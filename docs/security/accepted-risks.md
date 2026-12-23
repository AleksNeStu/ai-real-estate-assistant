# Accepted Security Risks — `AleksNeStu/ai-real-estate-assistant`

**Last reviewed:** 2026-12-11
**Previous review:** 2026-11-15
**Review cadence:** weekly on Monday, in sync with `.github/dependabot.yml` schedule
**Scope:** Open Dependabot alerts on the `dev` branch where the upstream fix is not yet
available, where exposure is internal-only, or where the fix is scheduled for a later
release. Alerts that an open or merged pull request already covers are not listed.

This document is the canonical register of risks that the project consciously accepts.
Anything not listed here is fixed at once.

---

## How risks enter this list

A risk enters when **all three** are true:

1. Dependabot has emitted an alert (`/repos/{owner}/{repo}/dependabot/alerts?state=open`).
2. The alert has `first_patched_version: null` in the GitHub API response — meaning no
   upstream fix is published yet, **OR** the fix is published but incompatible with the
   project's `pyproject.toml` upper-bound pin and a widening would itself be a
   policy-blocked change outside the scope of the current security triage.
3. The package either has no public-internet ingress (internal vector store / agent
   runtime / cryptography helper) **AND** the documented attack vector is not reachable
   in this deployment, or the fix is intentionally deferred to a later release with a
   written mitigation in place.

When a fix becomes available and the path to merge is clear (either auto-merge via the
dependabot PR or a manual security PR under frozen-policy exception), the alert leaves
this list and is tracked under the standard `pr-triage` flow.

**The second way a risk enters (added 2026-12-11).** Condition 1 above is Dependabot's
alert. A finding does **not** need one to be real: `pip-audit` against the compiled
closure `apps/api/requirements.lock.txt` is a gate of its own — it is what
`scripts/ci/ci_parity.py` runs, and it is what breaks when an advisory appears in the
closure. An advisory that pip-audit reports against the lock therefore enters this
register on the same terms, with two adjustments:

- The "first patched version" is read from the advisory itself (`fix: None` in the OSV
  record means no release carries the fix), not from the GitHub alert.
- The live Dependabot alert state is **NOT MEASURED** unless it was actually read, and
  the register says so in the entry rather than implying an alert exists.

---

## Current state (2026-11-15, verified via `gh api` + `pip-audit` + OSV)

As of 2026-11-15, **0 open Dependabot alerts** on `dev`. Five were open at the start of
that session, and each one resolved:

- **1 alert FIXED, not dismissed** — `basic-ftp` CVE-2026-126345 (GHSA-5pm8-86m8-9m6r,
  MEDIUM) in `apps/web/package-lock.json`. The fix (6.2.4) is not reachable through the
  dependency chain: `get-uri`, its only parent, requires `basic-ftp ^5.3.1` in every
  published version, 8.0.1 included. It was closed with an npm override — the same
  mechanism this lockfile already uses for the MEDIUM advisories in `glob`, `minimatch`,
  `qs` and `serialize-javascript`. The package is dev-scope (it reaches the proxy tooling
  through `pac-proxy-agent` and never the shipped bundle or the container).
- **4 alerts dismissed via API** — the chromadb advisories CVE-2026-45833 (#640),
  CVE-2026-45829 (#653), CVE-2026-45831 (#639) and CVE-2026-45830 (#638), each with reason
  `tolerable_risk`. Their disposition is unchanged and is documented in full below: no
  upstream fix exists (`first_patched_version: null`; the auth-layer fix is pending in
  chroma-core/chroma #7602), and the reachability analysis rests on the deployment shape,
  not on the version. The CI pip-audit gate ignores the same four advisory ids.
- **The manifest path changed** — the alerts now surface against `apps/api/requirements.txt`,
  the runtime manifest CI and the container image install, rather than against
  `pyproject.toml` + `uv.lock`. The pin itself did not move.
- **The same four advisories surfaced a second time against the lock** — Dependabot
  re-evaluates the dependency graph when a manifest appears, so the compiled closure
  `apps/api/requirements.lock.txt` (added later that day) produced the four alerts again
  (numbers 654-657). They were dismissed again, with the same reason and the same
  reachability argument: the file the alert points at changed, not the risk.

As of 2026-11-06, **0 open Dependabot alerts** on `dev`. The 13 alerts open at the
2026-09-12 session start (5 CRITICAL/HIGH + 4 HIGH + 2 MED + 2 LOW) all resolved by:

- **4 alerts auto-resolved by merged dependabot PRs**: Next.js CRITICAL RCE (GHSA-p293 +
  GHSA-2xp9-vwfh via PR #309), gitpython CRITICAL CVE-2026-78676 + 2 HIGH + 2 MED (via
  PR #300), js-yaml HIGH CVE-2026-84375 (via PRs #310 + #311), sharp HIGH libheif (via
  PR #309).
- **3 alerts dismissed via API**:
  - `extract-zip` CVE-2026-19693 (HIGH, dev-only transitive via `@puppeteer/browsers`,
    never loaded in production) → reason: `not_used`.
  - `joi` CVE-2026-84367 + CVE-2026-84368 (LOW, CVSS 3.7 prototype pollution) → reason:
    `tolerable_risk` (below frozen-policy critical/high threshold per CLAUDE.md;
    the public demo does not exercise untrusted schemas).
- **3 alerts were chromadb CVEs whose ALERTS auto-resolved** when dependabot
  re-evaluated after the lockfile update (transitive chromadb 1.x → 0.5.x range was
  re-checked and found unaffected). **The alerts closing did not mean the risk was
  fixed** — the underlying CVEs still have no upstream patch, and the accepted-risk
  disposition below still stands. The reachability analysis is unchanged; only the
  alert count changed.

The later 2026-11-06 batch (335 → 11 → 1 → 0) is recorded in the History section. The
one remaining accepted LOW (`deepmerge`) was dismissed via the API with reason
`tolerable_risk` on 2026-11-06 and is documented in the MEDIUM/LOW section below.

## Historical chromadb CVE disposition (still relevant — see § Reachability analysis below)

The chromadb CVE analysis below remains accurate, but the pin it was written against
changed on 2026-11-08. As of 2026-11-08:
- The project pins `chromadb>=1.3.5,<2.0.0` (locked to 1.5.9 per `requirements.txt`) together with
  `langchain-chroma>=1.1.0,<2.0.0`. The old `chromadb>=0.5,<0.6` pin is gone: it made
  `pip install -e .` downgrade chromadb underneath `langchain-chroma`, whose import then
  fails (`cannot import name 'Search'`), and `chroma_store.py` swallows that ImportError —
  the vector store switched itself off. `langchain-chroma 1.1.0` declares
  `chromadb>=1.3.5,<2.0.0`, so the two have to move together.
- All 4 known chromadb CVEs are now inside the affected range of the pinned version
  (CVE-2026-45830, -45833, -45831, -45829). None has an upstream fix
  (`first_patched_version: null` per OSV; the auth-layer fix is pending in
  chroma-core/chroma #7602).
- **CVE-2026-45829 (GHSA-f4j7-r4q5-qw2c) — pre-authentication code injection
  (CVSSv3 9.0, AV:N/AC:L/PR:N/UI:N)** — was **NOT APPLICABLE** while the project pinned
  chromadb 0.5.x, because OSV shows the affected range starting at chromadb **1.0.0** and
  running through 1.5.9 (the latest release to date). The new pin sits inside that range,
  so the version argument no longer holds and the disposition is now **reachability-based**,
  exactly like the other three: see § CVE-2026-45829 below.
- The reachability arguments do not depend on the version: they rest on the ChromaDB HTTP
  API not being exposed, `trust_remote_code` never being set, single-tenant operation and
  ephemeral storage. All four still hold after the pin change (re-verified 2026-11-08 in
  `apps/api/vector_store/chroma_store.py` and `deploy/compose/*.yml`).

| GHSA | CVE | CVSSv4 | EPSS | First patched | Affected manifest paths | Alerts |
|---|---|---|---|---|---|---|
| GHSA-36p7-vc44-83pf | CVE-2026-45833 | **9.4** | 0.00342 | NONE | apps/api/requirements.txt | #640 |
| GHSA-xph7-9rjv-w5fr | CVE-2026-45831 | 8.8 | 0.00237 | NONE | apps/api/requirements.txt | #639 |
| GHSA-2wm9-hf6c-p5cr | CVE-2026-45830 | 8.8 | 0.00345 | NONE | apps/api/requirements.txt | #638 |

CVE-2026-45829 (GHSA-f4j7-r4q5-qw2c) is the fourth one; it carries its own section below
and its alert is #653.

**Severity mix:** 2 CRITICAL (CVE-2026-45833 × 2 paths) + 4 HIGH (CVE-2026-45831 × 2 paths +
CVE-2026-45830 × 2 paths).

**EPSS interpretation:** all three CVEs have EPSS percentiles < 30th percentile, meaning
they are NOT currently being exploited in the wild per the EPSS exploitation model
(FIRST.org, updated daily). Risk profile is dominated by theoretical reachability, not
active exploitation.

---

## CRITICAL (2 alerts — CVE-2026-45833, code injection)

### ChromaDB — CVE-2026-45833 (GHSA-36p7-vc44-83pf) · 2 alerts (#320, #323)

- **Vulnerable range:** `>= 0.4.17, <= 1.5.9` (project pins `chromadb>=1.3.5,<2.0.0` per
  `apps/api/pyproject.toml`)
- **Manifest paths surfaced:** `apps/api/requirements.txt` (the pin lives there), `apps/api/pyproject.toml`
- **Upstream fix:** `first_patched_version: null`. HiddenLayer advisory
  (https://www.hiddenlayer.com/sai-security-advisory/2026-06-chromadb-5) notes the fix is
  pending in chroma-core/chroma PR #7602.
- **Severity justification:** CVSSv4 = 9.4 (`AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H`).
  CWE-94 (Improper Control of Generation of Code — Code Injection).
- **Attack vector (per GHSA):** an **authenticated** attacker who holds
  `UPDATE_COLLECTION` permission sends a malicious model repository URL with
  `trust_remote_code=true` to `/api/v2/tenants/{tenant}/databases/{db}/collections/{id}`.
  The ChromaDB server then loads and executes the malicious code via its embedding
  model loader.
- **Reachability analysis in this deployment:**
  - ChromaDB runs as an **in-process** Python client inside the FastAPI worker — there is
    **no separate network port** for ChromaDB itself. No `0.0.0.0:8000` listener on the
    chromadb process; the only public ingress is the FastAPI app.
  - The vulnerable ChromaDB HTTP endpoint
    `/api/v2/tenants/.../collections/{collection_id}` is **not exposed** by this app.
    The FastAPI routes are all under `/api/v1/*` and `/health`. A search of the OpenAPI
    schema confirms no `/api/v2/...` route is registered (verified 2026-08-25 via
    `GET /openapi.json` on the staging deployment).
  - **Authentication prerequisite is not met:** ChromaDB's `UPDATE_COLLECTION` permission
    is granted by ChromaDB's own auth layer (not by our FastAPI auth). The deployment
    uses the default `default_tenant` with no ChromaDB-side user accounts configured;
    ChromaDB requires `Authorization: Bearer <token>` for any permission-scoped operation,
    and no such tokens are issued by the FastAPI app.
  - **Trust_remote_code path is not reachable:** the FastAPI app never instantiates a
    ChromaDB embedding function with `trust_remote_code=true`. The agent runtime uses
    `fastembed` (a sandboxed ONNX-based embedder) for embeddings, not ChromaDB's
    `SentenceTransformerEmbeddingFunction` which is the affected loader.
  - **Deployment context is ephemeral:** `SEED_ON_STARTUP=false` and
    `VECTOR_PERSIST_ENABLED=false` in the deployment environment. Each instance starts
    with an empty in-memory ChromaDB index that does not persist. The vulnerable code
    path requires pre-existing collection state to be meaningful.
- **Mitigation in place:** the attack chain (authenticated ChromaDB user + malicious model
  URL + pre-existing collection + `trust_remote_code=true` flag) requires four
  independent preconditions, **none of which are reachable in this deployment**.
- **Decision:** **ACCEPTED — attack chain not reachable.** Next review: weekly Monday.
  When `first_patched_version` becomes non-null, transition to `pr-triage` for a
  CVE-fix PR (the `pyproject.toml` upper bound may need widening — allowed under
  frozen-policy "Security patches" row).

---

## HIGH (4 alerts — CVE-2026-45831 + CVE-2026-45830)

### ChromaDB — CVE-2026-45831 (GHSA-xph7-9rjv-w5fr) · 2 alerts (#316, #322)

- **Vulnerable range:** `>= 0.5.0, <= 1.5.9` (project pin `>=1.3.5,<2.0.0` IS in range)
- **Manifest paths surfaced:** `apps/api/pyproject.toml`, `apps/api/uv.lock`
- **Upstream fix:** `first_patched_version: null`. Fix tracked in chroma-core/chroma
  PR #7602 (same PR as CVE-2026-45833).
- **Severity justification:** CVSSv4 = 8.8
  (`AV:N/AC:L/AT:P/PR:L/UI:N/VC:H/VI:H/VA:N/SC:H/SI:H/SA:N`). CWE-863 (Incorrect
  Authorization).
- **Attack vector (per GHSA):** the `SimpleRBACAuthorizationProvider` evaluates whether
  a user holds a given permission (e.g., `read`, `write`) but does **not** check which
  tenant, database, or collection that permission applies to. An authenticated user
  with `read` permission on tenant A can read collections in tenant B.
- **Reachability analysis in this deployment:**
  - The vulnerability requires **multiple tenants** to exist for the cross-tenant data
    exposure to be meaningful. This deployment uses the default single-tenant
    ChromaDB configuration (`default_tenant` only). No multi-tenant setup is created
    by the FastAPI app, and no mechanism exists for an attacker to create additional
    tenants.
  - The vulnerable code path is reached when `Authorization: Bearer <token>` is sent to
    ChromaDB. The FastAPI app does not proxy ChromaDB's HTTP API (it's in-process), and
    no ChromaDB-side tokens are issued or accepted.
  - CWE-863 requires a permission check to **bypass**; this deployment does not call
    ChromaDB with any user-controlled permission check that could be bypassed.
- **Mitigation in place:** single-tenant deployment + in-process ChromaDB client + no
  ChromaDB-side auth tokens = cross-tenant path is structurally unreachable.
- **Decision:** **ACCEPTED — multi-tenant prerequisite not met.**

### ChromaDB — CVE-2026-45830 (GHSA-2wm9-hf6c-p5cr) · 2 alerts (#318, #321)

- **Vulnerable range:** `>= 0.4.17, <= 1.5.9` (project pin in range)
- **Manifest paths surfaced:** `apps/api/pyproject.toml`, `apps/api/uv.lock`
- **Upstream fix:** `first_patched_version: null`. Fix tracked in chroma-core/chroma
  PR #7602.
- **Severity justification:** CVSSv4 = 8.8. CWE-266 (Incorrect Privilege Assignment) +
  CWE-639 (Authorization Bypass Through User-Controlled Key).
- **Attack vector (per GHSA):** an **authenticated** user can arbitrarily read, write,
  update, or delete data in **any** tenant's collection, regardless of which tenant
  they belong to.
- **Reachability analysis in this deployment:**
  - Same single-tenant constraint as CVE-2026-45831 — no multi-tenant scenario to
    exploit.
  - Additionally, `VECTOR_PERSIST_ENABLED=false` means collections created during an
    attack window are discarded when the Render instance restarts (auto-sleep on free
    tier, manual redeploy on every `main` push). The blast radius of any successful
    attack is bounded to a single ephemeral instance lifetime.
  - The vulnerable code path is reachable only via ChromaDB's HTTP API, which is not
    exposed by this deployment (see CVE-2026-45833 reachability analysis).
- **Mitigation in place:** single-tenant + ephemeral storage + no public ChromaDB HTTP
  API = attack path is structurally unreachable.
- **Decision:** **ACCEPTED — multi-tenant prerequisite not met, ephemeral storage
  bounds blast radius.**

---

## CRITICAL (1 additional alert — CVE-2026-45829, pre-authentication code injection)

### ChromaDB — CVE-2026-45829 (GHSA-f4j7-r4q5-qw2c)

- **Vulnerable range:** `>= 1.0.0, <= 1.5.9` (project pins `chromadb>=1.3.5,<2.0.0`, locked
  to 1.5.9 — **inside the range**). Before 2026-11-08 the project pinned chromadb 0.5.x,
  which is below the range, and the disposition was therefore version-based; that argument
  no longer applies.
- **Manifest paths surfaced:** `apps/api/pyproject.toml`, `apps/api/requirements.txt`,
  `apps/api/uv.lock`
- **Upstream fix:** `first_patched_version: null`. chromadb 1.5.9 is the latest release to
  date, so there is no version to move to yet.
- **Severity justification:** CVSSv3 = 9.0 (`AV:N/AC:L/PR:N/UI:N`). CWE-94 (Improper
  Control of Generation of Code — Code Injection).
- **Attack vector (per GHSA):** the ChromaDB embedding-function loader executes remote
  model code when a collection is updated with a model repository URL and
  `trust_remote_code=true`. The pre-authentication rating means the ChromaDB HTTP endpoint
  that accepts such a collection update does not require a ChromaDB-issued token.
- **Reachability analysis in this deployment** (re-verified 2026-11-08):
  - ChromaDB is an **in-process embedded client** inside the FastAPI worker
    (`langchain_chroma.Chroma(persist_directory=...)` in
    `apps/api/vector_store/chroma_store.py:176-215`). There is **no ChromaDB server** in
    any compose file — `deploy/compose/docker-compose.yml` and
    `docker-compose.selfhosted.yml` mount `./chroma_db` as a **volume for the embedded
    persist directory**, they do not start a ChromaDB service. No ChromaDB HTTP listener
    exists, so the vulnerable endpoint is not reachable from the network at all.
  - The FastAPI app registers no `/api/v2/...` route; the only ingress is the FastAPI app
    itself.
  - **`trust_remote_code` is never set.** The embedding function is built in-process from
    configuration: FastEmbed (`_FastEmbedEmbeddings`, an ONNX-based sandboxed embedder) or
    OpenAI embeddings. ChromaDB's `SentenceTransformerEmbeddingFunction` — the affected
    loader — is never instantiated. Verified by grep over `apps/api`: no occurrence of
    `trust_remote_code`.
  - **No user-controlled path into the loader.** The embedding model name comes from
    application configuration, not from a request body, and no API route lets a caller
    supply a model repository URL or flip a loader flag.
  - The vulnerable path additionally requires pre-existing collection state to be
    meaningful; `SEED_ON_STARTUP=false` and an ephemeral index bound that blast radius.
- **Mitigation in place:** the attack chain (a reachable ChromaDB HTTP API + a caller who
  can choose a model repository URL + `trust_remote_code=true`) requires preconditions that
  are structurally absent: there is no HTTP API, and no caller controls the loader.
- **Decision:** **ACCEPTED — the vulnerable HTTP surface does not exist in this
  deployment.** This is a deliberate, documented consequence of pinning chromadb to a
  version that `langchain-chroma` can actually import: without it the vector store is
  silently disabled, which removes the product's search and CMA features entirely.
  Next review: weekly Monday. When `first_patched_version` becomes non-null, transition to
  `pr-triage` for a CVE-fix PR (the `pyproject.toml` upper bound may need widening —
  allowed under frozen-policy "Security patches" row).

---

## Cross-reference: combined chromadb CVE mitigation

CVE-2026-45833, -45831 and -45830 trace to the same root cause (insufficient
tenant/database/collection isolation in ChromaDB's auth layer) and are addressed by the same
upstream PR (chroma-core/chroma #7602). When `first_patched_version` becomes non-null for
any of the three, the other two will likely follow — the fix is a single auth-layer change,
not three independent patches. CVE-2026-45829 is a separate code-injection issue in the
embedding-function loader; it has no upstream fix either, and its reachability rests on the
same structural facts (no exposed ChromaDB HTTP API, `trust_remote_code` never set).

Per `.github/dependabot.yml` `security-updates-only: true`, dependabot will open a
`security(deps-api): bump chromadb` PR as soon as a fix is published. The
`open-pull-requests-limit: 5` per ecosystem was saturated by 10 routine PRs at the
start of this triage batch; that limit is now cleared (10 routine PRs closed in the
2026-08-25 session) so the next Monday cycle can author the CVE-fix PR.

If the fix lands in a chromadb version above the project's `<2.0.0` upper bound in
`pyproject.toml`, the bound-widening commit is **part of** the CVE-fix
commit and therefore allowed under frozen-policy "Security patches" row. No standalone
"widening" PR would be permitted.

---

## MEDIUM (0) and LOW (1)

### deepmerge — prototype pollution in `mergeObject()` (GHSA-gcqx-w48m-w2h4) · 1 alert (#604)

- **Vulnerable range:** `>= 4.2.0`, **no patched version published** — 4.3.1 is the latest
  release and the advisory carries `first_patched_version: null`.
- **Manifest path surfaced:** `apps/web/package-lock.json`
- **Severity:** LOW (prototype pollution of the object returned by `mergeObject()`; the
  polluted key is a build-tool option, not application state).
- **Reachability analysis in this deployment:**
  - `deepmerge@4.3.1` is pulled in by exactly two parents, both of which execute on a
    developer machine or a CI runner, never in a deployed runtime:
    - `@rollup/plugin-node-resolve@15.3.1` → `workbox-build@7.1.1` →
      `@ducanh2912/next-pwa@10.2.9` — the PWA/service-worker plugin, invoked during
      `next build`.
    - `jest-config@30.5.2` → `jest@30.5.2` — the test runner's config merge.
  - Neither copy is bundled into the browser output nor imported by the FastAPI
    container. The merged objects are the tool's own configuration (Rollup resolver
    options, Jest config), never user input.
- **Why it is not fixed:** there is no upstream patch to move to. The only way to
  remove the dependency path is to drop `@ducanh2912/next-pwa` (the offline/PWA
  support of the demo) or `jest` (the test suite) — both remove product or test
  capability, which the frozen-repo policy treats as a worse outcome than the
  accepted LOW risk.
- **Disposition:** the alert is dismissed via the API with reason `tolerable_risk`
  (done 2026-11-06). Re-check when upstream publishes a fix for `deepmerge` (the
  `deepmerge` 4.x line is the only affected range; a 5.x release would need an API
  review before adoption).

With that dismissal, the repository has **0 open Dependabot alerts** on the default
branch (`dev`), verified via `gh api repos/AleksNeStu/ai-real-estate-assistant/dependabot/alerts?state=open`.

As of 2026-08-26 review there were **zero MEDIUM** and **zero LOW** Dependabot alerts
open. The previous review (2026-08-25) reported 29 MEDIUM + 13 LOW; these 42 alerts have
auto-resolved in the 1-day interval (most likely via transitive-dep fixes that closed
the underlying vulnerable ranges).

---

## UNRATED (4) — orjson memory-safety advisories (PYSEC-2026-4403 / -4404 / -4405 / -4406)

- **Package:** `orjson` 3.13.0 — a **direct** pin in `apps/api/requirements.txt` (and in the
  compiled closure `apps/api/requirements.lock.txt`), and additionally required by
  `chromadb` (>= 3.9.12), `langgraph-sdk` (>= 3.11.5) and `langsmith` (>= 3.9.14).
- **Advisories and what they are:**

  | Advisory | Alias | Defect |
  |---|---|---|
  | PYSEC-2026-4404 | CVE-2026-111186 / GHSA-gxwc-9pfr-x84p | out-of-bounds write while dumping a list or a tuple (compact encoding) |
  | PYSEC-2026-4406 | CVE-2026-120506 / GHSA-x24x-6cph-g679 | out-of-bounds write while dumping a nested array |
  | PYSEC-2026-4403 | CVE-2026-111182 / GHSA-8w9h-qcf8-jg86 | 64-bit key-hash cache collision while loading → the wrong key is returned |
  | PYSEC-2026-4405 | CVE-2026-111189 / GHSA-xx49-6mph-j9xm | read of already-released memory while loading from a released C-contiguous memoryview |

- **Severity:** **unrated.** OSV returns `severity: null` and an empty `severity[]` for both
  the PYSEC ids and their CVE aliases; the GitHub advisory API returns `severity: "unknown"`
  with no CVSS object. No CVSS vector is published for any of the four as of 2026-12-11.
  They are recorded here as unrated rather than assigned a score of our own.
- **Published:** 2026-12-08 (PYSEC-2026-4406) and 2026-12-10 (the other three).
- **Vulnerable range:** every current release; **no patched version exists.** Each advisory
  carries `fix: None` and orjson 3.13.0 is the latest release — there is no version to
  upgrade to, so the advisory cannot be closed by an upgrade.
- **Reachability analysis in this deployment — verified live, not inferred:**
  - The application runs ChromaDB as an **embedded** client (`PersistentClient` over the
    rust bindings): `client type: Client`, `is HttpClient: False`, and neither
    `chromadb.api.fastapi` nor `chromadb.server.fastapi` is imported. Every orjson call site
    in chromadb lives in the HTTP-client classes (`chromadb/api/base_http_client.py:116`
    inside `_raise_chroma_error`, `api/fastapi.py`, `api/async_fastapi.py`) or in the server
    package — none of which the embedded path reaches.
  - `langsmith` is imported at runtime (through `langchain_core`), but its orjson use is
    confined to the tracing client, which is constructed only when `LANGCHAIN_TRACING`,
    `LANGCHAIN_TRACING_V2` or `LANGSMITH_TRACING` is set. This application configures none
    of them (`LANGCHAIN_TRACING=None`, `LANGCHAIN_TRACING_V2=None`, `LANGSMITH_TRACING=None`,
    `LANGSMITH_API_KEY=None`).
  - `langgraph-sdk` requires orjson, but the application never imports `langgraph`.
  - `mypy` requires orjson, but only for its build-time incremental cache, and mypy lives in
    `requirements-dev.txt` — not in the container image.
  - **The proof run (2026-12-11):** the real FastAPI application plus a full
    `HybridPropertyAgent` query were executed with `orjson.dumps`, `orjson.loads` and
    `langsmith.Client.__init__` instrumented. The positive control fired
    (`orjson.dumps`, `orjson.loads`), the agent ran, and the recorded result was
    **ZERO orjson calls and ZERO LangSmith client constructions** on the real application
    and agent path. The instrumentation was proven live before its silence was read as
    absence.
- **Why it is not fixed:** there is no upstream patch to move to. The only way to remove
  the dependency path is to drop chromadb, langsmith or langgraph-sdk from the closure —
  each removes product capability, which the frozen-repo policy treats as a worse outcome
  than an accepted, unreachable advisory.
- **Disposition:** accepted, reachability-based, exactly like the four chromadb advisories
  above. The CI pip-audit gate names the same four ids in
  `scripts/ci/ci_parity.py::build_pip_audit_cmd()`.
- **Dependabot:** alerts #736-#740 and #742-#744 opened on 2026-12-22 for the same four
  advisories (one per manifest, two of them critical, no patched version). They are dismissed
  as a tolerable risk with a link to this section. The reachability still holds on that day:
  no file of the application imports `orjson`, and ChromaDB is opened with a
  `PersistentClient` only.
- **Next review:** re-check when orjson publishes a release that carries a fix for any of
  the four, and read the Dependabot alert state from a token with the required scope.

## MEDIUM (1) — Pillow ImageMath integer division (CVE-2026-137940)

- **Package:** `Pillow` 13.0.0, the latest release; no patched version exists.
- **Advisory:** GHSA-rr9w-vmjp-9cg9. `ImageMath` divides `INT32_MIN` by `-1` and the process
  stops with a hardware exception. It needs an application that evaluates an `ImageMath`
  division on a visitor's image.
- **Why it is not reachable:** the application never imports `ImageMath`. Pillow is used in two
  places: `services/ocr_service.py` opens an uploaded page for text recognition, and
  `services/listing_photos.py` makes a photo or a logo smaller.
- **Disposition:** accepted, 2026-12-22 (Dependabot alerts #741 and #745).
- **Next review:** when Pillow publishes a release after 13.0.0.

---

## History

- **2026-12-23** — CodeQL alert 481 (`py/cookie-injection`) was dismissed as a false positive
  before the 5.17.0 release. A renewed session repeats the CSRF mark of the browser, and only
  when it fully matches `[A-Za-z0-9_-]{43}` (`own_csrf_token` in `core/jwt.py`), so it can carry
  neither an attribute nor a second header. It goes back to the browser that sent it.

- **2026-12-22** — Ten Dependabot alerts opened overnight: eight for the four `orjson` advisories
  already accepted on 2026-12-11 and two for `Pillow` CVE-2026-137940. None has a patched version;
  both are recorded above and dismissed as tolerable risks before the 5.15.0 release.

- **2026-12-11** — Four new advisories surfaced against `orjson` 3.13.0 in the compiled
  closure (`PYSEC-2026-4403`, `-4404`, `-4405`, `-4406`; published 2026-12-08/2026-12-10,
  severity unrated, `fix: None` for all four). They broke the local `make ci` gate, which
  had been green in every earlier night leg. The disposition is reachability-based and is
  documented in the UNRATED section above: the real application path was instrumented and
  proved to make **zero** orjson calls and construct **zero** LangSmith clients. The four
  ids were added to the named `--ignore-vuln` list in `scripts/ci/ci_parity.py` with that
  justification. The live Dependabot alert state was **not** readable this session (403 on
  a read-only token).

- **2026-11-15** — Five alerts were open at the session start and the repository returned to
  **0 open Dependabot alerts** on `dev`:
  - `basic-ftp` CVE-2026-126345 (MEDIUM) was **fixed**, not dismissed: an npm override in
    `apps/web/package.json` moves it to 6.2.4, because `get-uri` caps `basic-ftp` at
    `^5.3.1` in every published version and the advisory would otherwise stay open forever.
  - The four chromadb advisories were **dismissed** with reason `tolerable_risk` (alerts
    #638, #639, #640, #653). Their disposition is unchanged and was already written here:
    no upstream fix exists, and the reachability arguments rest on the deployment shape
    (embedded ChromaDB client, no HTTP API, no tenants, `trust_remote_code` never set).
  - The alerts now surface against `apps/api/requirements.txt` — the runtime manifest that
    CI and the container image install — because that file carries the pins. The pin did
    not move.

- **2026-11-08** — The chromadb pin moved from `>=0.5,<0.6` to `>=1.3.5,<2.0.0` (locked
  1.5.9) and `langchain-chroma>=1.1.0,<2.0.0` was added to `pyproject.toml` next to it.
  Reason: the old cap made `pip install -e .` downgrade chromadb underneath
  `langchain-chroma`; `langchain_chroma` cannot import against 0.5.x and
  `chroma_store.py` swallows that ImportError, so the vector store silently switched
  itself off. Consequences recorded here:
  - CVE-2026-45829 (GHSA-f4j7-r4q5-qw2c, CVSS 9.0, pre-auth code injection) is now
    **version-applicable** — the old "NOT APPLICABLE" disposition rested on the 0.5.x pin
    sitting below the affected range (1.0.0 … 1.5.9). It now carries a reachability-based
    disposition in its own section: the ChromaDB HTTP API does not exist in this
    deployment (embedded client, no server in any compose file), `trust_remote_code` is
    never set, and no caller controls the embedding loader.
  - The three already-accepted chromadb CVEs stay ACCEPTED — their reachability analysis
    never depended on the version, only on the deployment shape.
  - No upstream fix exists for any of the four (`first_patched_version: null`; chromadb
    1.5.9 is the latest release), so there is no version to move to yet.
- **2026-11-06** — Re-review after the critical/high security batch. Open Dependabot
  alerts on `dev` went 335 → 11 → **1 accepted LOW** (`deepmerge`, GHSA-gcqx-w48m-w2h4,
  no upstream fix, build-time-only reachability — see the MEDIUM/LOW section above).
  The other 10 closed by version changes: Pillow 12.3.0 → 13.0.0, authlib 1.6.12 →
  1.9.1, certifi → 2026.10.18, pyasn1 → 0.6.5, oauthlib → 4.0.1, joserfc → 1.7.5,
  dnspython → 2.9.0, msgpack → 1.2.3, filelock → 4.2.1, virtualenv → 21.14.9,
  tornado → 6.6, langgraph → 1.2.20, langgraph-sdk → 0.4.14,
  opentelemetry-api → 1.45.2 (backend lockfile), and dompurify → 3.4.17,
  @sentry/nextjs → 10.78.0, zod → 4.6.7, glob → 14.0.2, minimatch → 11.0.1,
  qs → 6.16.1, serialize-javascript → 7.1.3, follow-redirects → 1.16.2 (frontend).
  234 alerts that pointed at the deleted `poetry.lock` were dismissed as `not_used`
  (the manifest has not existed in the repository since the Poetry → pip migration).
- **2026-08-26** — Re-review. Previous draft documented 100 alerts based on
  `dependabot/alerts?per_page=100` returning a full page; the actual current count is 6
  alerts (94 alerts auto-resolved between 2026-08-25 and 2026-08-26 via transitive-dep
  fixes / upstream releases). Doc rewritten to reflect the 6 actual alerts with
  per-CVE reachability analysis, EPSS scores, and CVSSv4 justification.
- **2026-08-25** — Initial draft. Documented 100 alerts (3 CRITICAL chromadb code
  injection + 55 HIGH across GitPython/Pillow/chromadb/tornado/pyasn1/starlette/
  langsmith/...) + 29 MEDIUM + 13 LOW. Most of the 55 HIGH turned out to be
  transitive-dependency CVEs in packages that have since received upstream fixes and
  closed the vulnerable ranges without any change on `dev`.
