# Architecture

```mermaid
flowchart LR
  U[Web UI] --> A[HTTP server]
  A --> C[Commerce service]
  A --> G[Gemini agent]
  G --> M[MCP HTTP endpoint]
  E[External MCP client] --> M
  M --> C
  C --> DB[(SQLite)]
  S[Dataset JSON] --> Seed[Idempotent seed]
  Seed --> DB
```

The Node HTTP server serves the frontend and REST routes. `backend/mcp.js` handles JSON-RPC MCP requests and calls the same `backend/commerce.js` functions as REST. `backend/agent.js` sends tool calls through `/mcp` over HTTP. The agent cannot invoke `place_order` or `approve_high_value`; the UI requires a separate review action. The agent uses Gemini's function calling API when a server-side API key is configured. It has not been exercised with a real key in this environment.

```mermaid
erDiagram
  USERS ||--|| PROFILES : has
  USERS ||--|| CARTS : has
  CARTS ||--o{ CART_ITEMS : contains
  RESTAURANTS ||--o{ DISHES : offers
  DISHES ||--o{ CART_ITEMS : selected
  USERS ||--o{ CONFIRMATIONS : owns
  USERS ||--o{ ORDERS : places
  ORDERS ||--o{ ORDER_ITEMS : snapshots
  USERS ||--o{ CONVERSATIONS : has
  CONVERSATIONS ||--o{ MESSAGES : contains
```

`backend/db.js` creates tables with foreign keys and uniqueness checks. `scripts/seed.js` upserts source restaurants and dishes by original ID. Local SQLite is used because the requested Python and package dependencies were unavailable in the sandbox. This is a technical deviation and lacks PostgreSQL migrations and a durable cloud data layer.

Authentication uses an HMAC signed JWT for 24 hours. Passwords use Node's memory hard `scrypt` with random salts; the requested Argon2 library was unavailable. The JWT subject is the only source for user ownership. Evaluation users are synthetic, freshly created, rate limited, and profile locked. Profiles, carts, confirmations, orders, and conversations are keyed by user ID.

Search applies the user's city, diet, allergens, and budget first. Request filters can tighten the result. `veg` allows only veg dishes; `jain` also requires `jain_friendly`; `eggetarian` allows veg and egg; `nonveg` allows all. Allergy input is normalized to the dataset vocabulary. The cart service rechecks constraints, restaurant hours in Asia/Kolkata, and authoritative prices after each mutation. It rejects over budget changes within a SQLite transaction, leaving the previous cart intact. A cart holds one restaurant. ETA is prep time plus travel distance at 18 km/hour from the dataset restaurant coordinates to the simulated city centre.

Preview creates a random UUID, records exact cart version, profile version, total, owner and expiry. `place_order` starts an immediate transaction, revalidates all constraints, consumes the ID, snapshots order items and clears the cart. A uniqueness constraint on `orders.confirmation_id` also prevents duplicate orders. Above ₹2,000 a separate approval flag is bound to that exact confirmation. The web client provides the explicit human action. External MCP clients must do that themselves; a confirmation token alone cannot prove consent.

Order status derives from UTC placement time and saved ETA: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`; `CANCELLED` is terminal. These statuses are simulated. Cancellation is permitted in the first two stages. No background timer is required, so state survives restarts.

Injected restaurant descriptions are kept in the database for fidelity but excluded from search/menu outputs and agent context. Tool input is checked against an allowlist. SQL uses bound parameters. Error responses omit internal exception details. CORS is same origin by default and can be set to a single `FRONTEND_ORIGIN`.

Current limits: direct MCP protocol code lacks official SDK and real-client verification; schema validation and output typing are incomplete; no SSE streaming, live tracking push or preference memory; no reliable natural-language state extraction without a configured model; no production PostgreSQL; no deployed security or load testing. The database file needs a durable volume. See [README](README.md) for setup and status.
