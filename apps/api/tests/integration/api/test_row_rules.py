"""The database itself keeps workspaces apart: a query that forgets to ask whose a row is finds nothing else.

Needs a PostgreSQL server the test may create databases on (`TEST_POSTGRES_URL`).
"""

from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from db.analytics_repos import AuditLogRepository
from db.models import (
    Agency,
    AgencyMember,
    AgentAssignment,
    AgentInquiry,
    AgentProfile,
    AgentProperty,
    AuditLogEntry,
    Client,
    Lead,
    Shortlist,
    ShortlistItem,
    User,
)
from db.row_rules import RULES, act_for, as_the_system, install

from .whole_site import SERVER, open_database

pytestmark = pytest.mark.skipif(not SERVER, reason="row level security is PostgreSQL's")

# anna and ben are one agency, zoe is another, olaf works alone.
PEOPLE = ("anna", "ben", "zoe", "olaf")


async def _settle(sessions) -> None:
    async with sessions() as session:
        session.add_all(
            User(id=name, email=f"{name}@example.com", role="agent", is_active=True)
            for name in PEOPLE
        )
        await session.commit()
        session.add_all([Agency(id="ours", name="Ours"), Agency(id="theirs", name="Theirs")])
        await session.commit()
        session.add_all(
            AgencyMember(agency_id=agency, user_id=name, role="agent")
            for name, agency in (("anna", "ours"), ("ben", "ours"), ("zoe", "theirs"))
        )
        session.add_all(
            Client(
                id=f"client-{name}", user_id=name, name=name, next_step="Call", next_on=date.today()
            )
            for name in PEOPLE
        )
        session.add_all(
            AgentProperty(
                id=f"flat-{name}",
                user_id=name,
                city="Gdynia",
                property_type="apartment",
                listing_type="sale",
            )
            for name in PEOPLE
        )
        await session.commit()


async def _seen(session, model) -> set[str]:
    return set(await session.scalars(select(model.user_id)))


async def test_a_forgetful_query_finds_only_what_is_one_s_own(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            await act_for(session, "anna")
            assert await _seen(session, Client) == {"anna"}
            # Listings are what colleagues show each other.
            assert await _seen(session, AgentProperty) == {"anna", "ben"}
            # And again after a commit, on whatever connection the pool gives.
            await session.commit()
            assert await _seen(session, Client) == {"anna"}
        async with sessions() as session:
            # Nobody was named: the jobs and the holder of a link work as before.
            assert await _seen(session, Client) == set(PEOPLE)


async def test_nothing_of_somebody_else_is_written(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            await act_for(session, "zoe")
            changed = await session.execute(
                text("UPDATE clients SET name = 'mine' WHERE user_id = 'anna'")
            )
            assert changed.rowcount == 0
            session.add(Client(id="planted", user_id="anna", name="x"))
            with pytest.raises(DBAPIError, match="row-level security"):
                await session.flush()


async def test_the_role_is_nobody_s_after_the_transaction(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            await act_for(session, "anna")
            await session.commit()
        async with sessions() as session:
            assert await session.scalar(text("SELECT current_user = session_user"))


async def test_every_protected_table_has_its_rule_in_the_database(tmp_path):
    async with open_database(tmp_path) as sessions:
        async with sessions() as session:
            protected = set(
                await session.scalars(
                    text("SELECT tablename FROM pg_policies WHERE policyname = 'keep_apart'")
                )
            )
        assert protected == set(RULES)


async def test_a_listing_on_one_s_own_list_is_read_and_not_written(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            session.add(Shortlist(id="list-olaf", user_id="olaf", name="Ewa"))
            await session.commit()
            session.add(
                ShortlistItem(user_id="olaf", shortlist_id="list-olaf", property_id="flat-anna")
            )
            await session.commit()
        async with sessions() as session:
            await act_for(session, "olaf")
            assert await _seen(session, AgentProperty) == {"olaf", "anna"}
            changed = await session.execute(
                text("UPDATE agent_properties SET city = 'x' WHERE id = 'flat-anna'")
            )
            assert changed.rowcount == 0


async def test_an_owner_of_the_tables_that_is_no_superuser_keeps_working(tmp_path):
    """A managed database: the application's user owns the tables and FORCE holds for it too."""
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            for statement in (
                "DROP ROLE IF EXISTS app_owner_probe",
                "CREATE ROLE app_owner_probe NOLOGIN",
                "GRANT app_rows TO app_owner_probe",
                "ALTER TABLE clients OWNER TO app_owner_probe",
                "DROP POLICY system_work ON clients",
                "CREATE POLICY system_work ON clients TO app_owner_probe USING (true) WITH CHECK (true)",
                "SET LOCAL ROLE app_owner_probe",
            ):
                await session.execute(text(statement))
            assert await _seen(session, Client) == set(PEOPLE)
            await session.rollback()


async def test_an_ordinary_user_who_was_given_the_role_can_install_again(tmp_path):
    """The application's user may not create roles; an administrator made the role and let it in."""
    async with open_database(tmp_path) as sessions:
        async with sessions() as session:
            await session.execute(text("DROP ROLE IF EXISTS app_plain_probe"))
            await session.execute(text("CREATE ROLE app_plain_probe NOLOGIN"))
            await session.execute(text("GRANT app_rows TO app_plain_probe"))
            await session.execute(text("GRANT ALL ON SCHEMA public TO app_plain_probe"))
            for table in (*RULES, "audit_log_entries"):
                await session.execute(text(f"ALTER TABLE {table} OWNER TO app_plain_probe"))
            # The migrations of an installation run as this user, so the functions are theirs too.
            for function in ("audit_log_is_append_only", "agencies_of_the_person"):
                await session.execute(text(f"ALTER FUNCTION {function}() OWNER TO app_plain_probe"))
            await session.execute(text("SET LOCAL ROLE app_plain_probe"))
            await (await session.connection()).run_sync(install)
            await session.rollback()


async def test_a_lead_and_a_message_are_read_by_their_two_sides(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            session.add(AgentProfile(id="profile-anna", user_id="anna"))
            await session.commit()
            session.add_all(
                [
                    Lead(id="assigned", visitor_id="v1", email="someone@example.com"),
                    Lead(id="left-by-olaf", visitor_id="v2", email="Olaf@example.com"),
                ]
            )
            session.add(
                AgentInquiry(
                    id="question",
                    agent_id="profile-anna",
                    user_id="zoe",
                    name="Zoe",
                    email="zoe@example.com",
                    message="Is it free?",
                    inquiry_type="general",
                )
            )
            await session.commit()
            session.add(AgentAssignment(lead_id="assigned", agent_id="anna", is_primary=True))
            await session.commit()

        for person, leads, messages in (
            ("anna", {"assigned"}, {"question"}),
            ("ben", set(), {"question"}),
            ("zoe", set(), {"question"}),
            ("olaf", {"left-by-olaf"}, set()),
        ):
            async with sessions() as session:
                await act_for(session, person)
                assert set(await session.scalars(select(Lead.id))) == leads, person
                assert set(await session.scalars(select(AgentInquiry.id))) == messages, person


async def test_the_audit_log_is_written_once(tmp_path):
    async with open_database(tmp_path) as sessions:
        async with sessions() as session:
            # The way the application writes: inserted, then sealed to the chain.
            for action in ("login", "logout"):
                await AuditLogRepository(session).append(action=action, actor_email="a@example.com")
            await session.commit()
        async with sessions() as session:
            assert all((await session.scalars(select(AuditLogEntry.entry_hash))).all())
        async with sessions() as session:
            # What erasing an account does.
            await session.execute(text("UPDATE audit_log_entries SET actor_email = NULL"))
            await session.commit()
        for statement in (
            "UPDATE audit_log_entries SET action = 'other'",
            "UPDATE audit_log_entries SET actor_email = 'b@example.com'",
            "DELETE FROM audit_log_entries",
        ):
            async with sessions() as session:
                with pytest.raises(DBAPIError, match="append-only"):
                    await session.execute(text(statement))


async def test_the_application_may_read_past_a_person_and_then_is_that_person_again(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            await act_for(session, "olaf")
            async with as_the_system(session):
                assert await _seen(session, Client) == set(PEOPLE)
            assert await _seen(session, Client) == {"olaf"}


async def test_an_agency_is_seen_by_its_people_and_joined_by_the_application(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            await act_for(session, "anna")
            assert set(await session.scalars(select(Agency.id))) == {"ours"}
            # Who is where is read, and changed only by their own agency.
            assert await _seen(session, AgencyMember) == {"anna", "ben", "zoe"}
            thrown_out = await session.execute(
                text("DELETE FROM agency_members WHERE user_id = 'zoe' RETURNING user_id")
            )
            assert thrown_out.all() == []
        async with sessions() as session:
            await act_for(session, "olaf")
            assert set(await session.scalars(select(Agency.id))) == set()
            session.add(AgencyMember(agency_id="theirs", user_id="olaf", role="owner"))
            with pytest.raises(DBAPIError):
                await session.commit()
        async with sessions() as session:
            await act_for(session, "olaf")
            async with as_the_system(session):
                async with as_the_system(session):
                    pass
                # A block inside this one does not give the person's role back early.
                assert set(await session.scalars(select(Agency.id))) == {"ours", "theirs"}
                session.add(AgencyMember(agency_id="ours", user_id="olaf", role="agent"))
                await session.commit()
            assert set(await session.scalars(select(Agency.id))) == {"ours"}


async def test_a_profile_is_read_by_everybody_and_written_by_its_agent(tmp_path):
    async with open_database(tmp_path) as sessions:
        await _settle(sessions)
        async with sessions() as session:
            session.add_all(AgentProfile(id=f"agent-{n}", user_id=n) for n in ("anna", "zoe"))
            await session.commit()
        async with sessions() as session:
            await act_for(session, "anna")
            assert await _seen(session, AgentProfile) == {"anna", "zoe"}
            changed = await session.execute(
                text("UPDATE agent_profiles SET total_sales = 9 WHERE user_id = 'zoe' RETURNING id")
            )
            assert changed.all() == []
