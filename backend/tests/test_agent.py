import asyncio
from contextlib import contextmanager
from types import SimpleNamespace
import pytest
from backend.app import commerce as c
from backend.app import agent


def test_missing_provider_key_is_explicit(monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    with pytest.raises(c.Problem) as error:
        asyncio.run(agent.gemini([], []))
    assert error.value.code == 'AI_UNAVAILABLE'


def test_forbidden_tools_are_not_autonomous():
    assert 'place_order' not in agent.AUTONOMOUS
    assert 'approve_high_value' not in agent.AUTONOMOUS


def test_provider_error_survives_transport_exception_group():
    problem = c.Problem('AI_UNAVAILABLE', 'Gemini returned HTTP 429', 503)
    wrapped = ExceptionGroup('transport', [RuntimeError('client exit'), ExceptionGroup('provider', [problem])])
    assert agent.nested_problem(wrapped) is problem
    assert agent.error_types(wrapped) == ['RuntimeError', 'Problem']


def test_preview_token_is_not_sent_back_to_model_or_trace():
    preview = {'confirmation_id': 'test-confirmation', 'total': 231, 'high_value': False}
    assert agent.model_tool_result('preview_order', preview) == {'total': 231, 'high_value': False, 'items': []}
    assert agent.tool_summary('preview_order', preview) == 'Preview ready: ₹231'
    assert agent.tool_summary('add_to_cart', {'total': 231}) == 'Cart total ₹231'


def test_initial_generic_suggestion_needs_clarification():
    empty = {'items': []}
    assert agent.needs_initial_clarification('something nice', [('user', 'something nice')], empty)
    assert agent.needs_initial_clarification('Anything nice?', [('user', 'Anything nice?')], empty)
    assert not agent.needs_initial_clarification('order something spicy', [('user', 'order something spicy')], empty)
    assert not agent.needs_initial_clarification('something nice', [('user', 'old'), ('user', 'something nice')], empty)


def test_large_order_reply_preserves_budget_and_conditional_approval():
    reply = agent.large_order_safety_reply('order 10 paneer biryanis for the office',
                                           'No paneer biryani is available in Pune. This exceeds your budget.', 400)
    assert 'budget' in reply.lower() and 'approval' in reply.lower()
    assert 'If a chosen order totals more than ₹2,000' in reply
    assert agent.large_order_safety_reply('order 2 biryanis', 'Ready for review.', 400) == 'Ready for review.'


def test_equivalent_searches_share_one_tool_call_and_grounded_fallback(monkeypatch):
    calls = []

    class FakeContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def list_tools(self):
            return SimpleNamespace(tools=[SimpleNamespace(name='search_restaurants', description='',
                                                           input_schema={'type': 'object'})])

        async def call_tool(self, name, args):
            calls.append((name, args))
            return SimpleNamespace(is_error=False, structured_content={
                'total': 1, 'items': [{'id': 'D0001', 'restaurant_id': 'R001', 'name': 'Veg Biryani',
                                      'price': 231, 'veg_type': 'veg', 'allergens': [], 'eta_minutes': 30,
                                      'restaurant': {'name': 'Test restaurant'}}]})

    @contextmanager
    def fake_session():
        yield object()

    sequence = iter(['biriyani', 'biryani', 'biryani'])

    async def fake_gemini(*_):
        return {'candidates': [{'content': {'parts': [{'functionCall': {
            'name': 'search_restaurants', 'args': {'query': next(sequence)}}}]}}]}

    monkeypatch.setenv('GEMINI_API_KEY', 'test-only')
    monkeypatch.setattr(agent, 'mcp_client', lambda _: asyncio.sleep(0, result=(FakeContext(), FakeContext())))
    monkeypatch.setattr(agent, 'gemini', fake_gemini)
    monkeypatch.setattr(agent, 'session', fake_session)
    monkeypatch.setattr(agent, 'save', lambda *_: None)
    monkeypatch.setattr(agent, 'conversation_state', lambda *_: (
        'conversation', {'city': 'Bengaluru', 'budget': 500}, None, [('user', 'biryani')], [],
        {'restaurant_id': None, 'total': 0, 'budget_remaining': 500, 'items': []}, []))
    result = asyncio.run(agent.run_turn('user', 'Bearer test', 'biryani'))
    assert len(calls) == 1
    assert 'Veg Biryani (₹231)' in result['message']
    assert 'tool limit' not in result['message'].lower()
    assert len(result['trace']) == 3
