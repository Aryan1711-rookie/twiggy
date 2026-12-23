"""Validate model-generated commerce arguments before MCP dispatch."""
import re
from app.schemas.cart import CartUpdateRequest
from app.schemas.restaurant import RestaurantSearchRequest


from app.agent.cart_actions import clear_language


def explicit_clear(message):
    return clear_language(message) is not None


def catalogue_ids(name, result):
    if not result.get("ok"):
        return set()
    data = result["data"]
    if name == "search_restaurants":
        return {d["id"] for group in data["results"] for d in group["dishes"]}
    if name == "get_menu" and data.get("orderable"):
        return {d["id"] for d in data["dishes"]}
    return set()


def validate_model_arguments(name, arguments, cart, discovered_ids, message):
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object")
    if name == "search_restaurants":
        # Validate/coerce through the existing contract, not a parallel schema.
        return RestaurantSearchRequest.model_validate(arguments).model_dump(exclude_unset=True)
    if name != "add_to_cart":
        return arguments

    operation = arguments.get("operation", "add")
    if operation == "clear":
        if not explicit_clear(message):
            raise ValueError("Clearing the cart requires the user's explicit request.")
    else:
        did = arguments.get("dish_id")
        if not isinstance(did, str) or not did.strip():
            raise ValueError("Select a verified dish_id from search_restaurants, get_menu, or the current cart first.")
        current_ids = {item["dish_id"] for item in cart["items"]}
        if did not in current_ids and did not in discovered_ids:
            raise ValueError("That dish_id was not returned in the current search/menu or cart; verify it before adding.")
        if operation == "remove" and did not in current_ids:
            raise ValueError("Cannot remove an item that is not in the current cart.")
    request = CartUpdateRequest.model_validate(arguments)
    validated = request.model_dump(mode="json", exclude_unset=True)
    validated.setdefault("operation", request.operation)
    validated.setdefault("quantity", request.quantity)
    return validated
