"""The generic local runtime - one provider for every OpenAI-compatible server.

Eleven local runtimes speak one dialect: an OpenAI-compatible
``POST {base}/chat/completions`` and ``GET {base}/models``. LM Studio,
llama.cpp, vLLM, LocalAI, Jan, GPT4All, KoboldCpp, llamafile, MLC LLM,
Ramalama and Docker Model Runner are all of them, and the product needs one
entry to reach all of them.

The port a runtime listens on is not a property of the runtime but of the
machine it runs on: llama.cpp moved its default from 8080 to 9931, Ramalama
takes the next free port in a range, and Docker Model Runner serves under
``/engines``. So the endpoint is read from the environment when the
deployment names one, and otherwise found by probing the ports the runtimes
are known to use.

Ollama has a provider of its own - it pulls models on demand and answers
natively. This one is for the runtimes that only speak the OpenAI dialect.
"""

import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from .base import LocalModelProvider, ModelInfo
from .live import discover_openai_compatible_endpoint, openai_compatible_models

logger = logging.getLogger(__name__)

# The endpoints the local runtimes are known to use, in the order they are
# preferred: the address of the runtime and the path prefix it serves the
# OpenAI-compatible API under.
CANDIDATE_ENDPOINTS: tuple[tuple[str, str], ...] = (
    ("http://localhost:1234", "/v1"),  # LM Studio
    ("http://127.0.0.1:9931", "/v1"),  # llama.cpp (llama-server, current default)
    ("http://localhost:8000", "/v1"),  # vLLM, MLC LLM
    ("http://localhost:8080", "/v1"),  # LocalAI, llamafile, llama.cpp (older default)
    ("http://127.0.0.1:1337", "/v1"),  # Jan
    ("http://localhost:4891", "/v1"),  # GPT4All
    ("http://localhost:5001", "/v1"),  # KoboldCpp
    ("http://localhost:12434", "/engines/v1"),  # Docker Model Runner
    ("http://localhost:8321", "/v1"),  # OGX (ex-llama-stack)
    ("http://localhost:8180", "/v1"),  # Ramalama (the far end of its range)
)

# How long a candidate gets to answer the probe.
DISCOVERY_TIMEOUT_SECONDS = 1.0

# How long a failed probe is remembered before it is tried again. A runtime
# that is started after the deployment must not be missed for ever.
RETRY_AFTER_SECONDS = 30.0

# The key the OpenAI client is handed. A local runtime has no key and does
# not check one; the client insists on having something to put in the
# Authorization header, and this is what it gets.
_PLACEHOLDER_KEY = "local"

# The endpoint that was found, and when the last failed probe happened. The
# two are module state on purpose: the probe is a network round trip and it
# must not happen on every request.
_lock = threading.Lock()
_discovered: Optional[str] = None
_last_failure: Optional[float] = None


def _normalized_base(base_url: str) -> str:
    """The base the OpenAI client is pointed at.

    The OpenAI-compatible API of a local runtime lives under ``/v1``; a base
    that names it already is left alone.
    """
    base = base_url.rstrip("/")
    if base.endswith("/v1") or base.endswith("/v1beta"):
        return base
    return f"{base}/v1"


def _discovered_endpoint() -> Optional[str]:
    """The endpoint of the local runtime on this machine, if one answers.

    A found endpoint is remembered; a failed probe is remembered for half a
    minute, so a runtime that starts after the deployment is picked up
    without the probe running on every request.
    """
    global _discovered, _last_failure

    with _lock:
        if _discovered:
            return _discovered

        now = time.monotonic()
        if _last_failure is not None and now - _last_failure < RETRY_AFTER_SECONDS:
            return None

        found = discover_openai_compatible_endpoint(
            CANDIDATE_ENDPOINTS, timeout=DISCOVERY_TIMEOUT_SECONDS
        )
        if found:
            _discovered = found
            return found

        _last_failure = now
        return None


class LocalProvider(LocalModelProvider):
    """Any local runtime that speaks the OpenAI dialect."""

    @property
    def name(self) -> str:
        return "local"

    @property
    def display_name(self) -> str:
        return "Local runtime (OpenAI-compatible)"

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        if "base_url" not in self.config:
            # A deployment that knows where its runtime listens names it, and
            # the probe is skipped.
            configured = os.getenv("LOCAL_BASE_URL")
            if configured:
                self.config["base_url"] = _normalized_base(configured)

    @property
    def base_url(self) -> Optional[str]:
        """The endpoint of the runtime - the one named, or the one found."""
        configured = self.config.get("base_url")
        if configured:
            return str(configured)
        return _discovered_endpoint()

    def list_models(self) -> List[ModelInfo]:
        """The runtime's own list, which the product asks for - not a claim.

        A local runtime serves whatever the machine holds, and a curated list
        of model ids would be a claim that goes stale the moment the runtime
        changes - the very rot the live list exists to end. So the curated
        catalogue of this provider is empty and the runtime's own answer is
        the catalogue.
        """
        return []

    def create_model(
        self,
        model_id: str,
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        streaming: bool = True,
        request_timeout: Optional[float] = None,
        **kwargs: Any,
    ) -> BaseChatModel:
        """Create a client for the local runtime."""
        base_url = self.base_url
        if not base_url:
            raise RuntimeError(
                "No local runtime was found. Start one (LM Studio, llama.cpp, vLLM, "
                "LocalAI, Jan, GPT4All, KoboldCpp, llamafile, MLC LLM, Ramalama, "
                "Docker Model Runner) or name the endpoint in LOCAL_BASE_URL."
            )

        timeout = request_timeout
        if timeout is None:
            timeout = self.config.get("request_timeout")
        if timeout is None:
            from config.settings import get_settings

            timeout = get_settings().llm_request_timeout_seconds

        llm = ChatOpenAI(
            model=model_id,
            temperature=temperature,
            streaming=streaming,
            api_key=SecretStr(_PLACEHOLDER_KEY),
            base_url=base_url,
            request_timeout=timeout,  # type: ignore[call-arg]
            **kwargs,
        )
        if max_tokens is not None:
            llm.max_tokens = max_tokens
        return llm

    def validate_connection(self) -> tuple[bool, Optional[str]]:
        """Whether a local runtime answers on this machine."""
        base_url = self.base_url
        if not base_url:
            return False, (
                "No local runtime was found. Start one, or name the endpoint in LOCAL_BASE_URL."
            )

        try:
            models = openai_compatible_models(base_url, None, timeout=DISCOVERY_TIMEOUT_SECONDS)
        except Exception as exc:  # noqa: BLE001 - the runtime's answer is the report
            return False, f"The local runtime did not answer: {exc}"

        if not models:
            return False, "The local runtime serves no models"
        return True, None

    def list_available_models(self) -> Optional[List[str]]:
        """The models the local runtime serves right now."""
        base_url = self.base_url
        if not base_url:
            return None
        return openai_compatible_models(base_url, None, timeout=DISCOVERY_TIMEOUT_SECONDS)
