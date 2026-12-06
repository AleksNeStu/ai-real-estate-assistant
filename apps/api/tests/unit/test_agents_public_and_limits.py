"""Static agent routes win over /{agent_id}; public payloads hide the account;
anonymous forms are limited per address."""

from datetime import datetime

from api.routers import agents, leads


def _paths(router):
    return [(r.path, sorted(r.methods)) for r in router.routes]


def test_static_agent_routes_come_before_the_id_route():
    paths = [p for p, _ in _paths(agents.router)]
    first_id = paths.index("/agents/{agent_id}")
    for static in ("/agents/profile", "/agents/inquiries", "/agents/appointments"):
        assert paths.index(static) < first_id


async def test_public_agent_payload_has_no_account_fields():
    class P:
        id = "a1"
        user_id = "u1"
        user = type("U", (), {"full_name": "Ann", "email": "ann@x.test"})()
        agency_name = license_number = license_state = None
        professional_email = "office@x.test"
        professional_phone = office_address = None
        specialties = service_areas = property_types = languages = []
        average_rating = 0.0
        total_reviews = total_sales = total_rentals = 0
        is_verified = is_active = True
        created_at = updated_at = datetime(2026, 1, 1)

        def __getattr__(self, name):
            return None

    public = await agents._build_agent_response(P(), public=True)
    own = await agents._build_agent_response(P())
    assert public.email is None and public.user_id is None
    assert public.professional_email == "office@x.test"
    assert own.email == "ann@x.test" and own.user_id == "u1"


def test_forms_carry_a_route_limit():
    for router, path in (
        (agents.router, "/agents/{agent_id}/contact"),
        (agents.router, "/agents/{agent_id}/schedule-viewing"),
        (leads.router, "/leads/visitor"),
        (leads.router, "/leads"),
    ):
        route = next(r for r in router.routes if r.path == path and "POST" in r.methods)
        names = [d.call.__name__ for d in route.dependant.dependencies]
        assert "_guard" in names, path


async def test_the_sixth_call_is_refused(monkeypatch):
    import pytest
    from fastapi import HTTPException
    from starlette.requests import Request

    from api.middleware.rate_limit import per_ip_route_limit
    from config.settings import get_settings

    monkeypatch.setattr(get_settings(), "api_rate_limit_enabled", True, raising=False)
    guard = per_ip_route_limit(5, "t")
    req = Request({"type": "http", "headers": [], "client": ("203.0.113.1", 1)})
    for _ in range(5):
        await guard(req)
    with pytest.raises(HTTPException) as err:
        await guard(req)
    assert err.value.status_code == 429
