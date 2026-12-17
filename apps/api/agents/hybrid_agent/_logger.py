"""
The package logger, resolved at call time.

`agents.hybrid_agent.logger` is a name a test can patch, so the modules
inside the package must not bind it at import time - they read it through
this proxy, which looks the CURRENT value up on the package every time it
is used. A module that held its own reference would keep logging to the
old logger after the patch, and the test would see nothing.
"""

from typing import Any


class PackageLogger:
    """Forwards every attribute to the package's current logger."""

    def __getattr__(self, name: str) -> Any:
        from . import logger as _current

        return getattr(_current, name)


logger = PackageLogger()
