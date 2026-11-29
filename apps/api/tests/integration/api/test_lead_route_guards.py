"""Every route that acts on a lead by id must carry a guard.

The BOLA that was reported was not one missing check - it was four copies of
the same ownership rule, three of which had drifted away. A structural gate
keeps the copies from drifting again: a route whose path carries a lead id
has to name one of the guards, or this test fails.

The guard a route carries is not always the same one:

- ``ensure_lead_access`` - the caller may act on the lead only if the lead's
  primary active assignment names them;
- an administrator gate - the route is closed to everybody else.

Both are refusals on the same question (may this caller touch this lead),
which is why both are accepted here.
"""

import inspect
import re

from api.deps.auth import ensure_lead_access

# A guard the endpoint may carry. The names are matched against the source of
# the endpoint, so a guard that lives in a helper has to be named by the
# endpoint that uses it.
GUARD_MARKERS = (
    "ensure_lead_access",
    "require_admin_access",
)

# An administrator-only route says so in its own words.
ADMIN_ROLE_GUARD = re.compile(r"""role\s+not\s+in\s+\(\s*["']admin["']""")


def _iter_routes(routes):
    """Yield ``(path, dependant)`` for every route, flattening included routers.

    FastAPI >= 0.163 nests the result of ``include_router`` behind an
    ``_IncludedRouter`` wrapper instead of copying the routes onto the app.
    """
    for route in routes:
        contexts = getattr(route, "effective_route_contexts", None)
        if contexts is not None:
            for context in contexts():
                yield context.path, getattr(context, "dependant", None)
            continue

        yield getattr(route, "path", None), getattr(route, "dependant", None)


def _lead_routes() -> list[tuple[str, str]]:
    """``(path, source)`` for every route whose path carries a lead id."""
    from api.main import app

    found = []
    for path, dependant in _iter_routes(app.routes):
        if path is None or dependant is None or "{lead_id}" not in path:
            continue
        endpoint = getattr(dependant, "call", None)
        if endpoint is None:
            continue
        try:
            source = inspect.getsource(endpoint)
        except (OSError, TypeError):  # pragma: no cover - a builtin endpoint
            source = ""
        found.append((path, source))
    return found


class TestEveryLeadRouteCarriesAGuard:
    def test_the_enumeration_finds_the_lead_routes(self):
        """An empty scan would call every route guarded."""
        paths = {path for path, _ in _lead_routes()}

        assert "/api/v1/leads/{lead_id}" in paths
        assert "/api/v1/leads/{lead_id}/status" in paths
        assert "/api/v1/leads/{lead_id}/score" in paths
        assert "/api/v1/leads/{lead_id}/assign" in paths

    def test_no_lead_route_is_un_guarded(self):
        unguarded = [
            path
            for path, source in _lead_routes()
            if not (
                any(marker in source for marker in GUARD_MARKERS) or ADMIN_ROLE_GUARD.search(source)
            )
        ]

        assert not unguarded, f"these routes act on a lead by id without a guard: {unguarded}"

    def test_the_ownership_guard_is_the_one_the_helper_defines(self):
        """The helper is the single definition of the ownership rule."""
        assert inspect.iscoroutinefunction(ensure_lead_access)
