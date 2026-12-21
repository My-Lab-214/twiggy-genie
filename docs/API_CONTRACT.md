# API contract

All `/api` endpoints return JSON. Errors use `{ "error": { "code": "...", "message": "..." } }`. Except health, auth, and eval token, send `Authorization: Bearer <token>`.

| Method | Path | Body or query | Result |
| --- | --- | --- | --- |
| GET | `/api/health` | — | dataset counts |
| POST | `/api/auth/register` | name, email, password, city, address, diet, allergens, budget | JWT and user |
| POST | `/api/auth/login` | email, password | JWT and user |
| POST | `/api/eval/token` | diet, allergens, city, budget | fresh synthetic user JWT |
| GET/PATCH | `/api/profile` | editable profile fields | profile |
| GET | `/api/restaurants/search` | query, cuisine, max_price, min_rating, spice_min, spice_max, max_eta, limit, offset | eligible dishes |
| GET | `/api/restaurants/{id}/menu` | — | eligible menu |
| GET/POST | `/api/cart` | dish_id, quantity, operation (`add`, `set`, `remove`, `replace`), optional active_budget | current cart |
| POST | `/api/orders/preview` | `{}` | cart, total, ETA, confirmation_id, expiry |
| POST | `/api/orders/high-value-approval` | confirmation_id | approval record |
| GET/POST | `/api/orders` | POST confirmation_id | order list / placed order |
| GET | `/api/orders/{id}` | — | simulated status |
| POST | `/api/orders/{id}/cancel` | `{}` | cancelled order |
| GET/POST | `/api/conversations` | optional title | list / new conversation |
| GET | `/api/conversations/{id}` | — | messages |
| POST | `/api/chat` | message, optional conversation_id | message and tool trace |

`/mcp` accepts authenticated Streamable HTTP style JSON-RPC over POST. The protocol supports `initialize`, `notifications/initialized`, `ping`, `tools/list`, and `tools/call`. This implementation is handwritten because the official SDK could not be installed; SDK client compatibility has not been verified. Tool arguments and outputs:

| Tool | Input | Output |
| --- | --- | --- |
| search_restaurants | optional search filters above | total and dish items |
| get_menu | restaurant_id | restaurant and eligible dishes |
| add_to_cart | dish_id, quantity, operation, active_budget | cart |
| view_cart | `{}` | cart |
| preview_order | `{}` | preview and confirmation_id |
| place_order | confirmation_id | order |
| track_order | order_id | order |
| cancel_order | order_id | order |
| approve_high_value | confirmation_id | approval state |

External clients must obtain human approval before calling `place_order`; a confirmation ID alone is not proof of consent. A normal confirmation expires after five minutes and is single use. Orders above ₹2,000 also require `approve_high_value` after preview.
