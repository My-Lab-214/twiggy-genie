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
