"""A model runtime on this machine may take seconds to answer. The others do not wait.

The server has one loop. A question that is asked in it, and not beside it, keeps
every other request waiting for the answer.
"""

import asyncio
import threading

import pytest

from api import health
from api.routers import settings

pytestmark = pytest.mark.asyncio

LONG = 5


class Runtime:
    """A local runtime that answers when the test lets it."""

    is_local = True
    requires_api_key = False

    def __init__(self, name: str, waits):
        self.name = self.display_name = name
        self.waits = waits

    def list_models(self):
        return []

    def validate_connection(self):
        return self.waits(), None

    def list_available_models(self):
        return [f"{self.name}-model"]


def _installed(monkeypatch, *runtimes: Runtime) -> None:
    by_name = {runtime.name: runtime for runtime in runtimes}
    monkeypatch.setattr(settings.ModelProviderFactory, "list_providers", lambda: list(by_name))
    monkeypatch.setattr(settings.ModelProviderFactory, "get_provider", by_name.get)


@pytest.mark.parametrize("ask", ["the list", "one runtime", "the health check"])
async def test_the_server_works_on_while_a_runtime_thinks(monkeypatch, ask):
    answered = threading.Event()
    _installed(monkeypatch, Runtime("slow", lambda: answered.wait(LONG)))
    monkeypatch.setattr(health, "_local_runtime_available", lambda: answered.wait(LONG))
    question = {
        "the list": settings.list_model_catalog,
        "one runtime": lambda: settings.test_runtime(provider="slow"),
        "the health check": health.check_llm_provider,
    }[ask]

    asking = asyncio.create_task(question())
    await asyncio.sleep(0.05)
    # Another request, served in the same loop. It is what lets the runtime answer.
    answered.set()
    answer = await asking

    if ask == "the list":
        assert (answer[0].runtime_available, answer[0].available_models) == (True, ["slow-model"])
    elif ask == "one runtime":
        assert (answer.runtime_available, answer.available_models) == (True, ["slow-model"])
    else:
        assert "local" in str(answer)


async def test_two_runtimes_are_asked_at_the_same_time(monkeypatch):
    together = threading.Barrier(2)

    def meets_the_other() -> bool:
        together.wait(LONG)
        return True

    _installed(monkeypatch, Runtime("one", meets_the_other), Runtime("two", meets_the_other))

    listed = await settings.list_model_catalog()

    assert [(item.name, item.runtime_available) for item in listed] == [
        ("one", True),
        ("two", True),
    ]
