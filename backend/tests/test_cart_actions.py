import copy
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from uuid import uuid4

with patch("groq.AsyncGroq"):
    from app.agent import genie

from app.agent.cart_actions import clear_language, explicit_clear_confirmation, PendingCartClear
from app.schemas.cart import CartUpdateRequest
from app.agent.selections import parse_simple_order, matches_requested_dish
from app.services import cart as service
from test_choice_selection import Fake, fake_session, completion, profile, dish


class FakeCart(Fake):
    def __init__(self):
        super().__init__()
        self.cart.update(restaurant_id="R1", total_amount=230, eta_minutes=25,
                         items=[{"dish_id":"D4","name":"Dabeli (Regular)","quantity":2,"unit_price":115}])
    async def call(self, session, name, args):
        if name=="add_to_cart":
            self.calls.append((name,args.copy()))
            assert args["expected_cart_id"] == self.cart["cart_id"]
            assert args["expected_cart_version"] == self.cart["version"]
            if args["operation"]=="clear":
                self.cart.update(items=[], total_amount=0, restaurant_id=None, eta_minutes=None)
            else:
                assert args["operation"]=="set"
                self.cart["items"][0]["quantity"]=args["quantity"]
                self.cart["total_amount"]=args["quantity"]*115
            self.cart["version"]+=1
            return {"ok":True,"data":copy.deepcopy(self.cart)}
        return await super().call(session,name,args)


class ParserTests(unittest.TestCase):
    def test_dosa_family_and_order_me(self):
        self.assertEqual(parse_simple_order("order me a dosa"), ("dosa", 1))
        self.assertTrue(matches_requested_dish("Mysore Masala Dosa (Regular)", "dosa"))
        self.assertFalse(matches_requested_dish("Pani Puri", "dosa"))
        self.assertFalse(matches_requested_dish("Mysore Masala Dosa", "Masala Dosa"))

    def test_explicit_hinglish_and_negative(self):
        self.assertEqual(clear_language("mera cart se saara item hta do"),"hinglish")
        self.assertEqual(clear_language("cart khaali kar do!"),"hinglish")
        self.assertEqual(clear_language("clear my cart"),"en")
        self.assertIsNone(clear_language("do not clear my cart"))
        self.assertIsNone(clear_language("mera cart se saara item hta do but order dosa"))
        self.assertFalse(explicit_clear_confirmation("yes but don't clear"))
        self.assertTrue(explicit_clear_confirmation("haan, cart khali kar do"))


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.user=profile(); self.cid=uuid4(); self.fake=FakeCart()
        self.ctx=patch.object(genie,"connect_mcp",fake_session); self.ctx.start()
        self.addCleanup(self.ctx.stop)
        self.ctx2=patch.object(genie,"execute_tool",self.fake.call); self.ctx2.start()
        self.addCleanup(self.ctx2.stop)
        self.model=patch.object(genie.model_router,"complete",AsyncMock(side_effect=AssertionError("Unexpected LLM")))
        self.model.start();self.addCleanup(self.model.stop)

    @property
    def state(self):
        return genie.conversations[(str(self.user.id),str(self.cid))]

    async def turn(self,message):
        return await genie.run_agent(self.user,"test-token",message,self.cid)

    async def test_screenshot_clear_yes(self):
        first=await self.turn("mera cart se saara item hta do")
        self.assertIn("Haan",first.reply)
        self.assertFalse(first.awaiting_confirmation)
        self.assertEqual(first.cart["total_amount"],230)
        self.assertEqual([n for n,_ in self.fake.calls],["view_cart"])
        second=await self.turn("haan")
        self.assertEqual(second.cart["items"],[])
        self.assertIsNone(second.order)
        self.assertIn("khaali",second.reply)
        self.assertEqual([n for n,_ in self.fake.calls],["view_cart","view_cart","add_to_cart"])
        replay=await self.turn("haan")
        self.assertIn("no pending",replay.reply.lower())
        self.assertEqual([n for n,_ in self.fake.calls].count("add_to_cart"),1)

    async def test_no_and_conflicting_approval(self):
        await self.turn("clear my cart")
        response=await self.turn("nahi")
        self.assertEqual(response.cart["total_amount"],230)
        await self.turn("clear my cart")
        response=await self.turn("place order")
        self.assertIsNone(response.order)
        self.assertEqual(response.cart["total_amount"],230)
        self.assertNotIn("add_to_cart",[n for n,_ in self.fake.calls])

    async def test_changed_cart_never_clears(self):
        await self.turn("clear my cart")
        self.fake.cart["version"]+=1
        response=await self.turn("yes")
        self.assertIn("changed",response.reply)
        self.assertEqual(response.cart["total_amount"],230)

    async def test_expired_clear_never_clears(self):
        await self.turn("clear my cart")
        with patch("app.agent.cart_actions.time.monotonic",return_value=10**15):
            response=await self.turn("yes")
        self.assertIn("expired",response.reply)
        self.assertEqual(response.cart["total_amount"],230)

    async def test_model_clear_proposal_needs_action_specific_yes(self):
        with patch.object(genie.model_router,"complete",AsyncMock(return_value=completion("add_to_cart",{"operation":"clear"}))):
            first=await self.turn("start from scratch with nothing in the basket")
        self.assertIn("yes, clear my cart",first.reply)
        second=await self.turn("yes")
        self.assertEqual(second.cart["total_amount"],230)
        third=await self.turn("yes, clear my cart")
        self.assertEqual(third.cart["items"],[])
        self.assertIsNone(third.order)

    async def test_order_preview_not_approved_by_a_clear_action(self):
        await self.turn("clear my cart")
        self.assertIsNone(self.state.pending)
        result=await self.turn("haan")
        self.assertIsNone(result.order)
        self.assertNotIn("place_order",[n for n,_ in self.fake.calls])

    async def test_mixed_identity_preserved_and_failed_search_followup_clarifies(self):
        first=await self.turn("Who are you? Also order me a dosa.")
        self.assertIn("Genie",first.reply)
        self.assertIn("dosa",first.reply.lower())
        self.assertIn("search_restaurants",[n for n,_ in self.fake.calls])
        self.assertEqual(next(a for n,a in self.fake.calls if n=="search_restaurants")["dish_name"],"dosa")
        second=await self.turn("make it two")
        self.assertIn("Which dish",second.reply)
        self.assertEqual(second.cart["total_amount"],230)
        self.assertNotIn("add_to_cart",[n for n,_ in self.fake.calls])

    async def test_quantity_edit_revalidates_and_previews(self):
        await self.turn("Who are you?")
        self.state.pending={"cart":copy.deepcopy(self.fake.cart)}
        response=await self.turn("make it three")
        self.assertEqual(response.cart["items"][0]["quantity"],3)
        self.assertTrue(response.awaiting_confirmation)
        self.assertIsNone(response.order)
        self.assertEqual([n for n,_ in self.fake.calls],["view_cart","add_to_cart","preview_order"])


class CartServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_stale_version_rejected_under_cart_row_lock(self):
        cart=NS(id=uuid4(),version=3)
        with patch.object(service,"load_cart",AsyncMock(return_value=cart)) as load, \
             patch.object(service,"load_cart_items",AsyncMock()) as rows:
            with self.assertRaisesRegex(service.CartError,"Cart changed"):
                await service.update_cart(NS(), NS(), CartUpdateRequest(operation="clear",expected_cart_id=cart.id,expected_cart_version=2))
        self.assertTrue(load.await_args.kwargs["lock"])
        rows.assert_not_awaited()
