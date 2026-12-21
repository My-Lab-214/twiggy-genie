# Requirement traceability

Status reflects local evidence on 2026-12-21. “Implemented” means source plus local tests; no live status has been verified.

| Requirement | Implementation | Test / evidence | Status | Live |
| --- | --- | --- | --- | --- |
| Official dataset import | `scripts/seed.js:seed` | `dataset seeding is idempotent` | Implemented | No |
| Auth, profiles, eval token | `backend/security.js`, `backend/commerce.js:createUser`, `backend/server.js:route` | `fresh evaluation users and JWT isolation` | Partial: scrypt instead of Argon2 | No |
| Per-user isolation | `backend/commerce.js`, `backend/mcp.js:handleMcp` | JWT and confirmation ownership tests | Implemented locally | No |
| Search filters | `backend/commerce.js:search` | search, Jain, eggetarian tests | Partial: no dedicated restaurant list endpoint | No |
| Hours, ETA, cart | `backend/commerce.js:isOpen,eta,mutateCart` | closed restaurant, rollback tests | Implemented locally | No |
| Confirmation and high value | `backend/commerce.js:preview,approveHighValue,place` | confirmation and high value tests | Implemented locally | No |
| Order lifecycle | `backend/commerce.js:order,cancel` | direct smoke flow | Partial: cancellation and time transitions need more tests | No |
| Eight MCP tools | `backend/mcp.js` | handler test and local HTTP discovery | Partial: direct protocol, no official SDK or external client test | Local only |
| Genie agent | `backend/agent.js:chat` | syntax check only | Partial: configured Gemini key and live calls needed | No |
| Explicit web approval | `frontend/app.js:cartView,bindCart` | browser demo order flow | Implemented locally | Local only |
| Prompt injection | `backend/commerce.js:search,menu` | injected description exclusion test | Implemented locally | No |
| SSE, tool trace | `backend/agent.js`, `frontend/app.js` | trace returned in JSON | Partial: no SSE | No |
| Preference memory | — | — | Not implemented | No |
| Live order tracking | `backend/commerce.js:order`, orders page | — | Partial: polling/push absent | No |
| 25 real AI evaluations | `evals/run.js` | not run: no key/socket access | Blocked | No |
| Python/FastAPI/PostgreSQL/Alembic | — | — | Not implemented | No |
| React/Vite/Tailwind | — | — | Not implemented; native JS/CSS UI | No |
| Deployment | — | — | Not deployed; persistent database needed | No |
| Documentation | `README.md`, `ARCHITECTURE.md`, `docs/*` | file review | Draft | No |

The unimplemented items are material. Do not use this matrix as a claim that the competition V1 is complete.
