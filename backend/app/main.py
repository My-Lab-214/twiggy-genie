"""FastAPI entry point; one process hosts REST, Genie and official MCP."""
import json
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, select
from backend.app import commerce as c
from backend.app.db import Conversation, Dish, Message, Restaurant, User, session, utcnow
from backend.app.mcp_server import BearerMCP, mcp, mcp_app


class EvalInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    diet: str
    allergens: list[str]
    city: str
    budget: int = Field(ge=1, le=100000)


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = None


@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title='Twiggy Genie Commerce', lifespan=lifespan)
origins = [x.strip() for x in os.getenv('FRONTEND_ORIGIN', 'http://localhost:5173').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=['GET', 'POST', 'PATCH', 'DELETE', 'OPTIONS'],
                   allow_headers=['Authorization', 'Content-Type', 'Mcp-Protocol-Version', 'Mcp-Session-Id', 'Last-Event-ID'],
                   expose_headers=['Mcp-Session-Id'])
eval_hits = defaultdict(deque)


@app.exception_handler(c.Problem)
async def problem_handler(request, exc):
    return JSONResponse({'error': {'code': exc.code, 'message': exc.message}}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    return JSONResponse({'error': {'code': 'INVALID_INPUT', 'message': 'Request validation failed'}}, status_code=422)


@app.exception_handler(Exception)
async def internal_handler(request, exc):
    return JSONResponse({'error': {'code': 'INTERNAL_ERROR', 'message': 'Internal server error'}}, status_code=500)


def identity(authorization: str | None = Header(default=None)):
    with session() as db:
        return c.token_user(db, authorization).id


@app.get('/api/health')
def health():
    with session() as db:
        return {'status': 'ok', 'dataset': {'restaurants': db.scalar(select(func.count()).select_from(Restaurant)),
                                           'dishes': db.scalar(select(func.count()).select_from(Dish))}}


@app.post('/api/auth/register')
def register(body: dict):
    with session() as db:
        return c.create_user(db, body)


@app.post('/api/auth/login')
def login(body: dict):
    with session() as db:
        return c.login(db, body.get('email'), body.get('password'))


@app.post('/api/eval/token')
def eval_token(body: EvalInput, request: Request):
    # Shared proxy IP is deliberately not used for identity, only coarse abuse control.
    ip = request.client.host if request.client else 'unknown'
    hits, now = eval_hits[ip], time.monotonic()
    while hits and hits[0] < now - 60:
        hits.popleft()
    c.demand(len(hits) < 30, 'RATE_LIMIT', 'Try again in a minute', 429)
    hits.append(now)
    with session() as db:
        return {'token': c.create_user(db, body.model_dump(), synthetic=True)['token']}


@app.get('/api/profile')
def profile(uid: str = Depends(identity)):
    with session() as db:
        return {'user': c.user_public(db.get(User, uid)), 'profile': c.public_profile(c.get_profile(db, uid))}


@app.patch('/api/profile')
def profile_update(body: dict, uid: str = Depends(identity)):
    with session() as db:
        return c.update_profile(db, uid, body)


@app.get('/api/restaurants/search')
def restaurant_search(request: Request, uid: str = Depends(identity)):
    q = dict(request.query_params)
    for key in ('max_price', 'max_eta', 'limit', 'offset', 'spice_min', 'spice_max'):
        if key in q:
            try:
                q[key] = int(q[key])
            except ValueError:
                raise c.Problem('INVALID_INPUT', f'{key} must be an integer')
    for key in ('jain', 'eggetarian', 'open_only'):
        if key in q:
            c.demand(q[key].lower() in ('true', 'false'), 'INVALID_INPUT', f'{key} must be boolean')
            q[key] = q[key].lower() == 'true'
    if 'allergens' in q:
        q['allergens'] = [x.strip() for x in q['allergens'].split(',') if x.strip()]
    with session() as db:
        return c.search(db, uid, q)


@app.get('/api/restaurants/{restaurant_id}/menu')
def get_menu(restaurant_id: str, uid: str = Depends(identity)):
    with session() as db:
        return c.menu(db, uid, restaurant_id)


@app.get('/api/cart')
def get_cart(uid: str = Depends(identity)):
    with session() as db:
        return c.cart(db, uid)


@app.post('/api/cart')
def change_cart(body: dict, uid: str = Depends(identity)):
    with session() as db:
        return c.mutate_cart(db, uid, body)


@app.post('/api/orders/preview')
def order_preview(uid: str = Depends(identity)):
    with session() as db:
        return c.preview(db, uid)


@app.post('/api/orders/high-value-approval')
def high_value(body: dict, uid: str = Depends(identity)):
    with session() as db:
        return c.approve_high_value(db, uid, body.get('confirmation_id'))


@app.post('/api/orders')
def order_place(body: dict, uid: str = Depends(identity)):
    with session() as db:
        return c.place(db, uid, body.get('confirmation_id'))


@app.get('/api/orders')
def order_list(uid: str = Depends(identity)):
    with session() as db:
        return c.orders(db, uid)


@app.get('/api/orders/{order_id}')
def order_get(order_id: str, uid: str = Depends(identity)):
    with session() as db:
        return c.get_order(db, uid, order_id)


@app.post('/api/orders/{order_id}/cancel')
def order_cancel(order_id: str, uid: str = Depends(identity)):
    with session() as db:
        return c.cancel(db, uid, order_id)


@app.get('/api/conversations')
def conversations(uid: str = Depends(identity)):
    with session() as db:
        rows = db.scalars(select(Conversation).where(Conversation.user_id == uid).order_by(Conversation.created_at.desc())).all()
        return [{'id': x.id, 'title': x.title, 'created_at': x.created_at.isoformat()} for x in rows]


@app.post('/api/conversations')
def conversation_new(body: dict, uid: str = Depends(identity)):
    import uuid
    with session() as db:
        x = Conversation(id=str(uuid.uuid4()), user_id=uid, title=str(body.get('title', 'New chat'))[:80])
        db.add(x)
        return {'id': x.id}


@app.get('/api/conversations/{conversation_id}')
def conversation_get(conversation_id: str, uid: str = Depends(identity)):
    with session() as db:
        x = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == uid))
        c.demand(x is not None, 'NOT_FOUND', 'Conversation not found', 404)
        messages = db.scalars(select(Message).where(Message.conversation_id == x.id).order_by(Message.created_at, Message.id)).all()
        return {'id': x.id, 'title': x.title, 'created_at': x.created_at.isoformat(),
                'messages': [{'id': m.id, 'role': m.role, 'content': m.content, 'trace': m.trace,
                              'created_at': m.created_at.isoformat()} for m in messages]}


@app.post('/api/chat')
async def chat(body: ChatInput, uid: str = Depends(identity), authorization: str | None = Header(default=None)):
    from backend.app.agent import chat_turn
    return await chat_turn(uid, authorization, body.message, body.conversation_id)


@app.post('/api/chat/stream')
async def chat_stream(body: ChatInput, uid: str = Depends(identity), authorization: str | None = Header(default=None)):
    from backend.app.agent import stream_turn
    async def events():
        async for event in stream_turn(uid, authorization, body.message, body.conversation_id):
            yield f"event: {event['type']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
    return StreamingResponse(events(), media_type='text/event-stream', headers={'Cache-Control': 'no-cache'})


@app.post('/api/genie/confirm')
async def genie_confirm(body: dict, uid: str = Depends(identity), authorization: str | None = Header(default=None)):
    from backend.app.agent import mcp_call
    cid = body.get('confirmation_id')
    with session() as db:
        c.approve_genie(db, uid, cid)
    # Consent is recorded by backend code, then the final action uses the official MCP client.
    return await mcp_call(authorization, 'place_order', {'confirmation_id': cid})


app.mount('/', BearerMCP(mcp_app()))
