"""Alerts for saved searches: new listings and lower prices, by e-mail.

Every search remembers the listings its owner has already been told about and
the price at that moment. A listing it does not remember is news, and so is a
price that fell far enough. The first look at a search only fills that memory,
so nobody is mailed what they saw when they saved it.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from html import escape
from typing import Any, Iterable, Optional, Protocol
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from core.security_utils import sanitize_for_log
from data.schemas import Property
from db.models import NotificationPreferenceDB, SavedSearchDB, User
from db.user_repos import NotificationPreferenceRepository
from notifications.search_adapter import db_to_pydantic

logger = logging.getLogger(__name__)

# One letter names this many listings per search and counts the rest.
LISTINGS_PER_SEARCH = 10

TEXTS = {
    "en": {
        "subject": "{count} updates in your saved searches",
        "new": "New listing",
        "drop": "Price reduced",
        "was": "was",
        "more": "and {count} more",
        "why": "You receive this because you asked for alerts on a saved search.",
        "manage": "Change or stop alerts",
        "no_price": "price not stated",
        "test_subject": "Alerts from your saved searches arrive here",
        "test_body": "This is a test. A new listing or a lower price in a saved search arrives as a letter like this one.",
    },
    "pl": {
        "subject": "Zmiany w zapisanych wyszukiwaniach: {count}",
        "new": "Nowe ogłoszenie",
        "drop": "Niższa cena",
        "was": "wcześniej",
        "more": "i jeszcze {count}",
        "why": "Otrzymujesz tę wiadomość, bo włączono powiadomienia dla zapisanego wyszukiwania.",
        "manage": "Zmień lub wyłącz powiadomienia",
        "no_price": "cena nie została podana",
        "test_subject": "Tu przychodzą alerty z zapisanych wyszukiwań",
        "test_body": "To jest test. Nowe ogłoszenie lub niższa cena w zapisanym wyszukiwaniu przychodzi w takiej wiadomości.",
    },
    "ru": {
        "subject": "Изменения в сохранённых поисках: {count}",
        "new": "Новое объявление",
        "drop": "Цена снижена",
        "was": "было",
        "more": "и ещё {count}",
        "why": "Вы получили это письмо, потому что включили уведомления для сохранённого поиска.",
        "manage": "Изменить или отключить уведомления",
        "no_price": "цена не указана",
        "test_subject": "Сюда приходят уведомления о ваших поисках",
        "test_body": "Это проверка. Новое объявление или снижение цены в сохранённом поиске придёт таким письмом.",
    },
}


class Mailer(Protocol):
    def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        html: bool = False,
        *,
        headers: Optional[dict[str, str]] = None,
    ) -> bool: ...


@dataclass(frozen=True)
class Change:
    """A listing worth a line in the letter. `was` is the price before a drop."""

    listing: Property
    was: Optional[float] = None


def _local(now: datetime, zone: str) -> datetime:
    try:
        return now.astimezone(ZoneInfo(zone))
    except (ZoneInfoNotFoundError, ValueError):
        return now.astimezone(UTC)


def _clock(value: Optional[str]) -> Optional[time]:
    try:
        return time.fromisoformat(value) if value else None
    except ValueError:
        return None


def _is_quiet(prefs: NotificationPreferenceDB, local: datetime) -> bool:
    start, end = _clock(prefs.quiet_hours_start), _clock(prefs.quiet_hours_end)
    if start is None or end is None or start == end:
        return False
    now = local.time()
    return start <= now < end if start < end else now >= start or now < end


def _is_due(
    search: SavedSearchDB, prefs: NotificationPreferenceDB, local: datetime, zone: str
) -> bool:
    """Whether it is the moment the owner chose for this search."""
    if search.alert_frequency == "instant":
        return not _is_quiet(prefs, local)

    checked: Optional[date] = None
    if search.alert_checked_at is not None:
        stored = search.alert_checked_at
        # SQLite returns the UTC wall clock without its zone.
        stored = stored if stored.tzinfo else stored.replace(tzinfo=UTC)
        checked = _local(stored, zone).date()
    if checked == local.date() or local.time() < (_clock(prefs.daily_digest_time) or time(9)):
        return False
    if search.alert_frequency == "weekly":
        return local.strftime("%A").lower() == prefs.weekly_digest_day.lower()
    return search.alert_frequency == "daily"


def _changes(
    search: SavedSearchDB, prefs: NotificationPreferenceDB, matches: Iterable[Property]
) -> list[Change]:
    seen: dict[str, Optional[float]] = search.alert_seen or {}
    found = []
    for listing in matches:
        if listing.id not in seen:
            if search.notify_on_new and prefs.new_listings_enabled:
                found.append(Change(listing))
            continue
        before, price = seen[listing.id], listing.price
        if (
            before
            and price is not None
            and (before - price) / before * 100 >= prefs.price_drop_threshold
            and price < before
            and search.notify_on_price_drop
            and prefs.price_alerts_enabled
        ):
            found.append(Change(listing, was=before))
    return found


def _remember(
    search: SavedSearchDB, matches: Iterable[Property], announced: Iterable[Change]
) -> dict[str, Optional[float]]:
    """What the owner knows now.

    A price that fell by less than the threshold keeps the old mark, so that
    several small steps still add up to an announcement.
    """
    seen: dict[str, Optional[float]] = dict(search.alert_seen or {})
    told = {change.listing.id for change in announced}
    for listing in matches:
        known = seen.get(str(listing.id))
        higher = known is not None and listing.price is not None and listing.price > known
        if listing.id not in seen or listing.id in told or known is None or higher:
            seen[str(listing.id)] = listing.price
    return seen


def _money(price: Optional[float], currency: Optional[str], text: dict[str, str]) -> str:
    return text["no_price"] if price is None else f"{price:,.0f} {currency or ''}".strip()


def _line(change: Change, site: str, language: str, text: dict[str, str]) -> str:
    listing = change.listing
    url = f"{site}/{language}/property/{quote(str(listing.id), safe='')}"
    title = escape(listing.title or listing.address or listing.city)
    price = escape(_money(listing.price, listing.currency, text))
    if change.was is not None:
        price += f" ({text['was']} {escape(_money(change.was, listing.currency, text))})"
    facts = [escape(listing.city)]
    if listing.area_sqm:
        facts.append(f"{listing.area_sqm:g} m²")
    label = text["drop"] if change.was is not None else text["new"]
    return (
        f'<li style="margin:0 0 14px"><small>{label}</small><br>'
        f'<a href="{escape(url)}"><strong>{title}</strong></a><br>'
        f"{price} · {' · '.join(facts)}</li>"
    )


def _letter(
    user: User, prefs: NotificationPreferenceDB, news: list[tuple[SavedSearchDB, list[Change]]]
) -> dict[str, Any]:
    language = user.language or "en"
    text = TEXTS.get(language, TEXTS["en"])
    site = get_settings().frontend_url.rstrip("/")
    parts = []
    for search, changes in news:
        lines = [_line(change, site, language, text) for change in changes[:LISTINGS_PER_SEARCH]]
        rest = len(changes) - len(lines)
        parts.append(
            f"<h2>{escape(search.name)}</h2><ul style='padding-left:18px'>{''.join(lines)}</ul>"
            + (f"<p>{text['more'].format(count=rest)}</p>" if rest > 0 else "")
        )
    manage = f"{site}/{language}/saved-searches"
    stop = f"{site}/api/v1/settings/notifications/unsubscribe/{prefs.unsubscribe_token}"
    return {
        "to_email": user.email,
        "subject": text["subject"].format(count=sum(len(changes) for _, changes in news)),
        "body": "".join(parts)
        + f'<hr><p><small>{text["why"]} <a href="{escape(manage)}">{text["manage"]}</a></small></p>',
        "html": True,
        "headers": {
            "List-Unsubscribe": f"<{stop}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        },
    }


def test_letter(user: User) -> dict[str, Any]:
    """The letter a person asks for to see that letters arrive."""
    language = user.language or "en"
    text = TEXTS.get(language, TEXTS["en"])
    manage = f"{get_settings().frontend_url.rstrip('/')}/{language}/saved-searches"
    return {
        "to_email": user.email,
        "subject": text["test_subject"],
        "body": f"<p>{text['test_body']}</p>"
        f'<hr><p><small><a href="{escape(manage)}">{text["manage"]}</a></small></p>',
        "html": True,
    }


async def run_search_alerts(
    session: AsyncSession,
    listings: Iterable[Property],
    mailer: Mailer,
    now: Optional[datetime] = None,
) -> dict[str, int]:
    """Look at every active search once and mail what is new.

    A letter that could not be sent changes nothing, so the next run tries it
    again.
    """
    now = now or datetime.now(UTC)
    stats = {"searches": 0, "letters": 0, "failed": 0}
    facts = [(listing, listing.model_dump()) for listing in listings if listing.id]

    rows = await session.execute(
        select(SavedSearchDB, User)
        .join(User, User.id == SavedSearchDB.user_id)
        .where(
            SavedSearchDB.is_active.is_(True),
            SavedSearchDB.alert_frequency != "none",
            User.is_active.is_(True),
        )
    )
    owned: dict[str, tuple[User, list[SavedSearchDB]]] = {}
    for search, user in rows.all():
        owned.setdefault(user.id, (user, []))[1].append(search)

    settings = NotificationPreferenceRepository(session)
    for user, searches in owned.values():
        prefs = await settings.get_or_create(user.id)
        if not (prefs.email_enabled and prefs.saved_search_enabled):
            continue
        local = _local(now, user.timezone)
        news: list[tuple[SavedSearchDB, list[Change]]] = []
        looked: dict[str, list[Property]] = defaultdict(list)
        for search in searches:
            first_look = search.alert_seen is None
            if not first_look and not _is_due(search, prefs, local, user.timezone):
                continue
            stats["searches"] += 1
            rule = db_to_pydantic(search)
            looked[search.id] = [listing for listing, fact in facts if rule.matches(fact)]
            if not first_look and (found := _changes(search, prefs, looked[search.id])):
                news.append((search, found))

        if news:
            try:
                letter = _letter(user, prefs, news)
                await asyncio.to_thread(mailer.send_email, **letter)
                stats["letters"] += 1
            except Exception as error:  # noqa: BLE001 - one mailbox must not stop the others
                stats["failed"] += 1
                logger.warning("A search alert was not sent: %s", sanitize_for_log(error))
                continue

        announced = {search.id: changes for search, changes in news}
        for search in searches:
            if search.id in looked:
                search.alert_seen = _remember(
                    search, looked[search.id], announced.get(search.id, [])
                )
                search.alert_checked_at = now
        await session.commit()
    return stats
