"""Render catalogue-backed options without letting the model relax restrictions."""
from app.guardrails.food import build_constraints, normalize_allergens


def verified_options(user, constraints, name, result):
    if not result or not result.get("ok"):
        return []
    data = result["data"]
    if name == "search_restaurants":
        groups = data["results"]
    elif name == "get_menu" and data.get("orderable"):
        groups = [{"restaurant": data["restaurant"], "dishes": data["dishes"]}]
    else:
        return []

    restrictions = build_constraints(
        user, constraints.get("diet"), constraints.get("excluded_allergens")
    )
    choices = []
    seen = set()
    for group in groups:
        restaurant = group["restaurant"]
        if not restaurant["is_open"] or restaurant["city"] != user.city:
            continue
        # Match Genie’s compact search results; menu results may have more.
        dishes = group["dishes"][:3] if name == "search_restaurants" else group["dishes"]
        for dish in dishes:
            if dish["id"] in seen or dish["restaurant_id"] != restaurant["id"]:
                continue
            if dish["veg_type"] not in restrictions.allowed_types:
                continue
            if restrictions.jain_required and not dish["jain_friendly"]:
                continue
            if normalize_allergens(dish["allergens"]) & restrictions.excluded_allergens:
                continue
            total = dish["price"] * dish["quantity"]
            if constraints.get("max_total") is not None and total > constraints["max_total"]:
                continue
            if (constraints.get("max_eta_minutes") is not None
                    and dish["eta_minutes"] > constraints["max_eta_minutes"]):
                continue
            seen.add(dish["id"])
            choices.append({
                "dish_id": dish["id"],
                "name": dish["name"],
                "restaurant_id": restaurant["id"],
                "restaurant_name": restaurant["name"],
                "quantity": dish["quantity"],
                "unit_price": dish["price"],
                "total_price": total,
                "eta_minutes": dish["eta_minutes"],
            })
            if len(choices) == 3:
                return choices
    return choices


def catalogue_reply(user, constraints, name, result):
    if not result.get("ok"):
        return (
            "I couldn't verify suitable dishes right now. "
            "Would you like me to try again?", []
        )

    options = verified_options(user, constraints, name, result)
    if not options:
        return (
            f"I couldn't find a matching option in {user.city} that meets your request. "
            "Would you like me to check another dish or cuisine while keeping "
            "your diet, allergy, and explicit budget restrictions?", []
        )

    lines = ["Here are matching options from the catalogue:"]
    for i, option in enumerate(options):
        label = chr(ord('A') + i)
        lines.append(
            f"{label}. {option['name']} × {option['quantity']} at "
            f"{option['restaurant_name']} — ₹{option['total_price']}, "
            f"about {option['eta_minutes']} min."
        )
        if option["total_price"] > user.budget:
            lines.append("  This is above your default budget.")
    lines.append("Choose an option by its letter or dish name.")
    return "\n".join(lines), options
