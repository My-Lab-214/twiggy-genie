# Requirements traceability

Source review date: 2026-12-25; verification updated 2026-12-27. [CI run 6](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52057762310) passed PostgreSQL migration, seed twice, 18 Python tests, frontend typecheck/build and a basic secret-pattern check. A feature-branch browser preview passed demo sign-in, search, cart, preview, simulated placement and cancellation. "Coded" does not claim a live model call or remote Inspector result. The local environment has no runnable Python or PostgreSQL.

| Requirement | Code path | Verification evidence / remaining check | State |
| --- | --- | --- | --- |
| Official JSON, IDs, idempotent import | `backend/scripts/seed.py:seed` | SHA/count/ID validation and PostgreSQL seed passed in CI | Tested in CI |
| Modular monolith | `backend/app/main.py`, `commerce.py`, `agent.py`, `mcp_server.py` | Runtime route integration pending | Coded |
| PostgreSQL normalized schema, migrations, fixed money | `db.py`, `migrations/versions/0001_initial.py` | Alembic migration and seed passed against PostgreSQL 17 in CI | Tested in CI |
| Safe repeatable deploy start | `scripts/start-render.sh` | Render deployment pending | Coded |
| Registration, login, Argon2, JWT | `commerce.py:create_user,login,token_user` | `test_dataset_and_auth` passed in CI | Tested in CI |
| Profile edit, synthetic lock, deterministic location | `commerce.py:city_location,update_profile`; `main.py:eval_token` | synthetic restriction and profile invalidation tests passed in CI | Tested in CI |
| Exact eval-token contract and limit | `main.py:EvalInput,eval_token` | HTTP validation/rate-limit test pending | Coded |
| Per-user isolation | `main.py:identity`, `mcp_server.py:identity`, `commerce.py` | order/confirmation ownership tests passed in CI | Tested in CI |
| Search filters, deterministic pagination, no-match | `commerce.py:search` | dietary/injection, pagination, rating, spice, price, ETA and no-match tests passed; broader matrix pending | Partial |
| Hours, Haversine, simulated ETA | `commerce.py:is_open,haversine,eta` | `test_hours_and_eta` passed; overnight and production-time cases need more testing | Partial |
| Atomic cart, diet, allergen and total budget | `commerce.py:mutate_cart,cart,eligible` | cart rollback/restriction tests passed in CI | Tested in CI |
| Persisted conversation constraints | `db.py:ConversationConstraint`; `agent.py:conversation_state` | persistence/invalidation test passed in CI | Tested in CI |
| Confirmation ownership/expiry/reuse/concurrency | `commerce.py:preview,confirmation,place` | owner/expiry/reuse and concurrent placement tests passed in CI | Tested in CI |
| Separate high value approval | `commerce.py:approve_high_value`; REST and MCP routes | dedicated Python test passed in CI; browser action pending | Partial |
| Genie fresh human approval and MCP placement | `main.py:genie_confirm`; `agent.py:AUTONOMOUS,mcp_call` | full UI/HTTP test pending | Coded |
| Official MCP, eight tools, auth, Host/Origin | `mcp_server.py` | official in-memory and HTTP SDK client tests passed; remote Inspector pending | Partial |
| Hosted Gemini manual tool loop | `agent.py:gemini,run_turn`; `scripts/check_gemini.py` | live key/model call and free quota pending | Partial |
| SSE actual text and tool trace | `agent.py:gemini,stream_turn`; `main.py:chat_stream`; `frontend/src/main.tsx` | stream integration test pending | Partial |
| React/TypeScript/Tailwind UI | `frontend/src/main.tsx`, `style.css` | typecheck/build and the primary public browser ordering flow passed; mobile/incognito pending | Partial |
| Simulated status/cancellation | `commerce.py:get_order,cancel` | cancellation test passed; restart test pending | Partial |
| Prior-order preference memory | `agent.py:conversation_state` | semantic model test pending | Partial |
| 25 actual intent evaluations | `evals/run.py` | not run: live backend, key/quota needed | Blocked |
| PostgreSQL Actions checks | `.github/workflows/ci.yml` | [CI run 6](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52057762310) passed: migration, seed twice, 18 tests, frontend build | Passed |
| Codespaces one command | `.devcontainer/`, `scripts/dev.sh` | Codespace execution pending | Partial |
| Render/Vercel/Neon deployment | `render.yaml`, `frontend/vercel.json` | Free feature-branch Render/Vercel previews and Neon project live; health and browser commerce flow passed; Gemini, Inspector, incognito pending | Partial |
| Documentation and handover | `README.md`, `ARCHITECTURE.md`, `docs/*` | local file review only | Draft |

No live Gemini evaluation or remote Inspector result has been verified. No competition entry has been submitted.
