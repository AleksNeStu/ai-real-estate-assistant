"""
The attributes the mixins of the agent performance service share.

The service was one class; it is a set of mixins now, and the coaching and
the trends halves call the entry points the service itself sets. These
declarations say so, so the type checker sees the whole.

Nothing here carries a value: a class body of annotations creates no runtime
attribute, so the service behaves exactly as it did.
"""

from typing import Any, Awaitable, Callable, Dict, List

from .models import AgentMetrics


class AgentPerformanceBase:
    """The state every mixin of the service reads."""

    # The entry point the service class implements; the coaching half calls it.
    get_agent_metrics: Callable[..., Awaitable[AgentMetrics]]

    # The team-wide statistics the trends half reads.
    _get_all_agents_stats: Callable[..., Awaitable[List[Dict[str, Any]]]]
