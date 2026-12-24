"""The numbers the project publishes, collected from the repository itself.

A count on a public surface is a claim, and a claim rots. "19 LLM providers"
was true for a week and then the registry grew; "9 deployment targets" was
true until a recipe was added. This script reads the numbers off the files
that carry them, so the published snapshot is a reading rather than a
remembering.

Three kinds of number, and they are kept apart:

- **The product's own numbers** — the providers in the registry, the hosts in
  the deployment index, the recipes in the folder, the workflows in
  ``.github/workflows``. They are read from the files, they are the same on
  every machine, and ``--check`` asserts them against those files, so they
  cannot go stale.
- **The accuracy of the price analysis** — what ``services.deed_backtest`` wrote,
  county by county, and how many counties the register can answer for. Read and
  checked the same way.
- **The community's numbers** — stars, forks, watchers, open issues. They
  change by the hour and only the platform knows them, so they are measured
  when the script runs, stamped with the date they were measured, and shown
  with that date. A missing measurement is written as ``null`` - never as a
  zero.

Usage:
    python scripts/metrics/collect_metrics.py            # write the snapshot
    python scripts/metrics/collect_metrics.py --check     # fail when it drifted
    python scripts/metrics/collect_metrics.py --offline   # skip the community numbers
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_APP = REPO_ROOT / "apps" / "web"

# The snapshot the web app reads. It lives inside the app so the page can
# import it without reaching outside its own project root.
SNAPSHOT = WEB_APP / "src" / "lib" / "metrics" / "data.json"

# The public repository the community numbers come from.
REPOSITORY = "AleksNeStu/ai-real-estate-assistant"

# The provider registry - the one list of providers.
PROVIDER_REGISTRY = REPO_ROOT / "apps" / "api" / "models" / "provider_factory.py"

# The deployment index and the architecture index - the two matrices.
DEPLOY_INDEX = REPO_ROOT / "docs" / "deployment" / "README.md"
DEPLOY_DIR = REPO_ROOT / "docs" / "deployment"
ARCH_INDEX = REPO_ROOT / "docs" / "architecture" / "llm-integration.md"

# The workflows, the compose files and the locales.
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
COMPOSE_DIR = REPO_ROOT / "deploy" / "compose"
MESSAGES_DIR = WEB_APP / "messages"

# The measured accuracy, and the counties the register names.
RCN_DIR = REPO_ROOT / "apps" / "api" / "data" / "rcn"
WARSAW, KRAKOW = "1465", "1261"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _section(text: str, heading: str) -> str:
    """The body of one markdown section, up to the next section of any level."""
    marker = f"## {heading}"
    if marker not in text:
        raise RuntimeError(f"The section {marker!r} is gone from the document.")
    body = text.split(marker, 1)[1]
    for level in ("### ", "## ", "# "):
        cut = body.find(f"\n{level}")
        if cut != -1:
            body = body[:cut]
    return body


def _dict_block(source: str, name: str) -> dict[str, str]:
    """The entries of one ``_NAME: Dict[...] = { ... }`` block, as a dict."""
    match = re.search(rf"{re.escape(name)}\s*:\s*Dict\[.*?\]\s*=\s*\{{", source)
    if not match:
        raise RuntimeError(f"The block {name!r} is gone from the registry.")
    body = source[match.end() :]
    depth = 1
    for index, character in enumerate(body):
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth == 0:
                body = body[:index]
                break
    entries: dict[str, str] = {}
    for key, value in re.findall(r'"([a-z0-9_]+)"\s*:\s*([^,\n]+)', body):
        entries[key] = value.strip().strip('"')
    return entries


def _table_rows(section: str, first_cell: str = "") -> list[list[str]]:
    """The body rows of the first table in a section, as lists of cells."""
    lines = section.split("\n")
    start = next(
        (index for index, line in enumerate(lines) if line.startswith("|")), None
    )
    if start is None:
        raise RuntimeError("The section no longer carries a table.")
    rows: list[list[str]] = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        rows.append(cells)
    if not rows:
        raise RuntimeError("The section's table is empty.")
    if first_cell and rows[0][0] != first_cell:
        raise RuntimeError(
            f"The table's first column is {rows[0][0]!r}, not {first_cell!r}."
        )
    return rows


def provider_count() -> int:
    """How many providers the registry holds."""
    return len(_dict_block(_read(PROVIDER_REGISTRY), "_PROVIDER_MODULES"))


def local_provider_count() -> int:
    """How many of them run on the machine and need no key."""
    source = _read(PROVIDER_REGISTRY)
    modules = _dict_block(source, "_PROVIDER_MODULES")
    keyed = _dict_block(source, "_PROVIDER_KEY_MAP")
    return len(modules) - len(keyed)


def deployment_targets() -> tuple[int, int]:
    """How many targets the index names, and how many the CI deploys.

    The source is the review matrix - the table that says how far each
    recipe has been carried, not only which host there is.
    """
    section = _section(_read(DEPLOY_INDEX), "The review matrix")
    rows = _table_rows(section, "Host")
    ci_column = next(index for index, cell in enumerate(rows[0]) if "CI" in cell)
    ci_driven = 0
    for row in rows[1:]:
        verdict = row[ci_column].lstrip("* ").lower()
        if verdict.startswith("yes"):
            ci_driven += 1
    return len(rows) - 1, ci_driven


def provider_surfaces() -> int:
    """How many operational surfaces a provider has to reach."""
    section = _section(_read(ARCH_INDEX), "The review matrix")
    rows = _table_rows(section)
    return len(rows) - 1


def deployment_recipes() -> int:
    """How many recipes the folder holds."""
    return len([path for path in DEPLOY_DIR.glob("*.md") if path.name != "README.md"])


def compose_files() -> int:
    """How many compose files the deployment ships."""
    return len(list(COMPOSE_DIR.glob("docker-compose*.yml")))


def workflows() -> int:
    """How many workflows the pipeline holds."""
    return len(list(WORKFLOWS_DIR.glob("*.yml")))


def languages() -> int:
    """How many languages the interface speaks."""
    return len(list(MESSAGES_DIR.glob("*.json")))


def accuracy() -> dict[str, Any]:
    """How close the price analysis gets, and where the register is silent."""
    measured = json.loads(_read(RCN_DIR / "accuracy.json"))
    register = json.loads(_read(RCN_DIR / "counties.json"))
    counties = measured["counties"]
    return {
        "measured_on": measured["measured_on"],
        "tested": measured["tested"],
        "counties": len(counties),
        "median_error": measured["median_error"],
        "within_20": measured["within_20"],
        "warsaw_error": counties[WARSAW]["median_error"],
        "krakow_error": counties[KRAKOW]["median_error"],
        "largest_error": max(county["median_error"] for county in counties.values()),
        "register_counties": len(register["names"]),
        "counties_without_town": len(register["without_town"]),
    }


def community_metrics() -> dict[str, Any]:
    """What the platform says about the repository right now.

    A number that could not be read is ``None`` - never a zero. A zero is a
    measurement; a missing one is not.
    """
    empty: dict[str, Any] = {
        "stars": None,
        "forks": None,
        "watchers": None,
        "open_issues": None,
    }
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPOSITORY}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "ai-real-estate-assistant",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            payload = json.loads(answer.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return empty
    return {
        "stars": payload.get("stargazers_count"),
        "forks": payload.get("forks_count"),
        "watchers": payload.get("subscribers_count"),
        "open_issues": payload.get("open_issues_count"),
    }


def collect(offline: bool = False) -> dict[str, Any]:
    """The whole snapshot."""
    targets, ci_driven = deployment_targets()
    providers = provider_count()
    local_providers = local_provider_count()
    measured_at = datetime.now(UTC).replace(microsecond=0).isoformat()

    return {
        "measured_at": measured_at,
        "source": "scripts/metrics/collect_metrics.py",
        "product": {
            "providers": providers,
            "local_providers": local_providers,
            "hosted_providers": providers - local_providers,
            "provider_surfaces": provider_surfaces(),
            "deployment_targets": targets,
            "ci_deploy_targets": ci_driven,
            "deployment_recipes": deployment_recipes(),
            "compose_files": compose_files(),
            "workflows": workflows(),
            "languages": languages(),
        },
        "accuracy": accuracy(),
        "community": (
            {
                "stars": None,
                "forks": None,
                "watchers": None,
                "open_issues": None,
            }
            if offline
            else community_metrics()
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail when the committed snapshot no longer matches the repository",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="do not read the community numbers from GitHub",
    )
    args = parser.parse_args()

    if args.check:
        if not SNAPSHOT.exists():
            print(f"FAIL  {SNAPSHOT} does not exist")
            return 1
        committed = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        fresh = collect(offline=True)
        # The community numbers move by the hour and are stamped with the
        # date they were measured, so only the numbers read from files are
        # compared here.
        drifted = [
            part
            for part in ("product", "accuracy")
            if committed.get(part) != fresh.get(part)
        ]
        for part in drifted:
            print(f"FAIL  the committed {part} no longer matches the repository:")
            print(f"  committed: {json.dumps(committed.get(part), sort_keys=True)}")
            print(f"  current:   {json.dumps(fresh.get(part), sort_keys=True)}")
        if drifted:
            return 1
        print("PASS  the committed metrics match the repository")
        return 0

    snapshot = collect(offline=args.offline)
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {SNAPSHOT}")
    print(json.dumps(snapshot["product"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
