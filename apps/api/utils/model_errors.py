"""Why there is no answer from a model - in words the reader can act on.

A deployment that cannot reach a model says so. It never sends a prepared text
in the model's place: a reader cannot tell one from an answer.

Each reason has a ``code``. The interface translates the code; ``message`` is
the English sentence for a caller that reads the API directly. The text of the
provider - the account, the quota, a part of the key - never travels: it stays
in the log.
"""

from __future__ import annotations

import os
from typing import Any, Optional

from fastapi import HTTPException


class NoModelAnswer(HTTPException):
    """The request cannot be answered by a model, and this is why.

    It is an HTTPException, so an endpoint has nothing to translate: the reason
    leaves as ``{"detail": {"code", "message", "retry_after"}}``.
    """

    code = "model_unavailable"
    http_status = 503
    default_message = "The AI provider does not answer right now. Please try again in a moment."

    def __init__(self, message: Optional[str] = None, *, retry_after: Optional[int] = None) -> None:
        self.message = message or self.default_message
        self.retry_after = retry_after
        body: dict[str, Any] = {"code": self.code, "message": self.message}
        if retry_after is not None:
            body["retry_after"] = retry_after
        super().__init__(
            status_code=self.http_status,
            detail=body,
            headers={"Retry-After": str(retry_after)} if retry_after is not None else None,
        )

    def __str__(self) -> str:
        return self.message


class ModelSwitchedOff(NoModelAnswer):
    """Whoever runs this deployment has turned the assistant off for now."""

    def __init__(self) -> None:
        super().__init__(
            "The assistant is switched off for now. Search and the calculators work as usual.",
            retry_after=300,
        )


def switched_off() -> Optional[ModelSwitchedOff]:
    """`KILL_SWITCH_AI=true` stops every call to a model, one with an own key too.

    For the hour when a provider answers nonsense or a bill runs away: restart
    the service with it, nothing has to be built. Any value but a clear "no"
    counts, because a typo at that hour must not leave the assistant running.
    """
    if os.getenv("KILL_SWITCH_AI", "").strip().lower() not in {"", "0", "false", "no", "off"}:
        return ModelSwitchedOff()
    return None


class ModelNotConfigured(NoModelAnswer):
    """No provider key and no local model: the assistant has nothing to speak with."""

    code = "model_not_configured"
    default_message = (
        "This installation has no AI model yet. Search and the calculators work without one. "
        "Add the key of a provider to the environment, run Ollama, or send your own key "
        "with the request."
    )


class ModelBudgetSpent(NoModelAnswer):
    """The answers this deployment pays for are used up for now."""

    code = "model_budget_spent"
    http_status = 429
    default_message = (
        "The free answers of this deployment are used up for now. Search and the calculators "
        "keep working, and your own provider key has no such limit."
    )


class VisitorLimitReached(NoModelAnswer):
    """This visitor asked as much as one visitor may."""

    code = "visitor_limit"
    http_status = 429
    default_message = (
        "You have reached the number of free questions for one visitor. "
        "Sign in or use your own provider key to go on."
    )


class OwnKeyInvalid(NoModelAnswer):
    """The key a visitor sent cannot be used as it is."""

    code = "own_key_invalid"
    http_status = 422
    default_message = "The provider or the key sent with the request is not usable."


class OwnKeyRefused(NoModelAnswer):
    """The provider turned the visitor's own key away."""

    code = "own_key_refused"
    http_status = 422
    default_message = "The provider refused this key. Check that it is active and complete."


class OwnKeyLimit(NoModelAnswer):
    """The visitor's own account has no room for the request."""

    code = "own_key_limit"
    http_status = 429
    default_message = "Your account with the provider has no requests or credit left."


_BY_CODE: dict[str, type[NoModelAnswer]] = {
    cls.code: cls
    for cls in (
        NoModelAnswer,
        ModelNotConfigured,
        ModelBudgetSpent,
        VisitorLimitReached,
        OwnKeyInvalid,
        OwnKeyRefused,
        OwnKeyLimit,
    )
}


def by_code(code: Optional[str]) -> NoModelAnswer:
    """The reason a code stands for; an unknown one is a provider that is silent."""
    return _BY_CODE.get(code or "", NoModelAnswer)()
