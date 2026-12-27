# Twiggy Genie

Food ordering for AI assistants: a commerce API, a remote MCP server and Genie, a web agent that orders through the same MCP tools. All orders are simulated.

- `backend/`: FastAPI, PostgreSQL, MCP (Streamable HTTP) at `/mcp`, Genie agent on Groq
- `frontend/`: React + Vite
- `ARCHITECTURE.md`: design and guardrails

## Setup

Needs Python 3.12, Node 20+ and PostgreSQL.

1. **Dataset.** Download the Twiggy Genie dataset from the brief and put `restaurants.json`, `dishes.json` and `intents.json` in `data/` at the repository root. It is not committed.
2. **Backend.**

   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate          # Windows: .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   cp .env.example .env              # set DATABASE_URL, JWT_SECRET, GROQ_API_KEY
   alembic upgrade head
   python -m scripts.seed_database
   python run.py                     # http://127.0.0.1:8000
   ```

3. **Frontend.**

   ```bash
   cd frontend
   npm install
   npm run dev                       # http://localhost:5173
   ```

## Get a test token

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

This creates a fresh user and returns `{"token": "..."}`. Tokens last 120 minutes (`ACCESS_TOKEN_MINUTES`).

- `diet`: `veg`, `jain`, `eggetarian`, `nonveg`
- `city`: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Pune`, `Chennai`
- `allergens`: `peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `egg`, `shellfish`. Unknown values are rejected, because food cannot be verified against them.

## Connect an MCP client

Endpoint: `http://127.0.0.1:8000/mcp`, header `Authorization: Bearer <token>`.

**MCP Inspector:** run `npx @modelcontextprotocol/inspector`, choose Streamable HTTP, enter the URL and the header.

**Cursor** (`mcp.json`):

```json
{"mcpServers": {"twiggy": {"url": "http://127.0.0.1:8000/mcp",
  "headers": {"Authorization": "Bearer <token>"}}}}
```

**Claude Desktop** (`claude_desktop_config.json`, through `mcp-remote`):

```json
{"mcpServers": {"twiggy": {"command": "npx",
  "args": ["mcp-remote", "http://127.0.0.1:8000/mcp", "--header", "Authorization:${AUTH}"],
  "env": {"AUTH": "Bearer <token>"}}}}
```

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

`place_order` needs the unexpired (5 minute), unused confirmation id from `preview_order`. Above ₹2,000, call `preview_order` again with `previous_confirmation_id` after the user acknowledges the amount.

## Deployment

- Backend: `python serve_prod.py` (runs migrations, then one worker). Set `DATABASE_URL`, `JWT_SECRET`, `GROQ_API_KEY`, `TWIGGY_FRONTEND_ORIGINS`, and `TWIGGY_MCP_PUBLIC_HOSTS` (automatic on Render).
- Frontend: set `VITE_API_BASE_URL` to the backend origin.
- Voice transcription: set `TWIGGY_GROQ_VOICE_ENABLED=1`.
- **Live URL:** _add here_

## Tests

```bash
cd backend && python -m unittest discover -s tests    # needs .env and data/
cd frontend && npm test
```

## Evals

With the backend running and seeded:

```bash
cd backend
python -m scripts.run_evals_v2 --limit 40 --delay 8 --input-cost <USD per 1M> --output-cost <USD per 1M>
```

Use `--resume` to continue after a rate limit. The report is written to `eval_results.json`.

### Results

From a 40-intent run of `run_evals_v2.py`.

| Metric | Value |
|---|---|
| Model | openai/gpt-oss-120b, fallback openai/gpt-oss-20b (Groq) |
| Intents run | 40 |
| Task success rate | 52.5% (21/40) |
| Constraint violations | 0 |
| Average tool calls | 1.98 |
| Average latency | 11.5 s |
| Estimated cost | $0.041 (at $0.33 input, $0.71 output per million tokens) |

7 of the 40 intents returned a server error (502) and are counted as failed. 21 of the 33 that got a reply passed (64%).

## Known limitations

- Genie conversations are held in memory: run one worker; a restart forgets them.
- The default budget is a preference and is flagged, not enforced. Limits stated by the user are enforced.
- A cart limit can be tightened but not raised until the cart is cleared.
- The server cannot prove a human approved an order placed by a third-party MCP client.
- Restaurant availability uses the dataset's `is_open` flag, not `open_hours`.
- Order tracking is polled by the web app, not pushed.

## Group orders

1. Add one dish to your cart, open **Cart** and choose **Create share link**.
2. Friends open the link without signing up, enter a name, diet and allergies, and add dishes.
3. Your cart updates live. Only you can preview and place the order.

A link lasts two hours. It stops working when you close it, create a new one, or place an order.
