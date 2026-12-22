import unittest

from app.agent.optimization import optimize_search_arguments


class SearchPlanningTests(unittest.TestCase):
    def test_inferred_indian_filter_does_not_block_jain_meal(self):
        original = {
            "cuisine": "Indian", "diet": "jain", "excluded_allergens": ["gluten"],
            "max_total": 300, "max_eta_minutes": 30, "quantity": 2, "limit": 8,
        }
        expected = {**original, "limit": 3}
        expected.pop("cuisine")
        result = optimize_search_arguments(original, "get me a light Jain lunch")
        self.assertEqual(result, expected)
        self.assertEqual(original["cuisine"], "Indian")

    def test_explicit_chinese_restriction_is_preserved(self):
        args = {"cuisine": "Chinese", "diet": "veg", "excluded_allergens": ["soy"]}
        result = optimize_search_arguments(args, "Chinese food, I am allergic to soy")
        self.assertEqual(result["cuisine"], "Chinese")
        self.assertEqual(result["excluded_allergens"], ["soy"])

    def test_previous_user_cuisine_is_preserved(self):
        args = {"cuisine": "South Indian", "diet": "jain"}
        result = optimize_search_arguments(
            args, "make it less spicy", ["I'd like South-Indian food"]
        )
        self.assertEqual(result["cuisine"], "South Indian")
        self.assertEqual(result["max_spice"], 2)

    def test_named_biryani_retains_exact_name_and_quantity(self):
        args = {
            "cuisine": "Indian", "dish_name": "chicken biryani",
            "quantity": 2, "diet": "nonveg", "max_total": 500,
        }
        result = optimize_search_arguments(args, "chicken biryani for two")
        self.assertEqual(result["cuisine"], "Biryani")
        self.assertEqual(result["dish_name"], "chicken biryani")
        self.assertEqual(result["quantity"], 2)
        self.assertEqual(result["max_total"], 500)

    def test_generic_dessert_category_preserves_budget_and_allergies(self):
        args = {
            "dish_name": "dessert", "diet": "veg",
            "excluded_allergens": ["tree_nut"], "max_total": 150,
        }
        result = optimize_search_arguments(args, "a dessert under 150")
        self.assertEqual(result["cuisine"], "Desserts")
        self.assertNotIn("dish_name", result)
        self.assertEqual(result["excluded_allergens"], ["tree_nut"])
        self.assertEqual(result["max_total"], 150)

    def test_explicit_unsupported_cuisine_is_not_silently_relaxed(self):
        result = optimize_search_arguments({"cuisine": "Indian"}, "Indian food please")
        self.assertEqual(result["cuisine"], "Indian")

    def test_negative_cuisine_mention_is_not_used_to_override(self):
        result = optimize_search_arguments(
            {"cuisine": "Indian"}, "I don't want Chinese food"
        )
        self.assertNotEqual(result.get("cuisine"), "Chinese")


if __name__ == "__main__":
    unittest.main(verbosity=2)
