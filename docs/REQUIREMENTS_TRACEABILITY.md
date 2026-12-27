# Requirements traceability

Source review date: 2026-12-25. "Code" means a path exists; it does **not** claim that Python CI, live model calls, deployment or Inspector passed. The local environment has no runnable Python or PostgreSQL. `frontend` typecheck/build passed; the old 14 Node tests passed only for the retired prototype. All live columns are pending.

| Requirement | Code path | Verification evidence / remaining check | State |
| --- | --- | --- | --- |
| Official JSON, IDs, idempotent import | `backend/scripts/seed.py:seed` | Source row/ID validation coded; PostgreSQL run pending | Coded |
| Modular monolith | `backend/app/main.py`, `commerce.py`, `agent.py`, `mcp_server.py` | Runtime route integration pending | Coded |
| PostgreSQL normalized schema, migrations, fixed money | `db.py`, `migrations/versions/0001_initial.py` | Alembic and PostgreSQL CI pending | Coded |
| Safe repeatable deploy start | `scripts/start-render.sh` | Render deployment pending | Coded |
| Registration, login, Argon2, JWT | `commerce.py:create_user,login,token_user` | `test_dataset_and_auth`; Python run pending | Coded |
| Profile edit, synthetic lock, deterministic location | `commerce.py:city_location,update_profile`; `main.py:eval_token` | `test_eval_user_restrictions`; Python run pending | Coded |
| Exact eval-token contract and limit | `main.py:EvalInput,eval_token` | HTTP validation/rate-limit test pending | Coded |
| Per-user isolation | `main.py:identity`, `mcp_server.py:identity`, `commerce.py` | order/confirmation ownership tests coded; Python run pending | Coded |
| Search filters, deterministic pagination, no-match | `commerce.py:search` | dietary/injection tests coded; full filter matrix pending | Partial |
| Hours, Haversine, simulated ETA | `commerce.py:is_open,haversine,eta` | `test_hours_and_eta`; Python run pending | Coded |
| Atomic cart, diet, allergen and total budget | `commerce.py:mutate_cart,cart,eligible` | cart rollback/restriction tests coded; Python run pending | Coded |
| Persisted conversation constraints | `db.py:ConversationConstraint`; `agent.py:conversation_state` | persistence/invalidation test coded; Python run pending | Coded |
| Confirmation ownership/expiry/reuse/concurrency | `commerce.py:preview,confirmation,place` | owner/expiry/reuse tests coded; concurrent test pending | Partial |
| Separate high value approval | `commerce.py:approve_high_value`; REST and MCP routes | dedicated Python test pending | Partial |
| Genie fresh human approval and MCP placement | `main.py:genie_confirm`; `agent.py:AUTONOMOUS,mcp_call` | full UI/HTTP test pending | Coded |
| Official MCP, eight tools, auth, Host/Origin | `mcp_server.py` | official in-memory and HTTP SDK tests coded; Python run/Inspector pending | Partial |
| Hosted Gemini manual tool loop | `agent.py:gemini,run_turn`; `scripts/check_gemini.py` | live key/model call and free quota pending | Partial |
| SSE actual text and tool trace | `agent.py:gemini,stream_turn`; `main.py:chat_stream`; `frontend/src/main.tsx` | stream integration test pending | Partial |
| React/TypeScript/Tailwind UI | `frontend/src/main.tsx`, `style.css` | typecheck and Vite build passed; browser testing pending | Partial |
| Simulated status/cancellation | `commerce.py:get_order,cancel` | cancellation test coded; restart test pending | Partial |
| Prior-order preference memory | `agent.py:conversation_state` | semantic model test pending | Partial |
| 25 actual intent evaluations | `evals/run.py` | not run: live backend, key/quota needed | Blocked |
| PostgreSQL Actions checks | `.github/workflows/ci.yml` | push blocked; no CI result | Blocked |
| Codespaces one command | `.devcontainer/`, `scripts/dev.sh` | Codespace execution pending | Partial |
| Render/Vercel/Neon deployment | `render.yaml`, `frontend/vercel.json` | account setup, URLs, smoke/Incognito pending | Blocked |
| Documentation and handover | `README.md`, `ARCHITECTURE.md`, `docs/*` | local file review only | Draft |

Do not infer evaluation success or deployment from code presence. No competition entry has been submitted.
