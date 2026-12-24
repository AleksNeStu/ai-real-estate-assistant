"""
The attributes the mixins of the agent performance service share.

The service was one class; it is a set of mixins now, and the coaching and
the trends halves call the entry points the service itself sets. These
declarations say so, so the type checker sees the whole.

The state is declared as annotations only: a class body that carries no
assignment creates no runtime attribute, so the service behaves exactly as
it did. The entry points are method stubs instead, because they are called:
the class that owns them overrides them with the real ones.
"""

from datetime import datetime
from typing import Any, Optional, Sequence

from .models import AgentMetrics


class AgentPerformanceBase:
    """The state every mixin of the service reads."""

    async def get_agent_metrics(
        self,
        agent_id: str,
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None,
    ) -> AgentMetrics:
        """The entry point the service class implements; the coaching half calls it."""
        raise NotImplementedError

    async def _get_all_agents_stats(
        self,
        period_start: datetime,
        period_end: datetime,
        agent_ids: Optional[Sequence[str]] = None,
        beside: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """The team-wide statistics the trends half reads."""
        raise NotImplementedError
