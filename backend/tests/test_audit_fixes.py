import unittest
from types import SimpleNamespace

from app.agent.constraints import capture_text_constraints, stated_allergens
from app.agent.genie import CONFIRMATIONS, SOFT_ACKNOWLEDGEMENTS
from app.api import orders
from app.guardrails.food import FoodSafetyError, build_constraints, validate_dish


class StatedAllergenTests(unittest.TestCase):
    def test_phrasings(self):
        cases = {
            "no peanuts": ["peanut"],
            "I'm allergic to peanuts and dairy": ["dairy", "peanut"],
            "no peanuts or dairy": ["dairy", "peanut"],
            "no peanuts, dairy or gluten please": ["dairy", "gluten", "peanut"],
            "nut free please": ["peanut", "tree_nut"],
            "no tree nuts": ["tree_nut"],
            "I have a peanut allergy": ["peanut"],
            "peanut and dairy allergy": ["dairy", "peanut"],
            "my allergies are egg and soy": ["egg", "soy"],
            "mujhe peanut se allergy hai": ["peanut"],
            "lactose intolerant": ["dairy"],
            "dairy mat dalna": ["dairy"],
        }
        for message, expected in cases.items():
            with self.subTest(message):
                self.assertEqual(stated_allergens(message), expected)

    def test_does_not_swallow_the_requested_food(self):
        self.assertEqual(stated_allergens("no peanuts, egg curry please"), ["peanut"])
        self.assertEqual(stated_allergens("no, milk is fine"), [])
        self.assertEqual(stated_allergens("order an egg curry"), [])
        self.assertEqual(stated_allergens("no onion in my milkshake"), [])

    def test_captured_into_state(self):
        state = {}
        capture_text_constraints(state, "I have a peanut allergy, under 300")
        self.assertEqual(state["excluded_allergens"], ["peanut"])
        self.assertEqual(state["max_total"], 300)


class GuardrailTests(unittest.TestCase):
    def test_chat_allergy_blocks_dish(self):
        user = SimpleNamespace(diet="veg", allergens=[], city="Pune")
        restaurant = SimpleNamespace(id="R1", city="Pune", is_open=True)
        dish = SimpleNamespace(restaurant_id="R1", veg_type="veg",
                               jain_friendly=False, allergens=["dairy"])
        constraints = build_constraints(user, None, stated_allergens("lactose intolerant"))
        with self.assertRaises(FoodSafetyError):
            validate_dish(user, restaurant, dish, constraints)


class ApprovalTests(unittest.TestCase):
    def test_soft_words_never_place_orders(self):
        self.assertFalse(CONFIRMATIONS & SOFT_ACKNOWLEDGEMENTS)


class RestImportTests(unittest.TestCase):
    def test_order_routes_have_their_services(self):
        for name in ("preview_order", "place_order", "CheckoutError"):
            self.assertTrue(hasattr(orders, name), name)
