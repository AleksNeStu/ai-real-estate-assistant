"""Tests for leads router endpoints."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api.deps.auth import get_current_active_user, get_current_user_optional
from api.routers import leads
from db.database import get_db as get_db_dep

_test_app = FastAPI()
_test_app.include_router(leads.router)


def _make_user(role="admin", user_id="admin-1"):
    user = MagicMock()
    user.id = user_id
    user.role = role
    user.email = f"{user_id}@test.com"
    return user


def _make_lead(lead_id="lead-1", email="lead@test.com", status="new", score=50):
    lead = MagicMock()
    lead.id = lead_id
    lead.visitor_id = "vis-1"
    lead.user_id = None
    lead.email = email
    lead.phone = "+48123456789"
    lead.name = "Test Lead"
    lead.budget_min = 100000
    lead.budget_max = 500000
    lead.preferred_locations = ["Krakow"]
    lead.status = status
    lead.source = "web"
    lead.current_score = score
    lead.first_seen_at = datetime.now(UTC)
    lead.last_activity_at = datetime.now(UTC)
    lead.created_at = datetime.now(UTC)
    lead.updated_at = datetime.now(UTC)
    lead.consent_given = True
    lead.consent_at = datetime.now(UTC)
    # A MagicMock answers every attribute with another mock: the optional
    # fields LeadResponse reads must be set, or validation fails.
    lead.assigned_agent_id = None
    lead.assigned_agent_name = None
    return lead


@pytest.fixture
def auth_admin():
    async def _admin():
        return _make_user()

    _test_app.dependency_overrides[get_current_active_user] = _admin
    _test_app.dependency_overrides[get_current_user_optional] = _admin
    yield
    _test_app.dependency_overrides.clear()


@pytest.fixture
def auth_user():
    async def _user():
        return _make_user(role="user")

    _test_app.dependency_overrides[get_current_active_user] = _user
    yield
    _test_app.dependency_overrides.clear()


@pytest.fixture
def auth_none():
    async def _none():
        return None

    _test_app.dependency_overrides[get_current_user_optional] = _none
    yield
    _test_app.dependency_overrides.clear()


@pytest.fixture
def mock_db():
    mock_session = AsyncMock()

    async def _get_db():
        yield mock_session

    _test_app.dependency_overrides[get_db_dep] = _get_db
    yield mock_session
    _test_app.dependency_overrides.pop(get_db_dep, None)


class TestTrackInteraction:
    @pytest.mark.asyncio
    async def test_track_success(self, auth_none, mock_db):
        with patch("api.routers.leads.LeadTrackingService") as mock_svc_cls:
            mock_svc = MagicMock()
            mock_svc.track_interaction = AsyncMock()
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post(
                    "/leads/track",
                    json={
                        "visitor_id": "vis-1",
                        "interaction_type": "view",
                        "property_id": "prop-1",
                    },
                )
                assert resp.status_code == 204


class TestCreateVisitor:
    @pytest.mark.asyncio
    async def test_create_visitor_success(self, mock_db):
        with patch("api.routers.leads.LeadTrackingService") as mock_svc_cls:
            lead = _make_lead()
            mock_svc = MagicMock()
            mock_svc.get_or_create_visitor = AsyncMock(return_value=(lead, True))
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post(
                    "/leads/visitor",
                    # "web" is not a lead source the schema accepts.
                    json={
                        "visitor_id": "vis-1",
                        "source": "organic",
                    },
                )
                assert resp.status_code == 201


class TestListLeads:
    @pytest.mark.asyncio
    async def test_list_leads_admin(self, auth_admin, mock_db):
        lead = _make_lead()
        with (
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
            patch("api.routers.leads.LeadScoreRepository") as mock_score_cls,
            patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls,
        ):
            mock_repo = MagicMock()
            mock_repo.get_list = AsyncMock(return_value=[lead])
            mock_repo.count = AsyncMock(return_value=1)
            mock_repo_cls.return_value = mock_repo

            mock_score = MagicMock()
            mock_score.get_latest_for_lead = AsyncMock(return_value=None)
            mock_score_cls.return_value = mock_score

            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads")
                assert resp.status_code == 200
                assert resp.json()["total"] == 1


class TestGetHighValueLeads:
    @pytest.mark.asyncio
    async def test_high_value_leads(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadScoringService") as mock_svc_cls:
            lead_dict = {
                "id": "lead-1",
                "visitor_id": "vis-1",
                "user_id": None,
                "email": "t@t.com",
                "name": "T",
                "phone": "+48123",
                "budget_min": None,
                "budget_max": None,
                "preferred_locations": [],
                "status": "active",
                "source": "web",
                "current_score": 85,
                "first_seen_at": datetime.now(UTC).isoformat(),
                "last_activity_at": datetime.now(UTC).isoformat(),
                "created_at": datetime.now(UTC).isoformat(),
                "updated_at": datetime.now(UTC).isoformat(),
                "consent_given": False,
                "consent_at": None,
                "assigned_agent_id": None,
                "assigned_agent_name": None,
                "latest_score": None,
                "interaction_count": 0,
                "recommendations": [],
            }
            mock_svc = MagicMock()
            mock_svc.get_high_value_leads = AsyncMock(return_value=[lead_dict])
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/high-value")
                assert resp.status_code == 200


class TestExportLeads:
    @pytest.mark.asyncio
    async def test_export_admin(self, auth_admin, mock_db):
        lead = _make_lead()
        with patch("api.routers.leads.LeadRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_list = AsyncMock(return_value=[lead])
            mock_repo_cls.return_value = mock_repo

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/export")
                assert resp.status_code == 200
                assert "text/csv" in resp.headers.get("content-type", "")

    @pytest.mark.asyncio
    async def test_export_non_admin_forbidden(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.get("/leads/export")
            assert resp.status_code == 403


class TestGetLead:
    @pytest.mark.asyncio
    async def test_get_lead_found(self, auth_admin, mock_db):
        lead = _make_lead()
        with (
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
            patch("api.routers.leads.LeadScoreRepository") as mock_score_cls,
            patch("api.routers.leads.LeadInteractionRepository") as mock_int_cls,
            patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls,
        ):
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=lead)
            mock_repo_cls.return_value = mock_repo

            mock_score = MagicMock()
            mock_score.get_latest_for_lead = AsyncMock(return_value=None)
            mock_score.get_history_for_lead = AsyncMock(return_value=[])
            mock_score_cls.return_value = mock_score

            mock_int = MagicMock()
            mock_int.get_by_lead = AsyncMock(return_value=[])
            mock_int_cls.return_value = mock_int

            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/lead-1")
                assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_get_lead_not_found(self, auth_admin, mock_db):
        with (
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
            patch("api.routers.leads.LeadScoreRepository") as mock_score_cls,
            patch("api.routers.leads.LeadInteractionRepository") as mock_int_cls,
            patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls,
        ):
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            for cls in [mock_score_cls, mock_int_cls, mock_assign_cls]:
                cls.return_value = MagicMock()

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/nonexistent")
                assert resp.status_code == 404


class TestUpdateLeadStatus:
    @pytest.mark.asyncio
    async def test_invalid_status(self, auth_admin, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.patch("/leads/lead-1/status?status=invalid_status")
            assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_valid_status(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadTrackingService") as mock_svc_cls:
            mock_svc = MagicMock()
            mock_svc.update_lead_status = AsyncMock(return_value=_make_lead(status="contacted"))
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.patch("/leads/lead-1/status?status=contacted")
                assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_status_lead_not_found(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadTrackingService") as mock_svc_cls:
            mock_svc = MagicMock()
            mock_svc.update_lead_status = AsyncMock(return_value=None)
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.patch("/leads/nonexistent/status?status=contacted")
                assert resp.status_code == 404


class TestUpdateLead:
    @pytest.mark.asyncio
    async def test_update_lead_not_found(self, auth_admin, mock_db):
        with (
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
            patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls,
        ):
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.patch("/leads/nonexistent", json={"name": "New Name"})
                assert resp.status_code == 404


class TestAssignAgent:
    @pytest.mark.asyncio
    async def test_assign_forbidden_role(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.post("/leads/lead-1/assign", json={"agent_id": "agent-1"})
            assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_assign_lead_not_found(self, auth_admin, mock_db):
        with (
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
            patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls,
        ):
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo
            mock_assign_cls.return_value = MagicMock()

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post("/leads/nonexistent/assign", json={"agent_id": "agent-1"})
                assert resp.status_code == 404


class TestBulkAssign:
    @pytest.mark.asyncio
    async def test_bulk_assign_forbidden(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.post(
                "/leads/bulk/assign",
                json={
                    "lead_ids": ["lead-1"],
                    "agent_id": "agent-1",
                },
            )
            assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_bulk_assign_all_fail(self, auth_admin, mock_db):
        with patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls:

            async def _fail(*a, **kw):
                raise Exception("fail")

            mock_assign = MagicMock()
            mock_assign.assign_lead_to_agent = _fail
            mock_assign_cls.return_value = mock_assign

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post(
                    "/leads/bulk/assign",
                    json={
                        "lead_ids": ["lead-1"],
                        "agent_id": "agent-1",
                    },
                )
                assert resp.status_code == 200
                assert resp.json()["failed_count"] == 1

    @pytest.mark.asyncio
    async def test_bulk_assign_multiple_fail(self, auth_admin, mock_db):
        with patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls:

            async def _fail(*a, **kw):
                raise Exception("fail")

            mock_assign = MagicMock()
            mock_assign.assign_lead_to_agent = _fail
            mock_assign_cls.return_value = mock_assign

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post(
                    "/leads/bulk/assign",
                    json={
                        "lead_ids": ["lead-1", "lead-2"],
                        "agent_id": "agent-1",
                    },
                )
                assert resp.status_code == 200
                assert resp.json()["success_count"] == 0


class TestBulkStatusUpdate:
    @pytest.mark.asyncio
    async def test_bulk_status_forbidden(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.post(
                "/leads/bulk/status",
                json={
                    "lead_ids": ["lead-1"],
                    "status": "contacted",
                },
            )
            assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_bulk_status_success(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadTrackingService") as mock_svc_cls:
            mock_svc = MagicMock()
            mock_svc.update_lead_status = AsyncMock(return_value=_make_lead())
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post(
                    "/leads/bulk/status",
                    json={
                        "lead_ids": ["lead-1"],
                        "status": "contacted",
                    },
                )
                assert resp.status_code == 200
                assert resp.json()["success_count"] == 1


class TestRecalculateScores:
    @pytest.mark.asyncio
    async def test_recalculate_forbidden(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.post("/leads/scores/recalculate", json={})
            assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_recalculate_success(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadScoringService") as mock_svc_cls:
            mock_svc = MagicMock()
            mock_svc.recalculate_all_scores = AsyncMock(
                return_value={
                    "recalculated": 5,
                    "failed": 0,
                    "skipped": 0,
                    "errors": [],
                }
            )
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post(
                    "/leads/scores/recalculate",
                    json={
                        "force": True,
                        "lead_ids": ["lead-1"],
                    },
                )
                assert resp.status_code == 200
                assert resp.json()["recalculated_count"] == 5


class TestScoringStatistics:
    @pytest.mark.asyncio
    async def test_statistics_forbidden(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.get("/leads/scores/statistics")
            assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_statistics_success(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadScoringService") as mock_svc_cls:
            mock_svc = MagicMock()
            mock_svc.get_scoring_statistics = AsyncMock(
                return_value={
                    "total_leads": 50,
                    "score_distribution": {"high_80_100": 10, "medium_50_79": 20, "low_0_49": 20},
                    "scores_calculated_today": 5,
                }
            )
            mock_svc_cls.return_value = mock_svc

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/scores/statistics")
                assert resp.status_code == 200
                assert resp.json()["total_leads"] == 50


class TestDeleteLead:
    @pytest.mark.asyncio
    async def test_delete_forbidden(self, auth_user, mock_db):
        transport = ASGITransport(app=_test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            resp = await c.delete("/leads/lead-1")
            assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_delete_not_found(self, auth_admin, mock_db):
        with patch("api.routers.leads.LeadRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.delete("/leads/nonexistent")
                assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_success(self, auth_admin, mock_db):
        lead = _make_lead()
        with patch("api.routers.leads.LeadRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=lead)
            mock_repo.delete = AsyncMock()
            mock_repo_cls.return_value = mock_repo

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.delete("/leads/lead-1")
                assert resp.status_code == 200
                assert "deleted" in resp.json()["message"].lower()


# ---------------------------------------------------------------------------
# Object-level authorization
# ---------------------------------------------------------------------------


def _make_lead_with_agent(lead_id="lead-1", status="new"):
    """A lead mock that satisfies LeadResponse (the agent fields included)."""
    lead = _make_lead(lead_id=lead_id, status=status)
    lead.assigned_agent_id = None
    lead.assigned_agent_name = None
    return lead


def _make_score_breakdown():
    return {
        "latest_score": {
            "total_score": 85,
            "search_activity_score": 80,
            "engagement_score": 90,
            "intent_score": 85,
            "score_factors": {"high_budget": 30},
            "recommendations": ["Follow up immediately"],
        }
    }


@pytest.fixture
def auth_unassigned_user():
    """An authenticated account that owns no lead at all."""

    async def _user():
        return _make_user(role="user", user_id="user-1")

    _test_app.dependency_overrides[get_current_active_user] = _user
    yield
    _test_app.dependency_overrides.pop(get_current_active_user, None)


@pytest.fixture
def auth_assigned_agent():
    """An authenticated agent that owns the lead under test."""

    async def _agent():
        return _make_user(role="agent", user_id="agent-1")

    _test_app.dependency_overrides[get_current_active_user] = _agent
    yield
    _test_app.dependency_overrides.pop(get_current_active_user, None)


class TestLeadObjectLevelAuthorization:
    """A lead may only be read or changed by the agent it is assigned to.

    Reported against PATCH /leads/{id}/status and GET /leads/{id}/score: both
    authenticated the caller and then acted on an arbitrary lead id, so any
    signed-in account could move any lead, read any lead's score breakdown,
    and read the lead's contact details out of the status response.
    """

    @pytest.mark.asyncio
    async def test_status_update_forbidden_for_unassigned_user(self, auth_unassigned_user, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadTrackingService") as mock_tracking_cls,
        ):
            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            mock_tracking = MagicMock()
            mock_tracking.update_lead_status = AsyncMock()
            mock_tracking_cls.return_value = mock_tracking

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.patch(
                    "/leads/lead-1/status",
                    params={"status": "lost", "notes": "unauthorized_change"},
                )
                assert resp.status_code == 403
                assert resp.json()["detail"] == "Not authorized to access this lead"

            # The lead was neither moved nor annotated by a caller who does
            # not own it, and no status_change interaction was written.
            mock_tracking.update_lead_status.assert_not_called()

    @pytest.mark.asyncio
    async def test_status_update_allowed_for_assigned_agent(self, auth_assigned_agent, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadTrackingService") as mock_tracking_cls,
        ):
            mock_assign = MagicMock()
            assignment = MagicMock()
            assignment.agent_id = "agent-1"
            mock_assign.get_primary_for_lead = AsyncMock(return_value=assignment)
            mock_assign_cls.return_value = mock_assign

            mock_tracking = MagicMock()
            mock_tracking.update_lead_status = AsyncMock(
                return_value=_make_lead_with_agent(status="lost")
            )
            mock_tracking_cls.return_value = mock_tracking

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.patch("/leads/lead-1/status", params={"status": "lost"})
                assert resp.status_code == 200
                assert resp.json()["status"] == "lost"

            mock_tracking.update_lead_status.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_status_update_allowed_for_admin(self, auth_admin, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadTrackingService") as mock_tracking_cls,
        ):
            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            mock_tracking = MagicMock()
            mock_tracking.update_lead_status = AsyncMock(
                return_value=_make_lead_with_agent(status="lost")
            )
            mock_tracking_cls.return_value = mock_tracking

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.patch("/leads/lead-1/status", params={"status": "lost"})
                assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_score_forbidden_for_unassigned_user(self, auth_unassigned_user, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadScoringService") as mock_scoring_cls,
        ):
            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            mock_scoring = MagicMock()
            mock_scoring.get_lead_score_breakdown = AsyncMock(return_value=_make_score_breakdown())
            mock_scoring_cls.return_value = mock_scoring

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/lead-1/score")
                assert resp.status_code == 403
                assert resp.json()["detail"] == "Not authorized to access this lead"

            mock_scoring.get_lead_score_breakdown.assert_not_called()

    @pytest.mark.asyncio
    async def test_score_allowed_for_assigned_agent(self, auth_assigned_agent, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadScoringService") as mock_scoring_cls,
        ):
            mock_assign = MagicMock()
            assignment = MagicMock()
            assignment.agent_id = "agent-1"
            mock_assign.get_primary_for_lead = AsyncMock(return_value=assignment)
            mock_assign_cls.return_value = mock_assign

            mock_scoring = MagicMock()
            mock_scoring.get_lead_score_breakdown = AsyncMock(return_value=_make_score_breakdown())
            mock_scoring_cls.return_value = mock_scoring

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/lead-1/score")
                assert resp.status_code == 200
                assert resp.json()["total_score"] == 85

    @pytest.mark.asyncio
    async def test_score_allowed_for_admin(self, auth_admin, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadScoringService") as mock_scoring_cls,
        ):
            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            mock_scoring = MagicMock()
            mock_scoring.get_lead_score_breakdown = AsyncMock(return_value=_make_score_breakdown())
            mock_scoring_cls.return_value = mock_scoring

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/lead-1/score")
                assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_get_lead_forbidden_for_unassigned_user(self, auth_unassigned_user, mock_db):
        with (
            patch("api.deps.auth.AgentAssignmentRepository") as mock_assign_cls,
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
        ):
            mock_assign = MagicMock()
            mock_assign.get_primary_for_lead = AsyncMock(return_value=None)
            mock_assign_cls.return_value = mock_assign

            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=_make_lead_with_agent())
            mock_repo_cls.return_value = mock_repo

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.get("/leads/lead-1")
                assert resp.status_code == 403
                assert resp.json()["detail"] == "Not authorized to access this lead"

    @pytest.mark.asyncio
    async def test_assign_lead_forbidden_for_agent_role(self, auth_assigned_agent, mock_db):
        with (
            patch("api.routers.leads.LeadRepository") as mock_repo_cls,
            patch("api.routers.leads.AgentAssignmentRepository") as mock_assign_cls,
        ):
            mock_repo = MagicMock()
            mock_repo.get_by_id = AsyncMock(return_value=_make_lead_with_agent())
            mock_repo_cls.return_value = mock_repo

            mock_assign = MagicMock()
            mock_assign.assign_lead_to_agent = AsyncMock()
            mock_assign_cls.return_value = mock_assign

            transport = ASGITransport(app=_test_app)
            async with AsyncClient(transport=transport, base_url="http://test") as c:
                resp = await c.post("/leads/lead-1/assign", json={"agent_id": "agent-2"})
                assert resp.status_code == 403
                assert resp.json()["detail"] == "Only admins can assign leads"

            mock_assign.assign_lead_to_agent.assert_not_called()
