# Architecture

```mermaid
flowchart LR
  Browser[React browser] -->|JWT REST and SSE| API[FastAPI]
  API --> Commerce[Commerce service]
  API --> Agent[Bounded Gemini agent]
  Agent -->|official MCP client| MCP[Official MCP server /mcp]
  External[External MCP client] --> MCP
  MCP --> Commerce
  Commerce --> DB[(PostgreSQL / Neon)]
  JSON[Supplied JSON] --> Seed[Idempotent seed]
  Seed --> DB
```

FastAPI, Genie, and MCP share one Render process and one origin. `backend/app/main.py` defines REST, SSE, CORS and ASGI lifespan. `backend/app/mcp_server.py` mounts the official SDK Streamable HTTP app at `/mcp`, protects all MCP HTTP requests with bearer authentication, and checks identity again per tool invocation. It uses stateless HTTP to prevent a session from carrying another user's context. The top-level lifespan runs the SDK session manager. Production Host and Origin allowlists come from environment variables.

```mermaid
erDiagram
  USERS ||--|| PROFILES : owns
  USERS ||--|| CARTS : owns
  RESTAURANTS ||--o{ DISHES : offers
  CARTS ||--o{ CART_ITEMS : has
  DISHES ||--o{ CART_ITEMS : references
  USERS ||--o{ CONFIRMATIONS : owns
  USERS ||--o{ ORDERS : places
  ORDERS ||--o{ ORDER_ITEMS : snapshots
  USERS ||--o{ CONVERSATIONS : owns
  CONVERSATIONS ||--|| CONVERSATION_CONSTRAINTS : stores
  CONVERSATIONS ||--o{ MESSAGES : records
```

`backend/app/db.py` defines the schema; Alembic creates it. All user state has a user foreign key or belongs to a user-owned parent. Dataset IDs remain stable. Price, budget and total columns use `NUMERIC(10,2)`. Quantities have a 1–20 database check. Order items snapshot dish ID, name, quantity and price. Indexes support city, restaurant, user orders, user conversations and messages. The source dataset descriptions are stored for fidelity but never included in MCP or search results.

`backend/app/commerce.py` centralizes eligibility, hours, Haversine ETA, cart mutation, preview, approval, placement, tracking and cancellation. A cart contains one restaurant. Updates construct and validate the full proposed item map, then write it in a transaction. Cart/constraint/profile versions bind confirmations. Cart and confirmation rows are locked at placement; order confirmation IDs are unique. PostgreSQL transactions prevent partial writes and duplicate placement.

`backend/app/agent.py` sends tool declarations from official MCP `list_tools` to Gemini and manually dispatches only an allowlist. It excludes `place_order` and `approve_high_value`. A maximum of six provider rounds and four tool calls per round bounds work. Gemini SSE text and sanitized tool progress are forwarded over `/api/chat/stream`; no model reasoning or credentials are sent. Conversations and structured restrictions persist in PostgreSQL. Previous eligible ordered dishes are optional preference hints and never override current restrictions. Provider failures leave Commerce REST and MCP available.

`frontend/src/main.tsx` provides sign-in, sign-up, profile, chat, search, live cart, explicit review/approval, orders and MCP guide. The review button requests a preview. A new Confirm click calls `/api/genie/confirm`, which records approval in backend state and invokes the MCP place tool through the SDK client. For an order over ₹2,000, a separate high value approval must happen first. Orders and ETA are clearly simulated.

PostgreSQL migration, repeatable seed, 19 Python tests, and official MCP client contracts passed in [CI run 12](https://github.com/My-Lab-214/twiggy-genie/actions/runs/52092724985). Free Render and Vercel feature-branch previews are live. A browser flow verified demo sign-in through simulated placement and cancellation; a live Gemini turn used MCP `view_cart`; remote Inspector discovered nine tools and called `view_cart`; and live SSE streamed tool states and text. The [25-intent report](evals/results/20261227T100524Z.md) on commit `99890ba` scored 22 programmatic successes and zero observed constraint violations. Codespaces startup, incognito browser verification, and human recommendation review remain open. The per-process evaluation creation rate limit does not coordinate across multiple workers. See traceability for each requirement.
