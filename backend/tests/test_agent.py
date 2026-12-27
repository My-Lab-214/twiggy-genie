import asyncio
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
    assert agent.model_tool_result('preview_order', preview) == {'total': 231, 'high_value': False}
    assert agent.tool_summary('preview_order', preview) == 'Preview ready: ₹231'
    assert agent.tool_summary('add_to_cart', {'total': 231}) == 'Cart total ₹231'
