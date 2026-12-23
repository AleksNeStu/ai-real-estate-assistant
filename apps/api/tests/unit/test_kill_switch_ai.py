"""One environment variable stops every call to a model, and nothing else."""

from unittest.mock import MagicMock

import pytest
from starlette.requests import Request

from api import dependencies
from utils import free_tier
from utils.model_errors import ModelSwitchedOff, switched_off

pytestmark = pytest.mark.asyncio


@pytest.fixture
def request_():
    return Request(
        {"type": "http", "headers": [], "method": "POST", "path": "/", "query_string": b""}
    )


@pytest.mark.parametrize("value", ["true", "1", "yes", "TRUE", "ture"])
async def test_anything_but_a_clear_no_switches_it_off(monkeypatch, value):
    monkeypatch.setenv("KILL_SWITCH_AI", value)
    assert isinstance(switched_off(), ModelSwitchedOff)


@pytest.mark.parametrize("value", ["", "0", "false", "off", " No "])
async def test_a_clear_no_leaves_it_on(monkeypatch, value):
    monkeypatch.setenv("KILL_SWITCH_AI", value)
    assert switched_off() is None


async def test_no_model_is_made_while_it_is_off(monkeypatch, request_):
    """The test double is on in these tests, so only the switch can refuse."""
    monkeypatch.setenv("KILL_SWITCH_AI", "true")

    with pytest.raises(ModelSwitchedOff) as refused:
        await dependencies.get_llm(request=request_)
    with pytest.raises(ModelSwitchedOff):
        await dependencies.get_llm_for_task("chat")

    assert refused.value.status_code == 503
    assert refused.value.headers == {"Retry-After": "300"}
    assert await dependencies.get_optional_llm(request=request_) is None
    assert dependencies.get_optional_llm_with_details(
        proven_email=None, provider_override=None, model_override=None, request=request_
    ) == (None, None, None)


async def test_a_chat_is_refused_before_it_is_counted(monkeypatch, request_):
    monkeypatch.setenv("KILL_SWITCH_AI", "true")
    limiter = MagicMock()
    monkeypatch.setattr(free_tier, "get_free_tier_rate_limiter", lambda: limiter)

    refusal = await free_tier.admit_model_call(request_, open_route=True)

    assert isinstance(refusal, ModelSwitchedOff)
    limiter.check.assert_not_called()


async def test_an_endpoint_with_an_answer_of_its_own_goes_on(monkeypatch, request_):
    monkeypatch.setenv("KILL_SWITCH_AI", "true")

    await free_tier.llm_spend_guard(refuse=False)(request_)
    with pytest.raises(ModelSwitchedOff):
        await free_tier.llm_spend_guard()(request_)
