"""What waits for an agent today, and why."""

from datetime import UTC, date, datetime, timedelta
from typing import Iterator

from db.client_repos import CONFIRMED, OPEN, REQUESTED, UNANSWERED
from db.models import Client, Shortlist
from db.schemas.clients import (
    ClientEnquiry,
    ClientShortlist,
    ClientSummary,
    ClientViewing,
    TodayItem,
    TodayReason,
)

# A person who waits for an answer comes before what the agent planned alone.
_ORDER = ("enquiry", "viewing_request", "viewing", "liked", "step")

LIKED = "liked"


def day_in_utc(day: date, utc_offset: int) -> tuple[datetime, datetime]:
    """When the day starts and ends for somebody `utc_offset` minutes east of Greenwich."""
    start = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(minutes=utc_offset)
    return start, start + timedelta(days=1)


def _aware(moment: datetime) -> datetime:
    """SQLite gives a moment back without its zone. It was stored in UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def shortlist_summary(shortlist: Shortlist) -> ClientShortlist:
    return ClientShortlist(
        id=shortlist.id,
        name=shortlist.name,
        shared=shortlist.share_token is not None,
        property_count=len(shortlist.items),
        liked_count=sum(item.reaction == LIKED for item in shortlist.items),
        created_at=shortlist.created_at,
    )


def reasons_for(
    client: Client, day: date, start: datetime, end: datetime
) -> Iterator[tuple[datetime, TodayReason]]:
    """Each reason with the moment it is sorted by."""
    for enquiry in client.enquiries:
        if enquiry.status in UNANSWERED:
            said = ClientEnquiry.model_validate(enquiry)
            yield _aware(enquiry.created_at), TodayReason(kind="enquiry", enquiry=said)
    for viewing in client.viewings:
        shown = ClientViewing.model_validate(viewing)
        if viewing.status == REQUESTED:
            yield (
                _aware(viewing.proposed_datetime),
                TodayReason(kind="viewing_request", viewing=shown),
            )
        elif viewing.status == CONFIRMED and viewing.confirmed_datetime:
            moment = _aware(viewing.confirmed_datetime)
            if start <= moment < end:
                yield moment, TodayReason(kind="viewing", viewing=shown)
    planned = _aware(client.planned_at or client.created_at)
    for shortlist in client.shortlists:
        answers = [_aware(item.reacted_at) for item in shortlist.items if item.reacted_at]
        if answers and max(answers) > planned:
            yield max(answers), TodayReason(kind="liked", liked=shortlist_summary(shortlist))
    if client.status == OPEN and client.next_on and client.next_on <= day:
        due = datetime(client.next_on.year, client.next_on.month, client.next_on.day, tzinfo=UTC)
        yield due, TodayReason(kind="step", days_late=(day - client.next_on).days)


def todays_list(
    clients: Iterator[Client] | list[Client], day: date, start: datetime, end: datetime
) -> list[TodayItem]:
    """One line for a client, with every reason they are on the list for."""
    found = []
    for client in clients:
        reasons = sorted(
            reasons_for(client, day, start, end),
            key=lambda reason: (_ORDER.index(reason[1].kind), reason[0]),
        )
        # The day a message gives a card is about that message, not a second thing to do.
        if client.next_step is None and len(reasons) > 1:
            reasons = [reason for reason in reasons if reason[1].kind != "step"]
        if reasons:
            moment, first = reasons[0]
            item = TodayItem(
                client=ClientSummary.model_validate(client),
                reasons=[reason for _, reason in reasons],
            )
            found.append(((_ORDER.index(first.kind), moment, client.id), item))
    return [item for _, item in sorted(found, key=lambda pair: pair[0])]
