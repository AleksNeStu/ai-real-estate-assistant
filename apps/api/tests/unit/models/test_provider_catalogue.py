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
import re
from pathlib import Path

import pytest

from models.provider_factory import (
    _PROVIDER_CLASS_NAMES,
    _PROVIDER_MODULES,
    PROVIDER_ENV_VARS,
)

# The registry IS the expectation. Everything below is derived from it.
THE_PROVIDERS = tuple(_PROVIDER_MODULES)

API_ROOT = Path(__file__).resolve().parents[3]
PROVIDERS_DIR = API_ROOT / "models" / "providers"
ENV_EXAMPLE = API_ROOT / ".env.example"
SETTINGS_DIR = API_ROOT / "config" / "settings"

# The files in the provider package that are not a provider: the abstract
# base every provider derives from, and the package marker.
NOT_A_PROVIDER = {"__init__", "base"}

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
