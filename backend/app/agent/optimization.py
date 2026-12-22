import re


# These are the actual cuisine labels in the supplied Twiggy catalogue.
CUISINE_LABELS = (
    "Biryani", "Chinese", "Desserts", "Healthy", "North Indian",
    "Seafood", "South Indian", "Street Food",
)


def _phrase(value):
    return " ".join(re.findall(r"[^\W_]+", str(value or "").casefold()))


def _mentioned(phrase, user_text):
    return bool(phrase) and f" {phrase} " in f" {user_text} "


def optimize_search_arguments(arguments, message, user_history=()):
    """Keep user-specified cuisine, avoid unsupported inferred search filters.

    No dietary, allergen, price, quantity, location or ETA constraint is removed.
    Restaurant and concrete dish names remain intact.
    """
    arguments = dict(arguments)
    text = message.lower()
    arguments["limit"] = min(arguments.get("limit") or 3, 3)

    # Use only user utterances as evidence of a requested cuisine. An assistant
    # suggestion or an untrusted catalogue description is not user intent.
    user_text = _phrase(" ".join([*user_history, message]))
    cuisine = _phrase(arguments.get("cuisine"))
    explicit_cuisines = [
        label for label in CUISINE_LABELS
        if _mentioned(_phrase(label), user_text)
        or (label == "Desserts" and _mentioned("dessert", user_text))
    ]
    cuisine_mentioned = _mentioned(cuisine, user_text) or (
        cuisine == "desserts" and _mentioned("dessert", user_text)
    )
    if cuisine and not cuisine_mentioned and not explicit_cuisines:
        # Do not turn guesses like "Indian" for Jain food or "North Indian"
        # for a named biryani into hard SQL filters.
        arguments.pop("cuisine", None)
    elif (
        cuisine
        and cuisine not in {_phrase(label) for label in CUISINE_LABELS}
        and len(explicit_cuisines) == 1
    ):
        # The model emitted an unsupported broad label despite the user's
        # named catalogue category. Let the model's concrete dish constraint
        # remain in place, while using the supported category.
        label = explicit_cuisines[0]
        phrase = "dessert" if label == "Desserts" else _phrase(label)
        if not re.search(
            rf"\b(?:no|not|without|avoid|except|anything but|other than|don t want)\s+"
            rf"(?:any\s+)?{re.escape(phrase)}\b",
            user_text
        ):
            arguments["cuisine"] = label

    # "Dessert" is a category in this dataset, not a concrete dish name.
    # Translate only a generic dessert search requested by the user.
    dish_name = _phrase(arguments.get("dish_name"))
    if (
        dish_name in {"dessert", "desserts"}
        and (
            _mentioned("dessert", user_text)
            or _mentioned("desserts", user_text)
        )
        and _phrase(arguments.get("cuisine")) in {"", "dessert", "desserts"}
    ):
        arguments.pop("dish_name", None)
        arguments["cuisine"] = "Desserts"

    if re.search(
        r"\b(less spicy|not spicy|mild|low spice|non-spicy)\b", text
    ):
        if arguments.get("max_spice") is None:
            arguments["max_spice"] = 2
    elif re.search(
        r"\b(spicy|fiery|teekha|tikha)\b", text
    ):
        if arguments.get("min_spice") is None:
            arguments["min_spice"] = 4

    return arguments


def compact_dish(dish):

    return {
        "id": dish["id"],
        "name": dish["name"],
        "price": dish["price"],
        "quantity": dish["quantity"],
        "total_price": dish["total_price"],
        "diet": dish["veg_type"],
        "jain_friendly": dish["jain_friendly"],
        "allergens": dish["allergens"],
        "spice": dish["spice_level"],
        "rating": dish["rating"],
        "eta": dish["eta_minutes"]
    }


def compact_tool_result(name, result):

    if not result["ok"]:
        return result

    data = result["data"]

    if name == "search_restaurants":

        return {
            "ok": True,
            "data": {
                "matched_restaurants":
                    data["matched_restaurants"],

                "matched_dishes":
                    data["matched_dishes"],

                "results": [
                    {
                        "restaurant_id":
                            item["restaurant"]["id"],

                        "restaurant_name":
                            item["restaurant"]["name"],

                        "cuisine":
                            item["restaurant"]["cuisine"],

                        "dishes": [
                            compact_dish(dish)
                            for dish in item["dishes"][:3]
                        ]
                    }
                    for item in data["results"]
                ]
            }
        }

    if name == "get_menu":

        return {
            "ok": True,
            "data": {
                "restaurant": data["restaurant"],
                "orderable": data["orderable"],
                "dishes": [
                    compact_dish(dish)
                    for dish in data["dishes"]
                ]
            }
        }

    if name == "preview_order":

        return {
            "ok": True,
            "data": {
                "cart": data["cart"],
                "expires_at": data["expires_at"],
                "requires_additional_confirmation":
                    data["requires_additional_confirmation"]
            }
        }

    return result
