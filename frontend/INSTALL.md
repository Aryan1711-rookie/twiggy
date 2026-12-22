# Twiggy Genie — 3D animated landing page patch

This is an **additive frontend patch** for the existing React + Vite Twiggy Genie app. It uses original procedural 3D meshes rendered with native WebGL; it does not reuse the referenced designer's assets or reproduce their exact visual layout. No new npm dependency, API key, external image or 3D model download is required.

## Install (Windows)

1. Back up `D:\Twiggy\frontend\src\main.jsx` if you have customized it.
2. Extract this ZIP into `D:\Twiggy` (merge folders). Accept replacing **only** `frontend\src\main.jsx`. The three other source files are new.
3. Keep your existing `App.jsx`, `Auth.jsx`, `api.js`, CSS, backend, MCP server, and dependencies. They are not overwritten.
4. Run the frontend:

   ```powershell
   cd D:\Twiggy\frontend
   npm run dev
   ```

5. Visit `http://localhost:5173/` (without the `#/app` hash). Select **Open Genie** or **Let's find food** to enter the original app at `http://localhost:5173/#/app`. Browser Back returns to the landing page. If your terminal shows a different Vite port, use that port instead.

## Features

- Responsive warm cream/green Twiggy identity.
- Original WebGL bowl, tomato, broccoli, lemon, chilli, paneer and dumpling models with baked procedural geometry, material lighting, falling/bouncing introduction, floating loop and mouse parallax.
- Animation pause/play and replay controls, reduced-motion preference, pixel-density cap, off-screen render suspension and WebGL initialization fallback.
- Example prompt carousel (illustrative; it does not submit an order), original app navigation, how-it-works and ordering guardrails sections.
- No additional backend changes or new packages.

## Validation performed

Bundled against the existing frontend's locally installed React, lucide-react and esbuild packages. The isolated preview rendered the actual WebGL hero in a browser. Verified the example prompt changes, pause/play and replay controls, the Open Genie route reaching the original login screen, and a 390px mobile viewport without horizontal overflow. No browser error/warning logs were captured. The full authenticated order flow was not rerun as part of this presentation-only change.
