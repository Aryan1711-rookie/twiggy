"""Preference-memory regression tests; no actual orders, LLM or remote calls."""
import copy
import unittest
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy.dialects import postgresql

with patch("groq.AsyncGroq"):
    from app.agent import genie
from app.agent.preference_memory import (
    HistoryRow, MemoryIntent, MemoryPlan, history_statement,
    parse_memory_intent, preference_summary, select_plan, use_plan,
)


NOW = datetime.now(timezone.utc)


def row(dish="D1", *, rid="R1", oid=None, age=0, quantity=1, name="Dosa"):
    return HistoryRow(oid or uuid4(), NOW - timedelta(days=age), rid,
                      "Restaurant " + rid, "South Indian", dish, name, quantity)


def user(allergens=None, diet="veg"):
    return NS(id=uuid4(), city="Pune", diet=diet, allergens=allergens or [], budget=500)


def empty_cart():
    return {
        "cart_id": str(uuid4()), "restaurant_id": None, "version": 1,
        "items": [], "total_amount": 0, "eta_minutes": None, "max_total": None,
        "max_eta_minutes": None, "requested_diet": None, "excluded_allergens": [],
        "over_default_budget": False, "requires_high_value_confirmation": False,
    }


def menu(price=240, allergens=None, veg_type="veg", open_=True, jain=True):
    dishes = [{
        "id": "D1", "restaurant_id": "R1", "name": "Dosa",
        "veg_type": veg_type, "jain_friendly": jain,
        "allergens": allergens or [], "price": price, "quantity": 1,
        "eta_minutes": 24, "spice_level": 2, "rating": 4.5,
    }]
    return {"ok": True, "data": {
        "restaurant": {"id": "R1", "name": "Restaurant R1", "city": "Pune",
                       "is_open": open_, "cuisine": "South Indian"},
        "orderable": open_, "dishes": dishes if open_ else [],
    }}


class MemoryPlanningTests(unittest.TestCase):
    def test_intent_distinguishes_recommendation_and_order(self):
        self.assertEqual(parse_memory_intent("My usual"), MemoryIntent("usual"))
        self.assertEqual(parse_memory_intent("Order my usual under ₹300 within 30 minutes"),
                         MemoryIntent("usual", True, None, 300, 30))
        self.assertEqual(parse_memory_intent("order my usual from Restaurant R1"),
                         MemoryIntent("usual", True, "restaurant r1"))
        self.assertEqual(parse_memory_intent("repeat my last order"), MemoryIntent("last", True))
        self.assertEqual(parse_memory_intent("order my usual no peanuts under ₹300"),
                         MemoryIntent("usual", True, None, 300, None))
        self.assertEqual(parse_memory_intent("what do I usually order"), MemoryIntent("summary"))
        self.assertIsNone(parse_memory_intent("don't order my usual"))
        self.assertIsNone(parse_memory_intent("order my usual but less spicy"))
        self.assertIsNone(parse_memory_intent("order my usual for two"))

    def test_frequency_not_quantity_and_recent_tie_breaker(self):
        rows = [row("D1", age=3), row("D1", age=2, quantity=2),
                row("D2", quantity=20, age=1)]
        plan = select_plan(rows, MemoryIntent("usual"))
        self.assertEqual(plan.items, (("D1", 2),))
        self.assertEqual(plan.frequency, 2)
        self.assertEqual(select_plan(rows[:1] + rows[-1:], MemoryIntent("usual")).items,
                         (("D2", 20),))

    def test_last_order_retains_exact_quantities(self):
        oid = uuid4()
        rows = [row("D1", oid=oid, quantity=2),
                row("D2", oid=oid, quantity=1), row("D3", age=1)]
        self.assertEqual(select_plan(rows, MemoryIntent("last", True)).items,
                         (("D1", 2), ("D2", 1)))

    def test_restaurant_selection_not_guessed(self):
        rows = [row("D1", rid="R1"), row("D2", rid="R2")]
        self.assertIsNone(select_plan(rows, MemoryIntent("usual", restaurant="restaurant")))
        self.assertEqual(select_plan(rows, MemoryIntent("usual", restaurant="Restaurant R2")).restaurant_id, "R2")
        self.assertIsNone(select_plan([], MemoryIntent("usual")))

    def test_query_scopes_user_delivered_city_and_bounds_order_ids(self):
        uid = uuid4()
        compiled = history_statement(uid, "Pune").compile(dialect=postgresql.dialect())
        sql = str(compiled)
        self.assertIn("orders.user_id =", sql)
        self.assertIn("orders.status =", sql)
        self.assertIn("restaurants.city =", sql)
        self.assertIn("LIMIT", sql)
        self.assertIn("order_items.order_id", sql)
        params = list(compiled.params.values())
        for value in [uid, "DELIVERED", "Pune", 50]:
            self.assertIn(value, params)

    def test_summary_labels_historical_counts(self):
        summary = preference_summary([row(age=2), row(age=1)])
        self.assertIn("2 most recent delivered orders", summary)
        self.assertIn("not current availability", summary)


class VerificationTests(unittest.IsolatedAsyncioTestCase):
    async def check_rejected(self, current_menu, *, profile=None, constraints=None):
        call = AsyncMock(return_value=current_menu)
        outcome = await use_plan(profile or user(), constraints or {},
                                 MemoryPlan("usual", "R1", (("D1", 1),), 2),
                                 empty_cart(), call, prepare=True)
        self.assertIsNone(outcome.preview)
        self.assertIsNone(outcome.offer)
        self.assertEqual([c.args[0] for c in call.await_args_list], ["get_menu"])
        self.assertFalse(outcome.cart["items"])
        return outcome

    async def test_profile_changes_and_current_allergens_block_memory(self):
        await self.check_rejected(menu(allergens=["peanut"]), profile=user(["peanut"]))
        await self.check_rejected(menu(veg_type="nonveg"))
        await self.check_rejected(menu(jain=False), profile=user(diet="jain"))
        await self.check_rejected(menu(allergens=["soy"]),
                                  constraints={"excluded_allergens": ["soy"]})

    async def test_current_price_eta_and_closed_restaurant(self):
        outcome = await self.check_rejected(menu(price=401), constraints={"max_total": 300})
        self.assertIn("401", outcome.reply)
        await self.check_rejected(menu(), constraints={"max_eta_minutes": 20})
        await self.check_rejected(menu(open_=False))

    async def test_existing_cart_is_never_replaced(self):
        cart = empty_cart()
        cart["items"] = [{"dish_id": "DOTHER", "quantity": 1}]
        call = AsyncMock()
        result = await use_plan(user(), {}, MemoryPlan("usual", "R1", (("D1", 1),), 2),
                                cart, call, prepare=True)
        call.assert_not_awaited()
        self.assertEqual(result.cart, cart)

    async def test_partial_multi_item_failure_never_previews_or_places(self):
        current = menu()
        current["data"]["dishes"].append({**current["data"]["dishes"][0], "id": "D2"})
        cart = empty_cart()
        cart.update(restaurant_id="R1", items=[{"dish_id":"D1", "quantity":1}])
        call = AsyncMock(side_effect=[current, {"ok":True,"data":cart},
                                     {"ok":False,"error":"race"}, {"ok":True,"data":cart}])
        result = await use_plan(user(), {}, MemoryPlan("last", "R1",
                                (("D1",1),("D2",1)),1), empty_cart(), call, prepare=True)
        self.assertIsNone(result.preview)
        self.assertEqual([c.args[0] for c in call.await_args_list],
                         ["get_menu","add_to_cart","add_to_cart","view_cart"])


class FakeCommerce:
    def __init__(self, price=240):
        self.cart = empty_cart()
        self.menu = menu(price=price)
        self.price = price
        self.names = []

    async def execute(self, session, name, args):
        self.names.append(name)
        if name == "view_cart":
            data = self.cart
        elif name == "get_menu":
            return copy.deepcopy(self.menu)
        elif name == "add_to_cart":
            qty = args["quantity"]
            self.cart.update(restaurant_id="R1", total_amount=self.price * qty,
                             eta_minutes=24,
                             items=[{"dish_id":"D1", "name":"Dosa", "quantity":qty}],
                             over_default_budget=self.price*qty > 500,
                             requires_high_value_confirmation=self.price*qty > 2000)
            data = self.cart
        elif name == "preview_order":
            data = {"cart": self.cart, "confirmation_id": str(uuid4()),
                    "expires_at":"later", "delivery_address":"Test address",
                    "requires_additional_confirmation":
                        self.price*self.cart["items"][0]["quantity"] > 2000
                        and "previous_confirmation_id" not in args}
        elif name == "place_order":
            self.cart = empty_cart()
            data = {"order_id":str(uuid4()),"status":"PLACED","total_amount":self.price}
        else:
            raise AssertionError(f"Unexpected tool: {name}")
        return {"ok":True,"data":copy.deepcopy(data)}


@asynccontextmanager
async def fake_mcp(token):
    yield NS()


class AgentFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        genie.conversations.clear()
        self.profile = user()
        self.history = [row(age=2), row(age=1)]
        self.cid = uuid4()
        self.commerce = FakeCommerce()

    async def run_turn(self, text, *, profile=None, cid=None):
        return await genie.run_agent(profile or self.profile, "test-token", text,
                                     cid or self.cid)

    async def test_recommend_then_yes_only_previews_then_yes_places(self):
        with patch.object(genie, "connect_mcp", fake_mcp), \
             patch.object(genie, "execute_tool", self.commerce.execute), \
             patch.object(genie, "load_history", AsyncMock(return_value=self.history)), \
             patch.object(genie.model_router, "complete", AsyncMock(side_effect=AssertionError("No model needed"))):
            first = await self.run_turn("my usual")
            self.assertFalse(first.awaiting_confirmation)
            self.assertEqual(self.commerce.names, ["view_cart","get_menu"])
            self.assertIn("2 delivered orders", first.reply)
            preview = await self.run_turn("yes")
            self.assertTrue(preview.awaiting_confirmation)
            self.assertNotIn("place_order",self.commerce.names)
            self.assertEqual(preview.cart["total_amount"],240)
            placed = await self.run_turn("yes")
            self.assertEqual(placed.order["status"],"PLACED")
            self.assertEqual(self.commerce.names.count("place_order"),1)
            self.assertEqual(placed.prompt_tokens,0)

    async def test_user_isolation_and_rejection(self):
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=self.history)) as read:
            await self.run_turn("my usual")
            self.assertEqual(read.await_args.args,(self.profile.id,self.profile.city))
            other = await self.run_turn("yes",profile=user())
            self.assertIn("no pending", other.reply.lower())
            await self.run_turn("no")
            denied=await self.run_turn("yes")
            self.assertIn("no pending", denied.reply.lower())
            self.assertNotIn("add_to_cart",self.commerce.names)

    async def test_high_value_reorder_keeps_additional_approval(self):
        self.commerce = FakeCommerce(price=2201)
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=self.history)):
            preview=await self.run_turn("order my usual")
            self.assertTrue(preview.awaiting_confirmation)
            self.assertNotIn("place_order", self.commerce.names)
            warning=await self.run_turn("yes")
            self.assertTrue(warning.awaiting_confirmation)
            self.assertNotIn("place_order", self.commerce.names)
            await self.run_turn("yes")
            self.assertEqual(self.commerce.names.count("place_order"),1)

    async def test_empty_history_and_budget_rejection_are_read_only(self):
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=[])):
            cold=await self.run_turn("order my usual")
            self.assertIn("don't have a delivered order",cold.reply)
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=self.history)):
            budget=await self.run_turn("order my usual under ₹100")
            self.assertIn("above",budget.reply)
            self.assertNotIn("add_to_cart",self.commerce.names)

    async def test_approval_revalidates_current_menu(self):
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=self.history)):
            await self.run_turn("my usual")
            self.commerce.menu=menu(veg_type="nonveg")
            refused=await self.run_turn("yes")
            self.assertFalse(refused.awaiting_confirmation)
            self.assertNotIn("add_to_cart",self.commerce.names)

    async def test_expired_offer_and_unsupported_edits_never_mutate(self):
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=self.history)):
            await self.run_turn("my usual")
            genie.conversations[(str(self.profile.id), str(self.cid))].memory_offer_expires=0.0
            expired=await self.run_turn("yes")
            self.assertIn("expired",expired.reply)
            ambiguous=await self.run_turn("order my usual but less spicy")
            self.assertIn("ambiguous",ambiguous.reply)
            self.assertNotIn("add_to_cart",self.commerce.names)

    async def test_explicit_allergen_suffix_is_preserved(self):
        self.commerce.menu=menu(allergens=["peanut"])
        with patch.object(genie,"connect_mcp",fake_mcp), \
             patch.object(genie,"execute_tool",self.commerce.execute), \
             patch.object(genie,"load_history",AsyncMock(return_value=self.history)):
            result=await self.run_turn("order my usual no peanuts under ₹300")
            self.assertFalse(result.awaiting_confirmation)
            self.assertNotIn("add_to_cart",self.commerce.names)
