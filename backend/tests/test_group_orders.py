import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from pydantic import ValidationError

from app.api.group import GuestAdd, GuestRules, guest_check, is_live, token_hash
from app.guardrails.food import FoodSafetyError


def person(diet="nonveg", allergens=()):
    return SimpleNamespace(diet=diet, allergens=list(allergens), city="Pune")


RESTAURANT = SimpleNamespace(id="r1", city="Pune", is_open=True, serves_jain=True)


def dish(veg_type="veg", allergens=()):
    return SimpleNamespace(id="d1", restaurant_id="r1", name="Test dish",
                           veg_type=veg_type, allergens=list(allergens),
                           is_available=True, jain_available=False)


def cart(diet=None, excluded=(), restaurant_id="r1"):
    return SimpleNamespace(requested_diet=diet, excluded_allergens=list(excluded),
                           restaurant_id=restaurant_id)


class GuestRuleTests(unittest.TestCase):
    def assert_blocked(self, host, basket, food, rules):
        with self.assertRaises(FoodSafetyError):
            guest_check(host, basket, RESTAURANT, food, rules)

    def test_host_rules_apply_to_guests(self):
        self.assert_blocked(person(allergens=["peanut"]), cart(),
                            dish(allergens=["peanut"]), GuestRules())
        self.assert_blocked(person(diet="veg"), cart(),
                            dish(veg_type="nonveg"), GuestRules())

    def test_guest_rules_apply_too(self):
        self.assert_blocked(person(), cart(), dish(allergens=["dairy"]),
                            GuestRules(allergens=["dairy"]))
        self.assert_blocked(person(), cart(), dish(veg_type="nonveg"),
                            GuestRules(diet="veg"))

    def test_rules_stated_for_this_cart_apply(self):
        self.assert_blocked(person(), cart(excluded=["soy"]),
                            dish(allergens=["soy"]), GuestRules())

    def test_safe_dish_is_allowed(self):
        guest_check(person(), cart(), RESTAURANT, dish(), GuestRules(diet="veg"))

    def test_unknown_allergen_is_rejected_not_ignored(self):
        with self.assertRaises(ValidationError):
            GuestRules(allergens=["sesame"])

    def test_blank_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            GuestAdd(name="   ", dish_id="d1")

    def test_only_a_hash_of_the_link_is_stored(self):
        self.assertNotIn("secret-token", token_hash("secret-token"))


class FakeDb:
    def __init__(self, orders=0):
        self.orders = orders

    async def scalar(self, query):
        return self.orders


class LinkLifetimeTests(unittest.IsolatedAsyncioTestCase):
    def group(self, closed=False, minutes=60):
        now = datetime.now(timezone.utc)
        return SimpleNamespace(closed_at=now if closed else None, restaurant_id="r1",
                               expires_at=now + timedelta(minutes=minutes),
                               host_user_id="u1", created_at=now)

    async def test_live_link(self):
        self.assertTrue(await is_live(FakeDb(), self.group(), cart()))

    async def test_dead_links(self):
        cases = {
            "closed": (FakeDb(), self.group(closed=True), cart()),
            "expired": (FakeDb(), self.group(minutes=-1), cart()),
            "cart cleared": (FakeDb(), self.group(), cart(restaurant_id=None)),
            "order placed": (FakeDb(orders=1), self.group(), cart()),
        }
        for name, args in cases.items():
            with self.subTest(name):
                self.assertFalse(await is_live(*args))
