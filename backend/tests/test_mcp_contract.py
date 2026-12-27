"""Official SDK contract test. HTTP bearer transport is separately guarded in ASGI."""
import asyncio
import json
from datetime import datetime, timezone
from mcp import Client
from backend.app import mcp_server
from backend.app import agent
from backend.app import commerce as c
from backend.tests.test_commerce import new_user


def test_official_sdk_tools(monkeypatch):
    user = new_user()
    monkeypatch.setattr(mcp_server, 'identity', lambda ctx: user['user']['id'])
    actual = c.is_open
    fixed = datetime(2026, 12, 25, 6, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(c, 'is_open', lambda restaurant, at=None: actual(restaurant, at or fixed))
    async def run():
        async with Client(mcp_server.mcp) as client:
            tools = await client.list_tools()
            names = {x.name for x in tools.tools}
            declarations = agent.tool_declarations(tools)
            assert {item['name'] for item in declarations} == names & agent.AUTONOMOUS
            assert {'search_restaurants', 'get_menu', 'add_to_cart', 'view_cart', 'preview_order',
                    'place_order', 'track_order', 'cancel_order'} <= names
            async def call(name, args):
                result = await client.call_tool(name, args)
                assert not result.is_error
                return result.structured_content or json.loads(result.content[0].text)
            found = await call('search_restaurants', {'limit': 1})
            dish = found['items'][0]
            menu = await call('get_menu', {'restaurant_id': dish['restaurant']['id']})
            assert menu['dishes']
            await call('add_to_cart', {'dish_id': dish['id']})
            assert (await call('view_cart', {}))['items']
            preview = await call('preview_order', {})
            order = await call('place_order', {'confirmation_id': preview['confirmation_id']})
            assert (await call('track_order', {'order_id': order['id']}))['id'] == order['id']
            assert (await call('cancel_order', {'order_id': order['id']}))['status'] == 'CANCELLED'
    asyncio.run(run())
