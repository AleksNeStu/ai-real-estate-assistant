"""A migration must leave the version that is still running able to work.

During an upgrade the old version serves requests on the new schema, and after
a rollback it serves all of them. So a table or a column goes in two releases:
the first stops using it, a later one drops it - and says since when it is
unused, in a line of the migration: `# unused since 5.17.0`.
"""

import ast
import re
from pathlib import Path

import pytest

VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"
BREAKS = {"drop_table", "drop_column", "rename_table"}
NAMED = re.compile(r"# unused since \d+\.\d+")


def breaking_calls(source: str) -> list[str]:
    """What `upgrade()` takes away from the version before it."""
    if NAMED.search(source):
        return []
    upgrade = next(
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "upgrade"
    )
    found = []
    for node in ast.walk(upgrade):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        renames = any(keyword.arg == "new_column_name" for keyword in node.keywords)
        if node.func.attr in BREAKS or renames:
            found.append(node.func.attr)
        elif node.func.attr == "add_column" and _demands_a_value(node):
            found.append("add_column")
    return found


def _demands_a_value(add_column: ast.Call) -> bool:
    """The old version inserts rows without the column, so it needs a default."""
    column = add_column.args[-1]
    options = {k.arg: ast.unparse(k.value) for k in getattr(column, "keywords", [])}
    return options.get("nullable") == "False" and "server_default" not in options


@pytest.mark.parametrize("path", sorted(VERSIONS.glob("*.py")), ids=lambda path: path.stem[16:28])
def test_the_running_version_survives_the_upgrade(path):
    assert breaking_calls(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "step",
    [
        "op.drop_column('users', 'phone')",
        "op.drop_table('users')",
        "op.alter_column('users', 'phone', new_column_name='tel')",
        "op.add_column('users', sa.Column('tel', sa.String(), nullable=False))",
    ],
)
def test_a_step_that_breaks_it_is_found_and_can_be_explained(step):
    assert breaking_calls(f"def upgrade():\n    {step}\n")
    assert not breaking_calls(f"def upgrade():\n    # unused since 5.17.0\n    {step}\n")
