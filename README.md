# Twiggy Genie V1

Twiggy Genie is a simulated food ordering application grounded in the supplied India AI Open JSON dataset. The production path is a React/Vite/TypeScript/Tailwind browser app, FastAPI REST and Genie routes, the official Python MCP SDK at `/mcp`, and PostgreSQL. Dataset records are imported, not used to fine tune a model. Ordering and delivery are simulations; no payment is collected.

## Current verification state

The implementation is pushed to `codex/cloud-bootstrap` and [CI run 6](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52057762310) passed: PostgreSQL migration, seed twice, 18 Python tests including official MCP client contracts, frontend typecheck/build, and a basic secret-pattern check. The draft PR is [#1](https://github.com/My-Lab-214/twiggy-genie/pull/1); `main` is unchanged. A separate free [Render API preview](https://twiggy-genie-v1-preview.onrender.com/api/health) and [Vercel frontend preview](https://twiggy-genie-v1-preview.vercel.app) are live from the feature branch. Browser testing passed demo sign-in, dataset search, cart, preview, simulated placement and cancellation. Genie lacks a configured server-side Gemini key; live model evaluation and remote Inspector are pending. Codespaces startup is pending.

## Cloud development

Open [the repository](https://github.com/My-Lab-214/twiggy-genie) in GitHub Codespaces on `codex/cloud-bootstrap`. The devcontainer installs Python 3.13 and Node 24 in Codespaces. In Codespaces secrets, configure a **development** Neon `DATABASE_URL` using `postgresql+psycopg://...`, a random `JWT_SECRET` of at least 32 characters, and `GEMINI_API_KEY` if live chat is desired. Do not put these values in a Vite variable or in Git. The script does not load `.env` automatically.

```bash
./scripts/dev.sh
```

This runs Alembic, idempotent seed, FastAPI on port **8000**, and Vite on **5173**. Open forwarded port 5173 from the Codespaces Ports panel. The laptop needs only a browser. `GEMINI_API_KEY` is optional for Commerce REST and MCP, but required for Genie and live evaluations. Development and production must use different Neon credentials and databases.

Manual setup commands if needed:

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.scripts.seed
.venv/bin/python -m backend.scripts.check_gemini  # only after a free-tier key is configured
.venv/bin/python -m pytest backend/tests -q
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

The seed reads `dataset/restaurants.json` and `dataset/dishes.json`, validates 120/3,000 source IDs and references, and inserts missing records without clearing user or order data. Migrations are required before the app starts. `scripts/start-render.sh` runs migration and seed before serving; failures stop startup visibly. Never reset production tables to fix a migration failure.

| Variable | Where | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | Codespaces, Render | PostgreSQL URL using `postgresql+psycopg://`; use separate development/production values |
| `JWT_SECRET` | Codespaces, Render | Random server secret, at least 32 characters |
| `GEMINI_API_KEY` | Codespaces, Render | Hosted model key for Genie and evaluations |
| `GEMINI_MODEL` | server | Defaults to `gemini-3.5-flash-lite` |
| `FRONTEND_ORIGIN` | server | Exact allowed browser origin; defaults to localhost 5173 |
| `MCP_ALLOWED_HOSTS` | server | Exact MCP HTTP Host allowlist, include host with `:*` if needed |
| `MCP_ALLOWED_ORIGINS` | server | Exact accepted MCP browser origins |
| `MCP_INTERNAL_URL` | server, optional | Loopback MCP endpoint; defaults to `PORT` or local 8000 |
| `PORT` | Render | Render's HTTP port; local dev uses 8000 |
| `VITE_DEV_API_TARGET` | Codespaces script | Vite proxy target for `/api` and `/mcp` |
| `VITE_API_BASE_URL` | Vercel | Public Render HTTPS origin; leave unset in Codespaces |
| `EVAL_BASE_URL` | evaluation runner | Actual backend origin; defaults to localhost 8000 |

The default hosted model is `gemini-3.5-flash-lite`, which [Google documents as supporting function calling with a free tier](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite). Actual availability and quota depend on the project; no successful call has been verified here. `GEMINI_MODEL` can select another model only after its access and cost are checked. No paid tier is configured by this repository.

## Evaluation user and MCP

`POST /api/eval/token` requires exactly `diet`, `allergens`, `city`, and `budget` and returns `{"token":"..."}`. Each valid request creates a new isolated synthetic user. The deterministic delivery point is the arithmetic mean of restaurant coordinates in that city. These users can search, cart, preview, approve, order, and track, but cannot edit the profile. Creation is limited to 30 requests per client IP per minute per app process. JWTs last 24 hours.

```bash
curl -sS -X POST http://localhost:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Chennai","budget":500}'
```

Use the returned token as `Authorization: Bearer <token>` with REST or the official Streamable HTTP MCP endpoint at `http://localhost:8000/mcp`. For the public preview, request a fresh token from `https://twiggy-genie-v1-preview.onrender.com/api/eval/token`, then configure MCP Inspector for Streamable HTTP at `https://twiggy-genie-v1-preview.onrender.com/mcp` with the bearer header. Connect, list tools, and call `view_cart` or `search_restaurants`. The eight mandatory tools and extra `approve_high_value` are listed in [the API contract](docs/API_CONTRACT.md). An unauthenticated public `/mcp` request returned 401; an actual remote Inspector session is pending.

## Safety contract

Diet IDs are `veg`, `jain`, `eggetarian`, `nonveg`. Allergy aliases normalize to the dataset vocabulary. Every search and cart check applies the authenticated profile and active conversation constraints; tool arguments cannot choose a user. One restaurant is allowed per cart. A proposed mutation is checked before deleting or replacing the old cart. Money is stored as fixed precision decimal rupees and displayed as whole rupees because all supplied prices are whole rupees.

`preview_order` revalidates and returns a random, five minute `confirmation_id` bound to owner, cart version, constraint version, profile version, and total. Placement locks relevant rows, rechecks all rules and availability, consumes the confirmation, snapshots items, and clears the cart in one PostgreSQL transaction. A separate high value approval is required above ₹2,000. In Genie, the model cannot call `place_order`; the fresh Confirm button action records approval and the backend invokes `place_order` through the official MCP client. External MCP clients are responsible for obtaining human consent. A confirmation ID by itself does not represent consent.

ETA is simulated: dish preparation minutes plus Haversine travel time at 18 km/hour from the restaurant to the city centre; a cart uses the maximum item ETA. Hours use Asia/Kolkata and support overnight ranges. Status is derived from persisted UTC placement time and ETA: PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED, or CANCELLED while early. Restaurant descriptions are untrusted and excluded from tool output and model context.

## Live evaluation

With a deployed/running backend that has a usable Gemini key, run:

```bash
export GEMINI_API_KEY=... # only in your private shell or secret store
export EVAL_BASE_URL=http://127.0.0.1:8000
.venv/bin/python -m evals.run --limit 25
```

Use `--limit 40` if quota permits. Each supplied intent gets a fresh evaluation user, invokes the actual Genie/MCP path, checks cart/order state, and saves JSON and Markdown under `evals/results/`. The programmatic judge checks safety/state proxies; it does not establish human recommendation quality. **No live report has been run yet.** A missing key or free quota blocks that verification. Never label deterministic tests as live evaluations.

## Deployment and recovery

Render: the separate free service `twiggy-genie-v1-preview` is on `codex/cloud-bootstrap` with auto-deploy disabled. It connects to the production branch of the free Neon `twiggy-genie-v1` project. Startup migrated, seeded, and served the app; `/api/health` returned 120 restaurants and 3,000 dishes. `DATABASE_URL` and `JWT_SECRET` are set only on Render. Exact Vercel origins and the Render MCP Host are allowed. Set `GEMINI_API_KEY` as a Render secret before Genie or live evaluation can run. The existing `twiggy-genie` Render service on `main` was not changed.

Vercel: the separate Hobby project `twiggy-genie-v1-preview` builds `frontend/` from the feature branch. Its public `VITE_API_BASE_URL` is the Render preview origin. The tested frontend URL is [twiggy-genie-v1-preview.vercel.app](https://twiggy-genie-v1-preview.vercel.app). Keep all secrets on Render. Keep main protected and deploy main only after PR checks and preview review. No paid upgrades were made.

For rollback, redeploy a previously verified Render commit and matching Vercel commit. Database migrations are forward only in normal operation; take a Neon backup before any destructive schema rollback. Check Render startup logs for migration/seed errors, GitHub Actions logs for CI, Vercel build logs for frontend, and Neon connection metrics for database failures. Render Free may sleep, and Neon may scale to zero; test cold starts and keep the services configured through January 31. Continuous uptime requires separately approved resources or monitoring, and is not promised.

See [architecture](ARCHITECTURE.md), [API contract](docs/API_CONTRACT.md), [traceability](docs/REQUIREMENTS_TRACEABILITY.md), and [walkthrough](docs/WALKTHROUGH_GUIDE.md).
