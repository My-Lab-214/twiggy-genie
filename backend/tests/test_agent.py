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
