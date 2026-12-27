"""Real Streamable HTTP contract with the official SDK and bearer authentication."""
import asyncio
import os
import subprocess
import sys
import time
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


def test_http_transport_auth_and_discovery():
    port = 18073
    server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app.main:app',
                               '--host', '127.0.0.1', '--port', str(port)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=os.environ.copy())
    try:
        async def check():
            base = f'http://127.0.0.1:{port}'
            async with httpx2.AsyncClient(timeout=8.0) as http:
                for _ in range(40):
                    if server.poll() is not None:
                        raise AssertionError('ASGI process exited before health check')
                    try:
                        if (await http.get(base + '/api/health')).status_code == 200:
                            break
                    except Exception:
                        pass
                    await asyncio.sleep(.25)
                else:
                    raise AssertionError('ASGI health check timed out')
                assert (await http.post(base + '/mcp', json={})).status_code == 401
                assert (await http.get(base + '/mcp')).status_code == 401
                invalid = await http.post(base + '/api/eval/token', json={
                    'diet': 'veg', 'allergens': [], 'city': 'Bengaluru', 'budget': 500,
                    'user_id': 'another-user'})
                assert invalid.status_code == 422
                token_response = await http.post(base + '/api/eval/token', json={
                    'diet': 'veg', 'allergens': [], 'city': 'Bengaluru', 'budget': 500})
                assert token_response.status_code == 200
                token = token_response.json()['token']
                chat = await http.post(base + '/api/chat', headers={'Authorization': 'Bearer ' + token},
                                       json={'message': 'Show me my cart'})
                assert chat.status_code == 200
                assert 'GEMINI_API_KEY' in chat.json()['message']
            async with httpx2.AsyncClient(headers={'Authorization': 'Bearer ' + token},
                                         timeout=httpx2.Timeout(15.0, read=30.0)) as http_client:
                transport = streamable_http_client(base + '/mcp', http_client=http_client)
                async with Client(transport) as client:
                    tools = await client.list_tools()
                    assert len(tools.tools) >= 8
                    cart = await client.call_tool('view_cart', {})
                    assert not cart.is_error
        asyncio.run(check())
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
