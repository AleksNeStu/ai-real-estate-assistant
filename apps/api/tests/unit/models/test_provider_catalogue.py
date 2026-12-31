"""The provider catalogue is the list the public copy publishes.

The README says the product answers from a list of providers and names them.
Nothing asserted that list: a provider dropped from the registry - or a
module that stopped importing - would have shipped silently, and the public
copy would have kept claiming a provider the product cannot reach.

These tests hold the registry to the code it describes, and they DERIVE their
expectations from the factory: a provider added to the registry needs no edit
in this file. The count the public copy states is owned by the drift guard in
the frontend (`apps/web/src/lib/__tests__/public-surfaces-truth.test.ts`),
which reads this same registry - so the number cannot rot here either.
"""

import importlib
import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

from ai.context_manager import DEFAULT_CONTEXT_WINDOW_FLOOR, DEFAULT_CONTEXT_WINDOWS
from api.health import configured_providers
from models.provider_factory import (
    _PROVIDER_CLASS_NAMES,
    _PROVIDER_KEY_SETTINGS,
    _PROVIDER_MODULES,
    PROVIDER_ENV_VARS,
)
from models.providers import __all__ as EXPORTED_PROVIDERS
from services.model_preference_service import AVAILABLE_MODELS
from utils.free_tier import _PROVIDERS_BY_NAME, PROVIDER_REGIONS

# The registry IS the expectation. Everything below is derived from it.
THE_PROVIDERS = tuple(_PROVIDER_MODULES)

# The providers that carry a key. Ollama and the generic local runtime run
# on the machine and carry none.
_KEYED_PROVIDERS = tuple(_PROVIDER_KEY_SETTINGS)

API_ROOT = Path(__file__).resolve().parents[3]
PROVIDERS_DIR = API_ROOT / "models" / "providers"
ENV_EXAMPLE = API_ROOT / ".env.example"
SETTINGS_DIR = API_ROOT / "config" / "settings"
REPO_ROOT = API_ROOT.parents[1]

# The files in the provider package that are not a provider: the abstract
# base every provider derives from, the package marker, and the layer that
# asks a provider which models it serves.
NOT_A_PROVIDER = {"__init__", "base", "live"}

# A module that reads its own variable names, e.g. a local endpoint.
GETENV = re.compile(r"os\.getenv\(\s*[\"']([A-Z0-9_]+)[\"']")


def _modules_on_disk() -> set[str]:
    """The provider modules the package actually holds."""
    return {
        f"models.providers.{path.stem}"
        for path in PROVIDERS_DIR.glob("*.py")
        if path.stem not in NOT_A_PROVIDER
    }


def _env_example_text() -> str:
    return ENV_EXAMPLE.read_text(encoding="utf-8")


def _settings_source() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(SETTINGS_DIR.glob("*.py")))


def _env_vars_read_by(slug: str) -> set[str]:
    """The environment variables a provider module reads itself."""
    source = (PROVIDERS_DIR / f"{slug}.py").read_text(encoding="utf-8")
    return set(GETENV.findall(source))


def _key_attributes() -> tuple[str, ...]:
    """The settings attribute each provider's key is read from."""
    return tuple(attribute for attribute in _PROVIDER_KEY_SETTINGS.values() if attribute)


def test_the_registry_holds_every_provider_module():
    """A provider module that is not registered cannot be reached.

    The other direction breaks just as hard: a registry entry whose module was
    deleted or renamed fails the first import of that provider.
    """
    assert set(_PROVIDER_MODULES.values()) == _modules_on_disk()


def test_every_provider_has_a_module_and_a_class():
    assert set(_PROVIDER_CLASS_NAMES) == set(_PROVIDER_MODULES)


@pytest.mark.parametrize("slug", THE_PROVIDERS)
def test_every_provider_module_imports_and_exposes_its_class(slug):
    module = importlib.import_module(_PROVIDER_MODULES[slug])
    class_name = _PROVIDER_CLASS_NAMES[slug]

    assert hasattr(module, class_name), f"{_PROVIDER_MODULES[slug]} does not expose {class_name}"


def test_the_env_example_documents_every_provider():
    """A self-hoster has to be able to configure what the product offers.

    The names are not always the slug in upper case: Grok is XAI, Qwen is
    DashScope, Zai is ZhipuAI, MiniMax answers to two names, and Ollama runs
    locally and needs no key at all. The factory names the variables of every
    provider, so this test asks for one documented variable per provider
    instead of repeating the map here.
    """
    text = _env_example_text()

    for slug in THE_PROVIDERS:
        variables = PROVIDER_ENV_VARS.get(slug, ())
        if variables:
            assert any(variable in text for variable in variables), (
                f"{slug} has no key variable in .env.example"
            )
            continue
        # A provider that needs no key still needs an endpoint: the variables
        # its own module reads are the ones the example file has to name.
        read = _env_vars_read_by(slug)
        assert read, f"{slug} reads no environment variable at all"
        assert any(variable in text for variable in read), (
            f"{slug} reads {sorted(read)} - none of them is in .env.example"
        )


def test_the_env_example_names_are_read_by_the_settings():
    """A variable the settings never read is a variable that does nothing.

    The example file and the settings have to agree: the file tells the
    self-hoster what to set, the settings decide what it means.
    """
    source = _settings_source()

    for slug in THE_PROVIDERS:
        variables = PROVIDER_ENV_VARS.get(slug, ())
        if not variables:
            # No key to rotate: the endpoint is read by the provider module.
            continue
        assert any(variable in source for variable in variables), (
            f"the settings never read a key variable of {slug}"
        )


# --- the review matrix, as assertions -------------------------------------
#
# The roster of providers was published in eight places and every one of
# them kept its own list. A provider that was registered but absent from
# one of them was a provider the product could not reach through that
# surface - and nothing said so. Each assertion below is one row of the
# matrix: the registry on one side, the surface on the other, and the
# failure naming the file that has to change.
#
# The surfaces:
#
#   1. the region map          apps/api/utils/free_tier.py
#   2. the cascade builders    apps/api/utils/free_tier.py
#   3. the readiness check     apps/api/api/health.py
#   4. the context windows     apps/api/ai/context_manager.py
#   5. the model catalogue     apps/api/services/model_preference_service.py
#   6. the package exports     apps/api/models/providers/__init__.py


def test_every_provider_has_a_region():
    """Surface 1 - the visitor's picker groups by region.

    A provider without a region is shown with the region "other" and a
    label that is its slug, so the picker reads "openai" instead of
    "OpenAI".
    """
    missing = [slug for slug in THE_PROVIDERS if slug not in PROVIDER_REGIONS]
    assert not missing, f"apps/api/utils/free_tier.py: PROVIDER_REGIONS has no region for {missing}"


def test_every_region_is_one_the_picker_knows():
    """Surface 1 - the region vocabulary is closed."""
    known = {"aggregator", "eu", "us", "cn", "local", "other"}
    unknown = {slug: region for slug, region in PROVIDER_REGIONS.items() if region not in known}
    assert not unknown, (
        f"apps/web/src/components/chat/provider-picker.tsx does not know the region of {unknown}"
    )


def test_every_provider_can_answer_through_the_cascade():
    """Surface 2 - the cascade reaches every registered provider.

    A slug in FREE_TIER_PROVIDER_CASCADE with no builder used to be
    skipped silently: the deployment asked for a provider and got none.
    """
    missing = [slug for slug in THE_PROVIDERS if slug not in _PROVIDERS_BY_NAME]
    assert not missing, f"apps/api/utils/free_tier.py: the cascade has no builder for {missing}"


def test_the_readiness_check_counts_every_provider():
    """Surface 3 - the readiness check sees the providers that are configured.

    A deployment that holds a key for the twelfth provider used to be
    reported as holding none: the check named five providers by hand and
    ignored the rest.
    """
    from types import SimpleNamespace

    settings = SimpleNamespace(
        default_provider="openai",
        **{attribute: "key" for attribute in _key_attributes()},
    )
    counted = set(configured_providers(settings))
    missing = [slug for slug in THE_PROVIDERS if slug in _KEYED_PROVIDERS and slug not in counted]
    assert not missing, f"apps/api/api/health.py: the readiness check does not count {missing}"


def test_the_only_providers_without_a_key_are_the_local_ones():
    """Surface 3 - a keyless provider is found by the probe, not by a key.

    Ollama and the generic local runtime run on the machine and carry no
    key; the readiness check finds them by asking them. A third keyless
    provider would be a provider the readiness check cannot see at all.
    """
    keyless = [slug for slug in THE_PROVIDERS if slug not in _KEYED_PROVIDERS]
    assert keyless == ["local", "ollama"], (
        f"apps/api/api/health.py: the readiness check finds only the local "
        f"providers without a key, so {keyless} would be invisible to it"
    )


def test_every_provider_has_a_context_window():
    """Surface 5 - a model is never budgeted at the floor by accident."""
    missing = [slug for slug in THE_PROVIDERS if slug not in DEFAULT_CONTEXT_WINDOWS]
    assert not missing, (
        f"apps/api/ai/context_manager.py: DEFAULT_CONTEXT_WINDOWS has no window for {missing}"
    )


def test_every_context_window_is_one_the_provider_serves():
    """Surface 5 - the window is the provider's own, not an opinion.

    A provider whose catalogue states no window at all (Groq) is exempt
    from the range check: there is nothing to be inside of. Its number is
    still held to the floor, so it is never smaller than the honest
    minimum.
    """
    from models.provider_factory import ModelProviderFactory

    for slug in THE_PROVIDERS:
        stated = [
            model.context_window
            for model in ModelProviderFactory.get_provider(slug).list_models()
            if model.context_window
        ]
        window = DEFAULT_CONTEXT_WINDOWS.get(slug)
        assert window is not None, (
            f"apps/api/ai/context_manager.py: DEFAULT_CONTEXT_WINDOWS has no window for {slug}"
        )
        if not stated:
            assert window >= DEFAULT_CONTEXT_WINDOW_FLOOR, (
                f"apps/api/ai/context_manager.py: the window {window} for {slug} is "
                f"below the floor {DEFAULT_CONTEXT_WINDOW_FLOOR}"
            )
            continue
        assert min(stated) <= window <= max(stated), (
            f"apps/api/ai/context_manager.py: the window {window} for {slug} is "
            f"outside the range its catalogue states ({min(stated)}-{max(stated)})"
        )


def test_every_provider_is_in_the_model_catalogue():
    """Surface 6 - a model of every provider can be picked."""
    missing = [slug for slug in THE_PROVIDERS if slug not in AVAILABLE_MODELS]
    assert not missing, (
        f"apps/api/services/model_preference_service.py: AVAILABLE_MODELS has no "
        f"entry for {missing}"
    )


def test_every_provider_is_exported_from_the_package():
    """Surface 7 - the package is a complete roster, not a partial copy."""
    package = importlib.import_module("models.providers")
    missing = [
        slug
        for slug in THE_PROVIDERS
        if _PROVIDER_CLASS_NAMES[slug] not in EXPORTED_PROVIDERS
        or not hasattr(package, _PROVIDER_CLASS_NAMES[slug])
    ]
    assert not missing, f"apps/api/models/providers/__init__.py does not export {missing}"


# The compose files that name the backend's environment themselves. The
# self-hosted stack is not among them: it passes its own .env into the
# container, so every key in that file reaches the deployment.
COMPOSE_FILES = (
    REPO_ROOT / "deploy" / "compose" / "docker-compose.yml",
    REPO_ROOT / "deploy" / "compose" / "docker-compose.quick.yml",
    REPO_ROOT / "deploy" / "compose" / "docker-compose.paas.yml",
)


def _backend_service_block(text: str) -> str:
    """The backend service's own block of a compose file."""
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.startswith("  backend:"):
            start = index + 1
            break
    if start is None:
        return ""

    end = len(lines)
    for index in range(start, len(lines)):
        line = lines[index]
        # The next service starts: two spaces, a name, a colon.
        if line.startswith("  ") and not line.startswith("    ") and line.rstrip().endswith(":"):
            end = index
            break
    return "\n".join(lines[start:end])


@pytest.mark.parametrize("compose_file", COMPOSE_FILES, ids=lambda path: path.name)
def test_every_provider_key_reaches_the_compose_stack(compose_file):
    """A provider the container cannot see is a provider the deployment has not.

    The compose file names the backend's environment itself, so a provider
    whose variable is missing there cannot be configured on a local or a
    panel deployment - the deployment answers with fewer providers than the
    product offers, and nobody can tell from the outside.
    """
    block = _backend_service_block(compose_file.read_text(encoding="utf-8"))
    assert block, f"{compose_file.name} has no backend service"

    missing = [
        slug
        for slug, variables in PROVIDER_ENV_VARS.items()
        if not any(f"{variable}=" in block for variable in variables)
    ]
    assert not missing, (
        f"{compose_file.name} does not pass the key of {missing} into the backend. "
        f"Add the variable to the backend's environment (see apps/api/.env.example)."
    )


def test_the_selfhosted_stack_passes_its_own_env_file():
    """The self-hosted stack carries every key by passing the file in."""
    text = (REPO_ROOT / "deploy" / "docker-compose.selfhosted.yml").read_text(encoding="utf-8")
    assert "env_file:" in text, (
        "deploy/docker-compose.selfhosted.yml has no env_file: - the deployment "
        "would carry none of the provider keys."
    )


@pytest.mark.parametrize(
    "example", ["your-minimax-api-key", "sk-your-openai-key", "sk-ant-your-anthropic-key"]
)
def test_an_unfilled_example_is_not_a_key(monkeypatch, example):
    """An .env copied from the example would otherwise claim to have a model."""
    from models import provider_factory

    monkeypatch.setattr(provider_factory, "_resolve_api_key", lambda _name: example)

    assert provider_factory.resolve_api_key("minimax") is None
    provider = provider_factory.ModelProviderFactory.get_provider("minimax", use_cache=False)
    assert provider.get_api_key() is None


# --- the generated tables ---------------------------------------------------


def _support_matrices() -> ModuleType:
    """The command that writes the two tables; it lives outside the package."""
    script = REPO_ROOT / "scripts" / "docs" / "generate_support_matrices.py"
    spec = importlib.util.spec_from_file_location("generate_support_matrices", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["providers", "deployment"])
def test_the_generated_matrices_are_current(name):
    """A stale table fails with the table that should be there."""
    downstream = Path(__file__).resolve().parents[5] / ".downstream-copy"
    if name == "deployment" and downstream.exists():
        pytest.skip("the deployment table is the public repository's")
    problem = _support_matrices().check(name)
    if problem:
        pytest.fail(problem, pytrace=False)
