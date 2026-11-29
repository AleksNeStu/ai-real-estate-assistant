"""The dependency overrides of the application do not outlive their test.

The overrides live on one application object, in one dictionary, and the
whole suite shares it. A module that installs a stub and does not remove it
hands that stub to every test that runs after it in the same worker - and
the suite runs with `-n auto`, so the order of the files is not the order of
the run and the leak lands on a different test each time.

That is not a theoretical hazard: a leak of `get_llm` made the identity
suite fail in CI and pass locally, because a test that proves which model a
proven identity resolves to was answered by another module's stub.

The guard is the fixture in `tests/conftest.py`. These tests hold it to its
contract. They drive the guard by hand rather than by ordering two tests,
because the suite runs distributed: two tests in one file are not guaranteed
to land on the same worker, so "the next test sees the leak" is not a thing
this suite can rely on.
"""

import pytest

from api.dependencies import get_llm
from api.main import app


def _the_guard():
    """The generator the fixture runs, so a test can enter and leave it."""
    fixture = __import__("tests.conftest", fromlist=["restore_dependency_overrides"])
    definition = fixture.restore_dependency_overrides
    raw = getattr(definition, "__wrapped__", None)
    if raw is None:  # pytest keeps the function under a private name too
        raw = definition._get_wrapped_function()
    return raw


def _run_the_guard(body):
    """Enter the guard, run `body`, leave the guard - and report what happened."""
    guard = _the_guard()()
    next(guard)
    try:
        body()
    finally:
        with pytest.raises(StopIteration):
            next(guard)


def test_a_leaked_override_does_not_survive_the_test_that_leaked_it():
    """The stub a test installs is gone when the test ends."""

    def leak():
        app.dependency_overrides[get_llm] = lambda: object()
        assert get_llm in app.dependency_overrides, "the stub was not installed"

    _run_the_guard(leak)

    assert get_llm not in app.dependency_overrides, "the stub outlived its test"


def test_an_override_that_a_test_rebinds_the_dictionary_over_is_undone():
    """A test that replaces the dictionary outright is undone too.

    Several modules assign `app.dependency_overrides = {}` instead of
    clearing it. The guard puts the original dictionary back, so the next
    test sees the dictionary it started with.
    """
    original = app.dependency_overrides

    def rebind():
        app.dependency_overrides = {}
        app.dependency_overrides[get_llm] = lambda: object()

    _run_the_guard(rebind)

    assert app.dependency_overrides is original
    assert get_llm not in app.dependency_overrides


def test_the_guard_leaves_the_overrides_of_the_earlier_tests_alone():
    """The guard restores the state it found - it does not empty the dict.

    A guard that cleared the dictionary would break every module that
    installs its stubs in a fixture of a wider scope.
    """
    app.dependency_overrides[get_llm] = lambda: object()
    try:

        def nothing():
            pass

        _run_the_guard(nothing)

        assert get_llm in app.dependency_overrides
    finally:
        app.dependency_overrides.pop(get_llm, None)
