"""Saved-search alerts: each person hears about their own searches, once."""

from datetime import UTC, datetime, timedelta

import pytest

from data.schemas import Property
from db.models import NotificationPreferenceDB, SavedSearchDB, User
from services.search_alerts import run_search_alerts

pytestmark = pytest.mark.asyncio

# A Tuesday, ten in the morning.
NOW = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)


class Mailbox:
    def __init__(self, broken: bool = False):
        self.sent: list[dict] = []
        self.broken = broken

    def send_email(self, **mail):
        if self.broken:
            raise RuntimeError("the mail server is down")
        self.sent.append(mail)
        return True


def _flat(id: str, city: str = "Kraków", price: float | None = 500_000, **facts) -> Property:
    return Property(
        id=id,
        title=f"Flat {id}",
        city=city,
        price=price,
        currency="PLN",
        listing_type="sale",
        **facts,
    )


async def _person(session, name: str, **profile) -> User:
    user = User(id=name, email=f"{name}@example.com", is_active=True, **profile)
    session.add(user)
    await session.flush()
    return user


async def _search(session, user: User, city: str = "Kraków", **settings) -> SavedSearchDB:
    settings = {"alert_frequency": "instant", **settings}
    search = SavedSearchDB(
        user_id=user.id, name=f"{city} search", filters={"city": city}, **settings
    )
    session.add(search)
    await session.flush()
    return search


async def _run(session, listings, mailbox, now=NOW):
    return await run_search_alerts(session, listings, mailbox, now)


async def test_what_was_there_when_the_search_was_saved_is_not_news(db_session):
    await _search(db_session, await _person(db_session, "anna"))
    mailbox = Mailbox()

    await _run(db_session, [_flat("1")], mailbox)
    await _run(db_session, [_flat("1")], mailbox)

    assert mailbox.sent == []


async def test_each_person_hears_only_about_their_own_search(db_session):
    await _search(db_session, await _person(db_session, "anna"), "Kraków")
    await _search(db_session, await _person(db_session, "ben"), "Gdańsk")
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("k", "Kraków"), _flat("g", "Gdańsk")], mailbox)

    letters = {mail["to_email"]: mail["body"] for mail in mailbox.sent}
    assert set(letters) == {"anna@example.com", "ben@example.com"}
    assert "Flat k" in letters["anna@example.com"] and "Flat g" not in letters["anna@example.com"]
    assert "Flat g" in letters["ben@example.com"] and "Flat k" not in letters["ben@example.com"]


async def test_a_listing_is_announced_once_and_the_next_one_still_arrives(db_session):
    await _search(db_session, await _person(db_session, "anna"))
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("1")], mailbox)
    await _run(db_session, [_flat("1")], mailbox)
    await _run(db_session, [_flat("1"), _flat("2")], mailbox)

    assert len(mailbox.sent) == 2
    assert "Flat 2" in mailbox.sent[1]["body"] and "Flat 1" not in mailbox.sent[1]["body"]


async def test_every_drop_beyond_the_threshold_is_announced(db_session):
    anna = await _person(db_session, "anna")
    db_session.add(
        NotificationPreferenceDB(user_id=anna.id, price_drop_threshold=5.0, unsubscribe_token="t")
    )
    await _search(db_session, anna)
    mailbox = Mailbox()

    for price in (500_000, 490_000, 450_000, 400_000):
        await _run(db_session, [_flat("1", price=price)], mailbox)

    assert len(mailbox.sent) == 2
    assert "500,000 PLN" in mailbox.sent[0]["body"] and "450,000 PLN" in mailbox.sent[0]["body"]
    assert "400,000 PLN" in mailbox.sent[1]["body"]


async def test_the_switches_of_the_search_are_obeyed(db_session):
    anna = await _person(db_session, "anna")
    await _search(db_session, anna, notify_on_new=False, notify_on_price_drop=True)
    await _search(db_session, anna, "Gdańsk", alert_frequency="none")
    await _search(db_session, anna, "Poznań", is_active=False)
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("1"), _flat("2", "Gdańsk"), _flat("3", "Poznań")], mailbox)

    assert mailbox.sent == []


async def test_nobody_who_unsubscribed_or_was_blocked_gets_a_letter(db_session):
    gone = await _person(db_session, "gone")
    db_session.add(
        NotificationPreferenceDB(user_id=gone.id, email_enabled=False, unsubscribe_token="t")
    )
    blocked = await _person(db_session, "blocked")
    blocked.is_active = False
    for user in (gone, blocked):
        await _search(db_session, user)
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("1")], mailbox)

    assert mailbox.sent == []


async def test_a_daily_search_waits_for_its_hour_and_comes_once_a_day(db_session):
    anna = await _person(db_session, "anna", timezone="Europe/Warsaw")
    await _search(db_session, anna, alert_frequency="daily")
    mailbox = Mailbox()
    await _run(db_session, [], mailbox, NOW - timedelta(days=1))

    # Nine o'clock in Warsaw is eight o'clock UTC.
    early, due = NOW.replace(hour=7, minute=59), NOW.replace(hour=8)
    await _run(db_session, [_flat("1")], mailbox, early)
    assert mailbox.sent == []
    await _run(db_session, [_flat("1")], mailbox, due)
    await _run(db_session, [_flat("1"), _flat("2")], mailbox, due + timedelta(hours=3))
    assert len(mailbox.sent) == 1

    await _run(db_session, [_flat("1"), _flat("2")], mailbox, due + timedelta(days=1))
    assert len(mailbox.sent) == 2 and "Flat 2" in mailbox.sent[1]["body"]


async def test_a_weekly_search_comes_on_its_day(db_session):
    anna = await _person(db_session, "anna")
    db_session.add(
        NotificationPreferenceDB(
            user_id=anna.id, weekly_digest_day="thursday", unsubscribe_token="t"
        )
    )
    await _search(db_session, anna, alert_frequency="weekly")
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("1")], mailbox, NOW + timedelta(days=1))
    assert mailbox.sent == []
    await _run(db_session, [_flat("1")], mailbox, NOW + timedelta(days=2))
    assert len(mailbox.sent) == 1


async def test_quiet_hours_hold_the_letter_until_they_end(db_session):
    anna = await _person(db_session, "anna")
    db_session.add(
        NotificationPreferenceDB(
            user_id=anna.id,
            quiet_hours_start="22:00",
            quiet_hours_end="08:00",
            unsubscribe_token="t",
        )
    )
    await _search(db_session, anna)
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("1")], mailbox, NOW.replace(hour=23))
    assert mailbox.sent == []
    await _run(db_session, [_flat("1")], mailbox, NOW + timedelta(hours=22))
    assert len(mailbox.sent) == 1


async def test_a_letter_that_failed_is_sent_again(db_session):
    await _search(db_session, await _person(db_session, "anna"))
    await _run(db_session, [], Mailbox())

    stats = await _run(db_session, [_flat("1")], Mailbox(broken=True))
    mailbox = Mailbox()
    await _run(db_session, [_flat("1")], mailbox)

    assert stats["failed"] == 1
    assert len(mailbox.sent) == 1


async def test_a_listing_that_states_no_price_or_rooms_is_not_a_match_for_a_limit(db_session):
    anna = await _person(db_session, "anna")
    search = await _search(db_session, anna)
    search.filters = {"city": "Kraków", "max_price": 600_000, "min_rooms": 2}
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    await _run(db_session, [_flat("1", price=None), _flat("2", rooms=3)], mailbox)

    assert "Flat 2" in mailbox.sent[0]["body"] and "Flat 1" not in mailbox.sent[0]["body"]


async def test_the_letter_links_to_the_listing_escapes_its_words_and_can_be_stopped(db_session):
    anna = await _person(db_session, "anna", language="pl")
    await _search(db_session, anna)
    mailbox = Mailbox()
    await _run(db_session, [], mailbox)

    flat = _flat("a/1")
    flat.title = "<script>alert(1)</script>"
    await _run(db_session, [flat], mailbox)

    (mail,) = mailbox.sent
    assert "/pl/property/a%2F1" in mail["body"]
    assert "<script>" not in mail["body"]
    assert "/api/v1/settings/notifications/unsubscribe/" in mail["headers"]["List-Unsubscribe"]
    assert mail["headers"]["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "Nowa oferta" in mail["body"]
