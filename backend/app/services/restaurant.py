from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, Restaurant, Dish

from app.schemas.restaurant import (
    RestaurantSearchRequest,
    RestaurantResponse,
    RestaurantMatch,
    DishResponse,
    SearchResponse,
    MenuResponse
)

from app.guardrails.food import (
    build_constraints,
    validate_dish,
    FoodSafetyError
)

from app.services.delivery import calculate_delivery_eta


def serialize_restaurant(restaurant):

    return RestaurantResponse(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        rating=restaurant.rating,
        is_open=restaurant.is_open
    )


def serialize_dish(
    dish,
    restaurant,
    user,
    quantity=1
):

    total = dish.price * quantity

    return DishResponse(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=dish.allergens,
        price=dish.price,
        quantity=quantity,
        total_price=total,
        rating=dish.rating,
        eta_minutes=calculate_delivery_eta(
            restaurant,
            user,
            dish.prep_minutes
        ),
        within_default_budget=total <= user.budget
    )


async def search_restaurants(
    db: AsyncSession,
    user: User,
    filters: RestaurantSearchRequest
) -> SearchResponse:

    constraints = build_constraints(
        user,
        filters.diet,
        filters.excluded_allergens
    )

    query = (
        select(Restaurant, Dish)
        .join(
            Dish,
            Restaurant.id == Dish.restaurant_id
        )
        .where(
            Restaurant.city == user.city,
            Restaurant.is_open.is_(True)
        )
    )

    if filters.restaurant_name:
        query = query.where(
            Restaurant.name.ilike(
                f"%{filters.restaurant_name}%"
            )
        )

    if filters.cuisine:
        query = query.where(
            Restaurant.cuisine.ilike(filters.cuisine)
        )

    if filters.dish_name:
        query = query.where(
            Dish.name.ilike(f"%{filters.dish_name}%")
        )

    if filters.max_price is not None:
        query = query.where(
            Dish.price <= filters.max_price
        )

    if filters.max_total is not None:
        query = query.where(
            Dish.price * filters.quantity
            <= filters.max_total
        )

    if filters.min_rating is not None:
        query = query.where(
            Restaurant.rating >= filters.min_rating
        )

    if filters.min_spice is not None:
        query = query.where(
            Dish.spice_level >= filters.min_spice
        )

    if filters.max_spice is not None:
        query = query.where(
            Dish.spice_level <= filters.max_spice
        )

    rows = (await db.execute(query)).all()

    grouped_dishes = defaultdict(list)
    restaurants = {}

    for restaurant, dish in rows:

        try:
            validate_dish(
                user,
                restaurant,
                dish,
                constraints
            )

        except FoodSafetyError:
            continue

        result = serialize_dish(
            dish,
            restaurant,
            user,
            filters.quantity
        )

        if (
            filters.max_eta_minutes is not None
            and result.eta_minutes > filters.max_eta_minutes
        ):
            continue

        restaurants[restaurant.id] = restaurant

        grouped_dishes[restaurant.id].append(result)

    matches = []

    for restaurant_id, dishes in grouped_dishes.items():

        dishes.sort(
            key=lambda d: (
                not d.within_default_budget,
                -d.rating,
                d.eta_minutes,
                d.total_price,
                d.id
            )
        )

        matches.append(
            RestaurantMatch(
                restaurant=serialize_restaurant(
                    restaurants[restaurant_id]
                ),
                dishes=dishes[:5],
                matching_dish_count=len(dishes)
            )
        )

    matches.sort(
        key=lambda item: (
            not item.dishes[0].within_default_budget,
            -item.dishes[0].rating,
            item.dishes[0].eta_minutes,
            -item.restaurant.rating
        )
    )

    return SearchResponse(
        matched_restaurants=len(matches),
        matched_dishes=sum(
            len(dishes)
            for dishes in grouped_dishes.values()
        ),
        results=matches[:filters.limit]
    )


async def get_menu(
    db: AsyncSession,
    user: User,
    restaurant_id: str
) -> MenuResponse | None:

    restaurant = await db.get(
        Restaurant,
        restaurant_id
    )

    if restaurant is None:
        return None

    if restaurant.city != user.city:
        return None

    restaurant_data = serialize_restaurant(restaurant)

    if not restaurant.is_open:

        return MenuResponse(
            restaurant=restaurant_data,
            dishes=[],
            orderable=False
        )

    constraints = build_constraints(user)

    dishes = (
        await db.scalars(
            select(Dish).where(
                Dish.restaurant_id == restaurant_id
            )
        )
    ).all()

    eligible_dishes = []

    for dish in dishes:

        try:
            validate_dish(
                user,
                restaurant,
                dish,
                constraints
            )

        except FoodSafetyError:
            continue

        eligible_dishes.append(
            serialize_dish(
                dish,
                restaurant,
                user
            )
        )

    eligible_dishes.sort(
        key=lambda d: (
            not d.within_default_budget,
            -d.rating,
            d.price
        )
    )

    return MenuResponse(
        restaurant=restaurant_data,
        dishes=eligible_dishes,
        orderable=bool(eligible_dishes)
    )