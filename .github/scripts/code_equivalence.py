#!/usr/bin/env python3
"""Has the CODE of a commit passed CI? (the release gate's question)

WHY THIS EXISTS
---------------
`ci.yml` runs on pushes to `main` and `dev`, but it IGNORES the documentation
(`paths-ignore: **.md, docs/**, .gitignore, LICENSE`). A commit that touches
only those paths therefore has NO CI run of its own.

The release gate (`publish-ghcr.yml` -> `ci-check`, `deploy-selfhosted.yml` ->
`ci-check`) has to answer the same question for such a commit: has THIS code
passed CI? The gate used to compare the two commits' TREE SHAs and to treat an
identical tree as "identical code". That comparison is wrong in the direction
that matters: a documentation-only commit has a DIFFERENT tree than the commit
it sits on, so the gate refused the verdict it was written to inherit, and a
release was blocked by a change to a README.

So the comparison is made where the question actually lives: the set of files
CI looks at. The ignore list is READ FROM `ci.yml` ITSELF (the `push`
trigger's `paths-ignore`), so the two can never drift apart, and the files
that list ignores are filtered out of both commits before they are compared.
Two commits whose remaining files are identical - same path, same mode, same
blob - hold the same code, and the earlier green verdict carries over.

The script FAILS CLOSED. Anything it cannot read - a truncated tree, a missing
`ci.yml`, a permission error, an unreadable run list - is "inconclusive", and
the caller publishes nothing.

USAGE (inside a workflow step; the token and the repo come from the env)

    GITHUB_TOKEN=$TOKEN python3 scripts/ci/code_equivalence.py <head>

EXIT CODES
    0  the code of <head> passed CI - the publish may continue
    1  it did not - nothing is published
    3  the verdict has not settled yet (CI is running, or its run has not
       appeared) - the caller waits and calls again
    2  inconclusive - nothing is published
"""

from __future__ import annotations

import base64
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN", "")
WORKFLOW = "ci.yml"
WORKFLOW_PATH = ".github/workflows/ci.yml"

GREEN, RED, INCONCLUSIVE, WAIT = 0, 1, 2, 3

# Everything that can go wrong while reading the API, and none of which is a
# verdict: a DNS failure, a dropped connection, a reset by the peer, a
# timeout, a malformed body. `OSError` covers `URLError` (and therefore
# `HTTPError`) as well as the socket errors urllib raises on its own -
# `RemoteDisconnected` is one of those and it is NOT a `URLError`, which is
# why the traceback it used to produce had to be caught here rather than
# there. The gate answers "inconclusive" and the caller publishes nothing.
READ_FAILURES = (
    OSError,
    http.client.HTTPException,
    ValueError,
    KeyError,
    RuntimeError,
)


def api(path: str) -> dict:
    request = urllib.request.Request(
        f"{API}{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def pattern_to_regex(pattern: str) -> re.Pattern[str]:
    """GitHub filter-pattern semantics -> a regex over a repository path.

    `**` matches any characters, `/` included; `*` matches any characters
    except `/`; `?` matches one character except `/`. A pattern without a `/`
    matches at ANY level (like .gitignore), so `LICENSE` matches `LICENSE` and
    `apps/LICENSE` alike.
    """
    out: list[str] = []
    index = 0
    while index < len(pattern):
        chunk = pattern[index:]
        if chunk.startswith("**/"):
            out.append("(?:.*/)?")
            index += 3
        elif chunk.startswith("**"):
            out.append(".*")
            index += 2
        elif pattern[index] == "*":
            out.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    if "/" not in pattern:
        out.insert(0, "(?:.*/)?")
    return re.compile("^" + "".join(out) + "$")


def ignored_paths(head_sha: str) -> list[str]:
    """The paths `ci.yml`'s push trigger ignores, read from `ci.yml` itself."""
    document = api(f"/repos/{REPO}/contents/{WORKFLOW_PATH}?ref={head_sha}")
    text = base64.b64decode(document["content"]).decode("utf-8")

    patterns: list[str] = []
    in_push = False
    push_indent = 0
    in_ignore = False
    for raw in text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if not in_push:
            # The `push:` trigger, not `pull_request:` - the gate inherits the
            # verdict of a PUSH run.
            if stripped == "push:":
                in_push = True
                push_indent = indent
            continue
        # The `push:` block ends at the first line that is not deeper than
        # `push:` itself. The `pull_request:` trigger that follows carries a
        # list of its own, and reading it as part of the push list would make
        # the gate ignore a path the push trigger does NOT ignore - the
        # permissive direction, which is the one that publishes unseen code.
        if stripped and not stripped.startswith("#") and indent <= push_indent:
            break
        if in_ignore:
            if stripped.startswith("- "):
                patterns.append(stripped[2:].strip().strip("'\""))
                continue
            in_ignore = False
        if stripped == "paths-ignore:":
            in_ignore = True
            continue
    if not patterns:
        raise RuntimeError(f"{WORKFLOW_PATH} declares no paths-ignore")
    return patterns


def changed_files(base: str, head: str) -> list[str]:
    """The paths that differ between two commits.

    The compare endpoint answers it in ONE call, and it answers it exactly:
    the files are the ones that changed, not a reconstruction from two trees.
    """
    comparison = api(f"/repos/{REPO}/compare/{base}...{head}")
    return [entry.get("filename", "") for entry in comparison.get("files", [])]


def same_code(base: str, head: str, ignores: list[re.Pattern[str]]) -> bool:
    """Do two commits hold the same CODE - the files CI looks at?

    The documentation is not code: CI ignores it, so a change to it leaves
    the code untouched. The comparison is the list of changed files, and it
    answers yes when every one of them is a file CI ignores.

    A comparison that cannot be made answers NO. The question is "are these
    the same code", and an unreadable answer is not a yes.
    """
    try:
        files = changed_files(base, head)
    except urllib.error.HTTPError:
        # GitHub refuses to compare commits that are too far apart. The
        # answer is then unknown, and unknown is not "the same code".
        return False
    except OSError:
        # A transport failure (a dropped connection, a DNS blip) is not an
        # answer about the code at all - it is a failure to read one. It
        # travels up to `main`, which reports "inconclusive"; swallowing it
        # here would turn a network hiccup into "not the same code" and the
        # gate would keep walking up the history for nothing.
        raise
    if len(files) >= 300:
        # GitHub caps the file list at 300; a diff that large certainly
        # changed the code, and the answer must not be a guess.
        return False
    return all(any(pattern.match(path) for pattern in ignores) for path in files)


def push_runs(head_sha: str) -> list[dict]:
    """Every PUSH run of the CI workflow for a commit, newest first."""
    runs = api(
        f"/repos/{REPO}/actions/workflows/{WORKFLOW}/runs"
        f"?head_sha={head_sha}&event=push&per_page=100"
    ).get("workflow_runs", [])
    runs.sort(key=lambda run: run.get("run_number", 0), reverse=True)
    return runs


def run_index() -> dict[str, dict]:
    """Every recent commit with a completed PUSH run of the CI workflow."""
    runs = api(
        f"/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?event=push&per_page=100"
    ).get("workflow_runs", [])
    index: dict[str, dict] = {}
    for run in runs:
        if run.get("event") != "push" or run.get("status") != "completed":
            continue
        sha = run.get("head_sha", "")
        if not sha:
            continue
        # A commit can have more than one push run (a re-run, a force push).
        # The newest one is the one that counts.
        if sha not in index or run.get("run_number", 0) > index[sha].get(
            "run_number", 0
        ):
            index[sha] = run
    return index


def ancestors(head: str, count: int = 50) -> list[str]:
    """The commits reachable from `head`, nearest first, `head` excluded.

    The repository's history is linear (the ruleset requires it), so this is
    the first-parent chain. One API call, not one per hop. The walk is
    bounded: a commit whose code was last tested fifty commits ago has not
    been tested in any sense the gate could rely on.
    """
    commits = api(f"/repos/{REPO}/commits?sha={head}&per_page={count}")
    return [
        commit.get("sha", "")
        for commit in commits
        if commit.get("sha") and commit.get("sha") != head
    ]


def completed_run_of(sha: str) -> dict | None:
    """The completed push run of one commit, if it has one.

    The index of recent runs covers the recent history. A commit older than
    the index is asked about directly, so a tag cut on an old commit is still
    judged against the run that commit really had.
    """
    for run in push_runs(sha):
        if run.get("status") == "completed":
            return run
    return None


def verdict(head: str) -> tuple[int, str]:
    ignores = [pattern_to_regex(pattern) for pattern in ignored_paths(head)]

    runs = push_runs(head)
    if runs:
        finished = [run for run in runs if run.get("status") == "completed"]
        if not finished:
            return WAIT, f"the CI of {head} is still running"
        green = [run for run in finished if run.get("conclusion") == "success"]
        if green:
            return GREEN, f"CI passed for {head} (run {green[0].get('id')})"
        return RED, (
            f"the CI of {head} did not succeed "
            f"({', '.join(str(run.get('conclusion')) for run in finished)})"
        )

    # No run of its own: CI ignores the documentation, so this commit touched
    # nothing CI runs on - unless its code really did change, in which case a
    # run is still on its way and the caller must wait for it.
    #
    # The verdict to inherit belongs to the closest ANCESTOR whose CODE is
    # the same. Taking the newest green run anywhere in the repository would
    # be wrong: a commit older than that run would be compared against code
    # that came after it. So the ancestors are walked from the nearest, and
    # the first one that carries the head's code carries the verdict - green
    # or red. A red ancestor with the same code is a real failure of this
    # code, and it must not be inherited as a green one.
    index = run_index()

    for ancestor in ancestors(head):
        base_run = index.get(ancestor) or completed_run_of(ancestor)
        if base_run is None:
            # This ancestor never ran CI - keep walking up.
            continue
        if not same_code(ancestor, head, ignores):
            # Its code is different, so its verdict is about other code. Keep
            # walking up to the ancestor that carries the head's code.
            continue
        if base_run.get("conclusion") == "success":
            return GREEN, (
                f"no CI run for {head}, but its code is identical to {ancestor}, "
                f"which passed CI (run {base_run.get('id')})"
            )
        return RED, (
            f"no CI run for {head}, but its code is identical to {ancestor}, "
            f"whose CI did not succeed ({base_run.get('conclusion')})"
        )
    return WAIT, (
        f"no CI run for {head} yet, and no ancestor of it carries the same code "
        f"with a CI run - the run for {head} is still to come"
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: code_equivalence.py <head>", file=sys.stderr)
        return INCONCLUSIVE
    head = sys.argv[1]
    if not REPO or not TOKEN:
        print("GITHUB_REPOSITORY and GITHUB_TOKEN are required", file=sys.stderr)
        return INCONCLUSIVE
    try:
        code, message = verdict(head)
    except READ_FAILURES as exc:
        print(f"ERROR: the code comparison could not be made: {exc}", file=sys.stderr)
        return INCONCLUSIVE
    if code == GREEN:
        print(message)
    elif code == WAIT:
        print(message, file=sys.stderr)
    else:
        print(f"ERROR: {message}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
