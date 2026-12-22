"""The model of the automated tests.

The suite that starts the whole application needs a model that costs nothing
and answers the same way every time. ``LLM_TEST_DOUBLE=true`` selects this one.

It is for tests only. The reply says what it is, so a deployment that turned it
on by mistake shows that at the first question instead of passing a prepared
text off as an answer.
"""

from __future__ import annotations

import logging
from typing import Any, List, Optional

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

logger = logging.getLogger(__name__)

TEST_DOUBLE_REPLY = (
    "This is the fixed reply of the test double, not an answer from a model. "
    "Unset LLM_TEST_DOUBLE to use a real one."
)


class TestDoubleLLM(BaseChatModel):
    """A chat model that returns one fixed sentence."""

    # Pytest collects classes named Test*; this one is not a test.
    __test__ = False

    @property
    def _llm_type(self) -> str:
        return "test-double"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        message = AIMessage(content=TEST_DOUBLE_REPLY)
        return ChatResult(generations=[ChatGeneration(message=message)])


def get_test_double() -> TestDoubleLLM:
    """The model of the automated tests, with a warning in the log."""
    logger.warning("LLM_TEST_DOUBLE is on: every answer is the fixed test reply")
    return TestDoubleLLM()
