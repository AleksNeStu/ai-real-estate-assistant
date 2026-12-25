# LLM Integration

This document describes the multi-provider Language Model integration system.

## Overview

The system uses a factory pattern to support multiple LLM providers with automatic fallback and user preference support.

## Architecture Diagram

```mermaid
graph TB
    subgraph Application
        A[FastAPI Endpoints]
        B[Dependencies]
    end

    subgraph LLM Layer
        C[ModelProviderFactory]
        D[19 Providers — see table below]
    end

    subgraph User Preferences
        J[User Email Header]
        K[User Model Prefs]
    end

    subgraph Settings
        L[Default Provider]
        M[Fallback Provider]
    end

    A --> B
    B --> C
    B --> J

    J --> K
    K --> C

    C --> D

    L --> C
    M --> C
```

The factory owns 19 lazy-loaded provider modules; each is a single
subclass of ``RemoteModelProvider`` (or ``LocalModelProvider`` for the two
local ones). See the table in *Supported Providers* below for the full
roster.

## Provider Selection Logic

The system uses a priority chain for provider selection:

```mermaid
flowchart TD
    A[LLM Request] --> B{X-User-Email Header?}

    B -->|Yes| C[Get User Preferences]
    B -->|No| D[Use Default Provider]

    C --> E{Has Preferred Provider?}
    E -->|Yes| F[Try Preferred Provider]
    E -->|No| D

    F --> G{Provider Available?}
    G -->|Yes| H[Create LLM Instance]
    G -->|No| D

    D --> I{Default Provider Available?}
    I -->|Yes| H
    I -->|No| J[Try Ollama Fallback]

    J --> K{Ollama Available?}
    K -->|Yes| H
    K -->|No| L[Raise Error]

    style H fill:#90EE90
    style L fill:#FFB6C1
```

### Selection Priority

1. **User Email Preference** (via `X-User-Email` header)
2. **Request Parameter Override** (explicit `provider`/`model` params)
3. **Settings Default** (`DEFAULT_PROVIDER`, `DEFAULT_MODEL`)
4. **Ollama Fallback** (if `OLLAMA_BASE_URL` configured)

## Supported Providers

Nineteen providers are wired through ``ModelProviderFactory``. Most ride
on the same OpenAI-compatible chat client (``ChatOpenAI``); only Anthropic
and Google use their native SDKs. Per-provider model catalogs come from
each provider's ``list_models()`` — the row count varies as new models ship.

| Provider | Slug | Base URL (or SDK) | Env var | Notes |
|----------|------|-------------------|---------|-------|
| OpenAI | `openai` | api.openai.com | `OPENAI_API_KEY` | Native SDK |
| Anthropic | `anthropic` | api.anthropic.com | `ANTHROPIC_API_KEY` | Native SDK |
| Google Gemini | `google` | generativelanguage.googleapis.com | `GOOGLE_API_KEY` | Native SDK |
| Grok (xAI) | `grok` | api.x.ai/v1 | `XAI_API_KEY` | OpenAI-compat |
| DeepSeek | `deepseek` | api.deepseek.com | `DEEPSEEK_API_KEY` | OpenAI-compat |
| OpenRouter | `openrouter` | openrouter.ai/api/v1 | `OPENROUTER_API_KEY` | Aggregator, 400+ models |
| Groq | `groq` | api.groq.com/openai/v1 | `GROQ_API_KEY` | LPU speed |
| Mistral | `mistral` | api.mistral.ai/v1, or `MISTRAL_BASE_URL` | `MISTRAL_API_KEY` | EU-hosted |
| Qwen | `qwen` | dashscope.aliyuncs.com/compatible-mode/v1 | `DASHSCOPE_API_KEY` | OpenAI-compat |
| ZAI (Zhipu) | `zai` | open.bigmodel.cn/api/paas/v4 | `ZHIPUAI_API_KEY` | OpenAI-compat |
| Moonshot (Kimi) | `moonshot` | api.moonshot.cn/v1 | `MOONSHOT_API_KEY` | OpenAI-compat |
| OpenCode | `opencode` | opencode.ai/zen/go/v1 | `OPENCODE_API_KEY` | Coding-models router |
| Together AI | `together` | api.together.xyz/v1 | `TOGETHER_API_KEY` | 200+ open-source, OpenAI-compat |
| Fireworks AI | `fireworks` | api.fireworks.ai/inference/v1 | `FIREWORKS_API_KEY` | Sub-200ms TTFT, OpenAI-compat |
| HuggingFace | `huggingface` | router.huggingface.co/v1 | `HUGGINGFACE_API_KEY` | 100k+ community models |
| MiniMax | `minimax` | api.minimax.io/v1 | `REALT_MINIMAX_API_KEY` / `MINIMAX_API_KEY` | OpenAI-compat, the demo's primary |
| NVIDIA NIM | `nvidia` | integrate.api.nvidia.com/v1 | `NVIDIA_API_KEY` | OpenAI-compat, Nemotron/GLM; free grant is trial credits |
| Ollama | `ollama` | localhost:11434 | *(local)* | No API key, runs on host |
| Local runtime | `local` | *probed* (localhost:1234, 8000, 8080, 9931, …) | `LOCAL_BASE_URL` | No API key; any OpenAI-compatible runtime |

The full model list for each provider lives in
``apps/api/models/providers/<slug>.py`` — those files are the source of
truth, not this doc. The factory dynamically registers the 19 slugs via
``ModelProviderFactory.list_providers()``.

### Configuration example (OpenAI default)

```python
# Application env (see .env.example for the full set)
OPENAI_API_KEY=sk-...
DEFAULT_PROVIDER=openai
DEFAULT_MODEL=gpt-4o
```

Setting ``DEFAULT_PROVIDER`` to any slug from the table above flips the
default for new chat requests without code changes; per-request overrides
flow through the ``X-User-Email`` header → ``preferred_provider`` preference.

### The local providers

Two providers run on the host, and neither carries an API key.

**Ollama** answers natively at ``OLLAMA_BASE_URL`` (default
``http://localhost:11434``) and pulls its models on demand. It is the
cascade fallback when ``ENABLE_MULTI_KEY_FALLBACK=true`` and no remote
provider has a valid key.

**The local runtime** (``local``) answers any runtime that speaks the
OpenAI dialect — LM Studio, llama.cpp, vLLM, LocalAI, Jan, GPT4All,
KoboldCpp, llamafile, MLC LLM, Ramalama and Docker Model Runner all do.
The endpoint is named in ``LOCAL_BASE_URL``; without it the runtime is found
by probing the ports those runtimes use. Its catalogue is the runtime's own
list, read live — a curated list of model ids would be a claim that goes
stale the moment the machine changes.

## ModelProviderFactory

The factory provides a unified interface for all providers. The class
itself is slim — provider classes live in
``apps/api/models/providers/<slug>.py`` and are loaded lazily on Render
to stay under the 512 MB free-tier memory cap (see the module docstring
in ``provider_factory.py`` for the warm/cold split):

```python
class ModelProviderFactory:
    _PROVIDERS: Dict[str, Type[ModelProvider]] = {}
    # Filled at module load time (eagerly outside Render, lazily on Render)
    # via _PROVIDER_MODULES -> _class_name_for().
```

### Factory Methods

```python
# List all 19 providers
providers = ModelProviderFactory.list_providers()
# ['openai', 'anthropic', 'google', 'grok', 'deepseek', 'openrouter',
#  'groq', 'mistral', 'qwen', 'zai', 'moonshot', 'opencode',
#  'together', 'fireworks', 'huggingface', 'local', 'ollama', 'minimax',
#  'nvidia']

# Get a specific provider
provider = ModelProviderFactory.get_provider("fireworks")

# List all models from all providers
models = ModelProviderFactory.list_all_models()

# Create a model by ID
llm = ModelProviderFactory.create_model(
    model_id="accounts/fireworks/models/llama-v3p3-70b-instruct",
    temperature=0.7,
    max_tokens=4096,
)

# Get provider availability
status = ModelProviderFactory.get_available_providers()
# [('openai', True, None), ('anthropic', False, 'API key missing'),
#  ('fireworks', True, None), ...]
```

### Registering a new provider

The registry is the one list: ``apps/api/models/provider_factory.py``
(``_PROVIDER_MODULES``). A provider is usable only when every step below is
done - each step has a check that fails while it is missing, so the order
below is the order the failures arrive in.

| # | File | What changes | What fails without it |
|---|---|---|---|
| 1 | ``apps/api/models/providers/<slug>.py`` | the provider class. Mirror ``deepseek.py`` for an OpenAI-compatible provider; Anthropic and Google take their own SDK path. The class name is ``Capitalize(slug) + "Provider"`` unless the slug is in ``_CLASS_NAME_OVERRIDES`` | ``test_the_registry_holds_every_provider_module`` |
| 2 | ``apps/api/models/provider_factory.py`` | ``_PROVIDER_MODULES[slug]``, ``_PROVIDER_KEY_MAP[slug]``, ``_PROVIDER_KEY_SETTINGS[slug]`` and ``PROVIDER_ENV_VARS[slug]``. ``_PROVIDER_CLASS_NAMES`` is derived from the slug | ``test_every_provider_has_a_module_and_a_class`` |
| 3 | ``apps/api/config/settings/fields_llm_providers.py`` and ``apps/api/config/settings/models.py`` | the ``<slug>_api_key`` field, and the ``update_api_key()`` branch that rotates it in a running process | ``test_the_env_example_names_are_read_by_the_settings`` |
| 4 | ``apps/api/utils/free_tier.py`` | ``PROVIDER_REGIONS[slug]`` (region + display name) and, for a provider that answers free, ``_PROVIDERS_BY_NAME[slug]`` with its ``_try_create_<slug>_free`` builder | the cascade skips a provider it cannot build, without saying why |
| 5 | ``apps/api/api/health.py`` | ``check_llm_provider()`` appends the slug when its key is configured | the health endpoint reports fewer providers than the product answers from |
| 6 | ``apps/api/.env.example`` | the key variable. The name is not always the slug in upper case: Grok is XAI, Qwen is DashScope, Zai is ZhipuAI, MiniMax answers to two names, and Ollama runs locally and needs no key at all | ``test_the_env_example_documents_every_provider`` |
| 7 | ``apps/web/src/lib/__tests__/public-surfaces-truth.test.ts`` | the display name in ``PROVIDER_NAMES``, and in ``OTHER_SPELLINGS`` when a document writes it another way | the guard does not know the name and reports it as a wrong one |
| 8 | the tracked documents that state the count: ``README.md``, ``docs/architecture/README.md``, ``docs/architecture/llm-integration.md``, ``docs/architecture/large-saas-overview.md``, ``docs/guides/local-development.md`` | each one states the new count, and names the provider where it lists them | the drift guard fails on every surface that states the old number or lists the old names |
| 9 | ``docs/architecture/llm-integration.md`` | the provider table and the sample output by hand; the generated matrix with `python scripts/docs/generate_support_matrices.py` | the drift guard for the first two, ``test_the_generated_matrices_are_current`` for the matrix |

**What needs no edit.** ``apps/api/tests/unit/models/test_provider_catalogue.py``
derives its expectations from the factory, so a provider added to the registry
needs no change there: the module on disk, the class, the documented variable
and the settings that read it are all compared against the registry itself.
The count the public copy states belongs to the drift guard in steps 7 and 8.

### The review matrix

Every operational surface a provider has to reach, and whether it reaches
**all** of them. The matrix is not a table someone maintains: each row names
the assertion that proves it, and that assertion reads the registry. A
provider added to the registry and forgotten on one of these surfaces turns
the row red and names the file to change.

| # | The surface | The file | Covers every provider? | The assertion that proves it |
|---|---|---|---|---|
| 1 | The visitor's picker groups by region | ``apps/api/utils/free_tier.py`` (``PROVIDER_REGIONS``) | yes | ``test_every_provider_has_a_region`` |
| 2 | The free-tier cascade builds a client | ``apps/api/utils/free_tier.py`` (``_PROVIDERS_BY_NAME``) | yes | ``test_every_provider_can_answer_through_the_cascade`` |
| 3 | The readiness check counts the configured providers | ``apps/api/api/health.py`` | yes | ``test_the_readiness_check_counts_every_provider`` |
| 4 | A model is budgeted with the provider's own context window | ``apps/api/ai/context_manager.py`` | yes | ``test_every_provider_has_a_context_window`` |
| 5 | A model of every provider can be picked | ``apps/api/services/model_preference_service.py`` | yes | ``test_every_provider_is_in_the_model_catalogue`` |
| 6 | The provider package exports every class | ``apps/api/models/providers/__init__.py`` | yes | ``test_every_provider_is_exported_from_the_package`` |
| 7 | The public copy names every provider and states the count | ``apps/web/src/lib/__tests__/public-surfaces-truth.test.ts`` | yes | *the FAQ, the message catalogues, llms.txt, the counted documents, the canonical list and the BYOK table* |
| 8 | The key variable is documented and read by the settings | ``apps/api/.env.example`` · ``config/settings/fields_llm_providers.py`` | yes | ``test_the_env_example_documents_every_provider`` · ``test_the_env_example_names_are_read_by_the_settings`` |

**What the matrix says about a surface that is not a list.** The readiness
check does not count the local providers by their key - it finds them by
asking them, so a third keyless provider would be a provider it could not
see. That is why the keyless set is asserted to be exactly the two local
ones (``test_the_only_providers_without_a_key_are_the_local_ones``).

**What the checklist cannot cover.** A surface that is not a list of
providers cannot be checked by membership: the context window of a model
depends on the provider's own catalogue, and the free tier of a provider
depends on what the vendor offers this month. Those are read from the
provider itself at runtime, and the assertions hold them to it - a window
outside the range the catalogue states fails, whatever the map says.

### Every provider, surface by surface

The matrix above says that a surface covers every provider; this one says where
each provider stands on it. It is written from the code by
`python scripts/docs/generate_support_matrices.py`, and
``test_the_generated_matrices_are_current`` fails on a stale table and prints
the one that belongs here. A cell names a symbol or an entry, never a line
number: a line moves with every unrelated edit.

<!-- generated:providers:start - written by `python scripts/docs/generate_support_matrices.py`, do not edit -->

| Column | Where it lives |
| --- | --- |
| Registry | `apps/api/models/provider_factory.py`: `_PROVIDER_MODULES`; the cell is the module in `apps/api/models/providers/` |
| Key field | `apps/api/config/settings/fields_llm_providers.py`: `LlmProviderFields` |
| Env example | `apps/api/.env.example`; the cell is the entry |
| Model catalogue | `apps/api/services/model_preference_service.py`: `AVAILABLE_MODELS` |
| Docs row | `docs/guides/local-development.md`: `Supported Providers` |
| Free-tier cascade | `apps/api/utils/free_tier.py`: `_PROVIDERS_BY_NAME`; "in the default" means `FREE_TIER_PROVIDER_CASCADE` names it when the deployment sets none |
| Region | `apps/api/utils/free_tier.py`: `PROVIDER_REGIONS` |
| Readiness check | `apps/api/api/health.py`: `check_llm_provider` |
| Key validator | `validate_connection` in the provider's own module. With a key it checks that one is set and that a client can be built; it does not ask the vendor whether the key works. A local provider is asked at its endpoint |
| Context window | `apps/api/ai/context_manager.py`: `DEFAULT_CONTEXT_WINDOWS`, in tokens |
| Package export | `apps/api/models/providers/__init__.py`: `__all__` |

| Provider | Registry | Key field | Env example | Model catalogue | Docs row | Free-tier cascade | Region | Readiness check | Key validator | Context window | Package export |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `openai` | `openai.py` | `openai_api_key` | `OPENAI_API_KEY` | `["openai"]` | OpenAI | `_try_create_generic` | us | by its key | `openai.py` | 128000 | `OpenAIProvider` |
| `anthropic` | `anthropic.py` | `anthropic_api_key` | `ANTHROPIC_API_KEY` | `["anthropic"]` | Anthropic | `_try_create_generic` | us | by its key | `anthropic.py` | 200000 | `AnthropicProvider` |
| `google` | `google.py` | `google_api_key` | `GOOGLE_API_KEY` | `["google"]` | Google Gemini | `_try_create_google_flash` | us | by its key | `google.py` | 1000000 | `GoogleProvider` |
| `grok` | `grok.py` | `grok_api_key` | `XAI_API_KEY` | `["grok"]` | Grok (xAI) | `_try_create_generic` | us | by its key | `grok.py` | 128000 | `GrokProvider` |
| `deepseek` | `deepseek.py` | `deepseek_api_key` | `DEEPSEEK_API_KEY` | `["deepseek"]` | DeepSeek | `_try_create_deepseek` | cn | by its key | `deepseek.py` | 64000 | `DeepSeekProvider` |
| `openrouter` | `openrouter.py` | `openrouter_api_key` | `OPENROUTER_API_KEY` | `["openrouter"]` | OpenRouter | `_try_create_openrouter_free`, in the default | aggregator | by its key | `openrouter.py` | 262144 | `OpenRouterProvider` |
| `groq` | `groq.py` | `groq_api_key` | `GROQ_API_KEY` | `["groq"]` | Groq | `_try_create_groq`, in the default | us | by its key | `groq.py` | 32768 | `GroqProvider` |
| `mistral` | `mistral.py` | `mistral_api_key` | `MISTRAL_API_KEY` | `["mistral"]` | Mistral | `_try_create_mistral` | eu | by its key | `mistral.py` | 128000 | `MistralProvider` |
| `qwen` | `qwen.py` | `qwen_api_key` | `DASHSCOPE_API_KEY` | `["qwen"]` | Qwen | `_try_create_generic` | cn | by its key | `qwen.py` | 131072 | `QwenProvider` |
| `zai` | `zai.py` | `zhipuai_api_key` | `ZHIPUAI_API_KEY` | `["zai"]` | ZAI (Zhipu) | `_try_create_generic` | cn | by its key | `zai.py` | 200000 | `ZaiProvider` |
| `moonshot` | `moonshot.py` | `moonshot_api_key` | `MOONSHOT_API_KEY` | `["moonshot"]` | Moonshot (Kimi) | `_try_create_generic` | cn | by its key | `moonshot.py` | 128000 | `MoonshotProvider` |
| `opencode` | `opencode.py` | `opencode_api_key` | `OPENCODE_API_KEY` | `["opencode"]` | OpenCode | `_try_create_generic` | aggregator | by its key | `opencode.py` | 262144 | `OpenCodeProvider` |
| `together` | `together.py` | `together_api_key` | `TOGETHER_API_KEY` | `["together"]` | Together AI | `_try_create_generic` | aggregator | by its key | `together.py` | 131072 | `TogetherProvider` |
| `fireworks` | `fireworks.py` | `fireworks_api_key` | `FIREWORKS_API_KEY` | `["fireworks"]` | Fireworks AI | `_try_create_generic` | aggregator | by its key | `fireworks.py` | 164000 | `FireworksProvider` |
| `huggingface` | `huggingface.py` | `huggingface_api_key` | `HUGGINGFACE_API_KEY` | `["huggingface"]` | HuggingFace | `_try_create_generic` | aggregator | by its key | `huggingface.py` | 131072 | `HuggingFaceProvider` |
| `local` | `local.py` | none: runs on your machine, no key | `LOCAL_BASE_URL` (endpoint) | empty: the runtime lists its own models | Local runtime (OpenAI-compatible) | `_try_create_local` | local | by asking it | `local.py` | 32768 | `LocalProvider` |
| `ollama` | `ollama.py` | none: runs on your machine, no key | `OLLAMA_API_BASE` (endpoint) | `["ollama"]` | Ollama (local models) | `_try_create_ollama`, in the default | local | by asking it | `ollama.py` | 128000 | `OllamaProvider` |
| `minimax` | `minimax.py` | `minimax_api_key` | `MINIMAX_API_KEY` | `["minimax"]` | MiniMax | `_try_create_minimax`, in the default | cn | by its key | `minimax.py` | 204800 | `MiniMaxProvider` |
| `nvidia` | `nvidia.py` | `nvidia_api_key` | `NVIDIA_API_KEY` | `["nvidia"]` | NVIDIA NIM | `_try_create_generic` | us | by its key | `nvidia.py` | 262144 | `NvidiaProvider` |

<!-- generated:providers:end -->

## Dependency Integration

LLM instances are injected via FastAPI dependencies:

```python
# apps/api/api/dependencies.py

def get_llm(
    x_user_email: Annotated[str | None, Header(alias="X-User-Email")] = None,
) -> BaseChatModel:
    """Get Language Model instance with user preference support."""
    default_provider = settings.default_provider
    default_model = settings.default_model

    # Try user preference
    if x_user_email:
        prefs = MODEL_PREFS_MANAGER.get_preferences(x_user_email)
        if prefs.preferred_provider:
            try:
                return _create_llm(prefs.preferred_provider, prefs.preferred_model)
            except Exception:
                pass  # Fall back to default

    # Use default
    return _create_llm(default_provider, default_model)
```

### Usage in Endpoints

```python
@router.post("/api/v1/chat")
async def chat(
    request: ChatRequest,
    llm: BaseChatModel = Depends(get_llm),
    api_key: str = Depends(get_api_key),
):
    # llm is automatically initialized with user preferences
    agent = get_agent(llm=llm)
    result = agent.process_query(request.message)
    return result
```

## User Model Preferences

Users can store their preferred provider and model:

```python
# apps/api/models/user_model_preferences.py

class ModelPreferences(BaseModel):
    email: str
    preferred_provider: Optional[str] = None
    preferred_model: Optional[str] = None

# Set preferences
MODEL_PREFS_MANAGER.set_preferences(
    email="user@example.com",
    provider="anthropic",
    model="claude-3-5-sonnet-20241022"
)

# Get preferences
prefs = MODEL_PREFS_MANAGER.get_preferences("user@example.com")
```

## LLM Configuration

### Temperature and Tokens

```python
# config/settings/

default_temperature: float = 0.7
default_max_tokens: int = 4096

# Per-request override
llm = ModelProviderFactory.create_model(
    model_id="gpt-4o",
    temperature=0.3,  # More deterministic
    max_tokens=8192,  # Longer responses
)
```

### Streaming Support

All providers support streaming responses:

```python
llm = ModelProviderFactory.create_model(
    model_id="gpt-4o",
    streaming=True
)

for chunk in llm.stream("Hello, world!"):
    print(chunk.content)
```

## Model Information

Each model provides metadata:

```python
class ModelInfo(BaseModel):
    id: str
    display_name: str
    provider_name: str
    context_window: int
    capabilities: List[ModelCapability]
    pricing: Optional[PricingInfo] = None
    description: Optional[str] = None
    recommended_for: List[str] = []

# Example
info = ModelInfo(
    id="gpt-4o",
    display_name="GPT-4o",
    provider_name="openai",
    context_window=128000,
    capabilities=[ModelCapability.VISION, ModelCapability.FUNCTION_CALLING],
    pricing=PricingInfo(
        input_price_per_1m=2.50,
        output_price_per_1m=10.00
    ),
    recommended_for=["chat", "vision", "tools"]
)
```

## Error Handling

The system gracefully handles provider failures:

```python
try:
    llm = get_llm(x_user_email="user@example.com")
except RuntimeError as e:
    # All providers failed
    return {"error": "LLM service unavailable"}
```

### Provider Validation

Each provider validates its connection:

```python
provider = ModelProviderFactory.get_provider("openai")
is_valid, error = provider.validate_connection()

if not is_valid:
    logger.warning(f"OpenAI provider unavailable: {error}")
    # Try fallback provider
```

## Performance Optimization

### Provider Caching

Provider instances are cached by default:

```python
# First call creates instance
provider1 = ModelProviderFactory.get_provider("openai")

# Subsequent calls return cached instance
provider2 = ModelProviderFactory.get_provider("openai")

# provider1 is provider2
assert provider1 is provider2
```

### Bypass Cache

```python
# Create fresh instance with new config
provider = ModelProviderFactory.get_provider(
    "openai",
    config={"api_key": "new-key"},
    use_cache=False
)
```

## File Locations

| Component | File |
|-----------|------|
| Factory | `apps/api/models/provider_factory.py` |
| Base Provider | `apps/api/models/providers/base.py` |
| OpenAI | `apps/api/models/providers/openai.py` |
| Anthropic | `apps/api/models/providers/anthropic.py` |
| Google | `apps/api/models/providers/google.py` |
| MiniMax | `apps/api/models/providers/minimax.py` |
| Ollama | `apps/api/models/providers/ollama.py` |
| User Prefs | `apps/api/models/user_model_preferences.py` |
| Dependencies | `apps/api/api/dependencies.py` |
