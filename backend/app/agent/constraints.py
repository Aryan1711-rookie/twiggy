import re

from app.guardrails.food import normalize_allergens, KNOWN_ALLERGENS


DIET_RANK = {
    "nonveg": 0,
    "eggetarian": 1,
    "veg": 2,
    "jain": 3
}


def remember_constraints(state, values):

    for key in ["max_total", "max_eta_minutes"]:

        value = values.get(key)

        if isinstance(value, int) and value > 0:

            current = state.get(key)

            state[key] = (
                min(current, value)
                if current is not None
                else value
            )

    diet = values.get("diet")

    if diet in DIET_RANK:

        current = state.get("diet")

        if (
            current is None
            or DIET_RANK[diet] > DIET_RANK[current]
        ):
            state["diet"] = diet

    allergens = values.get("excluded_allergens") or []

    if isinstance(allergens, list):

        state["excluded_allergens"] = sorted(
            normalize_allergens(
                state.get("excluded_allergens", [])
                + allergens
            )
        )


def capture_text_constraints(state, message):

    text = message.lower()

    budget_pattern = (
        r"(?:under|below|up to|at most|within|budget(?: of)?)"
        r"\s*(?:₹|rs\.?|inr)?\s*([\d,]+)"
        r"\s*(minutes?|mins?|hours?|hrs?)?"
    )

    for match in re.finditer(budget_pattern, text):

        if match.group(2):
            continue

        remember_constraints(
            state,
            {
                "max_total": int(
                    match.group(1).replace(",", "")
                )
            }
        )

    eta = re.search(
        r"(?:within|under|in|at most)\s*(\d+)\s*(?:minutes?|mins?)",
        text
    )

    if eta:

        remember_constraints(
            state,
            {"max_eta_minutes": int(eta.group(1))}
        )

    if "jain" in text:

        remember_constraints(
            state,
            {"diet": "jain"}
        )

    elif (
        re.search(r"\b(vegetarian|veg)\b", text)
        and not re.search(r"\bnon[- ]?veg", text)
    ):

        remember_constraints(
            state,
            {"diet": "veg"}
        )

    allergens = []

    for allergen in [
        "peanut",
        "peanuts",
        "dairy",
        "milk",
        "gluten",
        "soy",
        "egg",
        "eggs",
        "shellfish",
        "tree nuts",
        "nuts"
    ]:

        pattern = (
            rf"(?:no|without|allergic to)\s+{re.escape(allergen)}\b"
            rf"|{re.escape(allergen)}[- ]free"
        )

        if re.search(pattern, text):
            allergens.append(allergen)

    remember_constraints(
        state,
        {"excluded_allergens": allergens}
    )


class InvalidAllergenFilter(ValueError):
    pass


def apply_constraints(state, arguments):
    # A malformed model-generated allergen must never poison conversation state.
    # Reject it before any write; do not silently remove the requested exclusion.
    incoming = arguments.get("excluded_allergens")
    if incoming is not None:
        if not isinstance(incoming, list) or any(not isinstance(x, str) for x in incoming):
            raise InvalidAllergenFilter("Allergen exclusions must be a list of known allergens")
        unknown = normalize_allergens(incoming) - KNOWN_ALLERGENS
        if unknown:
            raise InvalidAllergenFilter("Cannot verify allergen: " + ", ".join(sorted(unknown)))
    existing = normalize_allergens(state.get("excluded_allergens", [])) - KNOWN_ALLERGENS
    if existing:
        raise InvalidAllergenFilter("Cannot verify saved allergen restrictions")
    remember_constraints(state, arguments)
    arguments.update(state)
    return arguments