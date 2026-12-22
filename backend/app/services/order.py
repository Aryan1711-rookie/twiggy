import hashlib
import json

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import (
    User,
    Restaurant,
    Dish,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
    OrderStatusHistory
)

from app.services.cart import (
    load_cart,
    summarize_cart
)

from app.guardrails.food import (
    build_constraints,
    validate_dish
)

from app.schemas.order import (
    PreviewResponse,
    OrderResponse,
    OrderItemResponse
)


CONFIRMATION_TTL_MINUTES = 5
HIGH_VALUE_THRESHOLD = 2000


class CheckoutError(ValueError):
    pass


async def lock_checkout(db, user):

    user = await db.scalar(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if user is None:
        raise CheckoutError("User not found")

    cart = await load_cart(
        db,
        user,
        lock=True
    )

    return user, cart


def generate_snapshot_hash(user, summary):

    cart_data = summary.model_dump(mode="json")

    cart_data["items"] = sorted(
        cart_data["items"],
        key=lambda item: item["dish_id"]
    )

    snapshot = {
        "cart": cart_data,
        "user": {
            "id": str(user.id),
            "diet": user.diet,
            "allergens": sorted(user.allergens),
            "budget": user.budget,
            "city": user.city,
            "address": user.address,
            "lat": user.lat,
            "lng": user.lng
        }
    }

    serialized = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


async def validate_checkout(db, user, cart):

    if cart.restaurant_id is None:
        raise CheckoutError("Cart is empty")

    restaurant = await db.scalar(
        select(Restaurant)
        .where(Restaurant.id == cart.restaurant_id)
        .with_for_update()
    )

    if restaurant is None:
        raise CheckoutError("Restaurant not found")

    rows = (
        await db.execute(
            select(CartItem, Dish)
            .join(
                Dish,
                CartItem.dish_id == Dish.id
            )
            .where(CartItem.cart_id == cart.id)
            .order_by(Dish.id)
            .with_for_update()
        )
    ).all()

    if not rows:
        raise CheckoutError("Cart is empty")

    constraints = build_constraints(
        user,
        cart.requested_diet,
        cart.excluded_allergens
    )

    for item, dish in rows:

        if item.quantity <= 0:
            raise CheckoutError(
                "Invalid item quantity"
            )

        validate_dish(
            user,
            restaurant,
            dish,
            constraints
        )

    summary = await summarize_cart(
        db,
        user,
        cart
    )

    if (
        cart.max_total is not None
        and summary.total_amount > cart.max_total
    ):
        raise CheckoutError(
            "Cart exceeds requested budget"
        )

    if summary.eta_minutes is None:
        raise CheckoutError("Unable to calculate ETA")

    if (
        cart.max_eta_minutes is not None
        and summary.eta_minutes > cart.max_eta_minutes
    ):
        raise CheckoutError(
            "Delivery ETA exceeds requested limit"
        )

    snapshot_hash = generate_snapshot_hash(
        user,
        summary
    )

    return rows, summary, snapshot_hash


async def validate_confirmation(
    db,
    user,
    cart,
    confirmation_id,
    summary,
    snapshot_hash
):

    confirmation = await db.scalar(
        select(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.cart_id == cart.id
        )
        .with_for_update()
    )

    if confirmation is None:
        raise CheckoutError(
            "Invalid confirmation ID"
        )

    now = datetime.now(timezone.utc)

    if confirmation.used_at is not None:
        raise CheckoutError(
            "Confirmation has already been used"
        )

    if confirmation.expires_at <= now:
        raise CheckoutError(
            "Confirmation has expired"
        )

    if confirmation.cart_version != cart.version:
        raise CheckoutError(
            "Cart has changed. Preview again."
        )

    if confirmation.snapshot_hash != snapshot_hash:
        raise CheckoutError(
            "Checkout details have changed. Preview again."
        )

    if confirmation.total_amount != summary.total_amount:
        raise CheckoutError(
            "Order amount has changed"
        )

    return confirmation


# ==================================================
# PREVIEW ORDER
# ==================================================

async def preview_order(
    db,
    user,
    previous_confirmation_id=None
):

    user, cart = await lock_checkout(db, user)

    _, summary, snapshot_hash = await validate_checkout(
        db,
        user,
        cart
    )

    high_value = (
        summary.total_amount > HIGH_VALUE_THRESHOLD
    )

    acknowledged = False

    if previous_confirmation_id is not None:

        if not high_value:
            raise CheckoutError(
                "Additional confirmation is not required"
            )

        previous = await validate_confirmation(
            db,
            user,
            cart,
            previous_confirmation_id,
            summary,
            snapshot_hash
        )

        if previous.high_value_acknowledged:
            raise CheckoutError(
                "Use the final confirmation ID"
            )

        previous.used_at = datetime.now(timezone.utc)

        acknowledged = True

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        cart_version=cart.version,
        snapshot_hash=snapshot_hash,
        total_amount=summary.total_amount,
        high_value_acknowledged=acknowledged,
        expires_at=(
            datetime.now(timezone.utc)
            + timedelta(minutes=CONFIRMATION_TTL_MINUTES)
        )
    )

    db.add(confirmation)

    await db.flush()

    response = PreviewResponse(
        confirmation_id=confirmation.id,
        expires_at=confirmation.expires_at,
        cart=summary,
        delivery_address=user.address,
        requires_additional_confirmation=(
            high_value and not acknowledged
        )
    )

    await db.commit()

    return response


# ==================================================
# PLACE ORDER
# ==================================================

async def place_order(
    db,
    user,
    confirmation_id
):

    user, cart = await lock_checkout(db, user)

    rows, summary, snapshot_hash = await validate_checkout(
        db,
        user,
        cart
    )

    confirmation = await validate_confirmation(
        db,
        user,
        cart,
        confirmation_id,
        summary,
        snapshot_hash
    )

    if (
        summary.total_amount > HIGH_VALUE_THRESHOLD
        and not confirmation.high_value_acknowledged
    ):
        raise CheckoutError(
            "Additional confirmation required for orders above ₹2000"
        )

    order = Order(
        user_id=user.id,
        restaurant_id=cart.restaurant_id,
        confirmation_id=confirmation.id,
        status="PLACED",
        total_amount=summary.total_amount,
        eta_minutes=summary.eta_minutes,
        delivery_address=user.address,
        delivery_lat=user.lat,
        delivery_lng=user.lng
    )

    db.add(order)

    await db.flush()

    order_items = []

    for cart_item, dish in rows:

        order_item = OrderItem(
            order_id=order.id,
            dish_id=dish.id,
            dish_name=dish.name,
            quantity=cart_item.quantity,
            unit_price=dish.price
        )

        db.add(order_item)

        order_items.append(
            OrderItemResponse(
                dish_id=dish.id,
                name=dish.name,
                quantity=cart_item.quantity,
                unit_price=dish.price,
                total_price=(
                    cart_item.quantity * dish.price
                )
            )
        )

        await db.delete(cart_item)

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="PLACED"
        )
    )

    # Consume confirmation

    confirmation.used_at = datetime.now(timezone.utc)

    # Reset the cart

    cart.restaurant_id = None
    cart.max_total = None
    cart.max_eta_minutes = None
    cart.requested_diet = None
    cart.excluded_allergens = []

    cart.version += 1

    response = OrderResponse(
        order_id=order.id,
        restaurant_id=order.restaurant_id,
        status=order.status,
        total_amount=order.total_amount,
        eta_minutes=order.eta_minutes,
        delivery_address=order.delivery_address,
        items=order_items,
        created_at=order.created_at
    )

    await db.commit()

    return response