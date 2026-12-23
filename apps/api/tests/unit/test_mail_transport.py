"""The mail settings reach the connection they describe."""

import asyncio

import pytest

from config.settings import get_settings
from core import email


@pytest.fixture
def service(monkeypatch):
    def make(**settings):
        for name, value in {"email_provider": "smtp", "smtp_host": "relay", **settings}.items():
            monkeypatch.setattr(get_settings(), name, value)
        monkeypatch.setattr(email, "_email_service", None)
        return email.get_email_service().provider

    return make


@pytest.mark.parametrize("encrypted", [True, False])
def test_the_encryption_setting_is_the_one_used(service, encrypted):
    """It was documented and read, and the connection never heard of it."""
    assert service(smtp_use_tls=encrypted).use_tls is encrypted


def test_a_relay_that_asks_for_no_name_is_used(service):
    transport = service(smtp_username="", smtp_password="")

    assert transport.name == "smtp"
    assert (transport.username, transport.password) == (None, None)


def test_half_a_sign_in_sends_nothing(service):
    assert service(smtp_username="someone", smtp_password="").name == "console"


async def _postbox(received: list[str]) -> asyncio.Server:
    """A mail server that says yes to everything and keeps what it was told."""

    async def talk(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"220 ready\r\n")
        in_mail = False
        while line := (await reader.readline()).decode():
            line = line.rstrip("\r\n")
            received.append(line)
            if in_mail and line != ".":
                continue
            in_mail = line.upper() == "DATA"
            answer = "354" if in_mail else "221" if line.upper() == "QUIT" else "250"
            writer.write(f"{answer} ok\r\n".encode())
        writer.close()

    return await asyncio.start_server(talk, "127.0.0.1", 0)


@pytest.mark.asyncio
async def test_a_mail_arrives(service):
    """It needed a package that no requirements file named: none was ever sent."""
    received: list[str] = []
    server = await _postbox(received)
    service(
        smtp_host="127.0.0.1",
        smtp_port=server.sockets[0].getsockname()[1],
        smtp_use_tls=False,
        smtp_username="",
        smtp_password="",
    )

    sent = await email.get_email_service().send_magic_link_email("a@example.com", "http://x/y", 15)
    server.close()

    assert sent is True
    assert "rcpt TO:<a@example.com>" in received
    assert any(line.startswith("Message-ID: <") for line in received)


@pytest.mark.asyncio
async def test_a_server_that_does_not_answer_is_a_no_and_not_a_crash(service):
    service(smtp_host="127.0.0.1", smtp_port=1, smtp_username="", smtp_password="")

    assert await email.get_email_service().send("a@example.com", "Hello", "Text") is False
