"""Letters about a visitor's message to an agent, and about the agent's answer.

A message or a viewing request is a row in the agent's inbox. The letter says
that the row is there. Its ``Reply-To`` is the visitor, so answering it answers
them. When the agent accepts or declines a viewing, the visitor gets a letter
in turn: until then a confirmed viewing was known to one side only.

A letter leaves on its own. The request is not held by a slow mail server, and
SQLite's single writer is not held with it. A letter that fails is logged, and
the row stays in the inbox.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from html import escape
from typing import Any, Optional
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from config.settings import get_settings
from core.security_utils import sanitize_for_log
from db.models import AgentInquiry, AgentProfile, ViewingAppointment
from notifications.lead_alerts import lead_alert_recipient, within_alert_budget

logger = logging.getLogger(__name__)

# Addresses of the generated agents. Nobody reads them.
GENERATED_DOMAINS = ("@realestate.demo", "@example.com")

TEXTS = {
    "en": {
        "message": "New message from {name}",
        "viewing": "Viewing request from {name}",
        "listing": "Listing",
        "phone": "Phone",
        "when": "Requested time",
        "reply": "Reply to this letter to answer {name}.",
        "inbox": "Open your inbox",
        "confirmed": "Your viewing is confirmed",
        "confirmed_text": "{agent} is expecting you.",
        "cancelled": "Your viewing cannot take place",
        "cancelled_text": "{agent} cannot show you the listing at the time you asked for.",
        "time": "Time",
        "reason": "Reason",
        "answer": "Reply to this letter to write to {agent}.",
        "agent": "The agent",
    },
    "pl": {
        "message": "Nowa wiadomość: {name}",
        "viewing": "Prośba o prezentację: {name}",
        "listing": "Ogłoszenie",
        "phone": "Telefon",
        "when": "Proponowany termin",
        "reply": "Odpowiedz na tę wiadomość, aby napisać do: {name}.",
        "inbox": "Otwórz skrzynkę",
        "confirmed": "Prezentacja potwierdzona",
        "confirmed_text": "{agent} czeka na Ciebie.",
        "cancelled": "Prezentacja nie odbędzie się",
        "cancelled_text": "{agent} nie może pokazać oferty w proponowanym terminie.",
        "time": "Termin",
        "reason": "Powód",
        "answer": "Odpowiedz na tę wiadomość, aby napisać do: {agent}.",
        "agent": "Agent",
    },
    "ru": {
        "message": "Новое сообщение: {name}",
        "viewing": "Запрос на просмотр: {name}",
        "listing": "Объявление",
        "phone": "Телефон",
        "when": "Желаемое время",
        "reply": "Ответьте на это письмо, чтобы написать: {name}.",
        "inbox": "Открыть входящие",
        "confirmed": "Просмотр подтверждён",
        "confirmed_text": "{agent} ждёт вас.",
        "cancelled": "Просмотр не состоится",
        "cancelled_text": "{agent} не может показать объект в выбранное время.",
        "time": "Время",
        "reason": "Причина",
        "answer": "Ответьте на это письмо, чтобы написать: {agent}.",
        "agent": "Агент",
    },
}

# The letters that have been handed over and not been sent yet.
on_their_way: set[asyncio.Task[None]] = set()


def announce_inquiry(state: Any, agent: AgentProfile, inquiry: AgentInquiry) -> None:
    """Tell the agent that a visitor wrote."""
    text, _ = _language(agent)
    facts = [(text["phone"], inquiry.phone)]
    _tell_agent(
        state,
        agent,
        text["message"],
        inquiry.name,
        inquiry.email,
        inquiry.property_id,
        facts,
        inquiry.message,
    )


def announce_viewing(state: Any, agent: AgentProfile, viewing: ViewingAppointment) -> None:
    """Tell the agent that a visitor wants to see a listing."""
    text, _ = _language(agent)
    facts = [
        (text["when"], _local(viewing.proposed_datetime, agent)),
        (text["phone"], viewing.client_phone),
    ]
    _tell_agent(
        state,
        agent,
        text["viewing"],
        viewing.client_name,
        viewing.client_email,
        viewing.property_id,
        facts,
        viewing.notes,
    )


def announce_answer(state: Any, agent: AgentProfile, viewing: ViewingAppointment) -> None:
    """Tell the visitor that the viewing was accepted or declined."""
    text, language = _language(agent)
    name = _one_line(agent.user.full_name) or text["agent"]
    accepted = viewing.status == "confirmed"
    time = viewing.confirmed_datetime if accepted else viewing.proposed_datetime
    facts = [
        (text["time"], _local(time or viewing.proposed_datetime, agent)),
        (text["reason"], None if accepted else viewing.cancellation_reason),
        (text["listing"], _listing(viewing.property_id, language)),
    ]
    body = (
        f"<p>{escape(text[viewing.status + '_text'].format(agent=name))}</p>"
        + _facts(facts)
        + f"<hr><p><small>{escape(text['answer'].format(agent=name))}</small></p>"
    )
    reply_to = agent.professional_email or agent.user.email
    _send(state, viewing.client_email, text[viewing.status], body, reply_to)


def _tell_agent(
    state: Any,
    agent: AgentProfile,
    subject: str,
    name: str,
    email: str,
    property_id: Optional[str],
    facts: list[tuple[str, Optional[str]]],
    message: Optional[str],
) -> None:
    text, language = _language(agent)
    recipient: Optional[str] = agent.user.email
    if agent.user.email.lower().endswith(GENERATED_DOMAINS):
        recipient = lead_alert_recipient()
        if recipient and not within_alert_budget():
            recipient = None
    if not recipient:
        return

    name = _one_line(name)
    inbox = f"{_site()}/{language}/workspace/today"
    body = (
        f"<p><strong>{escape(name)}</strong> &lt;{escape(email)}&gt;</p>"
        + _facts([*facts, (text["listing"], _listing(property_id, language))])
        + (f'<p style="white-space:pre-wrap">{escape(message)}</p>' if message else "")
        + f"<hr><p>{escape(text['reply'].format(name=name))}<br>"
        + f'<a href="{escape(inbox)}">{text["inbox"]}</a></p>'
    )
    _send(state, recipient, subject.format(name=name), body, email)


def _facts(facts: list[tuple[str, Optional[str]]]) -> str:
    lines = [f"{escape(label)}: {escape(value)}" for label, value in facts if value]
    return f"<p>{'<br>'.join(lines)}</p>" if lines else ""


def _language(agent: AgentProfile) -> tuple[dict[str, str], str]:
    language = agent.user.language or "en"
    return TEXTS.get(language, TEXTS["en"]), language


def _site() -> str:
    return get_settings().frontend_url.rstrip("/")


def _listing(property_id: Optional[str], language: str) -> Optional[str]:
    return f"{_site()}/{language}/property/{quote(property_id, safe='')}" if property_id else None


def _one_line(value: Optional[str]) -> str:
    return " ".join((value or "").split())


def _local(moment: datetime, agent: AgentProfile) -> str:
    zone = agent.user.timezone or "UTC"
    try:
        info = ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        zone, info = "UTC", ZoneInfo("UTC")
    # SQLite gives a moment back without its zone. It was stored in UTC.
    moment = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
    return f"{moment.astimezone(info):%Y-%m-%d %H:%M} ({zone})"


def _send(state: Any, recipient: str, subject: str, body: str, reply_to: str) -> None:
    mailer = getattr(state, "email_service", None)
    if mailer is None or not getattr(state, "email_enabled", False):
        return

    async def deliver() -> None:
        try:
            await asyncio.to_thread(
                mailer.send_email,
                to_email=recipient,
                subject=subject,
                body=body,
                html=True,
                headers={"Reply-To": reply_to},
            )
        except Exception as exc:  # noqa: BLE001 - the request is stored, only the letter is lost
            logger.warning(
                "A letter about an agent request was not sent: %s", sanitize_for_log(exc)
            )

    letter = asyncio.create_task(deliver())
    on_their_way.add(letter)
    letter.add_done_callback(on_their_way.discard)
