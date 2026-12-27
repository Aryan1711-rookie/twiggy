"""Group orders: the host shares a link, guests add dishes to the host's cart.

Guests need no account and can only add. The host alone can preview and place.
Every dish must pass the host's rules and the guest's own.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.guardrails.food import (
    KNOWN_ALLERGENS, FoodSafetyError, build_constraints, normalize_allergens, validate_dish
)
from app.models import Dish, GroupContribution, GroupOrder, Order, Restaurant, User
from app.schemas.auth import Diet
from app.schemas.cart import CartUpdateRequest
from app.services.cart import CartError, load_cart, summarize_cart, update_cart

router = APIRouter(prefix="/api/group", tags=["Group orders"])

LINK_LIFETIME = timedelta(hours=2)
MAX_GUEST_ITEMS = 30
CLOSED = "This group order link is no longer active."


class GuestRules(BaseModel):
    diet: Diet = "nonveg"
    allergens: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("allergens")
    @classmethod
    def known_allergens(cls, value):
        normalized = normalize_allergens(value)
        if normalized - KNOWN_ALLERGENS:
            raise ValueError("Unknown allergen: food cannot be checked against it")
        return sorted(normalized)


class GuestAdd(GuestRules):
    name: str = Field(min_length=1, max_length=30)
    dish_id: str = Field(max_length=10)
    quantity: int = Field(default=1, ge=1, le=10)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = " ".join(value.split())
        if not value:
            raise ValueError("Enter your name")
        return value


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def guest_check(host, cart, restaurant, dish, rules):
    """Raise unless the dish is safe for the host and for this guest."""
    validate_dish(host, restaurant, dish, build_constraints(
        host, cart.requested_diet, cart.excluded_allergens))
    guest = SimpleNamespace(diet=rules.diet, allergens=rules.allergens)
    validate_dish(host, restaurant, dish, build_constraints(guest))


async def is_live(db, group, cart):
    if group.closed_at or group.expires_at <= datetime.now(timezone.utc):
        return False
    if cart.restaurant_id != group.restaurant_id:
        return False
    # An order placed after the link was made ends the group.
    placed = await db.scalar(
        select(func.count()).select_from(Order).where(
            Order.user_id == group.host_user_id,
            Order.created_at >= group.created_at,
        )
    )
    return not placed


async def open_group(db, token, lock=False):
    group = await db.scalar(select(GroupOrder).where(GroupOrder.token_hash == token_hash(token)))
    if group is None:
        raise HTTPException(404, CLOSED)
    host = await db.get(User, group.host_user_id)
    cart = await load_cart(db, host, lock=lock)
    if lock:
        # The host may have closed the link while we waited for the cart.
        await db.refresh(group)
    if not await is_live(db, group, cart):
        raise HTTPException(410, CLOSED)
    return group, host, cart


async def guest_view(db, group, host, cart, rules):
    restaurant = await db.get(Restaurant, group.restaurant_id)
    summary = await summarize_cart(db, host, cart)
    dishes = (await db.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant.id).order_by(Dish.name, Dish.price)
    )).all()
    menu, listed = [], set()
    for dish in dishes:
        try:
            guest_check(host, cart, restaurant, dish, rules)
        except FoodSafetyError:
            continue
        # The catalogue holds duplicates a guest cannot tell apart.
        key = (dish.name, dish.price, dish.veg_type, tuple(dish.allergens), dish.spice_level)
        if key in listed:
            continue
        listed.add(key)
        menu.append({"id": dish.id, "name": dish.name, "price": dish.price,
                     "veg_type": dish.veg_type, "allergens": dish.allergens,
                     "spice_level": dish.spice_level})
    # Deliberately omits the host's address, budget and dietary profile.
    return {
        "host_name": host.name.split()[0] if host.name.split() else "Your friend",
        "restaurant_name": restaurant.name,
        "expires_at": group.expires_at,
        "items": [{"name": i.name, "quantity": i.quantity, "total_price": i.total_price}
                  for i in summary.items],
        "total_amount": summary.total_amount,
        "menu": menu,
    }


@router.post("")
async def create_group(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    cart = await load_cart(db, user, lock=True)
    if not cart.restaurant_id:
        raise HTTPException(400, "Add one dish first, so friends know which restaurant.")
    now = datetime.now(timezone.utc)
    await db.execute(update(GroupOrder).where(
        GroupOrder.host_user_id == user.id, GroupOrder.closed_at.is_(None)
    ).values(closed_at=now))
    token = secrets.token_urlsafe(24)
    group = GroupOrder(host_user_id=user.id, restaurant_id=cart.restaurant_id,
                       token_hash=token_hash(token), expires_at=now + LINK_LIFETIME)
    db.add(group)
    await db.commit()
    return {"token": token, "expires_at": group.expires_at}


@router.get("")
async def group_status(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    group = await db.scalar(select(GroupOrder).where(
        GroupOrder.host_user_id == user.id
    ).order_by(GroupOrder.created_at.desc()).limit(1))
    if group is None or not await is_live(db, group, await load_cart(db, user)):
        return {"active": False, "contributions": []}
    rows = (await db.execute(
        select(GroupContribution, Dish.name)
        .join(Dish, Dish.id == GroupContribution.dish_id)
        .where(GroupContribution.group_id == group.id)
        .order_by(GroupContribution.created_at)
    )).all()
    return {"active": True, "expires_at": group.expires_at, "contributions": [
        {"guest_name": c.guest_name, "dish_name": name, "quantity": c.quantity}
        for c, name in rows
    ]}


@router.post("/close")
async def close_group(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await load_cart(db, user, lock=True)
    await db.execute(update(GroupOrder).where(
        GroupOrder.host_user_id == user.id, GroupOrder.closed_at.is_(None)
    ).values(closed_at=datetime.now(timezone.utc)))
    await db.commit()
    return {"active": False}


@router.post("/join/{token}")
async def join_group(token: str, rules: GuestRules, db: AsyncSession = Depends(get_db)):
    group, host, cart = await open_group(db, token)
    return await guest_view(db, group, host, cart, rules)


@router.post("/join/{token}/items")
async def guest_add(token: str, request: GuestAdd, db: AsyncSession = Depends(get_db)):
    # The cart row lock serialises guests and keeps the checks below current.
    group, host, cart = await open_group(db, token, lock=True)
    added = await db.scalar(select(func.coalesce(func.sum(GroupContribution.quantity), 0))
                            .where(GroupContribution.group_id == group.id))
    if added + request.quantity > MAX_GUEST_ITEMS:
        raise HTTPException(400, f"This group can add up to {MAX_GUEST_ITEMS} items.")
    dish = await db.get(Dish, request.dish_id)
    if dish is None or dish.restaurant_id != group.restaurant_id:
        raise HTTPException(400, "That dish is not on this menu.")
    try:
        guest_check(host, cart, await db.get(Restaurant, group.restaurant_id), dish, request)
        db.add(GroupContribution(group_id=group.id, guest_name=request.name,
                                 dish_id=dish.id, quantity=request.quantity))
        # Commits the item and its attribution together. Guest rules are not
        # passed on: they must not become limits on the host's whole cart.
        await update_cart(db, host, CartUpdateRequest(
            operation="add", dish_id=dish.id, quantity=request.quantity))
    except (CartError, FoodSafetyError):
        await db.rollback()
        # A generic message: the real one can reveal the host's limits.
        raise HTTPException(400, "That item can't be added to this order. Ask the host.")
    group, host, cart = await open_group(db, token)
    return await guest_view(db, group, host, cart, request)
