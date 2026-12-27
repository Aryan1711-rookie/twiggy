# Architecture

```
React web app ──REST + SSE──> FastAPI ──> Genie agent ──> Groq (tool calling)
                                │             │
                                │             └── MCP client ──┐
External MCP clients ───────────┴──── /mcp (Streamable HTTP) <─┘
                                              │
                            services (cart, order, search)  <── REST /api/*
                                              │
                              guardrails ──> PostgreSQL <── order simulator
```

One FastAPI process serves the REST API, the MCP server and the agent. REST and MCP call the same service functions, so rules live in one place.

## Data model

`users`, `restaurants`, `dishes`, `carts` (one per user), `cart_items`, `order_confirmations`, `orders`, `order_items`, `order_status_history`. Every cart and order is keyed to one user, and every lookup filters by that user.

## Authentication

Passwords are hashed with Argon2. Access tokens are HS256 JWTs with issuer, audience and expiry. `/mcp` rejects requests without a valid bearer token before any tool runs.

## Ordering flow

1. `add_to_cart` validates the whole prospective cart under a row lock and bumps the cart version.
2. `preview_order` revalidates and stores a confirmation bound to user, cart, version, total and a hash of cart plus profile. It expires in 5 minutes.
3. `place_order` revalidates and accepts only a matching, unused confirmation.
4. Above ₹2,000 a second, acknowledged confirmation is required.

The simulator moves orders PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. Delivery ETA is prep time plus straight-line distance at 25 km/h.

## Guardrails (in code)

| Risk | Control |
|---|---|
| Allergen or diet breach | `guardrails/food.py` checks search, menu, add, preview and place |
| Allergy mentioned only in chat | `agent/constraints.py` parses common phrasings and merges them into tool arguments. Phrasing outside these patterns depends on the model. |
| Ordering without consent | The model is not given `place_order`; Python calls it only after an explicit yes |
| Prompt injection in restaurant data | Descriptions are never returned by any tool |
| Invented dishes | The model may only add ids returned by a search, menu or the current cart |
| Cart wiping | A clear request needs its own confirmation |

## Agent

Deterministic handlers cover greetings, named orders, quantity changes, confirmations, option picks and "my usual". Everything else goes to the model in a bounded loop (6 steps, 3 searches). Progress streams to the UI as SSE events.

## Trade-offs

- In-memory conversation state keeps the design simple but limits it to one instance.
- Python renders previews and option lists, which prevents invented prices but overrides some model wording, including a clarifying question asked after a search.

## Group orders

Guests add to the host's cart, so there is still one owner for every cart and order.

- The link holds a random 192-bit token. The database stores only its SHA-256 hash.
- A link grants two actions: view the restaurant menu and add items. Preview, place, edit and profile routes still need the host's login.
- Each dish is checked in code against the host's diet and allergens (plus any stated for this cart) and the guest's own.
- Guest responses omit the host's address, budget and dietary profile. The filtered menu can still hint at the host's restrictions.
- Adds lock the cart row and are capped at 30 items per link. Each add bumps the cart version, which invalidates an earlier preview.
- Guest diet and allergies are not stored. They filter that guest's own additions only.
