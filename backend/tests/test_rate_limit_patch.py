"""Mock tests for the rate-limit patch. No live Groq, database, or MCP calls."""
import asyncio
from contextlib import asynccontextmanager, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from fastapi import HTTPException
from groq import RateLimitError

# Avoid initializing a real HTTP client at import time in the mock suite.
with patch("groq.AsyncGroq"):
    from app.agent import genie
    from app.agent.llm_provider import (
        GenieRateLimited, ModelRouter, rate_limit_error, retry_after_seconds,
    )
    from app.agent.recommendations import catalogue_reply
    from app.api import agent as api
from app.schemas.agent import ChatRequest
from scripts import run_evals


def provider_error(header=None):
    response = httpx.Response(
        429, request=httpx.Request("POST", "https://example.invalid/chat"),
        headers={"Retry-After": header} if header else {},
    )
    return RateLimitError(
        "Rate limit reached; please try again in 14m24s.",
        response=response, body=None,
    )


def completion(name=None, args=None, content=None):
    calls = []
    if name:
        calls.append(NS(
            id=str(uuid4()),
            function=NS(name=name, arguments=json.dumps(args or {})),
        ))
    return NS(
        usage=NS(prompt_tokens=100, completion_tokens=10),
        choices=[NS(message=NS(tool_calls=calls, content=content))],
    )


def profile():
    return NS(
        id=uuid4(), diet="veg", allergens=["soy"],
        city="Pune", budget=500,
    )


def empty_cart():
    return {
        "cart_id": str(uuid4()), "restaurant_id": None, "version": 1,
        "items": [], "total_amount": 0, "eta_minutes": None,
        "max_total": None, "max_eta_minutes": None,
        "requested_diet": None, "excluded_allergens": [],
        "over_default_budget": False, "requires_high_value_confirmation": False,
    }


def dish(veg_type="veg", allergens=None, dish_id="DTEST"):
    return {
        "id": dish_id, "restaurant_id": "RTEST", "name": "Test dish",
        "veg_type": veg_type, "jain_friendly": True,
        "allergens": allergens or [], "price": 200, "quantity": 1,
        "total_price": 200, "eta_minutes": 20,
        "spice_level": 4, "rating": 4.2,
    }


def search_result(dishes):
    return {
        "ok": True,
        "data": {
            "matched_restaurants": int(bool(dishes)),
            "matched_dishes": len(dishes),
            "results": [{
                "restaurant": {
                    "id": "RTEST", "name": "Test Restaurant",
                    "cuisine": "Chinese", "city": "Pune",
                    "is_open": True,
                },
                "dishes": dishes,
            }] if dishes else [],
        },
    }


@asynccontextmanager
async def fake_session(token):
    names = ["search_restaurants", "get_menu", "add_to_cart", "view_cart",
             "preview_order", "place_order", "track_order", "cancel_order"]
    yield NS(list_tools=AsyncMock(return_value=NS(
        tools=[NS(name=n, inputSchema={"type": "object"}, description=n)
               for n in names]
    )))


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    def test_retry_duration_and_nested_groups(self):
        self.assertEqual(retry_after_seconds(provider_error()), 864)
        self.assertEqual(retry_after_seconds(provider_error("13")), 13)
        wrapped = ExceptionGroup("outer", [
            ExceptionGroup("inner", [GenieRateLimited(42)])
        ])
        self.assertEqual(rate_limit_error(wrapped).retry_after, 42)
        self.assertIsNone(rate_limit_error(
            ExceptionGroup("mixed", [GenieRateLimited(42), ValueError("bad")])
        ))

    async def test_fallback_and_cooldown(self):
        create = AsyncMock(side_effect=[provider_error("60"), completion(), completion()])
        router = ModelRouter(NS(chat=NS(completions=NS(create=create))),
                             "primary", ["fallback"])
        usage = {}
        await router.complete(usage)
        await router.complete(usage)
        self.assertEqual([c.kwargs["model"] for c in create.await_args_list],
                         ["primary", "fallback", "fallback"])
        self.assertEqual(usage["fallback"]["prompt_tokens"], 200)
        self.assertEqual(usage["primary"]["requests"], 1)

    async def test_all_models_limited(self):
        create = AsyncMock(side_effect=[provider_error("60"), provider_error("20")])
        router = ModelRouter(NS(chat=NS(completions=NS(create=create))),
                             "primary", ["fallback"])
        with self.assertRaises(GenieRateLimited) as ctx:
            await router.complete({})
        self.assertIn(ctx.exception.retry_after, (19, 20))
        with self.assertRaises(GenieRateLimited):
            await router.complete({})
        self.assertEqual(create.await_count, 2)

    async def test_json_and_sse_error_mapping(self):
        limit = GenieRateLimited(23)
        error = ExceptionGroup("wrapper", [ExceptionGroup("inner", [limit])])
        credentials = NS(credentials="dummy")
        request = ChatRequest(message="dinner")
        with patch.object(api, "run_agent", AsyncMock(side_effect=error)):
            with self.assertRaises(HTTPException) as ctx:
                await api.chat(request, profile(), credentials)
            self.assertEqual(ctx.exception.status_code, 429)
            self.assertEqual(ctx.exception.headers["Retry-After"], "23")
            self.assertEqual(ctx.exception.detail["code"], "provider_rate_limited")
            response = await api.stream_chat(request, profile(), credentials)
            events = "".join([event async for event in response.body_iterator])
            self.assertIn("event: error", events)
            self.assertIn('"status_code": 429', events)
            self.assertIn("event: done", events)


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_preview_is_terminal_and_approval_does_not_use_llm(self):
        cart = empty_cart()
        cart.update(
            restaurant_id="RTEST",
            total_amount=2200, eta_minutes=20, over_default_budget=True,
            requires_high_value_confirmation=True,
            items=[{"name": "Test dish", "quantity": 11, "dish_id": "DTEST"}],
        )
        first_preview = {
            "cart": cart, "confirmation_id": "first",
            "delivery_address": "Test address",
            "requires_additional_confirmation": True, "expires_at": "later",
        }
        second_preview = {**first_preview, "confirmation_id": "second",
                          "requires_additional_confirmation": False}
        order = {"order_id": "fake-order", "total_amount": 2200, "status": "PLACED"}
        responses = [
            {"ok": True, "data": empty_cart()},
            search_result([dish()]),
            {"ok": True, "data": cart},
            {"ok": True, "data": first_preview},
            {"ok": True, "data": cart},
            {"ok": True, "data": second_preview},
            {"ok": True, "data": cart},
            {"ok": True, "data": order},
            {"ok": True, "data": empty_cart()},
        ]
        tool = AsyncMock(side_effect=responses)
        model = AsyncMock(side_effect=[
            completion("search_restaurants", {"cuisine": "Chinese"}),
            completion("add_to_cart", {"dish_id": "DTEST", "quantity": 11}),
            completion("preview_order", {}),
        ])
        user = profile()
        with patch.object(genie, "connect_mcp", fake_session), \
             patch.object(genie, "execute_tool", tool), \
             patch.object(genie.model_router, "complete", model):
            result = await genie.run_agent(user, "fake", "order 11 dishes")
            self.assertEqual(model.await_count, 3)
            self.assertTrue(result.awaiting_confirmation)
            self.assertIsNone(result.order)
            self.assertNotIn("place_order", [c.args[1] for c in tool.await_args_list])
            result = await genie.run_agent(user, "fake", "yes", result.conversation_id)
            self.assertTrue(result.awaiting_confirmation)
            self.assertIsNone(result.order)
            result = await genie.run_agent(user, "fake", "yes", result.conversation_id)
            self.assertEqual(result.order["order_id"], "fake-order")
            self.assertEqual(model.await_count, 3)
            self.assertEqual(
                [c.args[2] for c in tool.await_args_list if c.args[1] == "place_order"],
                [{"confirmation_id": "second"}]
            )

    async def test_no_match_ignores_unsafe_model_suggestion(self):
        tool = AsyncMock(side_effect=[
            {"ok": True, "data": empty_cart()}, search_result([])
        ])
        model = AsyncMock(side_effect=[
            completion("search_restaurants", {"cuisine": "Chinese"}),
            completion(content="Would you be open to non-vegetarian Chinese options?"),
        ])
        with patch.object(genie, "connect_mcp", fake_session), \
             patch.object(genie, "execute_tool", tool), \
             patch.object(genie.model_router, "complete", model):
            result = await genie.run_agent(profile(), "fake", "Chinese food, I am allergic to soy")
        self.assertNotIn("non-vegetarian", result.reply)
        self.assertIn("diet, allergy", result.reply)
        self.assertFalse(result.recommendations)

    async def test_duplicate_search_stops(self):
        tool = AsyncMock(side_effect=[
            {"ok": True, "data": empty_cart()}, search_result([])
        ])
        model = AsyncMock(side_effect=[
            completion("search_restaurants", {"cuisine": "Chinese"}),
            completion("search_restaurants", {"cuisine": "Chinese"}),
        ])
        with patch.object(genie, "connect_mcp", fake_session), \
             patch.object(genie, "execute_tool", tool), \
             patch.object(genie.model_router, "complete", model):
            result = await genie.run_agent(profile(), "fake", "Chinese food")
        self.assertEqual(tool.await_count, 2)
        self.assertEqual(model.await_count, 2)
        self.assertIn("couldn't find", result.reply)

    def test_recommendations_are_checked(self):
        reply, options = catalogue_reply(profile(), {"max_total": 250},
            "search_restaurants", search_result([
                dish("nonveg", dish_id="NONVEG"),
                dish("veg", ["soy"], dish_id="SOY"),
                dish("veg", dish_id="SAFE"),
            ]))
        self.assertEqual([option["dish_id"] for option in options], ["SAFE"])
        self.assertIn("Test dish", reply)

    async def test_partial_rate_limit_does_not_retry_write(self):
        tool = AsyncMock(side_effect=[
            {"ok": True, "data": empty_cart()}, search_result([dish()])
        ])
        model = AsyncMock(side_effect=[
            completion("search_restaurants", {"cuisine": "Chinese"}),
            GenieRateLimited(25)
        ])
        with patch.object(genie, "connect_mcp", fake_session), \
             patch.object(genie, "execute_tool", tool), \
             patch.object(genie.model_router, "complete", model):
            with self.assertRaises(GenieRateLimited) as ctx:
                await genie.run_agent(profile(), "fake", "Chinese food")
        partial = ctx.exception.partial_result
        self.assertEqual(partial["prompt_tokens"], 100)
        self.assertEqual(len(partial["tool_calls"]), 2)
        self.assertFalse(partial["awaiting_confirmation"])


class EvalTests(unittest.TestCase):
    def test_rate_limited_partial_usage_and_unpriced_fallback(self):
        intent = run_evals.load_json("intents.json")[0]
        partial = {
            "reply": "Rate limited", "cart": None, "tool_calls": [],
            "prompt_tokens": 120, "completion_tokens": 20,
            "model_usage": {
                "primary": {"requests": 1, "prompt_tokens": 100, "completion_tokens": 10},
                "fallback": {"requests": 2, "prompt_tokens": 20, "completion_tokens": 10}
            },
        }
        response = httpx.Response(
            429, request=httpx.Request("POST", "http://test/api/agent/chat"),
            json={"detail": {
                "retry_after_seconds": 12, "partial_result": partial
            }},
        )
        error = httpx.HTTPStatusError("rate limited", request=response.request,
                                     response=response)
        args = NS(model="primary", prices={"primary": {"input": 0.33, "output": 0.71}})
        with patch.object(run_evals, "create_eval_user", return_value="fake"), \
             patch.object(run_evals, "chat", side_effect=error) as chat:
            result = run_evals.run_intent(None, intent, args)
        self.assertEqual(chat.call_count, 1)
        self.assertEqual(result["http_error_status"], 429)
        self.assertEqual(result["retry_after_seconds"], 12)
        self.assertEqual(result["input_tokens"], 120)
        self.assertEqual(result["unpriced_models"], ["fallback"])
        self.assertIsNone(result["estimated_cost_usd"])
        self.assertFalse(result["passed"])
        self.assertTrue(result["cost_may_be_incomplete"])

    def test_normalization_and_obvious_reply_conflict(self):
        intent = next(i for i in run_evals.load_json("intents.json") if i["id"] == 31)
        old = {
            "reply": "Would you be open to non-vegetarian Chinese options?",
            "cart": None, "tool_calls": [],
        }
        self.assertIn("Reply suggested non-vegetarian food",
                      run_evals.check_constraints([old], intent))
        self.assertEqual(run_evals.normalize_text("Veg\u00a0Manchurian"), "veg manchurian")

    def test_checkpoint_pauses_then_resumes(self):
        intents = run_evals.load_json("intents.json")[:3]

        def record(intent, passed, status=None):
            return {
                "id": intent["id"], "intent": intent["text"],
                "profile": intent["profile"], "expected": intent["expect"],
                "passed": passed, "issues": [] if passed else ["Execution error"],
                "violations": [], "tool_calls": 0, "latency_ms": 1,
                "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0,
                "http_error_status": status, "retry_after_seconds": 12 if status else None,
            }

        with tempfile.TemporaryDirectory() as folder:
            output = str(Path(folder) / "report.json")
            argv = ["run_evals", "--limit", "3", "--delay", "0",
                    "--input-cost", "0.33", "--output-cost", "0.71", "--output", output]
            with patch("sys.argv", argv), \
                 patch.object(run_evals.httpx, "Client"), \
                 patch.object(run_evals, "run_intent", side_effect=[
                     record(intents[0], True), record(intents[1], False, 429),
                 ]) as mock, redirect_stdout(io.StringIO()):
                self.assertEqual(run_evals.main(), 2)
                self.assertEqual(mock.call_count, 2)
            report = json.loads(Path(output).read_text(encoding="utf-8"))
            self.assertTrue(report["paused_on_rate_limit"])
            self.assertEqual(report["summary"]["remaining_intents"], 1)

            with patch("sys.argv", [*argv, "--resume"]), \
                 patch.object(run_evals.httpx, "Client"), \
                 patch.object(run_evals, "run_intent", side_effect=[
                     record(intents[1], True), record(intents[2], True)
                 ]) as mock, redirect_stdout(io.StringIO()):
                self.assertEqual(run_evals.main(), 0)
                self.assertEqual([call.args[1]["id"] for call in mock.call_args_list], [2, 3])
            report = json.loads(Path(output).read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["passed"], 3)
            self.assertEqual(len(report["previous_attempts"]), 1)
            self.assertTrue(report["mixed_run"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
