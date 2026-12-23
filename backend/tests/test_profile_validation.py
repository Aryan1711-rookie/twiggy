"""Regression tests: misspelled profile allergens and invalid model cart calls."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from pydantic import ValidationError

with patch("groq.AsyncGroq"):
    from app.agent import genie
    from app.api import auth

from app.schemas.auth import AllergenUpdateRequest, EvalTokenRequest, ProfileResponse, SignupRequest
from app.agent.tool_validation import validate_model_arguments
from test_choice_selection import Fake, fake_session, completion, cart, profile


class ProfileSchemaTests(unittest.TestCase):
    def test_eval_and_signup_reject_unknown_allergen(self):
        base = {"diet":"nonveg","allergens":["shellfood"],"city":"Delhi","budget":500}
        with self.assertRaisesRegex(ValidationError, "Cannot verify allergens"):
            EvalTokenRequest(**base)
        with self.assertRaisesRegex(ValidationError, "Cannot verify allergens"):
            SignupRequest(**base, name="Test user", email="test@example.com",
                          password="test-password",address="Test address, Delhi",lat=0,lng=0)

    def test_canonical_aliases_and_missing_update_field(self):
        req=EvalTokenRequest(diet="nonveg",city="Delhi",allergens=["peanuts","milk","shellfish","nuts"])
        self.assertEqual(req.allergens,["dairy","peanut","shellfish","tree_nut"])
        with self.assertRaises(ValidationError):
            AllergenUpdateRequest()
        with self.assertRaises(ValidationError):
            AllergenUpdateRequest(allergens=["shellfood"])
        self.assertEqual(AllergenUpdateRequest(allergens=["shellfish"]).allergens, ["shellfish"])

    def test_legacy_invalid_profile_can_still_be_read_and_repaired(self):
        response=ProfileResponse(id=uuid4(),name="Test User",email="test@example.com",diet="nonveg",
                                 city="Delhi",budget=500,address="Test address",lat=0,lng=0,
                                 allergens=["shellfood"])
        self.assertEqual(response.allergens,["shellfood"])


class ProfileRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_authenticated_update_preserves_cart_and_invalidates_preview(self):
        u=NS(id=uuid4(),allergens=["shellfood"])
        current=NS(version=7,items=["existing"])
        db=NS(commit=AsyncMock())
        with patch.object(auth,"load_cart",AsyncMock(return_value=current)) as load:
            result=await auth.update_my_allergens(AllergenUpdateRequest(allergens=["shellfish"]),u,db)
        self.assertIs(result,u)
        self.assertEqual(u.allergens,["shellfish"])
        self.assertEqual(current.version,8)
        self.assertEqual(current.items,["existing"])
        load.assert_awaited_once_with(db,u,lock=True)
        db.commit.assert_awaited_once()


class ToolValidationTests(unittest.TestCase):
    def test_missing_and_unverified_ids_never_go_to_mcp(self):
        for args in [{"dish_id":None},{"dish_id":""},{"dish_id":"INVENTED"}]:
            with self.assertRaises(ValueError):
                validate_model_arguments("add_to_cart",args,cart(),{"D4"},"order dabeli")
        valid=validate_model_arguments("add_to_cart",{"dish_id":"D4","quantity":2},
                                       cart(),{"D4"},"order dabeli")
        self.assertEqual(valid["dish_id"],"D4")
        with self.assertRaises(ValidationError):
            validate_model_arguments("add_to_cart",{"dish_id":"D4","quantity":-1},
                                     cart(),{"D4"},"order dabeli")
    def test_clear_requires_explicit_user_request(self):
        with self.assertRaises(ValueError):
            validate_model_arguments("add_to_cart",{"operation":"clear"},cart(),set(),"order dabeli")
        allowed=validate_model_arguments("add_to_cart",{"operation":"clear"},cart(),set(),"clear my cart")
        self.assertEqual(allowed["operation"], "clear")


class AgentValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_unknown_saved_profile_blocks_search_and_order(self):
        u=profile()
        u.allergens=["shellfood"]
        fake=Fake()
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",fake.call), \
             patch.object(genie.model_router,"complete",AsyncMock(side_effect=AssertionError("No LLM"))):
            result=await genie.run_agent(u,"token","order a dabeli")
        self.assertIn("saved allergy profile",result.reply)
        self.assertIn("shellfood",result.reply)
        self.assertEqual([name for name,args in fake.calls],["view_cart"])
        self.assertFalse(result.awaiting_confirmation)

    async def test_missing_dish_id_recovers_without_invalid_mcp_call(self):
        u=profile()
        fake=Fake()
        model=AsyncMock(side_effect=[
            completion("add_to_cart",{"dish_id":None}),
            completion("search_restaurants",{"dish_name":"dabeli"}),
            completion("add_to_cart",{"dish_id":"D4"}),
            completion("preview_order",{}),
        ])
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",fake.call), \
             patch.object(genie.model_router,"complete",model):
            result=await genie.run_agent(u,"token","I would like a dabeli")
        self.assertTrue(result.awaiting_confirmation)
        self.assertEqual([name for name,args in fake.calls],
                         ["view_cart","search_restaurants","add_to_cart","preview_order"])
        self.assertEqual(fake.calls[2][1]["dish_id"],"D4")
        self.assertIsNone(result.order)
