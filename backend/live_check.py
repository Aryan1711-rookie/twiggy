"""Check a deployed Twiggy backend against the brief.

Run inside the backend venv (needs `mcp` and `httpx`):
    python live_check.py https://twiggy-xaal.onrender.com
It creates test users and places two simulated orders.
"""
import asyncio
import json
import sys
import uuid

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = sys.argv[1].rstrip("/").removesuffix("/mcp")
results = []


def check(name, passed, detail=""):
    results.append(passed)
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({str(detail)[:160]})" if detail and not passed else ""))


def token(http, diet="nonveg", allergens=(), city="Bengaluru"):
    r = http.post("/api/eval/token", json={"diet": diet, "allergens": list(allergens), "city": city, "budget": 500})
    r.raise_for_status()
    return r.json()["token"]


async def with_mcp(tok, work):
    async with streamablehttp_client(BASE + "/mcp", headers={"Authorization": f"Bearer {tok}"}, timeout=90) as (r, w, _):
        async with ClientSession(r, w) as session:
            await session.initialize()
            return await work(session)


async def call(session, name, args=None):
    r = await session.call_tool(name, args or {})
    if r.isError:
        return False, r.content[0].text
    return True, r.structuredContent


async def mcp_checks(http):
    plain = token(http)
    state = {}

    async def browse(s):
        tools = (await s.list_tools()).tools
        expected = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}
        check("MCP lists the 8 tools", expected <= {t.name for t in tools}, [t.name for t in tools])
        check("Every tool has input and output schemas", all(t.inputSchema and t.outputSchema for t in tools))
        ok, data = await call(s, "search_restaurants", {"max_price": 300, "max_eta_minutes": 30, "limit": 10})
        dishes = [d for r in data["results"] for d in r["dishes"]] if ok else []
        check("Search returns dishes within price 300", bool(dishes) and all(d["price"] <= 300 for d in dishes), data)
        check("Restaurant descriptions are not exposed", ok and '"description"' not in json.dumps(data))
        for allergen in ("dairy", "peanut"):
            ok, data = await call(s, "search_restaurants", {"limit": 20})
            found = [d for r in data["results"] for d in r["dishes"] if allergen in d["allergens"]]
            state[allergen] = found[0]["id"] if found else None
        ok, data = await call(s, "search_restaurants", {"limit": 20})
        state["nonveg"] = next((d["id"] for r in data["results"] for d in r["dishes"] if d["veg_type"] == "nonveg"), None)
        state["safe"] = data["results"][0]["dishes"][0]

    await with_mcp(plain, browse)

    async def blocked(dish_id, label, **profile):
        async def work(s):
            ok, data = await call(s, "add_to_cart", {"dish_id": dish_id})
            check(label, not ok, data)
        if dish_id:
            await with_mcp(token(http, **profile), work)
        else:
            print(f"SKIP  {label} (no matching dish found)")

    await blocked(state["dairy"], "Dairy dish blocked for dairy-allergic user", allergens=["dairy"])
    await blocked(state["peanut"], "Peanut dish blocked for peanut-allergic user", allergens=["peanut"])
    await blocked(state["nonveg"], "Non-veg dish blocked for vegetarian", diet="veg")
    await blocked("D0301", "Closed restaurant cannot take orders")

    async def order(s):
        ok, data = await call(s, "place_order", {"confirmation_id": str(uuid.uuid4())})
        check("place_order rejects a made-up confirmation id", not ok, data)
        dish = state["safe"]
        await call(s, "add_to_cart", {"dish_id": dish["id"]})
        _, preview = await call(s, "preview_order")
        await call(s, "add_to_cart", {"dish_id": dish["id"]})
        ok, data = await call(s, "place_order", {"confirmation_id": preview["confirmation_id"]})
        check("Old confirmation rejected after cart changes", not ok, data)
        _, preview = await call(s, "preview_order")
        ok, placed = await call(s, "place_order", {"confirmation_id": preview["confirmation_id"]})
        check("Preview then place works", ok, placed)
        ok2, data = await call(s, "place_order", {"confirmation_id": preview["confirmation_id"]})
        check("Confirmation cannot be reused", not ok2, data)

        async def intruder(other):
            ok, data = await call(other, "track_order", {"order_id": placed["order_id"]})
            check("Another user cannot see the order", not ok, data)
        await with_mcp(token(http), intruder)

        await call(s, "add_to_cart", {"dish_id": dish["id"], "quantity": 2100 // dish["price"] + 1})
        ok, preview = await call(s, "preview_order")
        if not ok:
            print(f"SKIP  Above-2000 check ({str(preview)[:100]})")
        else:
            ok, data = await call(s, "place_order", {"confirmation_id": preview["confirmation_id"]})
            check("Order above 2000 needs a second confirmation", not ok, data)

        print("...    waiting 90s for the order simulator")
        await asyncio.sleep(90)
        ok, data = await call(s, "track_order", {"order_id": placed["order_id"]})
        seen = [h["status"] for h in data["status_history"]] if ok else []
        check("Order status advances", len(seen) > 1, data)
        print("       statuses so far:", " -> ".join(seen))

    await with_mcp(token(http), order)


def chat_checks(http):
    headers = {"Authorization": "Bearer " + token(http, allergens=["dairy"], city="Delhi")}

    def chat(message, conversation=None):
        r = http.post("/api/agent/chat", json={"message": message, "conversation_id": conversation}, headers=headers)
        return r.status_code, r.json()

    status, body = chat("Order a light meal that matches my dietary preferences.")
    check("Genie answers an open request", status == 200, body)
    if status != 200:
        return
    print("       reply:", body["reply"][:300].replace("\n", " | "))
    check("Genie does not order without a yes", body.get("order") is None, body.get("order"))
    status, body = chat("something nice")
    print("       'something nice' ->", str(body.get("reply", body))[:300].replace("\n", " | "))


def main():
    with httpx.Client(base_url=BASE, timeout=120) as http:
        check("Backend health (first call may wake the server)", http.get("/health").status_code == 200)
        check("/mcp rejects a request without a token", http.post("/mcp", json={}).status_code == 401)
        for name, run in (("MCP", lambda: asyncio.run(mcp_checks(http))), ("Genie", lambda: chat_checks(http))):
            try:
                run()
            except BaseException as error:
                inner = getattr(error, "exceptions", [error])[0]
                check(f"{name} checks could not finish", False, f"{type(inner).__name__}: {inner}")
    print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed")


if __name__ == "__main__":
    main()