from dataclasses import dataclass

from app.models import User, Dish, Restaurant


DIET_COMPATIBILITY = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"}
}

KNOWN_ALLERGENS = {
    "peanut",
    "tree_nut",
    "dairy",
    "gluten",
    "soy",
    "egg",
    "shellfish"
}

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "groundnuts": "peanut",
    "groundnut": "peanut",
    "milk": "dairy",
    "eggs": "egg",
    "soya": "soy",
    "soybean": "soy",
    "lactose": "dairy",
    "tree nuts": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut"
}


class FoodSafetyError(ValueError):
    pass


@dataclass(frozen=True)
class FoodConstraints:

    allowed_types: frozenset[str]
    excluded_allergens: frozenset[str]
    jain_required: bool


def normalize_allergens(allergens):

    normalized = set()

    for allergen in allergens:
        value = allergen.strip().lower()

        if value == "nuts":
            normalized.update({"peanut", "tree_nut"})

        elif value:
            normalized.add(
                ALLERGEN_ALIASES.get(value, value)
            )

    return normalized


def build_constraints(
    user: User,
    requested_diet: str | None = None,
    excluded_allergens: list[str] | None = None
) -> FoodConstraints:

    allowed_types = DIET_COMPATIBILITY[user.diet].copy()

    if requested_diet:
        allowed_types &= DIET_COMPATIBILITY[requested_diet]

    allergens = normalize_allergens(
        user.allergens + (excluded_allergens or [])
    )

    unknown = allergens - KNOWN_ALLERGENS

    if unknown:
        raise FoodSafetyError(
            f"Cannot verify allergens: {', '.join(sorted(unknown))}"
        )

    return FoodConstraints(
        allowed_types=frozenset(allowed_types),
        excluded_allergens=frozenset(allergens),
        jain_required=(
            user.diet == "jain"
            or requested_diet == "jain"
        )
    )


def validate_dish(
    user: User,
    restaurant: Restaurant,
    dish: Dish,
    constraints: FoodConstraints
):

    if not restaurant.is_open:
        raise FoodSafetyError("Restaurant is closed")

    if restaurant.city != user.city:
        raise FoodSafetyError(
            "Restaurant is outside your delivery city"
        )

    if dish.restaurant_id != restaurant.id:
        raise FoodSafetyError("Invalid restaurant-dish relationship")

    if dish.veg_type not in constraints.allowed_types:
        raise FoodSafetyError(
            "Dish violates dietary preferences"
        )

    if constraints.jain_required and not dish.jain_friendly:
        raise FoodSafetyError(
            "Dish is not Jain-friendly"
        )

    dish_allergens = normalize_allergens(dish.allergens)

    conflicts = dish_allergens & constraints.excluded_allergens

    if conflicts:
        raise FoodSafetyError(
            f"Dish contains restricted allergens: "
            f"{', '.join(sorted(conflicts))}"
        )