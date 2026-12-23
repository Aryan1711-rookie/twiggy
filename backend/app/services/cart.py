from sqlalchemy import select

from app.models import Cart, CartItem, Dish, Restaurant

from app.schemas.cart import (
    CartUpdateRequest,
    CartResponse,
    CartItemResponse
)

from app.guardrails.food import (
    build_constraints,
    validate_dish,
    normalize_allergens
)

from app.services.delivery import calculate_delivery_eta


class CartError(ValueError):
    pass


DIET_STRICTNESS = {
    "nonveg": 0,
    "eggetarian": 1,
    "veg": 2,
    "jain": 3
}


def tightest_limit(*values):

    valid = [value for value in values if value is not None]

    return min(valid) if valid else None


async def load_cart(db, user, lock=False):

    query = select(Cart).where(
        Cart.user_id == user.id
    )

    if lock:
        query = query.with_for_update()

    cart = await db.scalar(query)

    if cart is None:
        raise CartError("Cart not found")

    return cart


async def load_cart_items(db, cart):

    query = (
        select(CartItem, Dish)
        .join(Dish, CartItem.dish_id == Dish.id)
        .where(CartItem.cart_id == cart.id)
    )

    return (await db.execute(query)).all()


async def summarize_cart(db, user, cart):

    rows = await load_cart_items(db, cart)

    items = []

    total = 0
    eta = None

    restaurant = None

    if cart.restaurant_id:
        restaurant = await db.get(
            Restaurant,
            cart.restaurant_id
        )

    for item, dish in rows:

        item_total = item.quantity * dish.price

        total += item_total

        if restaurant:

            item_eta = calculate_delivery_eta(
                restaurant,
                user,
                dish.prep_minutes
            )

            eta = max(eta or 0, item_eta)

        items.append(
            CartItemResponse(
                dish_id=dish.id,
                name=dish.name,
                quantity=item.quantity,
                unit_price=dish.price,
                total_price=item_total,
                allergens=dish.allergens,
                veg_type=dish.veg_type
            )
        )

    return CartResponse(
        cart_id=cart.id,
        restaurant_id=cart.restaurant_id,
        version=cart.version,
        items=items,
        total_amount=total,
        eta_minutes=eta,
        max_total=cart.max_total,
        max_eta_minutes=cart.max_eta_minutes,
        requested_diet=cart.requested_diet,
        excluded_allergens=cart.excluded_allergens,
        over_default_budget=total > user.budget,
        requires_high_value_confirmation=total > 2000
    )


async def view_cart(db, user):

    cart = await load_cart(db, user)

    return await summarize_cart(db, user, cart)


async def update_cart(
    db,
    user,
    request: CartUpdateRequest
):

    cart = await load_cart(db, user, lock=True)
    # Validate the confirmed snapshot while holding the row lock.
    if (
        (request.expected_cart_id is not None and request.expected_cart_id != cart.id)
        or (request.expected_cart_version is not None and request.expected_cart_version != cart.version)
    ):
        raise CartError("Cart changed since confirmation; request a fresh preview")

    rows = await load_cart_items(db, cart)

    existing = {
        dish.id: (item, dish)
        for item, dish in rows
    }

    # Clear the cart

    if request.operation == "clear":

        for item, _ in rows:
            await db.delete(item)

        cart.restaurant_id = None
        cart.max_total = None
        cart.max_eta_minutes = None
        cart.requested_diet = None
        cart.excluded_allergens = []

    # Remove an item

    elif (
        request.operation == "remove"
        or (
            request.operation == "set"
            and request.quantity == 0
        )
    ):

        entry = existing.get(request.dish_id)

        if entry is None:
            raise CartError("Dish not found in cart")

        item, _ = entry

        await db.delete(item)

        if len(existing) == 1:
            cart.restaurant_id = None

    # Add or change quantity

    else:

        dish = await db.get(Dish, request.dish_id)

        if dish is None:
            raise CartError("Dish not found")

        restaurant = await db.get(
            Restaurant,
            dish.restaurant_id
        )

        if restaurant is None:
            raise CartError("Restaurant not found")

        if (
            cart.restaurant_id
            and cart.restaurant_id != restaurant.id
        ):
            raise CartError(
                "Only one restaurant is allowed per cart"
            )

        diets = [
            diet for diet in [
                cart.requested_diet,
                request.diet
            ]
            if diet is not None
        ]

        requested_diet = max(
            diets,
            key=lambda value: DIET_STRICTNESS[value],
            default=None
        )

        excluded_allergens = sorted(
            normalize_allergens(
                cart.excluded_allergens
                + request.excluded_allergens
            )
        )

        constraints = build_constraints(
            user,
            requested_diet,
            excluded_allergens
        )

        max_total = tightest_limit(
            cart.max_total,
            request.max_total
        )

        max_eta = tightest_limit(
            cart.max_eta_minutes,
            request.max_eta_minutes
        )

        quantities = {
            current_dish.id: item.quantity
            for item, current_dish in rows
        }

        if request.operation == "add":

            quantities[dish.id] = (
                quantities.get(dish.id, 0)
                + request.quantity
            )

        else:
            quantities[dish.id] = request.quantity

        if any(q > 100 for q in quantities.values()):
            raise CartError("Maximum quantity exceeded")

        dishes = {
            current_dish.id: current_dish
            for _, current_dish in rows
        }

        dishes[dish.id] = dish

        total = 0
        eta = 0

        # Validate the entire prospective cart

        for dish_id, quantity in quantities.items():

            current_dish = dishes[dish_id]

            validate_dish(
                user,
                restaurant,
                current_dish,
                constraints
            )

            total += current_dish.price * quantity

            eta = max(
                eta,
                calculate_delivery_eta(
                    restaurant,
                    user,
                    current_dish.prep_minutes
                )
            )

        if max_total is not None and total > max_total:

            raise CartError(
                f"Cart total ₹{total} exceeds "
                f"budget ₹{max_total}"
            )

        if max_eta is not None and eta > max_eta:

            raise CartError(
                f"Delivery ETA {eta} minutes exceeds "
                f"limit of {max_eta} minutes"
            )

        # Apply mutation only after validation passes

        if dish.id in existing:

            existing[dish.id][0].quantity = quantities[dish.id]

        else:

            db.add(
                CartItem(
                    cart_id=cart.id,
                    dish_id=dish.id,
                    quantity=quantities[dish.id]
                )
            )

        cart.restaurant_id = restaurant.id
        cart.max_total = max_total
        cart.max_eta_minutes = max_eta
        cart.requested_diet = requested_diet
        cart.excluded_allergens = excluded_allergens

    # Invalidate any previous confirmation

    cart.version += 1

    await db.flush()

    result = await summarize_cart(db, user, cart)

    await db.commit()

    return result