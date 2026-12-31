"""Nothing local and no internal reference reaches the public repository."""

import importlib.util
from pathlib import Path

import pytest

# A copy of this repository with pipelines of its own says so with this file.
own_pipelines = pytest.mark.skipif(
    (Path(__file__).resolve().parents[4] / ".downstream-copy").exists(),
    reason="guards the files and the deployment of the public repository",
)

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "security" / "public_tree.py"


@pytest.fixture
def guard():
    spec = importlib.util.spec_from_file_location("public_tree", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@own_pipelines
def test_the_repository_is_clean(guard):
    assert guard.private_paths() == []
    assert guard.internal_references() == []


# Put together at run time, or this file would report itself.
@pytest.mark.parametrize(
    "planted",
    [
        "see Ta" + "sk #1",
        "(TA" + "SK-017)",
        "Task" + "Master",
        "per Ru" + "le 5",
        "in Kee" + "Pass",
    ],
)
def test_a_reference_nobody_can_follow_is_found(guard, tmp_path, monkeypatch, planted):
    monkeypatch.setattr(guard, "REPO_ROOT", tmp_path)
    (tmp_path / "module.py").write_text(f"x = 1\n# {planted}\n", encoding="utf-8")

    assert guard.internal_references(["module.py"]) == [f"module.py:2: # {planted}"]


@pytest.mark.parametrize("innocent", ["a task # comment", "the rule of 72", "Rulebook", "task-1"])
def test_ordinary_words_pass(guard, tmp_path, monkeypatch, innocent):
    monkeypatch.setattr(guard, "REPO_ROOT", tmp_path)
    (tmp_path / "module.py").write_text(f"# {innocent}\n", encoding="utf-8")

    assert guard.internal_references(["module.py"]) == []
