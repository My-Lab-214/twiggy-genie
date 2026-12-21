# Technical walkthrough guide

This guide describes the code that exists today. It does not imply that hosted Gemini, an external MCP client or public deployment was verified.

## Short explanation

Twiggy Genie reads the official food dataset into SQLite. The browser and the MCP endpoint call one commerce service. That service validates profile diet, allergens, budget, restaurant hours, cart state, and final confirmation. A configured Gemini model can choose tools, but the agent cannot place an order. The person must review and click confirm in the web UI. Delivery is simulated.

## Concepts

- **LLM:** a hosted language model that interprets a user's food request.
- **AI agent:** a loop that asks the model for an action, calls an allowed tool, and gives the result back to the model.
- **Tool calling:** structured function name and arguments returned by the model.
- **MCP:** a common protocol for clients to discover and invoke tools.
- **REST versus MCP:** REST exposes application routes; MCP exposes discoverable tools through JSON-RPC messages.
- **Streamable HTTP:** MCP's HTTP transport. This prototype handles basic JSON-RPC requests at `/mcp` directly, but official client compatibility is not verified.
- **Bearer authentication:** the token in `Authorization: Bearer ...` identifies the caller.
- **JWT:** a signed token with a subject (user ID) and expiration.
- **Conversation state:** prior messages in SQLite, sent in a bounded window to Gemini. Structured constraint memory is incomplete.
- **Deterministic guardrails:** backend rules that run regardless of LLM output.
- **Prompt injection:** untrusted restaurant text trying to give the assistant instructions. Descriptions are excluded from tool results.
- **Confirmation ID:** short lived, random, single use ID bound to a cart version, profile version, total and user.
- **AI evaluation:** a script sends dataset intents to the actual agent and checks resulting state. The script exists but has not run with a provider.
- **SSE:** server sent events for streaming updates. It is not implemented in this prototype.
- **Database transaction:** a group of writes that commit together or roll back together. Cart changes and order placement use immediate transactions.

## Code path

| File | Purpose | Key inputs and outputs | Failure and security concerns |
| --- | --- | --- | --- |
| `scripts/seed.js` | Upsert official JSON records | JSON files → restaurant and dish rows | Original IDs preserved; never execute description text |
| `backend/db.js` | Create relational tables | database file path → SQLite connection | Local file needs durable storage in deployment |
| `backend/security.js` | Hash passwords and verify JWT | password/token → hash/user ID | Secret must be long and server side; scrypt differs from requested Argon2 |
| `backend/commerce.js` | Apply commerce rules | authenticated user ID and arguments → search/cart/order | Recheck on every mutation and final placement; use bound SQL |
| `backend/mcp.js` | Map MCP tools to commerce | JSON-RPC message → tool result | User derived from bearer token; external client test pending |
| `backend/agent.js` | Gemini tool loop | user message → response and trace | Blocks order placement tools; provider failure preserves cart |
| `backend/server.js` | HTTP routes and static UI | HTTP request → JSON or files | Authenticate non-public routes; limit body size |
| `frontend/app.js` | Browser navigation and review | API responses → rendered controls | UI approval is separate from chat instruction |
| `evals/run.js` | Evaluate supplied intents | 25–40 intents → result files | Not run without configured provider and network |
| `tests/commerce.test.js` | Local service checks | dataset and in-memory DB → assertions | Local pass does not prove live protocol compatibility |

## Walkthrough order

1. Open `docs/DATASET_ANALYSIS.md` and explain actual source fields and injected descriptions.
2. Show `scripts/seed.js` and the schema in `backend/db.js`.
3. Explain JWT identity in `backend/security.js`.
4. Trace search → add → preview → approve → place in `backend/commerce.js`.
5. Show that REST and MCP both call that commerce module.
6. Show the agent's MCP HTTP call and its blocked `place_order` action.
7. Show the UI review button and simulated order timeline.
8. Run `npm test` and state exactly what was and was not verified.

## Interview questions and concise answers

1. **What is the product?** A simulated food ordering assistant grounded in the supplied dataset.
2. **How many records are imported?** 120 restaurants and 3,000 dishes.
3. **Why preserve IDs?** Evaluation examples refer to IDs such as R001 and D0001.
4. **What does “train on the dataset” mean here?** The app seeds and retrieves its data; no model fine tuning was done.
5. **Why one commerce service?** REST and MCP need the same validation rules.
6. **Where is diet enforced?** In `eligible` and rechecked during cart validation.
7. **How is Jain food checked?** It must be veg and explicitly `jain_friendly`.
8. **What can eggetarian users order?** Veg and egg dishes, not nonveg.
9. **How are allergens normalized?** API aliases such as `peanuts` map to `peanut`.
10. **What happens with a conflicting allergen?** The dish is excluded from search and rejected from cart.
11. **How is budget checked?** Against the whole cart after mutation.
12. **What happens if an edit exceeds budget?** The transaction rolls back.
13. **Can the LLM choose a user ID?** No. The JWT subject determines identity.
14. **How are passwords stored?** Salted scrypt hashes in this prototype.
15. **Why not Argon2?** Its dependency could not be installed here; this is an unmet preferred stack requirement.
16. **What is a JWT?** A signed token with user ID and expiration.
17. **What is MCP?** A protocol for discovering and calling tools.
18. **How does Genie use MCP?** It sends JSON-RPC tool calls over HTTP to `/mcp`.
19. **Is the official MCP SDK used?** No; this direct implementation needs migration and client verification.
20. **Why use confirmation IDs in code?** Prompts alone cannot enforce ownership, expiry, cart version or single use.
21. **Does a confirmation ID prove human consent?** No; the UI or external client must get approval.
22. **Can Genie place an order itself?** No; the agent blocks `place_order` and the UI has a separate button.
23. **What changes invalidate a preview?** Cart changes, profile changes, or expiration.
24. **How are duplicate orders prevented?** The confirmation is consumed in a transaction and uniquely linked to one order.
25. **What about orders above ₹2,000?** They need a second approval tied to the same confirmation.
26. **How are operating hours interpreted?** In Asia/Kolkata, including overnight ranges.
27. **How is ETA calculated?** Preparation time plus Haversine travel time at 18 km/hour.
28. **Is ETA real time?** No; it is a deterministic simulation.
29. **Where is the delivery location?** A dataset city centre derived from restaurant coordinates.
30. **How are old order prices preserved?** Order items snapshot name, price and quantity.
31. **How does tracking survive restarts?** Status derives from persisted placement time and ETA.
32. **When can an order be cancelled?** While PLACED or ACCEPTED.
33. **How are prompt injections handled?** Restaurant descriptions are excluded from tool and model output.
34. **What if Gemini is unavailable?** Chat reports the failure; cart and API remain usable.
35. **How many tool calls can a chat turn make?** The loop is bounded to six model rounds.
36. **How are tool calls shown?** A trace records name, status, summary and latency.
37. **Is that trace streamed?** No; it is returned after the turn. SSE remains open work.
38. **What was a development blocker?** Python was not executable and npm registry DNS failed in this sandbox.
39. **What development bug was fixed?** Cart validation was expanded to reject old-city items after a profile city change.
40. **Was an evaluation failure fixed?** No actual AI evaluation has run, so none can be claimed.
41. **How was AI used?** Codex generated code and docs; local tests verified specific paths.
42. **Did the user review the code?** Not yet.
43. **Why SQLite?** It is built into Node 24 and runnable without package downloads here.
44. **Why is SQLite a deployment limit?** Ephemeral hosting can lose the database file.
45. **What is next?** Migrate to the requested Python stack, verify MCP with a real client, run Gemini evaluations, then deploy with durable storage.
