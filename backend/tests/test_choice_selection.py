"""Regression cases reconstructed from the Dabeli/Bhel Puri transcript."""
import unittest
import copy
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace as NS
from uuid import uuid4
from unittest.mock import AsyncMock, patch

with patch("groq.AsyncGroq"):
    from app.agent import genie

from app.agent.constraints import apply_constraints, InvalidAllergenFilter
from app.agent.selections import displayed_choice, parse_simple_order, catalogue_priority


def profile():
    return NS(id=uuid4(), diet="nonveg", allergens=[], city="Delhi", budget=500)


def cart():
    return {"cart_id":str(uuid4()),"restaurant_id":None,"version":1,"items":[],
            "total_amount":0,"eta_minutes":None,"max_total":None,"max_eta_minutes":None,
            "requested_diet":None,"excluded_allergens":[],"over_default_budget":False,
            "requires_high_value_confirmation":False}


def dish(id_, name, price, veg="veg"):
    return {"id":id_,"restaurant_id":"R1","name":name,"veg_type":veg,
            "jain_friendly":False,"allergens":[],"price":price,"quantity":1,
            "total_price":price,"eta_minutes":20,"spice_level":2,"rating":4.2}


DISHES=[dish("D1","Pani Puri",143),dish("D2","Chicken Kathi Roll",171,"nonveg"),
        dish("D3","Bhel Puri (Large)",171),dish("D4","Dabeli (Regular)",115)]
RESTAURANT={"id":"R1","name":"Demo catalogue restaurant","city":"Delhi",
            "cuisine":"Street Food","is_open":True,"rating":4.5}


def search(dishes):
    return {"ok":True,"data":{"matched_restaurants":int(bool(dishes)),
            "matched_dishes":len(dishes),"results":[{"restaurant":RESTAURANT,
            "dishes":dishes,"matching_dish_count":len(dishes)}] if dishes else []}}


def completion(name=None,args=None,reply=None):
    calls=[] if name is None else [NS(id=str(uuid4()),function=NS(name=name,arguments=json.dumps(args or {})))]
    return NS(usage=NS(prompt_tokens=10,completion_tokens=2),
              choices=[NS(message=NS(tool_calls=calls,content=reply))])


@asynccontextmanager
async def fake_session(token):
    names=["search_restaurants","get_menu","view_cart","add_to_cart","preview_order","place_order"]
    yield NS(list_tools=AsyncMock(return_value=NS(tools=[
        NS(name=n,inputSchema={"type":"object"},description=n) for n in names
    ])))


class Fake:
    def __init__(self):
        self.cart=cart()
        self.dishes=copy.deepcopy(DISHES)
        self.calls=[]
    async def call(self,session,name,args):
        self.calls.append((name,args.copy()))
        if name=="view_cart":
            data=self.cart
        elif name=="search_restaurants":
            name_filter=args.get("dish_name","").lower()
            if name_filter=="dabeli":
                # Include a false positive to prove the agent uses exact IDs/names.
                return copy.deepcopy(search([self.dishes[3],self.dishes[0]]))
            return copy.deepcopy(search(self.dishes[:3]))
        elif name=="get_menu":
            data={"restaurant":RESTAURANT,"dishes":self.dishes,"orderable":True}
        elif name=="add_to_cart":
            d=next(d for d in self.dishes if d["id"]==args["dish_id"])
            self.cart.update(restaurant_id="R1",total_amount=d["price"]*args["quantity"],
                             eta_minutes=20,items=[{"dish_id":d["id"],"name":d["name"],"quantity":args["quantity"]}])
            data=self.cart
        elif name=="preview_order":
            data={"cart":self.cart,"confirmation_id":str(uuid4()),"expires_at":"later",
                  "delivery_address":"Delhi","requires_additional_confirmation":False}
        elif name=="place_order":
            total=self.cart["total_amount"]
            self.cart=cart()
            data={"order_id":str(uuid4()),"status":"PLACED","total_amount":total}
        else:
            raise AssertionError(name)
        return {"ok":True,"data":copy.deepcopy(data)}


class ChoiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        genie.conversations.clear()
        self.user=profile()
        self.cid=uuid4()
        self.fake=Fake()
    async def turn(self,text):
        return await genie.run_agent(self.user,"token",text,self.cid)
    async def test_dabeli_direct_order_never_broadens_and_nonveg_allows_veg(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call), \
             patch.object(genie.model_router,"complete",AsyncMock(side_effect=AssertionError("LLM unnecessary"))):
            response=await self.turn("Order a dabeli for me.")
            self.assertTrue(response.awaiting_confirmation)
            self.assertEqual(response.cart["items"][0]["dish_id"],"D4")
            self.assertEqual([n for n,a in self.fake.calls],
                             ["view_cart","search_restaurants","get_menu","add_to_cart","preview_order"])
            self.assertEqual(response.prompt_tokens,0)
            self.assertIsNone(response.order)
    async def suggest(self):
        with patch.object(genie.model_router,"complete",AsyncMock(side_effect=[
            completion("search_restaurants",{"cuisine":"Street Food"}),
            completion(reply="Here are some dishes.")
        ])):
            result=await self.turn("recommend street food")
        self.assertEqual([r["dish_id"] for r in result.recommendations],["D1","D2","D3"])
        self.assertIn("C. Bhel",result.reply)
        return result
    async def test_bhel_puri_name_selects_exact_displayed_id(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call):
            await self.suggest()
            with patch.object(genie.model_router,"complete",AsyncMock(side_effect=AssertionError("No model for choice"))):
                result=await self.turn("Bhel Puri")
                self.assertTrue(result.awaiting_confirmation)
                self.assertEqual(result.cart["items"][0]["dish_id"],"D3")
                self.assertNotIn("place_order",[n for n,a in self.fake.calls])
                confirmed=await self.turn("yes")
                self.assertEqual(confirmed.order["status"],"PLACED")
    async def test_c_option_and_letter_a(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call):
            await self.suggest()
            with patch.object(genie.model_router,"complete",AsyncMock(side_effect=AssertionError("No model"))):
                result=await self.turn("c option")
                self.assertTrue(result.awaiting_confirmation)
                self.assertEqual(result.cart["items"][0]["dish_id"],"D3")
        self.assertEqual(displayed_choice("a",[{"name":"Dabeli"}]),(True,{"name":"Dabeli"}))
    async def test_invalid_allergen_never_executes_or_poisons_state(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call), \
             patch.object(genie.model_router,"complete",AsyncMock(side_effect=[
                 completion("search_restaurants",{"excluded_allergens":["shellshell"]})
             ])):
            failed=await self.turn("something nice")
        self.assertFalse(failed.awaiting_confirmation)
        self.assertIn("allergen",failed.reply)
        self.assertEqual([n for n,a in self.fake.calls],["view_cart"])
        state=genie.conversations[(str(self.user.id),str(self.cid))]
        self.assertNotIn("shellshell",state.constraints["excluded_allergens"])
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call):
            fresh=await self.turn("order a dabeli")
        self.assertTrue(fresh.awaiting_confirmation)
    async def test_specific_result_is_not_overwritten_by_broad_search(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call), \
             patch.object(genie.model_router,"complete",AsyncMock(side_effect=[
                 completion("search_restaurants",{"dish_name":"dabeli"}),
                 completion("search_restaurants",{}),
                 completion(reply="Which do you want?")
             ])):
            result=await self.turn("find me dabeli options")
        self.assertEqual(result.recommendations[0]["dish_id"],"D4")
    async def test_new_allergy_and_other_restaurant_never_add(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call):
            await self.suggest()
            self.user.allergens=["peanut"]
            self.fake.dishes[2]["allergens"]=["peanut"]
            refused=await self.turn("c")
            self.assertFalse(refused.awaiting_confirmation)
            self.assertNotIn("add_to_cart",[n for n,a in self.fake.calls])
            self.fake.cart.update(restaurant_id="OTHER",items=[{"dish_id":"X","quantity":1}],total_amount=100)
            blocked=await self.turn("order a dabeli")
            self.assertIn("different restaurant",blocked.reply)
            self.assertNotIn("add_to_cart",[n for n,a in self.fake.calls])
    async def test_options_expire_and_yes_does_not_place(self):
        with patch.object(genie,"connect_mcp",fake_session), \
             patch.object(genie,"execute_tool",self.fake.call):
            await self.suggest()
            msg=await self.turn("yes")
            self.assertIn("Which displayed option",msg.reply)
            genie.conversations[(str(self.user.id),str(self.cid))].displayed_options_expires=0.0
            msg=await self.turn("a")
            self.assertIn("expired",msg.reply)
            missing=await self.turn("option a")
            self.assertIn("no recent option",missing.reply)
            self.assertNotIn("add_to_cart",[n for n,a in self.fake.calls])
    def test_constraints_transaction_and_complex_request(self):
        state={"max_total":300,"excluded_allergens":["peanut"]}
        with self.assertRaises(InvalidAllergenFilter):
            apply_constraints(state,{"excluded_allergens":["shellshell"],"max_total":1})
        self.assertEqual(state,{"max_total":300,"excluded_allergens":["peanut"]})
        self.assertIsNone(parse_simple_order("order a dabeli under ₹100"))
        self.assertIsNone(parse_simple_order("order 11 dishes"))
        self.assertEqual(parse_simple_order("Order a dabeli for me."),("dabeli",1))
