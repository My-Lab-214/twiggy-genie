"""Official SDK contract test. HTTP bearer transport is separately guarded in ASGI."""
import asyncio
from mcp import Client
from backend.app import mcp_server
from backend.tests.test_commerce import new_user


def test_official_sdk_tools(monkeypatch):
    user = new_user()
    monkeypatch.setattr(mcp_server, 'identity', lambda ctx: user['user']['id'])
    async def run():
        async with Client(mcp_server.mcp) as client:
            tools = await client.list_tools()
            names = {x.name for x in tools.tools}
            assert {'search_restaurants', 'get_menu', 'add_to_cart', 'view_cart', 'preview_order',
                    'place_order', 'track_order', 'cancel_order'} <= names
            result = await client.call_tool('view_cart', {})
            assert not result.is_error
    asyncio.run(run())
