"""What an extension is asked and told about mail, and what it needs to start."""

from types import ModuleType

import pytest

import extensions
from core.email import ConsoleEmailProvider, EmailService


@pytest.fixture
def install(monkeypatch):
    def _install(**answers):
        module = ModuleType("plus")
        for name, value in answers.items():
            setattr(module, name, value)
        monkeypatch.setattr(extensions, "load", lambda: (extensions.Extension("plus", module, ()),))

    return _install


class _Refusing(ConsoleEmailProvider):
    async def send(self, message):
        return False


async def test_a_suppressed_address_gets_nothing_and_a_failed_letter_is_told(install):
    told = []

    async def may_mail(address):
        return address != "gone@example.com"

    async def mail_failed(subject):
        told.append(subject)

    install(may_mail=may_mail, mail_failed=mail_failed)
    service = EmailService(_Refusing(), "from@example.com")

    assert await service.send("gone@example.com", "first", "body") is False
    assert told == []
    assert await service.send("here@example.com", "second", "body") is False
    assert told == ["second"]


async def test_a_list_that_cannot_be_read_does_not_stop_mail(install):
    async def may_mail(address):
        raise RuntimeError

    install(may_mail=may_mail)

    assert await extensions.may_mail("a@example.com") is True


def test_the_start_names_what_is_empty(install, monkeypatch):
    install(required_settings=("PLUS_KEY", "PLUS_SECRET"))
    monkeypatch.setenv("PLUS_KEY", "set")
    monkeypatch.delenv("PLUS_SECRET", raising=False)

    assert extensions.validate_startup() == ["PLUS_SECRET"]
