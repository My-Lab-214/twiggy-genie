# Twiggy Genie walkthrough in plain English

This guide explains the implemented Python path. PostgreSQL migration, repeatable seed and 24 Python tests passed in [CI run 21](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52130678500). The public feature-branch preview passed configurable demo setup, paginated food discovery, chat-to-checkout and simulated ordering. A real Gemini turn called MCP `view_cart`, and the official Inspector CLI remotely listed tools and called `view_cart`. Later complete 25-intent runs scored [24/25](../evals/results/20261227T120627Z.md) and [21/25](../evals/results/20261227T151626Z.md), each with zero observed constraint violations. The latter failures drove search, order-guidance and ambiguity fixes; no complete live rerun was made on the final commit before submission. Recommendation quality still needs human review.

## What happens when someone orders

1. `backend/scripts/seed.py` imports the supplied 120 restaurants and 3,000 dishes into PostgreSQL. IDs such as R001 and D0001 stay the same. Descriptions may contain hostile instructions, so they stay in the database but do not go to Genie.
2. A person signs in. `backend/app/commerce.py` checks the Argon2 password hash and signs a 24 hour JWT. The token's `sub` identifies the user. The client never chooses which user's cart to change.
3. `backend/app/main.py` receives REST requests and delegates business rules to `commerce.py`. An external assistant can use `/mcp`; `mcp_server.py` exposes the same commerce functions through the official MCP SDK.
4. Genie calls Gemini with the current profile, a small recent chat window, optional eligible prior favourites, and MCP tool schemas. Gemini proposes function names and arguments. `agent.py` checks each name against an allowlist and calls it through the official MCP client. The provider never executes a Python callable directly.
5. `commerce.py` filters search results and validates every proposed cart against diet, allergies, city, restaurant hours and total budget. It computes a simulated ETA. The cart contains dishes from one restaurant.
6. Preview creates a random five minute confirmation bound to the exact owner, cart, profile, constraints and total. A cart or profile change makes it stale.
7. The person reviews the preview and clicks Confirm. Above ₹2,000, they first click a separate high value approval button. `main.py:genie_confirm` persists fresh Genie approval and calls the MCP `place_order` tool. The LLM cannot choose that tool during its ordinary loop.
8. PostgreSQL locks rows and makes placement atomic. It consumes the confirmation, snapshots order items and clears the cart. The status timeline is simulated from saved UTC time and ETA, so a restart does not reset it.

## Terms

| Term | Meaning here |
| --- | --- |
| LLM | Gemini, a hosted language model that interprets food requests; no model was fine tuned on the dataset |
| Agent | A bounded loop that asks the LLM what tool to call, invokes allowed tools, and returns results |
| Tool | A typed operation such as `search_restaurants` or `view_cart` |
| MCP | Model Context Protocol, which lets compatible clients discover and invoke those tools |
| Streamable HTTP | MCP's HTTP transport at exactly `/mcp`; supports initialization, discovery and tool invocation |
| REST | Conventional HTTP routes such as `/api/cart` used by the browser and external code |
| JWT | Signed bearer token containing a user ID and expiry; verification determines identity |
| Guardrail | Server code that rejects unsafe choices regardless of LLM wording |
| Confirmation | Random, expiring, single use ID bound to the current validated cart and versions |
| Transaction | One group of database changes that all commit or all roll back |
| SSE | Server sent events that stream Gemini text and tool states to the browser over a bearer compatible fetch |
| Evaluation | Fresh synthetic users ask supplied intents; a runner judges actual cart, order and tool state |

## Important modules

| File | Job | Main risk it controls |
| --- | --- | --- |
| `backend/app/db.py` | SQLAlchemy tables and session | Persistent relationships and fixed precision money |
| `backend/migrations/versions/0001_initial.py` | Initial Alembic schema | Repeatable deployment, no startup wipe |
| `backend/scripts/seed.py` | Validated idempotent dataset import | Original IDs and no invented dishes |
| `backend/app/commerce.py` | Commerce rules and transactions | Diet, allergy, budget, hours, consent tokens, duplicate orders |
| `backend/app/mcp_server.py` | Official SDK tools and HTTP authentication | Same rules for external assistants and Genie |
| `backend/app/agent.py` | Gemini streaming and manual tool dispatch | Prevents autonomous placement and bounds calls |
| `backend/app/main.py` | REST, SSE, auth dependency, CORS, MCP mount | Route ownership and error shape |
| `frontend/src/main.tsx` | Browser forms, chat, cart and approval | Fresh explicit human action |
| `evals/run.py`, `evals/run_live.mjs` | Live supplied-intent run | Measures actual state, records failures honestly |
| `backend/tests/` | PostgreSQL and SDK tests | CI regression checks |

## Interview questions and code-grounded answers

1. **What is Twiggy Genie?** A simulated dataset-grounded food search and ordering app (`README.md`).
2. **How many source records?** `seed.py` requires 120 restaurants and 3,000 dishes.
3. **Why preserve R001 and D0001?** Source IDs are stable evaluation inputs and database keys (`db.py`).
4. **Was a model trained on the dataset?** No. JSON is seeded and queried (`seed.py`, `commerce.py`).
5. **Why a shared commerce module?** REST, MCP and Genie must enforce identical rules (`commerce.py`).
6. **Where is the database schema?** SQLAlchemy models in `db.py`; Alembic revision 0001 creates them.
7. **Why PostgreSQL?** It provides durable data, row locks and transactions for order placement.
8. **Why fixed precision money?** `NUMERIC(10,2)` avoids floating point totals in stored prices and orders.
9. **How is the dataset seeded safely?** Validation runs first; conflict inserts leave existing rows untouched (`seed.py`).
10. **Why are restaurant descriptions excluded?** Three contain prompt injections; `dish_public` and `menu` omit them.
11. **What is Argon2 used for?** Password hashing in `create_user` and verification in `login`.
12. **What does a JWT carry?** A signed `sub` user ID and timestamps in `issue_token`.
13. **Who chooses a user's cart?** `token_user` verifies the bearer token; API and MCP derive the user ID.
14. **What can a synthetic user do?** Search and simulate orders; `update_profile` blocks profile edits.
15. **How is the synthetic location chosen?** `city_location` averages the city's restaurant coordinates.
16. **How is eval creation limited?** `main.py:eval_token` allows 30 calls per client IP per minute per process.
17. **What does veg allow?** Only `veg_type=veg` (`eligible`).
18. **What does Jain allow?** Veg dishes marked `jain_friendly` (`eligible`).
19. **What does eggetarian allow?** Veg and egg dishes (`eligible`).
20. **How are allergies checked?** Normalized profile, conversation and request allergen sets filter or reject dishes.
21. **What if allergen data is unknown?** `eligible` conservatively rejects that dish if any allergy is relevant.
22. **What does an active conversation budget do?** It tightens the profile budget and persists on the cart (`conversation_state`).
23. **Can the LLM increase a budget?** No. Only authenticated profile editing can raise the default.
24. **What happens when an office order exceeds ₹400 and ₹2,000?** The budget blocks it; high value approval is a separate rule (`mutate_cart`).
25. **Why one restaurant per cart?** `mutate_cart` checks proposed restaurant IDs before writing.
26. **Can a failed replace empty the cart?** No. Validation occurs before deletion in the same transaction.
27. **How are opening hours interpreted?** `is_open` uses Asia/Kolkata and handles overnight ranges.
28. **How is ETA calculated?** `eta` adds prep minutes to Haversine distance divided by 0.3 km/minute.
29. **What is a cart ETA?** The maximum ETA among its items (`cart`).
30. **Are ETAs real?** No. The UI and API label them simulated.
31. **What is MCP?** A protocol for tool discovery and invocation; `mcp_server.py` uses the official Python SDK.
32. **Why stateless MCP HTTP?** Each request verifies its token without shared user session state.
33. **Why check Host and Origin?** MCP Streamable HTTP requires protection from cross-site and rebinding requests.
34. **How does Genie call tools?** `agent.py` uses an authenticated official MCP client over HTTP.
35. **Can Gemini directly execute Python tools?** No. `run_turn` manually checks and dispatches function calls.
36. **Can the model place an order?** `AUTONOMOUS` excludes `place_order` and `approve_high_value`.
37. **Does confirmation ID mean consent?** No. A fresh Confirm action is recorded before Genie placement.
38. **What binds a confirmation?** Owner, cart/profile/constraint versions, total and expiry (`Confirmation`).
39. **What prevents duplicate placement?** Row locks, consumed timestamp and unique `orders.confirmation_id`.
40. **Why snapshot order items?** Later menu changes cannot rewrite order history (`OrderItem`).
41. **How does status survive restarts?** `get_order` derives it from saved placement time and ETA.
42. **When can cancellation happen?** Only in PLACED or ACCEPTED (`cancel`).
43. **What is streamed to the UI?** Gemini text, tool progress and a final event (`chat_stream`).
44. **What does the evaluation runner judge?** Actual cart/order safety and tool traces for at least 25 supplied intents.
45. **What remains unverified?** Codespaces one-command startup, a separate incognito browser session, and broader human review of recommendations. A narrow mobile viewport was checked in the public preview (`REQUIREMENTS_TRACEABILITY.md`).
