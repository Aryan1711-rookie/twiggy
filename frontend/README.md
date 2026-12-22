# Twiggy Genie — React client

The web client uses the existing FastAPI Genie streaming endpoint. Genie, not the browser, is the MCP client. All orders are simulated. No API key should be placed in this frontend.

## Local setup (Windows PowerShell)

1. Start the existing backend in a separate terminal:

   ```powershell
   cd D:\Twiggy\backend
   .\venv\Scripts\Activate.ps1
   python run.py
   ```

2. Extract this package into `D:\Twiggy` so that `D:\Twiggy\frontend\package.json` exists. In another terminal:

   ```powershell
   cd D:\Twiggy\frontend
   npm install
   npm run dev
   ```

3. Open the Vite URL shown in the terminal (usually `http://localhost:5173`). Create an account or use the Demo tab to create a fresh test account with city, diet, allergens and budget. Signup's coordinates default to the selected city's approximate centre; enter actual delivery coordinates to improve distance-based ETA.

## Demo flow

- Demo profile: Bengaluru, vegetarian, peanut allergy, ₹500 default budget.
- Send: `Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian`.
- Inspect the real streaming tool calls and cart. Before approval the order is only a preview.
- Try a multi-turn edit, e.g. `make it two` (the backend may reject the change if it exceeds the explicit cap). Confirm only the preview you want.
- Choose `Yes, place order` or type `yes`. The UI sends a chat turn, never a direct placement request. High-value orders show a further approval when required by Genie.
- Watch the simulated order progress in the tracking panel. Tracking uses REST polling every four seconds, not a server-pushed order-status SSE feed.

## Integration and deployment

- `POST /api/auth/login`, `POST /api/auth/signup`, `GET /api/auth/me` and `POST /api/eval/token` provide authenticated profiles.
- `POST /api/agent/chat/stream` sends a bearer token and streams status, tool calls, cart updates, previews, order updates and final replies. The current backend sends complete final text, not token-by-token text deltas.
- `GET /api/cart`, `POST /api/cart/items` support the live cart and guarded quantity edits. Any manual cart edit invalidates the UI's pending preview; request a new preview.
- `GET /api/orders/{id}` and `POST /api/orders/{id}/cancel` handle tracking and explicit cancellation.
- Sessions are stored in browser `sessionStorage`; chat history and the active tracked order are held in memory. Refreshing loses the open conversation, but not the authenticated server-side cart. To resume tracking, ask Genie using your order ID. Sign-out removes the token.
- No automatic order retries: on network failure the UI asks you to verify your cart/order status and refreshes the cart. An interrupted request may already have committed a server-side change.
- The Vite dev/preview proxy forwards `/api` to `http://127.0.0.1:8000`. Override with `TWIGGY_API_TARGET` in PowerShell if needed. For production, serve `dist` with HTTPS and reverse-proxy `/api/` to FastAPI on the same origin, with response buffering disabled for the streaming route. Do not expose the evaluation-token endpoint publicly outside the evaluation environment without appropriate controls.
- Run `npm test` for the streaming parser tests, `npm run build` for the production bundle.

## Small existing backend issue noticed during integration

If `app/api/orders.py` still has two identical imports from `app.services.order_lifecycle` and no order checkout service import, replace the duplicate second block with:

```python
from app.services.order import (
    preview_order,
    place_order,
    CheckoutError,
)
```

The MCP preview/order workflow already worked in evals. This fixes the direct REST preview/place route references; the React interface does not depend on those direct checkout routes.
