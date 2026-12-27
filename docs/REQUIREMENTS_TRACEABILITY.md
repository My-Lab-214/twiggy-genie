# Requirements traceability

Source review date: 2026-12-25; verification updated 2026-12-27. [CI run 14](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52099202171) passed PostgreSQL migration, seed twice, Python tests, frontend typecheck/build and a basic secret-pattern check. A feature-branch browser preview passed configurable demo sign-in, automatically loaded and paginated search, cart, chat-to-checkout, preview, simulated placement and cancellation. One live Gemini turn used MCP `view_cart`; the official Inspector CLI remotely discovered nine tools and called `view_cart`; bearer-authenticated SSE emitted text, tool states and completion. The [25-intent report](../evals/results/20261227T100524Z.md) on commit `99890ba` records 22 programmatic successes, three task failures and zero observed constraint violations. Targeted retests of intents 5 and 23 passed on later deployed commit `015b9ed`. The local environment has no runnable Python or PostgreSQL. Codespaces startup and incognito testing remain pending.

| Requirement | Code path | Verification evidence / remaining check | State |
| --- | --- | --- | --- |
| Official JSON, IDs, idempotent import | `backend/scripts/seed.py:seed` | SHA/count/ID validation and PostgreSQL seed passed in CI | Tested in CI |
| Modular monolith | `backend/app/main.py`, `commerce.py`, `agent.py`, `mcp_server.py` | Runtime route integration pending | Coded |
| PostgreSQL normalized schema, migrations, fixed money | `db.py`, `migrations/versions/0001_initial.py` | Alembic migration and seed passed against PostgreSQL 17 in CI | Tested in CI |
| Safe repeatable deploy start | `scripts/start-render.sh` | Free Render preview migrated, seeded and served 120/3,000 records | Live verified |
| Registration, login, Argon2, JWT | `commerce.py:create_user,login,token_user` | `test_dataset_and_auth` passed in CI | Tested in CI |
| Profile edit, synthetic lock, deterministic location | `commerce.py:city_location,update_profile`; `main.py:eval_token` | synthetic restriction and profile invalidation tests passed in CI | Tested in CI |
| Exact eval-token contract and limit | `main.py:EvalInput,eval_token` | HTTP validation test and live creation passed; rate limit only code reviewed | Partial |
| Per-user isolation | `main.py:identity`, `mcp_server.py:identity`, `commerce.py` | order/confirmation ownership tests passed in CI | Tested in CI |
| Search filters, deterministic pagination, no-match | `commerce.py:search`; `frontend/src/main.tsx` | dietary/injection, pagination, rating, spice 0–5, price, ETA and no-match tests passed; live browser loaded and paginated 350 Mumbai results; broader matrix pending | Partial |
| Hours, Haversine, simulated ETA | `commerce.py:is_open,haversine,eta` | `test_hours_and_eta` passed; overnight and production-time cases need more testing | Partial |
| Atomic cart, diet, allergen and total budget | `commerce.py:mutate_cart,cart,eligible` | cart rollback/restriction tests passed in CI | Tested in CI |
| Persisted conversation constraints | `db.py:ConversationConstraint`; `agent.py:conversation_state` | persistence/invalidation test passed in CI | Tested in CI |
| Confirmation ownership/expiry/reuse/concurrency | `commerce.py:preview,confirmation,place` | owner/expiry/reuse and concurrent placement tests passed in CI | Tested in CI |
| Separate high value approval | `commerce.py:approve_high_value`; REST and MCP routes | dedicated Python test passed in CI; browser action pending; live intent 5 explanation missed approval threshold | Partial |
| Genie fresh human approval and MCP placement | `main.py:genie_confirm`; `agent.py:AUTONOMOUS,mcp_call`; `frontend/src/main.tsx` | public browser affirmative reply opened fresh preview, explicit Confirm placed an order; live intent 15 did not prepare an order because requested dish absent in city | Partial |
| Official MCP, eight tools, auth, Host/Origin | `mcp_server.py` | official in-memory and HTTP SDK tests passed; Inspector CLI remotely listed nine tools and called `view_cart`; unauthenticated `/mcp` returned 401 | Live verified |
| Hosted Gemini manual tool loop | `agent.py:gemini,run_turn`; `scripts/check_gemini.py` | live model response and MCP tool call passed; evaluation encountered transient HTTP 429/503 | Partial |
| SSE actual text and tool trace | `agent.py:gemini,stream_turn`; `main.py:chat_stream`; `frontend/src/main.tsx` | live authenticated SSE returned pending/running/completed tool events, text and done; browser reconnect behavior pending | Partial |
| React/TypeScript/Tailwind UI | `frontend/src/main.tsx`, `style.css` | typecheck/build and public browser ordering, configurable demo, automatic search, pagination and replace-cart labels passed; mobile/incognito pending | Partial |
| Simulated status/cancellation | `commerce.py:get_order,cancel` | cancellation test passed; restart test pending | Partial |
| Prior-order preference memory | `agent.py:conversation_state` | semantic model test pending | Partial |
| 25 actual intent evaluations | `evals/run.py`, `evals/run_live.mjs` | [25 live cases](../evals/results/20261227T100524Z.md): 22 success, three task failures, zero observed constraint violations; quality requires human review | Completed with failures |
| PostgreSQL Actions checks | `.github/workflows/ci.yml` | [CI run 14](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52099202171) passed: migration, seed twice, Python tests, frontend build | Passed |
| Codespaces one command | `.devcontainer/`, `scripts/dev.sh` | Codespace execution pending | Partial |
| Render/Vercel/Neon deployment | `render.yaml`, `frontend/vercel.json` | Free feature-branch previews and Neon project live; health, browser commerce, Gemini turn and remote Inspector passed; incognito pending | Partial |
| Documentation and handover | `README.md`, `ARCHITECTURE.md`, `docs/*` | local file review only | Draft |

The live report is a programmatic proxy, not a claim that every recommendation is correct. No competition entry has been submitted.
