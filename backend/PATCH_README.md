# Twiggy Genie search planning patch

This is a small follow-up to the rate-limit patch. It changes only the agent's search planning and prompt, plus adds tests. No new dependency, database migration, MCP contract change, or secret.

## Why

Live intent #2 failed because the model supplied cuisine=Indian while asking for Jain lunch in Mumbai. The catalogue has no cuisine label named Indian. Independent inspection found 114 open Jain-compatible vegetarian dishes in Mumbai, including idli, upma and khichdi. We avoid treating unrequested model-inferred cuisine labels as hard filters. Named searches keep their dish, quantity and safety constraints. Generic dessert searches use the actual Desserts category where appropriate.

The patch does not weaken user diet, allergens, explicit price/ETA constraints, restaurant or concrete dish filters, or the confirmation flow. Explicit unsupported broad cuisines still fail closed if there is no safe supported mapping. Case #8's latest HTTP 502 is a separate failure requiring the backend traceback.

## Install

Stop the backend. Back up or commit your current code. Extract into a staging folder and copy the included backend files into D:\Twiggy\backend, preserving paths.

- backend/app/agent/genie.py
- backend/app/agent/optimization.py
- backend/tests/test_search_planning.py

Run from the backend with your venv activated:

```powershell
python -m unittest discover -s tests -v
python run.py
```

The previous 12 tests and seven new search-planning tests passed offline against your installed project dependencies (19 total). No live provider/database requests were made.

In a second terminal, target the two unresolved cases using a new report name:

```powershell
python -m scripts.run_evals_v2 --ids 2 8 --delay 8 --output eval_search_fix.json --input-cost 0.33 --output-cost 0.71 --model-price openai/gpt-oss-20b 0.17 0.36
```

Live verification remains necessary. If case 8 returns 502 again, capture the backend traceback. Do not infer the root cause from the status code alone. Preserve earlier evaluation results.
