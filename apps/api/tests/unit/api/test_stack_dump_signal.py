"""The stack dump on demand must never take the deployment down.

The demo stopped answering on 2026-12-02 and the log could not say what it
was waiting for. A signal that dumps every thread's stack is now registered
at startup, and the registration is instrumented - but an instrument that
raises during the startup takes the whole deployment with it.

The `all` argument of `faulthandler.register` is the trap: it is not an
argument every Python knows, and the interpreter that refuses it must not
turn into a failed startup. These tests pin the fallback, and they run on a
platform that has no SIGUSR1 at all - the registration is exercised through
a fake, so a Windows workstation catches what a Linux CI run would.
"""

import importlib
from types import SimpleNamespace

import pytest

main_mod = importlib.import_module("api.main")


class _RecordingRegister:
    """A `faulthandler.register` that remembers how it was called."""

    def __init__(self, accepts_all: bool = True):
        self.accepts_all = accepts_all
        self.calls: list[dict] = []

    def __call__(self, signal, file=None, **kwargs):
        if "all" in kwargs and not self.accepts_all:
            raise TypeError("'all' is an invalid keyword argument for register()")
        self.calls.append({"signal": signal, "file": file, **kwargs})
        return None


def _patch(monkeypatch, register, sigusr1=True):
    """Put the fake into the module's globals, as the startup sees them."""
    monkeypatch.setattr(
        main_mod,
        "signal",
        SimpleNamespace(SIGUSR1=object()) if sigusr1 else SimpleNamespace(),
        raising=False,
    )
    monkeypatch.setattr(
        main_mod,
        "faulthandler",
        SimpleNamespace(register=register) if register is not None else SimpleNamespace(),
        raising=False,
    )


def test_the_dump_is_registered_with_every_thread(monkeypatch):
    register = _RecordingRegister(accepts_all=True)
    _patch(monkeypatch, register)

    assert main_mod._register_stack_dump_signal() is True
    assert len(register.calls) == 1
    assert register.calls[0]["all"] is True


def test_an_interpreter_that_refuses_all_still_registers_the_dump(monkeypatch):
    """The fallback is the whole point: a keyword argument is not a startup."""
    register = _RecordingRegister(accepts_all=False)
    _patch(monkeypatch, register)

    assert main_mod._register_stack_dump_signal() is True
    assert len(register.calls) == 1
    assert "all" not in register.calls[0]


def test_a_platform_without_the_signal_registers_nothing(monkeypatch):
    register = _RecordingRegister()
    _patch(monkeypatch, register, sigusr1=False)

    assert main_mod._register_stack_dump_signal() is False
    assert register.calls == []


def test_a_platform_without_the_module_registers_nothing(monkeypatch):
    _patch(monkeypatch, None)

    assert main_mod._register_stack_dump_signal() is False


@pytest.mark.parametrize("error", [OSError("no"), ValueError("no")])
def test_a_refused_registration_is_not_a_crash(monkeypatch, error):
    def _boom(signal, file=None, **kwargs):
        raise error

    _patch(monkeypatch, _boom)

    assert main_mod._register_stack_dump_signal() is False
