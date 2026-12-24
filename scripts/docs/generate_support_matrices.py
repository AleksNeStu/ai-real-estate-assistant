"""Generate the two support matrices of the documentation.

``providers``: every LLM provider of the registry by the surfaces it has to
reach, in ``docs/architecture/llm-integration.md``. ``deployment``: every host
of the deployment index by how far it was carried, in
``docs/deployment/README.md``.

Both are read from the code, the workflows and the recipes, and written between
two markers. A cell names a file and a symbol, never a line number: a line moves
with every unrelated edit, and the check would then fail on a table that is
still true.

A cell is one of three things: the place, the reason there is none, or
``MISSING``. A table with a ``MISSING`` cell fails the check even when the
document carries it.

Usage:
    python scripts/docs/generate_support_matrices.py           # write the tables
    python scripts/docs/generate_support_matrices.py --check   # fail if they drifted
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "apps" / "api"
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
PROVIDER_DOC = REPO_ROOT / "docs" / "architecture" / "llm-integration.md"
DEPLOYMENT_DOC = REPO_ROOT / "docs" / "deployment" / "README.md"
KEY_GUIDE = REPO_ROOT / "docs" / "guides" / "local-development.md"

COMMAND = "python scripts/docs/generate_support_matrices.py"
MISSING = "**MISSING**"
NOT_PROVEN = "not proven here"
NO_KEY = "none: runs on your machine, no key"

# --- markdown ------------------------------------------------------------


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _section(text: str, heading: str) -> str:
    """The text under one heading, up to the next heading of its level or above."""
    level = len(heading) - len(heading.lstrip("#"))
    lines = text.split("\n")
    if heading not in lines:
        raise RuntimeError(f"The heading {heading!r} is gone from the document.")
    start = lines.index(heading) + 1
    end = start
    while end < len(lines) and not re.match(rf"#{{1,{level}}} ", lines[end]):
        end += 1
    return "\n".join(lines[start:end])


def _first_table(section: str) -> list[list[str]]:
    """The body rows of the first table in a section."""
    rows: list[list[str]] = []
    for line in section.split("\n"):
        if line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif rows:
            break
    if len(rows) < 3:
        raise RuntimeError("The section no longer carries a table.")
    return rows[2:]


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(cells)} |" for cells in lines)


def _anchor(heading: str) -> str:
    """The anchor a heading gets in the rendered document."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")


def _where(path: str, symbol: str) -> str:
    """A file and a symbol in it; a symbol that moved away is an error."""
    if symbol not in _read(REPO_ROOT / path):
        raise RuntimeError(f"{path} no longer holds {symbol}.")
    return f"`{path}`: `{symbol}`"


# --- the providers -------------------------------------------------------


def _documented_keys() -> dict[str, tuple[str, str]]:
    """Slug -> (name, variable cell) of the key table a self-hoster reads."""
    rows = _first_table(_section(_read(KEY_GUIDE), "### Supported Providers"))
    return {row[1].strip("`"): (row[0], row[2]) for row in rows}


def _default_cascade() -> list[str]:
    """The cascade a deployment gets when it names none.

    Read from the source: the environment of the machine that writes the
    table must not decide what the table says.
    """
    source = _read(API_DIR / "config" / "settings" / "fields_models_llm.py")
    match = re.search(r'"FREE_TIER_PROVIDER_CASCADE",\s*"([^"]+)"', source)
    if not match:
        raise RuntimeError("The default of FREE_TIER_PROVIDER_CASCADE has moved.")
    return [slug.strip() for slug in match.group(1).split(",")]


def provider_matrix() -> str:
    """Every provider of the registry by the surfaces it has to reach."""
    if str(API_DIR) not in sys.path:
        sys.path.insert(0, str(API_DIR))

    import models.providers as package
    from ai.context_manager import DEFAULT_CONTEXT_WINDOWS
    from api.health import configured_providers
    from config.settings.fields_llm_providers import LlmProviderFields
    from models.provider_factory import (
        _PROVIDER_KEY_SETTINGS,
        _PROVIDER_MODULES,
        PROVIDER_ENV_VARS,
        ModelProviderFactory,
    )
    from services.model_preference_service import AVAILABLE_MODELS
    from utils.free_tier import _BESPOKE_BUILDERS, _PROVIDERS_BY_NAME, PROVIDER_REGIONS

    env_example = _read(API_DIR / ".env.example")
    health_source = _read(API_DIR / "api" / "health.py")
    documented = _documented_keys()
    default_cascade = _default_cascade()

    def provider_class(slug: str) -> type:
        return type(ModelProviderFactory.get_provider(slug))

    def is_local(slug: str) -> bool:
        return not ModelProviderFactory.get_provider(slug).requires_api_key

    def module_file(slug: str) -> str:
        return f"{_PROVIDER_MODULES[slug].rsplit('.', 1)[1]}.py"

    def variables(slug: str) -> tuple[str, ...]:
        """The key variables; for a local provider, the ones its module reads."""
        if not is_local(slug):
            return PROVIDER_ENV_VARS.get(slug, ())
        source = _read(API_DIR / "models" / "providers" / module_file(slug))
        return tuple(re.findall(r"os\.getenv\(\s*\"([A-Z0-9_]+)\"", source))

    def key_field(slug: str) -> str:
        if is_local(slug):
            return NO_KEY
        field = _PROVIDER_KEY_SETTINGS.get(slug, "")
        return f"`{field}`" if field in LlmProviderFields.model_fields else MISSING

    def env_entry(slug: str) -> str:
        for name in variables(slug):
            if re.search(rf"^(?:# ?)?{name}=", env_example, re.MULTILINE):
                return f"`{name}`" + (" (endpoint)" if is_local(slug) else "")
        return MISSING

    def catalogue(slug: str) -> str:
        if AVAILABLE_MODELS.get(slug):
            return f'`["{slug}"]`'
        # An empty entry is a decision, and only a local runtime may take it.
        chosen = slug in AVAILABLE_MODELS and is_local(slug)
        return "empty: the runtime lists its own models" if chosen else MISSING

    def docs_row(slug: str) -> str:
        name, cell = documented.get(slug, ("", ""))
        named = re.findall(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+", cell)
        if not name:
            return MISSING
        if not is_local(slug) and not named:
            return f"{MISSING}: the row names no variable"
        if not is_local(slug) and set(named) - set(variables(slug)):
            return f"{MISSING}: the row names a variable the factory does not read"
        return name

    def cascade(slug: str) -> str:
        if slug not in _PROVIDERS_BY_NAME:
            return MISSING
        builder = _BESPOKE_BUILDERS.get(slug)
        name = builder.__name__ if builder else "_try_create_generic"
        return f"`{name}`" + (", in the default" if slug in default_cascade else "")

    def region(slug: str) -> str:
        return PROVIDER_REGIONS.get(slug, MISSING)

    def readiness(slug: str) -> str:
        if is_local(slug):
            probed = f'providers.append("{slug}")' in health_source
            return "by asking it" if probed else MISSING
        held = SimpleNamespace(**{_PROVIDER_KEY_SETTINGS.get(slug, "_"): "key"})
        return "by its key" if configured_providers(held) == [slug] else MISSING

    def validator(slug: str) -> str:
        own = "validate_connection" in vars(provider_class(slug))
        return f"`{module_file(slug)}`" if own else MISSING

    def window(slug: str) -> str:
        return str(DEFAULT_CONTEXT_WINDOWS.get(slug, MISSING))

    def export(slug: str) -> str:
        name = provider_class(slug).__name__
        exported = name in package.__all__ and hasattr(package, name)
        return f"`{name}`" if exported else MISSING

    columns: list[tuple[str, str, Callable[[str], str]]] = [
        (
            "Registry",
            _where("apps/api/models/provider_factory.py", "_PROVIDER_MODULES")
            + "; the cell is the module in `apps/api/models/providers/`",
            lambda slug: f"`{module_file(slug)}`",
        ),
        (
            "Key field",
            _where(
                "apps/api/config/settings/fields_llm_providers.py", "LlmProviderFields"
            ),
            key_field,
        ),
        (
            "Env example",
            "`apps/api/.env.example`; the cell is the entry",
            env_entry,
        ),
        (
            "Model catalogue",
            _where("apps/api/services/model_preference_service.py", "AVAILABLE_MODELS"),
            catalogue,
        ),
        (
            "Docs row",
            _where("docs/guides/local-development.md", "Supported Providers"),
            docs_row,
        ),
        (
            "Free-tier cascade",
            _where("apps/api/utils/free_tier.py", "_PROVIDERS_BY_NAME")
            + '; "in the default" means `FREE_TIER_PROVIDER_CASCADE` names it '
            "when the deployment sets none",
            cascade,
        ),
        (
            "Region",
            _where("apps/api/utils/free_tier.py", "PROVIDER_REGIONS"),
            region,
        ),
        (
            "Readiness check",
            _where("apps/api/api/health.py", "check_llm_provider"),
            readiness,
        ),
        (
            "Key validator",
            "`validate_connection` in the provider's own module. With a key it "
            "checks that one is set and that a client can be built; it does not "
            "ask the vendor whether the key works. A local provider is asked at "
            "its endpoint",
            validator,
        ),
        (
            "Context window",
            _where("apps/api/ai/context_manager.py", "DEFAULT_CONTEXT_WINDOWS")
            + ", in tokens",
            window,
        ),
        (
            "Package export",
            _where("apps/api/models/providers/__init__.py", "__all__"),
            export,
        ),
    ]

    legend = _table(
        ["Column", "Where it lives"], [[title, place] for title, place, _ in columns]
    )
    matrix = _table(
        ["Provider", *(title for title, _, _ in columns)],
        [
            [f"`{slug}`", *(cell(slug) for _, _, cell in columns)]
            for slug in _PROVIDER_MODULES
        ],
    )
    return f"{legend}\n\n{matrix}"


# --- the deployment targets ----------------------------------------------


def _ci_smoke(config: str) -> str:
    """The CI job that brings this compose file up, or nothing."""
    jobs = re.split(
        r"^  (?=[\w-]+:$)", _read(WORKFLOWS_DIR / "ci.yml"), flags=re.MULTILINE
    )
    for job in jobs:
        code = "\n".join(
            line for line in job.split("\n") if not line.lstrip().startswith("#")
        )
        if config in code and re.search(r"docker compose .*\bup\b", code):
            return job.split(":", 1)[0]
    return ""


def _deploy_workflow(configs: list[str]) -> str:
    """The deploy workflow that rolls one of these files, or nothing."""
    for path in sorted(WORKFLOWS_DIR.glob("deploy*.yml")):
        text = _read(path)
        # A file goes by its name there; a folder's name alone says nothing.
        if any((Path(c).name if Path(c).suffix else c) in text for c in configs):
            tag = re.search(r'tags:\n\s+- "([^"]+)"', text)
            return f"yes: `{path.name}`" + (
                f", on a `{tag.group(1)}` tag" if tag else ""
            )
    return ""


def _recorded_state(guide: str) -> str:
    """What the guide's own status table says about a live run, or nothing."""
    text = _read(DEPLOYMENT_DOC.parent / guide)
    if "## Verification status" not in text.split("\n"):
        return ""
    states = [row[-1] for row in _first_table(_section(text, "## Verification status"))]
    source = f"[its status table]({guide}#verification-status)"
    dates = [
        match.group(1)
        for state in states
        if "local Docker" in state and (match := re.search(r"(\d{4}-\d\d-\d\d)", state))
    ]
    local = f"; the images were checked on local Docker ({dates[0]})" if dates else ""
    if any("not run" in state for state in states):
        return f"{NOT_PROVEN}: {source} says not run{local}"
    return f"recorded in {source}"


def _recorded_transcript(page: str, anchor: str) -> str:
    """A dated proof transcript in the section a row points at, or nothing."""
    for heading in re.findall(r"^#+ .+$", page, re.MULTILINE):
        if _anchor(heading.lstrip("# ")) != anchor:
            continue
        # The transcript stands beside the recipe, in the same chapter.
        chapter = page.split(heading, 1)[1].split("\n## ", 1)[0]
        if "### What was proved" not in chapter:
            return ""
        proof = _section(page, "### What was proved")
        date = re.search(r"\d{4}-\d\d-\d\d", proof)
        if "kind cluster" in proof and date:
            return (
                f"a local kind cluster ({date.group(0)}, "
                f"[the transcript](#what-was-proved)); a hosted cluster: {NOT_PROVEN}"
            )
    return ""


def deployment_matrix() -> str:
    """Every host of the index by how far it was carried."""
    page = _read(DEPLOYMENT_DOC)
    anchors = {
        _anchor(heading) for heading in re.findall(r"^#+ (.+)$", page, re.MULTILINE)
    }
    rows: list[list[str]] = []

    for row in _first_table(_section(page, "## The hosts at a glance")):
        host, _, _, ci_claim = row[:4]
        links = [
            target
            for target in re.findall(r"\]\(([^)\s]+)\)", " ".join(row))
            if not target.startswith("http")
        ]
        guides = [link for link in links if link.split("#")[0].endswith(".md")]
        in_page = [link[1:] for link in links if link.startswith("#")]
        configs = [
            (DEPLOYMENT_DOC.parent / link).resolve()
            for link in links
            if link not in guides and not link.startswith("#")
        ]
        dead = [path.name for path in configs if not path.exists()]
        dead += [
            guide
            for guide in guides
            if not (DEPLOYMENT_DOC.parent / guide.split("#")[0]).exists()
        ]
        dead += [f"#{anchor}" for anchor in in_page if anchor not in anchors]
        if dead:
            rows.append([host, f"{MISSING}: {', '.join(dead)}", "-", "-", "-"])
            continue

        names = [path.relative_to(REPO_ROOT).as_posix() for path in configs]
        if names:
            recipe = "yes: " + ", ".join(f"`{name}`" for name in names)
        elif any("```bash" in _read(DEPLOYMENT_DOC.parent / guide) for guide in guides):
            recipe = "commands only, no file of its own"
        else:
            recipe = MISSING

        smoke = next(filter(None, map(_ci_smoke, names)), "")
        proofs = [
            f"a CI runner only (`{smoke}` in `ci.yml` starts the stack); "
            f"a server: {NOT_PROVEN}"
            if smoke
            else "",
            *(_recorded_state(guide) for guide in guides),
            *(_recorded_transcript(page, anchor) for anchor in in_page),
        ]
        proved = next(filter(None, proofs), f"{NOT_PROVEN}: no record")

        workflow = _deploy_workflow(names)
        if bool(workflow) != ci_claim.strip("* ").lower().startswith("yes"):
            workflow = f"{MISSING}: the table above and the workflows disagree"

        documents = [f"[{guide}]({guide})" for guide in guides]
        documents += [f"[this page](#{anchor})" for anchor in in_page]
        if documents:
            documented = "yes: " + ", ".join(documents)
        elif "no recipe" in " ".join(row).lower():
            documented = "no guide: the files are the whole contract"
        else:
            documented = MISSING

        rows.append([host, recipe, proved, workflow or "no", documented])

    return _table(
        ["Host", "Recipe exists", "Proved live", "Driven by CI", "Documented"], rows
    )


# --- the documents -------------------------------------------------------

MATRICES: dict[str, tuple[Path, Callable[[], str]]] = {
    "providers": (PROVIDER_DOC, provider_matrix),
    "deployment": (DEPLOYMENT_DOC, deployment_matrix),
}


def _block(name: str, table: str) -> str:
    return (
        f"<!-- generated:{name}:start - written by `{COMMAND}`, do not edit -->\n\n"
        f"{table}\n\n<!-- generated:{name}:end -->"
    )


def _current(name: str, text: str) -> str:
    """The block the document carries now, markers included."""
    match = re.search(
        rf"<!-- generated:{name}:start.*?<!-- generated:{name}:end -->", text, re.DOTALL
    )
    if not match:
        raise RuntimeError(f"The markers of the {name} table are gone.")
    return match.group(0)


def check(name: str) -> str:
    """Nothing when the document is right; otherwise the table it should carry."""
    path, build = MATRICES[name]
    table = build()
    where = path.relative_to(REPO_ROOT).as_posix()
    if MISSING in table:
        return f"{where}: the {name} table has a hole.\n\n{table}"
    if _current(name, _read(path)) != _block(name, table):
        return f"{where}: the {name} table is stale. Run: {COMMAND}\n\n{table}"
    return ""


def write(name: str) -> None:
    path, build = MATRICES[name]
    text = _read(path)
    path.write_text(
        text.replace(_current(name, text), _block(name, build())),
        encoding="utf-8",
        newline="\n",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the support matrices")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Fail when a committed table differs from the generated one",
    )
    args = parser.parse_args(argv)

    failed = False
    for name in MATRICES:
        if not args.check:
            write(name)
        problem = check(name)
        failed = failed or bool(problem)
        print(problem or f"The {name} table is up to date.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
