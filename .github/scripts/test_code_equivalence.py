"""The pattern semantics and the verdict of `code_equivalence.py`.

GitHub's filter patterns are not glob patterns and not regexes: `**` crosses a
`/`, `*` does not, and a pattern without a `/` matches at ANY level. A wrong
translation here would either publish code CI never saw, or block a release
over a README - the two failures the gate exists to prevent, in opposite
directions. So the translation is pinned by tests.

The verdict is pinned too, against a fake GitHub: the gate has to inherit a
green verdict over a documentation-only commit, refuse a red one, and wait
when the commit's own run has not appeared yet.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import code_equivalence as gate
from code_equivalence import (
    GREEN,
    INCONCLUSIVE,
    RED,
    WAIT,
    pattern_to_regex,
)


def matches(pattern: str, path: str) -> bool:
    return bool(pattern_to_regex(pattern).match(path))


def test_a_pattern_without_a_slash_matches_at_any_level() -> None:
    assert matches("LICENSE", "LICENSE")
    assert matches("LICENSE", "apps/api/LICENSE")
    assert matches(".gitignore", "apps/web/.gitignore")
    assert not matches("LICENSE", "apps/api/LICENSE.md")


def test_double_star_crosses_a_slash_and_single_star_does_not() -> None:
    assert matches("docs/**", "docs/marketing/README.md")
    assert matches("docs/**", "docs/a/b/c.md")
    assert not matches("docs/*", "docs/marketing/README.md")
    assert matches("docs/*", "docs/README.md")


def test_a_double_star_extension_matches_at_any_depth() -> None:
    assert matches("**.md", "README.md")
    assert matches("**.md", "docs/marketing/README.md")
    assert matches("**.md", "apps/api/tests/unit/test_x.md")
    assert not matches("**.md", "apps/api/api/main.py")
    assert not matches("**.md", "docs/marketing/README.markdown")


def test_the_ignore_list_of_this_repository_covers_what_ci_ignores() -> None:
    # The four patterns ci.yml declares, and the files they must and must not
    # swallow.
    assert matches("**.md", "docs/marketing/show-hn.md")
    assert matches("docs/**", "docs/community/METRICS.md")
    assert not matches("docs/**", "apps/api/api/main.py")
    assert not matches("**.md", "apps/web/package.json")
    assert not matches(".gitignore", "apps/api/.gitignore.py")
    # A pattern without a slash matches at any level (gitignore semantics), so
    # this one DOES swallow a nested .gitignore - the same way CI's own filter
    # reads it.
    assert matches(".gitignore", "apps/api/.gitignore")


# --- the verdict, against a fake GitHub -------------------------------------
#
# The fake answers four kinds of call: the workflow file (base64), a tree, a
# list of commits, and a list of workflow runs. A commit is written as a
# short name, and its CODE is the set of paths it touched - the tree holds
# one blob per path.

CI_YML = b"""on:
  push:
    branches: [main, dev]
    paths-ignore:
      - '**.md'
      - 'docs/**'
"""

# A workflow whose `pull_request` trigger ignores a path the `push` trigger
# does not. The gate asks about PUSH runs, so it must read the push list
# alone: reading both would make it ignore a path CI actually runs on.
CI_YML_TWO_TRIGGERS = b"""on:
  push:
    branches: [main, dev]
    paths-ignore:
      - '**.md'
  pull_request:
    branches: [main, dev]
    paths-ignore:
      - '**.md'
      - 'assets/**'
"""


class FakeGitHub:
    """The endpoints the gate reads, from an in-memory repository.

    `trees` maps a commit to its files and their content. The compare
    endpoint answers "what differs between these two commits" from it, the
    way GitHub does - the NET difference between the two trees.
    """

    def __init__(
        self,
        trees: dict[str, dict[str, str]],
        runs: dict[str, list[dict]],
        order: list[str],
        workflow: bytes = CI_YML,
    ) -> None:
        self.trees = trees
        self.runs = runs
        self.order = order
        self.workflow = workflow

    def __call__(self, path: str) -> object:
        if "/contents/" in path:
            return {"content": __import__("base64").b64encode(self.workflow).decode()}
        if "/compare/" in path:
            span = path.split("/compare/", 1)[1].split("?", 1)[0]
            base = span.split("...", 1)[0]
            head = span.split("...", 1)[1]
            before = self.trees.get(base, {})
            after = self.trees.get(head, {})
            differing = [
                name
                for name in set(before) | set(after)
                if before.get(name) != after.get(name)
            ]
            return {"files": [{"filename": name} for name in sorted(differing)]}
        if "/commits?sha=" in path:
            sha = path.split("/commits?sha=", 1)[1].split("&", 1)[0]
            return [{"sha": name} for name in self.order if name != sha]
        if "/actions/workflows/" in path and "/runs" in path:
            if "head_sha=" in path:
                sha = path.split("head_sha=", 1)[1].split("&", 1)[0]
                return {"workflow_runs": self.runs.get(sha, [])}
            return {"workflow_runs": []}
        raise AssertionError(f"unexpected call: {path}")


def _run(run_id: int, conclusion: str | None, status: str = "completed") -> dict:
    return {
        "id": run_id,
        "run_number": run_id,
        "conclusion": conclusion,
        "status": status,
    }


def _verdict(fake: FakeGitHub, head: str) -> tuple[int, str]:
    original = gate.api
    gate.api = fake
    try:
        return gate.verdict(head)
    finally:
        gate.api = original


def test_a_green_run_of_its_own_is_the_verdict() -> None:
    fake = FakeGitHub(
        trees={"c1": {"apps/api/main.py": "a"}},
        runs={"c1": [_run(1, "success")]},
        order=["c1"],
    )
    code, message = _verdict(fake, "c1")
    assert code == GREEN
    assert "CI passed for c1" in message


def test_a_red_run_of_its_own_blocks() -> None:
    fake = FakeGitHub(
        trees={"c1": {"apps/api/main.py": "a"}},
        runs={"c1": [_run(1, "failure")]},
        order=["c1"],
    )
    code, message = _verdict(fake, "c1")
    assert code == RED
    assert "did not succeed" in message


def test_a_running_run_is_waited_for() -> None:
    fake = FakeGitHub(
        trees={"c1": {"apps/api/main.py": "a"}},
        runs={"c1": [_run(1, None, status="in_progress")]},
        order=["c1"],
    )
    code, message = _verdict(fake, "c1")
    assert code == WAIT
    assert "still running" in message


def test_a_documentation_only_commit_inherits_the_green_verdict() -> None:
    # c2 touched only the documentation, so CI never ran for it. Its code is
    # c1's code, so c1's green verdict carries over. This is the case the
    # whole-tree comparison got wrong.
    fake = FakeGitHub(
        trees={
            "c1": {"apps/api/main.py": "a"},
            "c2": {"apps/api/main.py": "a", "docs/marketing/README.md": "b"},
        },
        runs={"c1": [_run(1, "success")]},
        order=["c2", "c1"],
    )
    code, message = _verdict(fake, "c2")
    assert code == GREEN
    assert "identical to c1" in message


def test_a_documentation_only_commit_above_a_red_run_stays_red() -> None:
    # The inherited verdict is the ancestor's, whatever colour it is.
    fake = FakeGitHub(
        trees={
            "c1": {"apps/api/main.py": "a"},
            "c2": {"apps/api/main.py": "a", "docs/marketing/README.md": "b"},
        },
        runs={"c1": [_run(1, "failure")]},
        order=["c2", "c1"],
    )
    code, message = _verdict(fake, "c2")
    assert code == RED
    assert "identical to c1" in message


def test_a_commit_whose_code_changed_waits_for_its_own_run() -> None:
    # c2 changed the code, so a run for it is still to come. It must NOT
    # inherit c1's verdict: c1's verdict is about other code.
    fake = FakeGitHub(
        trees={
            "c1": {"apps/api/main.py": "a"},
            "c2": {"apps/api/main.py": "a", "apps/api/new.py": "b"},
        },
        runs={"c1": [_run(1, "success")]},
        order=["c2", "c1"],
    )
    code, message = _verdict(fake, "c2")
    assert code == WAIT
    assert "still to come" in message


def test_a_documentation_commit_above_unrelated_code_inherits_the_nearer_one() -> None:
    # c1 and c3 carry the same code; c2 changed it and c3 changed it back.
    # The nearest ancestor with the same code is c1 - the one that ran.
    fake = FakeGitHub(
        trees={
            "c1": {"apps/api/main.py": "a"},
            "c2": {"apps/api/main.py": "a", "apps/api/other.py": "b"},
            "c3": {"apps/api/main.py": "a", "docs/marketing/README.md": "c"},
        },
        runs={"c1": [_run(1, "success")]},
        order=["c3", "c2", "c1"],
    )
    code, message = _verdict(fake, "c3")
    assert code == GREEN
    assert "identical to c1" in message


def test_only_the_push_trigger_s_ignore_list_is_read() -> None:
    # `ci.yml` declares a `paths-ignore` under `push:` AND under
    # `pull_request:`. The gate asks about PUSH runs, so it must read the
    # push list alone - reading both would make it treat `assets/**` as
    # ignored, and a commit that changed only the assets would be published
    # without CI ever having looked at it.
    fake = FakeGitHub(
        trees={"c1": {"apps/api/main.py": "a"}},
        runs={},
        order=["c1"],
        workflow=CI_YML_TWO_TRIGGERS,
    )
    original = gate.api
    gate.api = fake
    try:
        patterns = gate.ignored_paths("c1")
    finally:
        gate.api = original
    assert patterns == ["**.md"]


def test_a_transport_failure_is_inconclusive_and_not_a_traceback() -> None:
    # A dropped connection is not a verdict about the code. The gate must
    # report "inconclusive" and exit with INCONCLUSIVE, so the caller waits
    # instead of publishing - and it must not die with a traceback, which the
    # caller would read as "the code did not pass CI".
    class BrokenGitHub:
        def __call__(self, _path: str) -> object:
            raise ConnectionResetError("connection reset by peer")

    original = gate.api
    gate.api = BrokenGitHub()
    argv = sys.argv
    sys.argv = ["code_equivalence.py", "c1"]
    try:
        code = gate.main()
    finally:
        gate.api = original
        sys.argv = argv
    assert code == INCONCLUSIVE


def test_a_transport_failure_does_not_become_a_code_comparison() -> None:
    # The same failure, one level down: the comparison of two commits is
    # unreadable, so it must not be answered "the code differs" - that
    # answer would send the gate walking up the history for no reason.
    fake = FakeGitHub(
        trees={"c1": {"apps/api/main.py": "a"}, "c2": {"apps/api/main.py": "a"}},
        runs={"c1": [_run(1, "success")]},
        order=["c2", "c1"],
    )

    class BrokenCompare:
        def __call__(self, path: str) -> object:
            if "/compare/" in path:
                raise ConnectionResetError("connection reset by peer")
            return fake(path)

    original = gate.api
    gate.api = BrokenCompare()
    try:
        with pytest.raises(ConnectionResetError):
            gate.verdict("c2")
    finally:
        gate.api = original
