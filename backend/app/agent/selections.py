"""Deterministic named-order and displayed-option selection.

MCP remains the authority for catalogue, eligibility, cart and confirmation.
"""
import re
from types import SimpleNamespace
from dataclasses import dataclass
from app.guardrails.food import build_constraints, validate_dish, FoodSafetyError


def phrase(value):
    return " ".join(re.findall(r"[^\W_]+", str(value or "").casefold()))


def base_name(value):
    return phrase(re.sub(r"\s*\([^)]*\)\s*$", "", str(value or "")))


def parse_simple_order(message):
    """Handle precise 'order a dish' requests, not complex meal descriptions."""
    text = message.casefold().strip(" .!?")
    text = re.sub(r"^please\s+|\s+please$", "", text)
    match = re.fullmatch(r"order\s+(?:me\s+)?(.+)", text)
    if not match:
        return None
    name = re.sub(r"\s+for me$", "", match.group(1)).strip()
    quantity = 1
    qty_match = re.match(r"^(a|an|one|two|three|four|five|\d+)\s+", name)
    if qty_match:
        counts = {"a":1,"an":1,"one":1,"two":2,"three":3,"four":4,"five":5}
        value = qty_match.group(1)
        quantity = counts[value] if value in counts else int(value)
        name = name[qty_match.end():]
    if quantity < 1 or quantity > 100 or not name or len(name) > 120:
        return None
    # Keep complex requests in the regular planning path. Never discard a
    # constraint, restaurant preference, modifier, or a negation to force a match.
    if re.search(r"\b(something|anything|meal|meals|food|dishes|dish|lunch|dinner|breakfast|dessert|desserts|under|below|within|minutes?|budget|from|with|without|no|not|except|and|or|for|less|more|spicy|mild|usual|last|cart|please|allergic|allergy|free)\b", name):
        return None
    if not re.fullmatch(r"[\w\s()'-]+", name, re.UNICODE):
        return None
    # Exact names and variants are checked against returned catalogue data.
    return name, quantity


def matches_requested_dish(dish_name, target):
    if "(" in target:
        return phrase(dish_name) == phrase(target)
    actual = base_name(dish_name)
    wanted = base_name(target)
    if wanted == "dosa":
        # A generic dosa request can select a verified named dosa variant,
        # but a specific named request still requires an exact base name.
        return actual == "dosa" or actual.endswith(" dosa")
    return actual == wanted or (actual + "s") == wanted


def displayed_choice(message, options):
    """Return (is_reference, unique_choice_or_none). A/B/C never reach the LLM."""
    text = phrase(message)
    ordinal = {
        "a":0,"b":1,"c":2,"d":3,"1":0,"2":1,"3":2,"4":3,
        "first":0,"second":1,"third":2,"fourth":3,
    }
    key = re.sub(r"^(?:option|choice)\s+|\s+(?:option|choice)$", "", text)
    if key in ordinal and (options or key in {'a', 'b', 'c', 'd'} or 'option' in text or 'choice' in text):
        index = ordinal[key]
        return True, options[index] if index < len(options) else None
    # A named selection can match a displayed variant or its unambiguous base.
    exact = [o for o in options if phrase(o["name"]) == text]
    if len(exact) == 1:
        return True, exact[0]
    if len(exact) > 1:
        return True, None
    same_base = [o for o in options if base_name(o["name"]) == text]
    if same_base:
        return True, same_base[0] if len(same_base) == 1 else None
    return False, None


@dataclass
class ChoiceResult:
    reply: str
    cart: dict
    preview: dict | None = None


async def prepare_choice(user, constraints, option, cart, call):
    """Resolve a verified id and quantity, add safely, then preview; never place."""
    rid, did, quantity = option["restaurant_id"], option["dish_id"], option["quantity"]
    if cart["items"] and cart["restaurant_id"] != rid:
        return ChoiceResult("Your current cart belongs to another restaurant. "
                            "I won't clear or replace it. Review or clear it before adding this dish.", cart)
    if not 1 <= quantity <= 100:
        return ChoiceResult("Please choose a valid quantity from 1 to 100.", cart)

    result = await call("get_menu", {"restaurant_id": rid})
    if not result.get("ok"):
        return ChoiceResult("I couldn't verify that restaurant's current menu. Please try searching again.",cart)
    menu = result["data"]
    restaurant = menu["restaurant"]
    dish = next((d for d in menu["dishes"] if d["id"] == did), None)
    if not menu["orderable"] or restaurant["id"] != rid or dish is None:
        return ChoiceResult("That dish is no longer available or eligible. Would you like a new search?",cart)
    try:
        restrictions = build_constraints(user, constraints.get("diet"), constraints.get("excluded_allergens"))
        validate_dish(user, SimpleNamespace(**restaurant), SimpleNamespace(**dish), restrictions)
    except (FoodSafetyError, KeyError, TypeError, ValueError):
        return ChoiceResult("That dish no longer satisfies your current diet or allergy restrictions. "
                            "Would you like a different option?",cart)
    current_total = cart["total_amount"] + dish["price"] * quantity
    if constraints.get("max_total") is not None and current_total > constraints["max_total"]:
        return ChoiceResult(f"Adding this would exceed your ₹{constraints['max_total']} cart budget. "
                            "Would you like another option?",cart)
    if constraints.get("max_eta_minutes") is not None and dish["eta_minutes"] > constraints["max_eta_minutes"]:
        return ChoiceResult("That dish exceeds your delivery time limit. Would you like a faster option?",cart)

    added = await call("add_to_cart", {
        "dish_id":did,"quantity":quantity,"operation":"add",
        **{k:v for k,v in constraints.items()
           if k in {"diet","excluded_allergens","max_total","max_eta_minutes"}}
    })
    if not added.get("ok"):
        fresh = await call("view_cart", {})
        if fresh.get("ok"):
            cart = fresh["data"]
        return ChoiceResult("I couldn't add the selected dish. Please review your cart and restrictions. "
                            "No order was placed.",cart)
    cart = added["data"]
    preview = await call("preview_order", {})
    if not preview.get("ok"):
        return ChoiceResult("I added the selected dish, but the preview failed. Review your cart. "
                            "No order was placed.",cart)
    return ChoiceResult(f"Added {dish['name']} × {quantity} from {restaurant['name']}.",
                        preview["data"]["cart"],preview["data"])


def catalogue_priority(name, arguments, result):
    """Prefer successful, specific searches over broad retries or failed tools."""
    if not result.get("ok"):
        return -2
    if name == "get_menu":
        return 1 if result["data"].get("orderable") and result["data"].get("dishes") else -1
    if not result["data"].get("matched_dishes"):
        return -1
    return 2 if arguments.get("dish_name") else 1 if arguments.get("restaurant_name") else 0
