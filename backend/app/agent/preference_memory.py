"""Account-scoped preference memory derived from delivered orders.

History is a hint, never a source of current price, eligibility or availability.
All menu reads, cart mutations, and previews go through existing MCP tools.
"""
from dataclasses import dataclass, field
from datetime import datetime
from collections import Counter, defaultdict
from types import SimpleNamespace
from uuid import UUID
import re

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models import Order, OrderItem, Restaurant
from app.guardrails.food import build_constraints, validate_dish, FoodSafetyError


@dataclass(frozen=True)
class MemoryIntent:
    kind: str
    prepare: bool = False
    restaurant: str | None = None
    max_total: int | None = None
    max_eta_minutes: int | None = None


@dataclass(frozen=True)
class HistoryRow:
    order_id: UUID
    created_at: datetime
    restaurant_id: str
    restaurant_name: str
    cuisine: str
    dish_id: str
    dish_name: str
    quantity: int


@dataclass(frozen=True)
class MemoryPlan:
    kind: str
    restaurant_id: str
    items: tuple[tuple[str, int], ...]
    frequency: int


@dataclass
class MemoryResult:
    reply: str
    cart: dict
    preview: dict | None = None
    offer: MemoryPlan | None = None
    recommendations: list[dict] = field(default_factory=list)


def parse_memory_intent(message: str) -> MemoryIntent | None:
    """Conservative explicit intent grammar. Do not act on negated or ambiguous text."""
    text = " ".join(message.lower().replace("’", "'").split()).strip(" .?!")
    text = re.sub(r"^please\s+|\s+please$", "", text)
    budget = eta = None
    # Accept simple, explicit numeric limits at the end. More complex modifiers
    # are not interpreted by this deterministic path.
    for _ in range(6):
        restriction = re.search(
            r"\s+(?:(?:no|without|allergic to)\s+"
            r"(?:peanuts?|dairy|milk|gluten|soy|eggs?|shellfish|tree nuts|nuts)"
            r"|(?:jain|vegetarian|veg)(?: only)?)$", text
        )
        if restriction:
            # The existing capture_text_constraints function persists these
            # recognized restrictions from the original, unmodified message.
            text = text[:restriction.start()].strip()
            continue
        m = re.search(
            r"\s+(?:under|below|within|up to|at most)\s+"
            r"(?:₹|rs\.?|inr)?\s*([\d,]+)\s*(minutes?|mins?)?$", text
        )
        if not m:
            break
        n = int(m.group(1).replace(",", ""))
        if n <= 0 or n > 10000000:
            return None
        if m.group(2):
            eta = n if eta is None else min(eta, n)
        else:
            budget = n if budget is None else min(budget, n)
        text = text[:m.start()].strip()

    restaurant = None
    if " from " in text:
        text, restaurant = text.split(" from ", 1)
        if not restaurant.strip() or len(restaurant) > 150:
            return None
        restaurant = restaurant.strip()

    if text in {
        "show my preferences", "what are my preferences",
        "show my favourites", "show my favorites",
        "what are my favourites", "what are my favorites",
        "what do i usually order", "what do i order most",
        "what is my favourite restaurant", "what is my favorite restaurant",
    } and restaurant is None and budget is None and eta is None:
        return MemoryIntent("summary")

    usual = r"my usual(?: (?:order|meal|lunch|dinner|food))?"
    if re.fullmatch(r"(?:order|get me|add|prepare|reorder|repeat)\s+" + usual, text):
        return MemoryIntent("usual", True, restaurant, budget, eta)
    if re.fullmatch(r"(?:(?:what is|what's|show me|suggest|recommend|find) )?" + usual, text):
        return MemoryIntent("usual", False, restaurant, budget, eta)
    if text in {
        "repeat my last order", "reorder my last order", "order my last order",
        "order the same as last time", "order what i had last time",
        "get me the same as last time", "repeat last order",
    }:
        return MemoryIntent("last", True, restaurant, budget, eta)
    if text in {"same as last time", "show my last order", "what was my last order"}:
        return MemoryIntent("last", False, restaurant, budget, eta)
    return None


def references_memory(message: str) -> bool:
    """Catch ambiguous history references without letting the model guess."""
    return bool(re.search(
        r"\b(?:my usual|my last order|same as last time|what i had last time|"
        r"my favou?rites?|i usually order)\b", message, re.IGNORECASE
    ))


def history_statement(user_id: UUID, city: str):
    # Limit orders BEFORE joining items, so a repeat meal is never truncated.
    recent = (
        select(
            Order.id.label("order_id"), Order.created_at,
            Order.restaurant_id, Restaurant.name.label("restaurant_name"),
            Restaurant.cuisine,
        )
        .join(Restaurant, Restaurant.id == Order.restaurant_id)
        .where(Order.user_id == user_id, Order.status == "DELIVERED",
               Restaurant.city == city)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(50).subquery()
    )
    return (
        select(recent.c.order_id, recent.c.created_at, recent.c.restaurant_id,
               recent.c.restaurant_name, recent.c.cuisine, OrderItem.dish_id,
               OrderItem.dish_name, OrderItem.quantity)
        .join(OrderItem, OrderItem.order_id == recent.c.order_id)
        .order_by(recent.c.created_at.desc(), recent.c.order_id.desc(), OrderItem.dish_id)
    )


async def load_history(user_id: UUID, city: str) -> list[HistoryRow]:
    async with AsyncSessionLocal() as db:
        result = await db.execute(history_statement(user_id, city))
        return [HistoryRow(**row) for row in result.mappings()]


def _recent(rows):
    return sorted(rows, key=lambda r: (r.created_at, str(r.order_id)), reverse=True)


def select_plan(rows: list[HistoryRow], intent: MemoryIntent) -> MemoryPlan | None:
    rows = _recent(rows)
    if intent.restaurant:
        name = intent.restaurant.casefold()
        exact = {r.restaurant_id for r in rows if r.restaurant_name.casefold() == name}
        matching = exact or {
            r.restaurant_id for r in rows if name in r.restaurant_name.casefold()
        }
        # Do not silently pick one of multiple historical restaurants.
        if len(matching) != 1:
            return None
        rows = [r for r in rows if r.restaurant_id in matching]
    if not rows:
        return None

    if intent.kind == "last":
        latest = [r for r in rows if r.order_id == rows[0].order_id]
        quantities = Counter()
        for row in latest:
            quantities[row.dish_id] += row.quantity
        return MemoryPlan("last", rows[0].restaurant_id,
                          tuple(sorted(quantities.items())), 1)

    # Frequency counts distinct orders, not units bought in one transaction.
    groups = defaultdict(list)
    for row in rows:
        groups[(row.restaurant_id, row.dish_id)].append(row)
    _, ranked = max(
        groups.items(),
        key=lambda item: (len({r.order_id for r in item[1]}),
                          item[1][0].created_at, str(item[1][0].order_id),
                          item[0])
    )
    latest = ranked[0]
    return MemoryPlan("usual", latest.restaurant_id,
                      ((latest.dish_id, latest.quantity),),
                      len({r.order_id for r in ranked}))


def preference_summary(rows: list[HistoryRow]) -> str:
    if not rows:
        return ("I don't have any delivered orders for you in this city yet. "
                "What cuisine would you like today?")
    recent = _recent(rows)
    # Count each order once for restaurant and cuisine, and each dish once per order.
    order_rows = {row.order_id: row for row in reversed(recent)}
    restaurants = Counter(row.restaurant_name for row in order_rows.values())
    cuisines = Counter(row.cuisine for row in order_rows.values())
    per_order_dishes = {(row.order_id, row.dish_name): row.dish_name for row in recent}
    dishes = Counter(per_order_dishes.values())
    def top(counter):
        name, count = counter.most_common(1)[0]
        return f"{name} ({count} delivered orders)"
    return (
        f"From your {len(order_rows)} most recent delivered orders in this city:\n\n"
        f"- Most ordered dish: {top(dishes)}\n"
        f"- Most visited restaurant: {top(restaurants)}\n"
        f"- Most ordered cuisine: {top(cuisines)}\n\n"
        "These are past preferences, not current availability. "
        "Say 'my usual' to check your favourite against today's menu."
    )


def _expected_items(cart: dict) -> dict[str, int]:
    return {item["dish_id"]: item["quantity"] for item in cart["items"]}


async def use_plan(user, constraints: dict, plan: MemoryPlan, cart: dict,
                   call, *, prepare: bool) -> MemoryResult:
    """Verify exact historical IDs in a fresh MCP menu. Never place an order."""
    if prepare and cart["items"]:
        return MemoryResult(
            "Your cart already has items. I won't replace or duplicate them. "
            "Review or clear your cart first, then ask for your usual again.", cart
        )

    menu_result = await call("get_menu", {"restaurant_id": plan.restaurant_id})
    if not menu_result.get("ok"):
        return MemoryResult("I couldn't verify that past restaurant's current menu. "
                            "Would you like to search for something else?", cart)
    menu = menu_result["data"]
    restaurant = menu["restaurant"]
    if (not menu.get("orderable") or not restaurant.get("is_open")
            or restaurant["id"] != plan.restaurant_id
            or restaurant["city"] != user.city):
        return MemoryResult("That past restaurant is not currently orderable in your city. "
                            "Would you like a fresh recommendation?", cart)
    dishes = {dish["id"]: dish for dish in menu["dishes"]}
    verified = []
    try:
        restrictions = build_constraints(
            user, constraints.get("diet"), constraints.get("excluded_allergens")
        )
        for dish_id, quantity in plan.items:
            dish = dishes.get(dish_id)
            if dish is None or not 1 <= quantity <= 100:
                raise FoodSafetyError("Historical item unavailable or invalid")
            validate_dish(user, SimpleNamespace(**restaurant),
                          SimpleNamespace(**dish), restrictions)
            verified.append((dish, quantity))
    except (FoodSafetyError, KeyError, TypeError, ValueError):
        return MemoryResult("Your past meal no longer matches the current menu or your "
                            "dietary and allergy restrictions. Would you like a safe alternative?", cart)
    if not verified:
        return MemoryResult("There are no verified items in that past meal.", cart)

    total = sum(d["price"] * q for d, q in verified)
    eta = max(d["eta_minutes"] for d, _ in verified)
    if constraints.get("max_total") is not None and total > constraints["max_total"]:
        return MemoryResult(
            f"Your past meal currently costs ₹{total}, above your ₹{constraints['max_total']} "
            "limit. Would you like a cheaper option?", cart)
    if constraints.get("max_eta_minutes") is not None and eta > constraints["max_eta_minutes"]:
        return MemoryResult(
            f"Your past meal currently takes about {eta} minutes, above your "
            f"{constraints['max_eta_minutes']}-minute limit. Would you like a faster option?", cart)

    options = [{
        "dish_id": d["id"], "name": d["name"], "restaurant_id": restaurant["id"],
        "restaurant_name": restaurant["name"], "quantity": q, "unit_price": d["price"],
        "total_price": d["price"] * q, "eta_minutes": d["eta_minutes"],
    } for d, q in verified]
    lines = "\n".join(f"- {d['name']} × {q}" for d, q in verified)
    heading = (
        "Your last delivered order was" if plan.kind == "last" else
        f"You've ordered this dish in {plan.frequency} delivered order"
        f"{'s' if plan.frequency != 1 else ''}. Here is your past favourite"
    )
    explanation = (f"{heading} from {restaurant['name']}:\n{lines}\n\n"
                   f"Current total: ₹{total}\nEstimated delivery: {eta} minutes.")
    if total > user.budget:
        explanation += "\nThis exceeds your default budget."

    if not prepare:
        if cart["items"]:
            return MemoryResult(explanation + "\nYour cart already has items. "
                                "Review or clear it before reordering this meal.", cart,
                                recommendations=options)
        return MemoryResult(
            explanation + "\nWould you like me to add this and show an order preview? "
            "Reply yes to prepare it, not to place it.", cart, offer=plan,
            recommendations=options
        )

    # Explicit repeat order or yes to the separate memory offer. No place_order.
    expected = {}
    for dish, quantity in verified:
        result = await call("add_to_cart", {
            "dish_id": dish["id"], "operation": "set", "quantity": quantity,
            **{k: v for k, v in constraints.items()
               if k in {"diet", "excluded_allergens", "max_total", "max_eta_minutes"}}
        })
        if not result.get("ok"):
            fresh = await call("view_cart", {})
            if fresh.get("ok"):
                cart = fresh["data"]
            return MemoryResult(
                "I couldn't prepare the complete past meal. Check your current cart; "
                "I haven't placed an order or created a confirmation.", cart)
        cart = result["data"]
        expected[dish["id"]] = quantity
        if (cart["restaurant_id"] != restaurant["id"]
                or _expected_items(cart) != expected):
            return MemoryResult(
                "Your cart changed while I was preparing the meal. Please review it. "
                "No order was placed.", cart)

    preview = await call("preview_order", {})
    if not preview.get("ok"):
        return MemoryResult("I added the meal but couldn't get a valid order preview. "
                            "Review the cart before trying again.", cart)
    data = preview["data"]
    cart = data["cart"]
    if cart["restaurant_id"] != restaurant["id"] or _expected_items(cart) != expected:
        return MemoryResult("Your cart changed before I could show the preview. "
                            "Please review it; no order was placed.", cart)
    return MemoryResult("I found your past meal and prepared it.", cart, preview=data,
                        recommendations=options)
