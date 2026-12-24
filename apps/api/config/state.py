"""Where the application writes.

One directory holds everything a running application keeps: the database, the vector
index, the logs, the uploads and the caches. APP_STATE_DIR names it, and with it the
rest of the file system may be read-only. Without it the files stay where they have
always been: in the directory the process was started in - /app in the image, apps/api
by hand, the root of the repository with the local launcher.

Every path the application writes comes from here.
"""

import os
from pathlib import Path


def state_dir() -> Path:
    """The directory of the state, as an absolute path."""
    named = os.getenv("APP_STATE_DIR", "").strip()
    return Path.cwd() / Path(named).expanduser()


def state_path(relative: str, env: str | None = None) -> Path:
    """A file or a directory of the state.

    Args:
        relative: Its place in the state directory
        env: The variable that gives it a place of its own. An absolute path stands
            as it is, a relative one is taken under the state directory.
    """
    named = os.getenv(env, "").strip() if env else ""
    return state_dir() / Path(named or relative).expanduser()


def state_name(path: Path) -> str:
    """The name to remember a file by: its place in the state, not on the machine.

    `state_path` finds the file again, also after the state has moved.
    """
    root = state_dir()
    return str(path.relative_to(root) if path.is_relative_to(root) else path)
