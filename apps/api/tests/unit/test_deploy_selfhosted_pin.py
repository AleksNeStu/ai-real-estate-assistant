"""The deployment's own pin must have a restore point before it moves.

The roll of v5.7.3 wrote the pin and lost the backup: the log of the
successful deploy says "WARNING: the previous .env could not be backed up",
and the pin write that followed went through anyway. The .env the pin lives
in is the deployment's own secret file, so the write moved it without a
restore point.

The cause is the deployment directory. It usually belongs to another
account: the deploy user reads the compose file and the .env next to it,
but cannot write into the directory - the delivery of the privileged list
already died there with "Permission denied" and was moved to the deploy
user's home for that reason. A copy placed in that directory therefore
never lands, and the pin write has to ask for root to move at all.

This test runs the pin block itself, with the copy that cannot be placed,
and asks the only question that matters: is there a restore point that
holds the .env as it was before the pin moved?
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

# A copy of this repository with pipelines of its own says so with this file.
own_pipelines = pytest.mark.skipif(
    (Path(__file__).resolve().parents[4] / ".downstream-copy").exists(),
    reason="guards the files and the deployment of the public repository",
)

WORKFLOW = ".github/workflows/deploy-selfhosted.yml"

# The .env as it stands before the roll. The pin names the version the
# stack is on; the rest is the deployment's own secrets.
ENV_BEFORE = "SECRET=keepme\nAIRE_IMAGE_TAG=5.7.3\n"

# The tag the roll puts in.
TAG = "9.9.9"

# The shells that are tried, in order. `bash` on the Windows PATH is the
# WSL launcher, which does not see the Windows filesystem - the Git Bash
# that ships with Git does.
BASH_CANDIDATES = (
    "bash",
    r"C:\Program Files\Git\bin\bash.exe",
    r"C:\Program Files (x86)\Git\bin\bash.exe",
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _pin_block() -> str:
    """The part of the roll that moves the deployment's own pin."""
    text = (_repo_root() / WORKFLOW).read_text(encoding="utf-8")
    start = text.index('PIN_FILE="$DEPLOY_PATH/.env"')
    end = text.index('docker compose -f "$COMPOSE_FILE" up -d', start)
    return text[start:end]


def _a_bash_that_sees_this_filesystem() -> str | None:
    """A bash that can read and write where this test runs.

    The check is a real write: a shell that cannot see this filesystem
    would answer "no file" for a path that is right here, and the test
    would pass for the wrong reason.
    """
    for candidate in BASH_CANDIDATES:
        resolved = shutil.which(candidate) or (candidate if Path(candidate).exists() else None)
        if resolved is None:
            continue
        directory = Path(tempfile.mkdtemp(prefix="pin-probe-"))
        probe = directory / "probe"
        try:
            subprocess.run(
                [resolved, "-c", 'printf x > "$1"', "_", probe.as_posix()],
                capture_output=True,
                check=False,
            )
            if probe.exists() and probe.read_text(encoding="utf-8") == "x":
                return resolved
        except OSError:
            continue
        finally:
            shutil.rmtree(directory, ignore_errors=True)
    return None


def _run_the_pin_block(
    bash: str, root: Path, *, copy_breaks: bool, root_breaks: bool
) -> Path | None:
    """Run the pin block and answer: where did the restore point land?"""
    deploy = root / "deploy"
    home = root / "home"
    deploy.mkdir(exist_ok=True)
    home.mkdir(exist_ok=True)
    (deploy / ".env").write_text(ENV_BEFORE, encoding="utf-8")

    # The broken tools are shell functions: a function wins over the PATH
    # lookup, and it behaves the same on every platform.
    stubs = ""
    if copy_breaks:
        stubs += "cp() { return 1; }\n"
    if root_breaks:
        stubs += "sudo() { return 1; }\n"

    # The variables are set inside the script: Git Bash rewrites HOME from
    # its own passwd entry, so an environment variable would not survive.
    script = (
        "set -euo pipefail\n"
        + stubs
        + f'DEPLOY_PATH="{deploy.as_posix()}"\n'
        + f'HOME="{home.as_posix()}"\n'
        + f'IMAGE_TAG="{TAG}"\n'
        + _pin_block()
    )
    subprocess.run([bash, "-c", script], capture_output=True, check=False)

    points = sorted(deploy.glob(".env.bak-*")) + sorted(home.glob(".aire-env-backup-*"))
    for point in points:
        if point.read_text(encoding="utf-8") == ENV_BEFORE:
            return point
    return None


@pytest.fixture(scope="module")
def bash() -> str:
    found = _a_bash_that_sees_this_filesystem()
    if found is None:
        pytest.skip("no shell on this machine sees the filesystem this test runs in")
    return found


@own_pipelines
def test_the_pin_keeps_a_restore_point_when_the_copy_cannot_be_placed(
    bash: str, tmp_path: Path
) -> None:
    """A restore point survives the copy that could not be placed.

    Three cases: everything works, the copy fails, and the copy fails and
    root is not there either. In every one of them the .env as it was
    before the roll must still exist somewhere - that is the difference
    between a pin that moved and a pin that moved reversibly.
    """
    for copy_breaks, root_breaks in ((False, False), (True, False), (True, True)):
        root = tmp_path / f"case-{copy_breaks}-{root_breaks}"
        root.mkdir()
        landed = _run_the_pin_block(bash, root, copy_breaks=copy_breaks, root_breaks=root_breaks)
        assert landed is not None, (
            "the pin moved with no restore point: the copy that could not be "
            f"placed (copy_breaks={copy_breaks}, root_breaks={root_breaks}) "
            "took the .env with it"
        )


@own_pipelines
def test_the_last_resort_is_the_deploy_users_own_home(bash: str, tmp_path: Path) -> None:
    """With neither the directory nor root available, the home is the last resort.

    The deployment directory belongs to another account and root may not be
    there either, so the deploy user's own home is the one place the copy
    is guaranteed to land. That rung is the one the v5.7.3 roll was missing.
    """
    root = tmp_path / "the-last-resort"
    root.mkdir()
    landed = _run_the_pin_block(bash, root, copy_breaks=True, root_breaks=True)
    assert landed is not None, "no restore point at all"
    assert landed.name.startswith(".aire-env-backup-"), (
        f"the restore point landed in {landed.name} instead of the deploy user's home"
    )
    assert landed.parent.name == "home"


@own_pipelines
def test_the_pin_itself_still_moves(bash: str, tmp_path: Path) -> None:
    """The pin still names the version that was rolled - the fix changed nothing else."""
    root = tmp_path / "the-pin"
    root.mkdir()
    _run_the_pin_block(bash, root, copy_breaks=False, root_breaks=False)
    env_after = (root / "deploy" / ".env").read_text(encoding="utf-8")
    assert f"AIRE_IMAGE_TAG={TAG}" in env_after
    assert "SECRET=keepme" in env_after
