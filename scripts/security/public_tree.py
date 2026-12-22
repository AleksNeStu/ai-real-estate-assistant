"""Keep local-only files and internal notes out of the public repository.

Two checks over what git tracks:

- a path `.gitignore` names is not tracked: secrets, editor settings, agent
  instructions and task files stay on the machine they belong to;
- no text refers to a tracker, a rule book or a task number that a reader of
  this repository cannot open. Say what the code does instead.

Usage:
    python scripts/security/public_tree.py

Exit codes: 0 clean, 1 something is in the wrong place, 2 git did not answer.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Written in two parts, so this file does not report itself.
INTERNAL = re.compile(
    r"\b(?:Ta"
    + r"sk #\d|TA"
    + r"SK-\d|Task"
    + r"Master|Ru"
    + r"le \d{1,3}\b|Kee"
    + r"Pass)"
)

# The past stays as it was written.
HISTORY = ("CHANGELOG.md",)


def _git(*arguments: str) -> list[str]:
    result = subprocess.run(
        ["git", "-c", "core.quotepath=off", *arguments],
        cwd=REPO_ROOT,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode not in (0, 1):
        print(result.stderr.strip(), file=sys.stderr)
        raise SystemExit(2)
    return result.stdout.splitlines()


def private_paths() -> list[str]:
    """Tracked files that .gitignore says are not for the repository."""
    return _git("ls-files", "--cached", "--ignored", "--exclude-standard")


def internal_references(paths: list[str] | None = None) -> list[str]:
    """`file:line: text` for every reference a reader cannot follow."""
    found = []
    for path in paths if paths is not None else _git("ls-files"):
        file = REPO_ROOT / path
        if path in HISTORY or not file.is_file() or file.stat().st_size > 2_000_000:
            continue
        content = file.read_bytes()
        if b"\x00" in content[:4096]:
            continue
        for number, line in enumerate(
            content.decode("utf-8", "replace").splitlines(), 1
        ):
            if INTERNAL.search(line):
                found.append(f"{path}:{number}: {line.strip()[:120]}")
    return found


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    paths, references = private_paths(), internal_references()
    if paths:
        print("Tracked, but .gitignore says they are local (git rm --cached <path>):")
        print("".join(f"  {path}\n" for path in paths))
    if references:
        print("References a reader of this repository cannot follow:")
        print("".join(f"  {line}\n" for line in references))
    if not paths and not references:
        print("The public tree is clean.")
    return 1 if paths or references else 0


if __name__ == "__main__":
    sys.exit(main())
