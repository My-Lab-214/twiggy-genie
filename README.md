# Twiggy Genie

Twiggy Genie is a simulated food ordering prototype grounded in the supplied India AI Open dataset. It imports 120 restaurants and 3,000 dishes, checks diet, allergens, budget and restaurant availability in backend code, and requires a short lived confirmation ID before creating an order. It includes a web UI, Commerce API, MCP style endpoint, and optional hosted Gemini tool calling chat.

## Cloud development first

The canonical repository is [My-Lab-214/twiggy-genie](https://github.com/My-Lab-214/twiggy-genie). Open **Code → Codespaces → Create codespace** in a browser. Its devcontainer installs Python and Node in the cloud. Run `./scripts/dev.sh`, then open forwarded port **5173** in the Codespaces Ports panel. No Python, Node, PostgreSQL or Docker installation is required on your laptop. See the [browser-based cloud workflow](docs/CLOUD_WORKFLOW.md) for secrets, Neon, previews, Render, Vercel, MCP testing and rollback.

The current baseline still runs the Node commerce service on port 3000. The Python/FastAPI, official MCP SDK, PostgreSQL and React migration must pass CI and preview review before it replaces that baseline. A Codespace preview stops with the Codespace; public deployment is a later, separately verified step.

## Current status

The local service layer, JSON-RPC handler, and a basic browser order flow have been tested. **This is not yet a competition complete V1.** The official Python MCP SDK, FastAPI/PostgreSQL stack, streaming chat, official MCP client interoperability, real Gemini calls, 25 live AI evaluations, and public deployment remain unverified or unimplemented. The sandbox lacked a runnable Python executable and npm registry connectivity. A local HTTP and browser check succeeded with sandbox escalation. No evaluation success rate or deployment status is claimed.

The supplied dataset is seeded into SQLite and used for retrieval and deterministic validation. No model fine tuning was performed. See [dataset analysis](docs/DATASET_ANALYSIS.md).

## Optional local run

Requires Node.js 24 or later; no `npm install` is required. In PowerShell:

```powershell
$env:JWT_SECRET='replace-this-with-a-random-secret-of-at-least-32-characters'
npm run seed
npm start
```

Open `http://localhost:3000`. The UI offers sign up, sign in, and a synthetic demo account. Demo accounts can order simulated food but cannot edit their profile. To enable Genie chat, set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` on the server before startup. Obtain a key through [Google AI Studio](https://aistudio.google.com/apikey). A missing key produces a clear chat error; catalog, cart, and ordering still work. Do not expose the key in the frontend.

Environment variables are listed in [.env.example](.env.example). This app reads process environment variables directly; `.env.example` is a reference, not an automatically loaded configuration file. `DATABASE_PATH` defaults to `./twiggy.db`. Seeding is idempotent and retains user and order tables. Database tables are created when opened. There are no Alembic migrations in this Node prototype.

Run tests:

```powershell
npm test
```

Last local run on 2026-12-21: **14 passed, 0 failed**. These tests cover data import, auth isolation, search restrictions, closed restaurants, cart rollback, confirmation checks, high value approval, order cancellation, profile changes, MCP handler discovery, and injected description exclusion. They do not prove hidden tests or live interoperability.

A local HTTP smoke test successfully called `/api/health`, `/api/eval/token`, and `/mcp` tool discovery. In a browser, a synthetic demo user searched the dataset, added a dish, previewed and placed a simulated order. Saved conversation reopening and the mobile cart control were checked. With no Gemini key, chat displayed its configuration message. This is a basic browser check, not a full end to end or external client test.

To run actual dataset AI evaluations once the server and Gemini key are working:

```powershell
$env:EVAL_BASE_URL='http://localhost:3000'
$env:EVAL_COUNT='25'
npm run eval
```

The runner creates a fresh user for each supplied intent, sends it to the real chat route, checks cart and order state, and writes JSON and Markdown results to `evals/results/`. **It has not been run here**: no Gemini credential was supplied. Token usage and cost are marked unavailable. Do not interpret the existence of this script as a measured success rate.

## Evaluation token

`POST /api/eval/token` creates a fresh isolated synthetic user every time. No signup or extra key is required. Example:

```powershell
$body = '{"diet":"veg","allergens":["peanuts"],"city":"Chennai","budget":500}'
Invoke-RestMethod -Method Post -Uri http://localhost:3000/api/eval/token -ContentType application/json -Body $body
```

The response is `{ "token": "..." }`. Use it as `Authorization: Bearer <token>` at `/mcp` and authenticated REST routes. `peanuts` normalizes to dataset identifier `peanut`. The synthetic delivery location is the arithmetic mean of restaurant coordinates in the specified city. The endpoint is limited to 30 requests per IP per minute in memory. Tokens last 24 hours. Set a strong `JWT_SECRET` in production.

## Commerce and MCP

See [API contract](docs/API_CONTRACT.md) for all endpoints and tool arguments. The MCP endpoint is `http://localhost:3000/mcp`. It supports initialization, tool listing and calling with JSON-RPC. A sample discovery request:

```powershell
$headers = @{ Authorization = "Bearer <token>" }
$request = '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
Invoke-RestMethod -Method Post -Uri http://localhost:3000/mcp -Headers $headers -ContentType application/json -Body $request
```

The eight mandatory tool names are `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`. `approve_high_value` is an extra tool for orders above ₹2,000. MCP Inspector may be pointed at `/mcp` with the bearer header and Streamable HTTP transport; **this connection has not been verified with Inspector**. The current server is a direct protocol implementation, not the official SDK.

The backend's normal order flow is: add item → preview → receive `confirmation_id` → explicit UI confirmation → place. Cart or profile changes invalidate the preview. Confirmation IDs expire after five minutes and can be consumed only once. Above ₹2,000, an additional explicit approval is required. External MCP clients must obtain human approval themselves before calling `place_order`. An ID alone does not prove human consent.

## Architecture and safety

The [architecture document](ARCHITECTURE.md) describes the service path and schema. SQL statements use bound parameters. The authenticated JWT determines the user; tool arguments cannot choose another user. Allergen, diet, budget, restaurant hours, price and ETA checks run in the shared commerce service. Restaurant descriptions never enter search or menu tool output. Historical order items store name, price, and quantity at order time. Delivery status is simulated from persisted placement time and ETA, so refreshes do not reset it. Cancellation is allowed only while `PLACED` or `ACCEPTED`.

## Hosting limitations and remaining work

This prototype uses a local SQLite file. A host with ephemeral storage would lose user data. [Render's free web service](https://render.com/docs/free) spins down after 15 minutes idle and does not provide durable local storage for this design. A public deployment needs a persistent database adapter and live validation of auth, MCP, AI provider access, streaming, and browser behavior. Do not deploy this version as a competition submission without those steps. The official [MCP Python SDK ASGI guidance](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/run/asgi.md) and its [security advisory](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-fmmv-w9g8-j3gc) should be reviewed when migrating to the requested Python stack.

No secrets are in this repository. Git initialization required sandbox escalation and succeeded. No GitHub push, paid resource, or submission was performed.

## AI usage

Codex generated implementation and documentation, then ran syntax checks, a direct commerce smoke flow, and the local test suite. See [AI usage log](docs/AI_USAGE_LOG.md). The user has not yet reviewed or approved the generated code.
