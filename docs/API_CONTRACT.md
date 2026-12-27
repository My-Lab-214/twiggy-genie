# REST, SSE and MCP contracts

All `/api` routes return JSON. Errors use `{"error":{"code":"...","message":"..."}}` with a meaningful HTTP status. Except health, register, login and eval token, every route requires `Authorization: Bearer <JWT>`. User IDs in bodies and tool arguments are ignored; identity comes only from the verified token. Prices and budgets in public requests and responses are whole rupees from the source dataset. The database stores money in fixed precision `NUMERIC(10,2)`.

| Method | Route | Input | Result |
| --- | --- | --- | --- |
| GET | `/api/health` | — | status and seeded counts |
| POST | `/api/auth/register` | name, email, password, address, city, diet, allergens, budget | JWT and user |
| POST | `/api/auth/login` | email, password | JWT and user |
| POST | `/api/eval/token` | exactly diet, allergens, city, budget | fresh isolated JWT |
| GET/PATCH | `/api/profile` | PATCH allows name, address, city, diet, allergens, budget | profile |
| GET | `/api/restaurants/search` | query, city, cuisine, diet, allergens, max_price, min_rating, spice_min, spice_max, max_eta, open_only, jain, eggetarian, limit, offset | paginated eligible dishes and total |
| GET | `/api/restaurants/{restaurant_id}/menu` | dataset ID, e.g. R001 | eligible menu |
| GET/POST | `/api/cart` | POST dish_id, quantity, operation, optional active_budget | current cart |
| POST | `/api/orders/preview` | empty body | authoritative cart, confirmation_id, expiry, high_value |
| POST | `/api/orders/high-value-approval` | confirmation_id | separate approval for totals above ₹2,000 |
| POST | `/api/genie/confirm` | confirmation_id | records fresh Genie approval then places via official MCP client |
| GET/POST | `/api/orders` | POST confirmation_id | orders / placed order |
| GET | `/api/orders/{order_id}` | — | simulated status |
| POST | `/api/orders/{order_id}/cancel` | empty body | cancelled order if PLACED or ACCEPTED |
| GET/POST | `/api/conversations` | POST optional title | list / new conversation |
| GET | `/api/conversations/{conversation_id}` | — | messages and trace |
| POST | `/api/chat` | message, optional conversation_id | final message and trace |
| POST | `/api/chat/stream` | same | SSE `tool`, `text`, `heartbeat`, `done` events |

`POST /api/cart` uses `operation=add` to increment, `set` to set a positive quantity, `remove` to remove, and `replace` to atomically replace the cart with one dish. Quantity is 1–20. Failed changes leave the previous cart unchanged. A cart has one restaurant. Active conversation restrictions can tighten the default profile but a model cannot raise the profile budget. A default budget change requires authenticated PATCH `/api/profile`.

Search applies the authenticated city's profile restriction even if a request supplies another city. `min_rating` applies to both dish and restaurant ratings. The default `open_only=true` filters closed restaurants. `max_eta` means simulated minutes, and all delivery times are simulated. Diet/allergen filters tighten the profile. `allergens` on REST search is a comma separated list. The API normalizes `peanuts`, `nuts`, `tree_nuts`, `eggs`, and `milk` to the dataset's identifiers. Unknown allergy input is rejected; a dish with unknown allergy information is excluded when an allergy is relevant.

The official MCP Python SDK exposes Streamable HTTP at exactly `/mcp`. Include the bearer header on initialization, discovery and every invocation. The eight mandatory tools are:

| Tool | Input | Output |
| --- | --- | --- |
| `search_restaurants` | optional search filters, limit/offset | compact matching dish list and total |
| `get_menu` | restaurant_id | restaurant and eligible dishes |
| `add_to_cart` | dish_id, quantity, operation, active_budget | cart |
| `view_cart` | none | cart |
| `preview_order` | none | cart, confirmation_id, expiry |
| `place_order` | confirmation_id | simulated order |
| `track_order` | order_id | simulated status |
| `cancel_order` | order_id | cancelled order |

The extra `approve_high_value` tool accepts `confirmation_id` and is required above ₹2,000. External MCP clients must obtain a fresh affirmative human action after showing the preview before calling `place_order`. A confirmation ID is an expiring single use capability, not evidence of consent. Genie cannot select `place_order` or `approve_high_value` in its autonomous tool loop. The UI sends a fresh Confirm action to `/api/genie/confirm`; high value approval uses a separate action.

SSE frames have `event: tool` with name, status, sanitized arguments, summary and latency; `event: text` with actual assistant text; and `event: done` with the final response. A heartbeat prevents idle disconnection. The browser uses bearer compatible `fetch` streaming.

The Orders page refreshes from persisted order state every 10 seconds and on navigation, so reconnecting or reloading does not reset simulated status.
