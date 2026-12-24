"""Everything the running application writes lies under one directory.

APP_STATE_DIR names it. Without it the files stay where they have always been: in
the directory the process was started in, now spelled out as an absolute path.
"""

import ast
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

API = Path(__file__).resolve().parents[2]
REPOSITORY = API.parents[1]

# What writes, and the file or directory it writes, as it was before the setting.
WRITERS = {
    "settings.data_dir": "data",
    "settings.assets_dir": "assets",
    "settings.uploads_dir": "uploads",
    "settings.chroma_dir": "chroma_db",
    "settings.auth_storage_dir": ".auth",
    "the database": "data/auth.db",
    "the audit log": "data/audit",
    "the audit log of the connectors": "logs/mcp_audit",
    "the retention of that log": "logs/mcp_audit",
    "the codes of the e-mail sign-in": ".auth",
    "the preferred models": ".preferences",
    "the documents": "uploads/documents",
    "the avatars": "uploads/avatars",
    "the avatars of a deleted account": "uploads/avatars",
    "the catalogue cache": ".app_cache/properties.json",
    "the previous catalogue cache": ".app_cache/properties_prev.json",
    "the exchange rates": "cache/fx_rates",
    "the register exports": "cache/rcn",
    "the classification metrics": "data/classification_metrics.db",
    "the context metrics": "data/context_metrics.db",
    "the chat sessions": "data/sessions.db",
    "the session statistics": ".analytics",
    "the alerts": ".alerts",
    "the alerts of the scheduler": ".alerts",
    "the saved searches": ".user_data",
    "the vector store of the seeders": "chroma_db",
}

PROBE = """
import json
from unittest.mock import MagicMock
from sqlalchemy.engine import make_url
from agents.classification_metrics import METRICS_DB_PATH
from ai.context_metrics import CONTEXT_METRICS_DB_PATH
from ai.memory import CONNECTION_STRING, get_session_history
from analytics.session_tracker import SessionTracker
from api.audit import AuditLogger
from api.routers.profile import _AVATAR_UPLOAD_DIR
from config.settings import settings
from data.rcn.rcn_client import DEFAULT_CACHE_DIR
from db.database import get_database_url
from mcp.audit import MCPAuditLogger
from mcp.retention import MCPAuditRetention
from models.user_model_preferences import MODEL_PREFS_MANAGER
from notifications.alert_manager import AlertManager
from notifications.scheduler import NotificationScheduler
from services.account_data import AVATARS
from services.document_storage import DocumentStorageService
from services.fx_rates import CurrencyConverter
from utils import property_cache
from utils.auth_storage import AuthStorage
from utils.saved_searches import SavedSearchManager
from vector_store.chroma_store.store import ChromaPropertyStore

ChromaPropertyStore._create_embeddings = lambda *_: None
get_session_history("probe").add_user_message("hello")
SessionTracker("probe").finalize_session()
SessionTracker.get_aggregate_stats()
print("PATHS" + json.dumps({
    "settings.data_dir": str(settings.data_dir),
    "settings.assets_dir": str(settings.assets_dir),
    "settings.uploads_dir": str(settings.uploads_dir),
    "settings.chroma_dir": str(settings.chroma_dir),
    "settings.auth_storage_dir": str(settings.auth_storage_dir),
    "the database": make_url(get_database_url()).database,
    "the audit log": str(AuditLogger()._log_dir),
    "the audit log of the connectors": str(MCPAuditLogger()._log_dir),
    "the retention of that log": str(MCPAuditRetention()._log_dir),
    "the codes of the e-mail sign-in": str(AuthStorage().storage_path),
    "the preferred models": str(MODEL_PREFS_MANAGER.storage_path),
    "the documents": str(DocumentStorageService().storage_path),
    "the avatars": str(_AVATAR_UPLOAD_DIR),
    "the avatars of a deleted account": str(AVATARS),
    "the catalogue cache": str(property_cache.CACHE_FILE),
    "the previous catalogue cache": str(property_cache.PREV_CACHE_FILE),
    "the exchange rates": str(CurrencyConverter()._cache_dir),
    "the register exports": str(DEFAULT_CACHE_DIR),
    "the classification metrics": str(METRICS_DB_PATH),
    "the context metrics": str(CONTEXT_METRICS_DB_PATH),
    "the chat sessions": make_url(CONNECTION_STRING).database,
    "the session statistics": str(SessionTracker("probe").storage_path),
    "the alerts": str(AlertManager(MagicMock()).storage_path),
    "the alerts of the scheduler": str(NotificationScheduler(MagicMock())._storage_path_alerts),
    "the saved searches": str(SavedSearchManager().storage_path),
    "the vector store of the seeders": str(ChromaPropertyStore().persist_directory),
}))
"""


def _paths(cwd: Path, **environment: str) -> dict[str, Path]:
    """Start the application in a process of its own and ask it where it writes."""
    clean = {
        name: value
        for name, value in os.environ.items()
        if name not in {"APP_STATE_DIR", "DATABASE_URL"} and not name.endswith("_DIR")
    }
    done = subprocess.run(
        [sys.executable, "-c", PROBE],
        cwd=cwd,
        env={
            **clean,
            "ENVIRONMENT": "development",
            "PYTHONPATH": str(API),
            "PYTHONIOENCODING": "utf-8",
            **environment,
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert done.returncode == 0, done.stderr[-3000:]
    told = next(line for line in done.stdout.splitlines() if line.startswith("PATHS"))
    return {name: Path(path) for name, path in json.loads(told[len("PATHS") :]).items()}


def test_without_the_setting_every_path_stays_where_it_was(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    assert paths == {writer: tmp_path / relative for writer, relative in WRITERS.items()}


def test_every_path_lies_under_the_state_directory(tmp_path: Path) -> None:
    started_in, state = tmp_path / "read_only", tmp_path / "volume" / "state"
    started_in.mkdir()
    paths = _paths(started_in, APP_STATE_DIR=str(state))
    assert paths == {writer: state / relative for writer, relative in WRITERS.items()}
    assert list(started_in.rglob("*")) == []
    assert (state / "data" / "sessions.db").is_file()


def test_a_path_of_its_own_wins(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from api.audit import AuditLogger
    from config.settings import AppSettings
    from mcp.audit import MCPAuditLogger
    from mcp.retention import MCPAuditRetention
    from vector_store.chroma_store.store import ChromaPropertyStore

    monkeypatch.setattr(ChromaPropertyStore, "_create_embeddings", lambda *_: None)
    monkeypatch.setenv("APP_STATE_DIR", str(tmp_path / "state"))
    for name in ("CHROMA_DIR", "AUTH_STORAGE_DIR", "AUDIT_LOG_DIR", "MCP_AUDIT_LOG_DIR"):
        monkeypatch.setenv(name, str(tmp_path / name))

    settings = AppSettings()
    assert settings.chroma_dir == tmp_path / "CHROMA_DIR"
    # The seeders fill the store the application reads.
    assert ChromaPropertyStore().persist_directory == settings.chroma_dir
    assert Path(settings.auth_storage_dir) == tmp_path / "AUTH_STORAGE_DIR"
    assert AuditLogger()._log_dir == tmp_path / "AUDIT_LOG_DIR"
    assert MCPAuditLogger()._log_dir == tmp_path / "MCP_AUDIT_LOG_DIR"
    assert MCPAuditRetention()._log_dir == tmp_path / "MCP_AUDIT_LOG_DIR"
    assert not (tmp_path / "state").exists()


def test_a_relative_path_of_its_own_is_taken_under_the_state_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from config.state import state_path

    monkeypatch.setenv("APP_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("AUDIT_LOG_DIR", "logs/audit")
    assert state_path("data/audit", env="AUDIT_LOG_DIR") == tmp_path / "logs" / "audit"


@pytest.mark.parametrize("blank", ["", "  "])
def test_a_blank_variable_is_no_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, blank: str
) -> None:
    """Compose hands an unset variable over as an empty one."""
    from config.state import state_dir, state_path

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_STATE_DIR", blank)
    monkeypatch.setenv("AUDIT_LOG_DIR", blank)
    assert state_dir() == Path.cwd()
    assert state_path("data/audit", env="AUDIT_LOG_DIR") == Path.cwd() / "data" / "audit"


def test_the_settings_show_the_state_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from config.settings import AppSettings

    monkeypatch.setenv("APP_STATE_DIR", str(tmp_path))
    assert AppSettings().app_state_dir == tmp_path


@pytest.mark.asyncio
async def test_a_document_is_found_after_the_state_has_moved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The database names a document by its place in the state, not on the machine."""
    from io import BytesIO

    from fastapi import UploadFile

    from services.document_storage import DocumentStorageService

    monkeypatch.setenv("APP_STATE_DIR", str(tmp_path / "before"))
    name, _, _ = await DocumentStorageService().save_file(
        "user-1", UploadFile(file=BytesIO(b"%PDF"), filename="offer.pdf")
    )
    assert not Path(name).is_absolute()

    (tmp_path / "before").rename(tmp_path / "after")
    monkeypatch.setenv("APP_STATE_DIR", str(tmp_path / "after"))
    storage = DocumentStorageService()
    assert await storage.read_file(name) == b"%PDF"
    await storage.delete_file(name)
    assert not list((tmp_path / "after").rglob("*.pdf"))


# --- the image and the stack that start it ------------------------------------


def test_the_self_hosted_stack_writes_only_to_its_mounts() -> None:
    stack = yaml.safe_load(
        (REPOSITORY / "deploy" / "docker-compose.selfhosted.yml").read_text(encoding="utf-8")
    )
    backend = stack["services"]["backend"]
    environment = dict(entry.split("=", 1) for entry in backend["environment"])
    mounts = [volume.split(":")[1] for volume in backend["volumes"]]

    assert backend["read_only"] == "${AIRE_READ_ONLY:-true}"
    assert [entry.split(":")[0] for entry in backend["tmpfs"]] == ["/tmp"]
    assert environment["APP_STATE_DIR"] in mounts
    # An installation that upgrades finds its files where they are.
    assert environment["DATABASE_URL"] == "sqlite+aiosqlite:////app/state/auth.db"
    assert environment["AUDIT_LOG_DIR"] == "/app/state/audit"
    assert environment["CHROMA_DIR"] == "/app/chroma_db"
    assert mounts == ["/app/state", "/app/chroma_db"]


def test_the_bundled_model_is_not_hidden_by_a_mount_over_tmp() -> None:
    """fastembed keeps its models in the temporary directory unless it is told otherwise."""
    lines = (
        (REPOSITORY / "deploy" / "docker" / "Dockerfile.backend").read_text("utf-8").splitlines()
    )
    named = lines.index("ENV FASTEMBED_CACHE_PATH=/app/.cache/fastembed")
    assert named < lines.index("RUN python /tmp/prebundle_fastembed.py")


# --- no new path of this kind -------------------------------------------------

# The commands of a maintainer run in a checkout, not in the container.
NOT_THE_APPLICATION = {"tests", "scripts", "tools", "assets", "docs", "migrations"}

# Read, never written.
READ_ONLY = {
    ("mcp/allowlist_validator.py", "config/mcp_allowlist.yaml"),
    ("config/settings/models.py", ".env"),
    ("data/excel_loader.py", "getcwd()"),
}

_NAMES = ("dir", "path", "file", "root", "directory", "folder")
_WRITERS = {"Path", "open", "mkdir", "makedirs", "connect", "join"}


def _is_relative_path(node: ast.AST | None) -> bool:
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return False
    text = node.value
    if not text or "://" in text or any(char.isspace() for char in text):
        return False
    return not text.startswith(("/", "~", "{", "<", "*")) and (
        "/" in text or text.startswith(".") or text.endswith((".db", ".json", ".csv"))
    )


def _names_a_path(name: str) -> bool:
    return any(part in _NAMES for part in name.lower().split("_"))


def _choices(node: ast.AST | None) -> Iterator[ast.AST | None]:
    """The value itself, or each value of `given or "a/default"`."""
    if isinstance(node, ast.BoolOp):
        for value in node.values:
            yield from _choices(value)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "str":
        for value in node.args:
            yield from _choices(value)
    else:
        yield node


def _relative_paths(source: str) -> Iterator[tuple[int, str]]:
    """Every place that takes a path relative to the directory of the process."""
    for node in ast.walk(ast.parse(source)):
        found: list[ast.AST | None] = []
        if isinstance(node, ast.Call):
            called = node.func.attr if isinstance(node.func, ast.Attribute) else ""
            called = node.func.id if isinstance(node.func, ast.Name) else called
            if called in {"getcwd", "cwd"}:
                yield node.lineno, f"{called}()"
            if called in _WRITERS and node.args:
                found.append(node.args[0])
            if called in {"getenv", "get"} and len(node.args) == 2:
                name = node.args[0]
                if isinstance(name, ast.Constant) and _names_a_path(str(name.value)):
                    found.append(node.args[1])
            found += [word.value for word in node.keywords if _names_a_path(word.arg or "")]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            arguments = node.args
            positional = [*arguments.posonlyargs, *arguments.args]
            values = [None] * (len(positional) - len(arguments.defaults)) + [*arguments.defaults]
            pairs = [*zip(positional, values, strict=True)]
            pairs += [*zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True)]
            found += [value for argument, value in pairs if _names_a_path(argument.arg)]
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(target, ast.Name) and _names_a_path(target.id) for target in targets):
                found.append(node.value)
        for value in [choice for given in found for choice in _choices(given)]:
            if _is_relative_path(value):
                assert isinstance(value, ast.Constant)
                yield value.lineno, str(value.value)


@pytest.mark.parametrize(
    "source",
    [
        'CACHE = Path("cache/rates")',
        'def __init__(self, storage_path: str = ".alerts"): ...',
        'def load(*, cache_dir=".cache"): ...',
        'Path(os.getenv("AUDIT_LOG_DIR", "data/audit"))',
        '_UPLOAD_DIR = "uploads/avatars"',
        'os.path.join(os.getcwd(), "data")',
        'Path.cwd() / "data"',
        'os.makedirs("uploads/avatars", exist_ok=True)',
        'open("state.json", "w")',
        'sqlite3.connect("data/metrics.db")',
        'AlertManager(service, storage_path=".alerts")',
        'def __init__(self, storage_path_alerts: str = ".alerts"): ...',
        'Path(given or str(named or "uploads/documents"))',
    ],
)
def test_the_audit_sees_a_relative_path(source: str) -> None:
    assert list(_relative_paths(source))


def test_every_path_is_taken_from_the_state_directory() -> None:
    sources = [API / "extensions.py"]
    for package in API.iterdir():
        if package.name.startswith(".") or package.name in NOT_THE_APPLICATION:
            continue
        if (package / "__init__.py").is_file():
            sources += package.rglob("*.py")
    assert len(sources) > 300, "the audit looks in the wrong place"

    left = []
    for path in sources:
        name = path.relative_to(API).as_posix()
        if name == "config/state.py":
            continue
        for line, value in _relative_paths(path.read_text(encoding="utf-8")):
            if (name, value) not in READ_ONLY:
                left.append(f"{name}:{line} {value}")
    assert not left, "take these from config.state.state_path:\n" + "\n".join(left)
