"""Official MCP SDK Streamable HTTP server. Identity is verified on every HTTP request."""
import os
from typing import TypedDict
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.transport_security import TransportSecuritySettings
from backend.app import commerce as c
from backend.app.db import session

mcp = MCPServer('twiggy-genie')


class SearchOutput(TypedDict):
    total: int
    items: list[dict]


class MenuOutput(TypedDict):
    restaurant: dict
    dishes: list[dict]


class CartOutput(TypedDict):
    restaurant_id: str | None
    version: int
    items: list[dict]
    total: int
    budget: int
    budget_remaining: int
    eta_minutes: int
    valid: bool
    problems: list[str]
    simulated: bool
    active_allergens: list[str]
    active_diet: str | None


class PreviewOutput(CartOutput):
    confirmation_id: str
    expires_at: str
    high_value: bool
    approval_required: bool


class OrderOutput(TypedDict):
    id: str
    restaurant_id: str
    total: int
    eta_minutes: int
    placed_at: str
    status: str
    remaining_minutes: int
    simulated: bool
    items: list[dict]


class ApprovalOutput(TypedDict):
    confirmation_id: str
    high_value_approved: bool


def identity(ctx: Context):
    headers = ctx.headers or {}
    authorization = next((v for k, v in headers.items() if k.lower() == 'authorization'), None)
    with session() as db:
        return c.token_user(db, authorization).id


def execute(ctx: Context, func, *args, **kwargs):
    uid = identity(ctx)
    with session() as db:
        return func(db, uid, *args, **kwargs)


@mcp.tool()
def search_restaurants(ctx: Context, city: str | None = None, cuisine: str | None = None,
                       query: str | None = None, diet: str | None = None,
                       allergens: list[str] | None = None, max_price: int | None = None,
                       min_rating: float | None = None, spice_min: int | None = None,
                       spice_max: int | None = None, max_eta: int | None = None,
                       open_only: bool = True, jain: bool = False, eggetarian: bool = False,
                       limit: int = 12, offset: int = 0) -> SearchOutput:
    """Find real eligible dishes in the user's city; results are paginated and prices are rupees."""
    q = {k: v for k, v in locals().items() if k != 'ctx' and v is not None}
    return execute(ctx, c.search, q)


@mcp.tool()
def get_menu(restaurant_id: str, ctx: Context) -> MenuOutput:
    """List eligible dishes for a dataset restaurant ID such as R001."""
    return execute(ctx, c.menu, restaurant_id)


@mcp.tool()
def add_to_cart(dish_id: str, ctx: Context, quantity: int = 1, operation: str = 'add',
                active_budget: int | None = None) -> CartOutput:
    """Atomically add, set, remove or replace a dish. Replace clears the old cart only after full validation."""
    data = {'dish_id': dish_id, 'quantity': quantity, 'operation': operation}
    if active_budget is not None:
        data['active_budget'] = active_budget
    return execute(ctx, c.mutate_cart, data)


@mcp.tool()
def view_cart(ctx: Context) -> CartOutput:
    """View authoritative cart total, restrictions and simulated ETA."""
    return execute(ctx, c.cart)


@mcp.tool()
def preview_order(ctx: Context) -> PreviewOutput:
    """Validate the cart and create a five minute, single-use confirmation ID."""
    return execute(ctx, c.preview)


@mcp.tool()
def place_order(confirmation_id: str, ctx: Context) -> OrderOutput:
    """Place a simulated order after the external client obtains fresh human consent."""
    return execute(ctx, c.place, confirmation_id)


@mcp.tool()
def track_order(order_id: str, ctx: Context) -> OrderOutput:
    """Get restart-safe simulated order state."""
    return execute(ctx, c.get_order, order_id)


@mcp.tool()
def cancel_order(order_id: str, ctx: Context) -> OrderOutput:
    """Cancel a simulated order while it is PLACED or ACCEPTED."""
    return execute(ctx, c.cancel, order_id)


@mcp.tool()
def approve_high_value(confirmation_id: str, ctx: Context) -> ApprovalOutput:
    """Record a separate explicit approval when the total exceeds ₹2,000."""
    return execute(ctx, c.approve_high_value, confirmation_id)


class BearerMCP:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['path'].rstrip('/') == '/mcp':
            headers = {k.decode().lower(): v.decode() for k, v in scope.get('headers', [])}
            try:
                with session() as db:
                    c.token_user(db, headers.get('authorization'))
            except c.Problem:
                body = b'{"error":{"code":"UNAUTHORIZED","message":"Valid bearer token required"}}'
                await send({'type': 'http.response.start', 'status': 401,
                            'headers': [(b'content-type', b'application/json'), (b'content-length', str(len(body)).encode())]})
                await send({'type': 'http.response.body', 'body': body})
                return
        await self.app(scope, receive, send)


def mcp_app():
    loopback = ['localhost', 'localhost:*', '127.0.0.1', '127.0.0.1:*']
    hosts = loopback + [x.strip() for x in os.getenv('MCP_ALLOWED_HOSTS', '').split(',') if x.strip()]
    origins = [x.strip() for x in os.getenv('MCP_ALLOWED_ORIGINS', 'http://localhost:5173').split(',') if x.strip()]
    security = TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins)
    return mcp.streamable_http_app(stateless_http=True, json_response=True,
                                   transport_security=security)
