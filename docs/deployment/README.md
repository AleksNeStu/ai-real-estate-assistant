# Deployment

The index of the deployment story: which host runs this project, where the
recipe for each one lives, what the CI deploys on its own, and which ports and
health paths each host expects.

Two hosts are **supported** — the CI deploys them without anyone touching a
console. Four more are **documented recipes**: the same published images, run
by hand. One is **frontend-only**, and one is **manifests only**.

---

## The hosts at a glance

| Host | What it is | Where the recipe is | CI deploys it? | What you bring |
|---|---|---|---|---|
| **Render** | A platform-hosted web service. The free plan caps each service at 512 MB, so it runs the [constrained single host](../../DEPLOYMENT_VARIANTS.md#constrained-single-host--limited-functionality) profile. | [`render.yaml`](../../render.yaml) · [the deployment guide](DEPLOYMENT.md) | **Yes** — `.github/workflows/deploy.yml`, on every green CI run on `dev` or `main` | A Render account, `RENDER_API_KEY` and the service IDs as repository secrets, and the LLM provider key |
| **Self-hosted VPS (Docker)** | A server you own, running the published images behind a TLS terminator you control. | [`deploy/docker-compose.selfhosted.yml`](../../deploy/docker-compose.selfhosted.yml) · [the deployment guide](DEPLOYMENT.md) | **Yes** — `.github/workflows/deploy-selfhosted.yml`, on every `v*` release tag | An SSH key, a host, a deployment directory on it, and a domain |
| **Railway** | Two hosted services running the two GHCR images, or one service built from the repository. | [railway.md](railway.md) · [`railway.toml`](../../railway.toml) | No — a manual cookbook | A Railway account, `API_ACCESS_KEY`, the image names |
| **Fly.io** | Two Fly apps, one per image, each in a small VM that stops when idle. | [fly.md](fly.md) · [`backend.fly.toml`](../../deploy/fly/backend.fly.toml) · [`frontend.fly.toml`](../../deploy/fly/frontend.fly.toml) | No — a manual cookbook | A Fly account, `flyctl`, two globally unique app names, `API_ACCESS_KEY` |
| **Google Cloud Run** | Two serverless services, one per image, that scale to zero. | [cloud-run.md](cloud-run.md) | No — a manual cookbook | A Google Cloud project with billing, `gcloud`, `API_ACCESS_KEY` |
| **Self-hosted PaaS panel (Coolify)** | A Docker Compose stack on a panel you run yourself; the panel assigns the domain and issues the certificate. | [coolify.md](coolify.md) · [`docker-compose.paas.yml`](../../deploy/compose/docker-compose.paas.yml) | No — a manual cookbook | A VPS with the panel installed, a domain, `API_ACCESS_KEY` |
| **Vercel** | The Next.js frontend only. The repository carries a [`vercel.json`](../../vercel.json) and [`apps/web/vercel.json`](../../apps/web/vercel.json) plus the [`scripts/deployment/vercel.ps1`](../../scripts/deployment/vercel.ps1) helper. | No recipe in this folder — the two config files are the whole contract | No | A Vercel account; the backend stays where it is |
| **Kubernetes** | Manifests for a cluster you already run. | [`k8s/base/`](../../k8s/base/) · [`k8s/production/`](../../k8s/production/) | No | A cluster, `kubectl`, and a `ghcr.io` pull secret |

---

## The review matrix

What each host actually is, as opposed to what it is documented to be. The
table above says which host the CI deploys; this one says how far each recipe
has been carried. Every cell is read off the recipe's own verification table,
and each recipe carries the date it was checked.

| Host | Workable? | Proved in a real environment? | CI-driven? | Recipe |
|---|---|---|---|---|
| **Render** | yes — two web services in [`render.yaml`](../../render.yaml) | the images are verified on local Docker (2026-12-11); the staging answered **200** on 2026-12-13 with a **66.3 s** cold start; the CI-driven deploy went **live** on 2026-12-13 at 19:05 UTC on commit `9e547a3db`, so the staging serves this repository's tip; the platform-side build is not part of this repository. **Its search answers 503**: the free plan's 512 MB is not enough for the vector stack to start (Task #204) | yes — [`deploy.yml`](../../.github/workflows/deploy.yml), on every green CI run on `dev` or `main` | [DEPLOYMENT.md](DEPLOYMENT.md) |
| **Self-hosted VPS (Docker)** | yes — [the compose file](../../deploy/docker-compose.selfhosted.yml) | yes — the CI rolls the published images onto the host and waits for the health URL to answer | yes — [`deploy-selfhosted.yml`](../../.github/workflows/deploy-selfhosted.yml), on every `v*` tag | [DEPLOYMENT.md](DEPLOYMENT.md) |
| **Local Docker Compose** | yes — five compose files under [`deploy/compose/`](../../deploy/compose/) | yes — the CI builds the stack, waits for it to be healthy and runs the e2e suite against it; the two optional profiles were run by hand on 2026-12-13: `local-llm` answered from a local Ollama (`"provider": "ollama"`), `internet` answered from Groq (`"provider": "groq"`) — the transcripts are in [DEPLOYMENT.md](DEPLOYMENT.md#the-two-optional-profiles-and-what-they-were-proved-to-do) | yes — the `compose-stack` job in [`ci.yml`](../../.github/workflows/ci.yml) | [DEPLOYMENT.md](DEPLOYMENT.md) |
| **Railway** | partly — [`railway.toml`](../../railway.toml) is the backend service; the two GHCR services are the recipe's Path B | the images are verified on local Docker (2026-12-11); the Railway-specific steps are **not run on a live project** | no — a manual cookbook | [railway.md](railway.md) |
| **Fly.io** | yes — [two `fly.toml` files](../../deploy/fly/) | the files parse and the images pass their health checks locally (2026-12-11); `fly deploy` is **not run** | no — a manual cookbook | [fly.md](fly.md) |
| **Google Cloud Run** | the recipe, not a manifest — `gcloud run deploy` commands | every flag is checked against `gcloud` 571.0.0 and the images are verified locally (2026-12-11); the deploy is **not run** — no project and no billing were used | no — a manual cookbook | [cloud-run.md](cloud-run.md) |
| **Self-hosted PaaS panel (Coolify)** | yes — [the compose file](../../deploy/compose/docker-compose.paas.yml) | the file validates and the stack starts on local Docker (2026-12-11); the panel steps are **not run on a live panel** | no — a manual cookbook | [coolify.md](coolify.md) |
| **Vercel** | partly — two `vercel.json` files: the root one builds `apps/web`, the one inside it builds that folder. Pick one | **not run** | no | no recipe in this folder |
| **Kubernetes** | **no** — the deployment reads a `backend-secrets` Secret that no manifest creates, and the production ingress carries the literal `api.yourdomain.com` | **not run** | no | manifests only |

**What the three columns mean.** *Workable* is whether the configuration in
this repository is complete enough to run — the files are there, they parse,
and nothing is missing. *Proved in a real environment* is whether somebody
ran it on the host it names; a recipe whose own table says "not run" has not
been run, whatever it claims to do. *CI-driven* is whether a green run of
this repository's pipeline deploys it without a human.

**Why the honest row is there.** A recipe that says "not run" is more useful
than one that says "ready": the reader knows what they are getting. The
recipe that is not workable yet is named as not workable, with the two files
that have to change.

---

## The deployed backends, measured

The table above says what each recipe claims. This one is what the running
deployments answered on **2026-12-13**, from outside the machine. Every row
carries the command and the date; a row without a measurement does not go in.

| Probe | Command | Answered | What it showed |
|---|---|---|---|
| The public demo's health | `curl https://realty.kittray.com/api/health` | **200** in 0.29 s | `{"status":"healthy","service":"ai-real-estate-assistant"}` |
| The public demo's capabilities | `curl https://realty.kittray.com/api/v1/capabilities` | **200** in 0.20 s | `demo_llm_mode: false`, `provider: minimax`, `model: MiniMax-M3.1-Flash` |
| The public demo's search | `curl -X POST https://realty.kittray.com/api/v1/search -d '{"query":"2-bedroom apartments in Krakow under 500000 EUR","limit":3}'` | **200** in 0.39 s | a real deed from the register of transaction prices — `rcn-63570188`, ul. Aleja Kijowska 10, Kraków, 500 000 PLN, 38.27 m² |
| The Render staging's health | `curl https://realestate-api-wkm7.onrender.com/health` | **200** in **66.3 s** | `{"status":"healthy"}` — the cold start is measured, not assumed. The first probe gave up at 90 s; the second, given the same URL, answered in 66.3 s. |
| The Render staging's deploy | `GET /v1/services/{id}/deploys` (Render API, `RENDER_API_KEY_AVN`) | **live** | both services — `realestate-api` and `realestate-web` — are live on commit `9e547a3db`, deployed 2026-12-13 19:05 UTC. The deploy path is the CI's own, and it works: the build pool that spent itself in November had reset, so the staging rolls on every green run instead of serving the image of 2026-11-23. |
| The Render staging's dependencies | `curl 'https://realestate-api-wkm7.onrender.com/health/detailed?include_dependencies=true'` | **200** in 8.05 s | `vector_store: degraded — "Timed out after 4.0s"`, `llm_providers: degraded — "No LLM providers configured"`. The staging's own report: its vector store did not finish starting inside the health check's 4 s window, and it has no provider key (Task #203). |
| The Render staging's search | `curl -X POST https://realestate-api-wkm7.onrender.com/api/v1/search -d '{"query":"apartments in Krakow","limit":3}'` | **503** in 38.4 s | `{"detail":"Service unavailable","status_code":503,"request_id":"…"}` — the application's own body, so the request reached the app. The staging answers its health and its capabilities, and it does not answer a search. |

**The free plan sleeps, and it has to be woken.** The staging is a **free**
instance, so it hibernates after a spell of inactivity and the next request
wakes it. Measured on 2026-12-13: the first request after a quiet period
answered in **28.3 s** (the wake), and a burst of requests inside the wake
window got **502** from the proxy, then **503** with
`x-render-routing: hibernate-wake-error`, and then **429** once the limiter
tripped. After a 100 s quiet period the same endpoints answered **200 in
0.29 s**. So: give the staging one request, give it a minute, and do not
hammer it — a 429 or a 503 here is the platform's sleep, not the application.

**The staging cannot serve a search, and its size is the reason.** The
measurement above is the application's own report: the vector store's first use
loads the embedding runtime, and the health check's own 4 s bound
(`api/health.py`, `_bounded_dependency_check`) is shorter than that takes on a
free-plan instance — so the store is reported as degraded before it has
finished starting, and the search that needed it answers 503. Render's free
plan caps each service at **512 MB** on a shared **0.25 CPU**, which
`render.yaml` already budgets for (`WEB_CONCURRENCY=1`, no background workers,
small pools). The public demo is not on that budget and answers the same
search **200 in 0.39 s**, so the search path itself is sound. The fix is a plan
with more memory, and that is the operator's click — **Task #204**. Until then
the staging is a *partial* deployment: it answers `/health` and
`/api/v1/capabilities`, and a search on it answers 503.

**The demo still runs the released image.** Its `/capabilities` offers two
providers (`minimax`, `groq`), not the full roster this repository now
carries: the demo is rolled by a release tag, and the tag is the operator's
click. The code that carries every provider is on `dev` — and, since the CI
deploy works again, it is on the **Render staging** too. The demo is the one
address that still waits for a tag.

---

## Which one should I pick?

| If you want… | Pick | Because |
|---|---|---|
| A public URL, and no server of your own | **Render** | The CI builds and deploys it on every green push. The free plan is a 512 MB host, so the feature set is partial — see [the variant matrix](../../DEPLOYMENT_VARIANTS.md). |
| A real deployment on your own infrastructure | **Self-hosted VPS** | The CI rolls the published images onto it on every release tag. Nothing is capped except your own hardware. |
| A hosted platform other than Render, and you do not mind running the recipe by hand | **Railway** · **Fly.io** · **Cloud Run** | Three cookbooks for the same two images. Each one states exactly what was verified and what was not. |
| Domains and TLS without wiring a reverse proxy yourself, on a server you own | **Self-hosted PaaS panel** | One compose file; the panel routes the domain and issues the certificate. |
| Only the Next.js frontend | **Vercel** | The root `vercel.json` builds `apps/web`. There is no backend service and no recipe in this folder. |
| A Kubernetes cluster you already run | **Kubernetes** | Manifests only. The backend is covered; there is no frontend manifest. |
| To try the app without deploying anything | **Local Docker** | `docker compose -f deploy/compose/docker-compose.quick.yml up -d` pulls the published images and is ready in about a minute. |

---

## Every deployment document in this repository

| Document | What it covers |
|---|---|
| [DEPLOYMENT.md](DEPLOYMENT.md) | The main guide: prerequisites, the compose stack, the self-hosted deployment, the CI deploy, verification, troubleshooting. |
| [deploy.md](deploy.md) | The short version — the target matrix, the build, and what the CI actually does. |
| [railway.md](railway.md) | Railway, in two paths: Nixpacks from the repository, or the two GHCR services. |
| [fly.md](fly.md) | Fly.io: two apps, the `fly.toml` files, and the design choices behind them. |
| [cloud-run.md](cloud-run.md) | Google Cloud Run: two serverless services and the `gcloud` commands. |
| [coolify.md](coolify.md) | A self-hosted PaaS panel: one compose file, the panel steps, the domain. |
| [PRODUCTION_OPTIMIZATION.md](PRODUCTION_OPTIMIZATION.md) | Caching, metrics, connection pooling, rate limiting, scaling, the monitoring stack. |
| [../guides/deployment.md](../guides/deployment.md) | The Docker + Caddy walkthrough for a VPS, with the reverse proxy in front. |
| [../../DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md) | The variants — Local Docker, self-hosted VPS, Render, constrained single host — with the feature matrix. |
| [../../QUICKSTART.md](../../QUICKSTART.md) | The three ways to run the app locally. |
| [../../LOCAL_DEMO.md](../../LOCAL_DEMO.md) | The scripted local demo (auto-seeded data). |

### The files the recipes are built from

| File | What it is |
|---|---|
| [`../../render.yaml`](../../render.yaml) | The Render blueprint — two web services, their environment, their health checks. |
| [`../../railway.toml`](../../railway.toml) | The Railway Nixpacks recipe — a backend service built from `apps/api`. |
| [`../../vercel.json`](../../vercel.json) · [`../../apps/web/vercel.json`](../../apps/web/vercel.json) | The Vercel build configuration for the frontend. |
| [`../../deploy/docker-compose.selfhosted.yml`](../../deploy/docker-compose.selfhosted.yml) | The self-hosted stack: the published images, the state on disk, one published port. |
| [`../../deploy/compose/docker-compose.yml`](../../deploy/compose/docker-compose.yml) | The local / VPS baseline — builds from source, with the optional profiles. |
| [`../../deploy/compose/docker-compose.quick.yml`](../../deploy/compose/docker-compose.quick.yml) | The pre-built-image variant. |
| [`../../deploy/compose/docker-compose.prod.yml`](../../deploy/compose/docker-compose.prod.yml) | The production overlay: stricter rate limits, Sentry, no seed data. |
| [`../../deploy/compose/docker-compose.paas.yml`](../../deploy/compose/docker-compose.paas.yml) | The self-hosted PaaS panel variant: no host ports, a variable image tag. |
| [`../../deploy/compose/docker-compose.gpu.yml`](../../deploy/compose/docker-compose.gpu.yml) | The GPU overlay — local development only. |
| [`../../deploy/fly/backend.fly.toml`](../../deploy/fly/backend.fly.toml) · [`../../deploy/fly/frontend.fly.toml`](../../deploy/fly/frontend.fly.toml) | The two Fly app configurations. |
| [`../../k8s/base/backend-deployment.yaml`](../../k8s/base/backend-deployment.yaml) | The Kubernetes backend deployment, its service, its probes. |
| [`../../k8s/production/`](../../k8s/production/) | The production overlay: the ingress, the HPA, the Redis deployment. |

---

## Ports and health checks

The backend and the frontend do not listen on the same port everywhere, and the
frontend's health path is not the same everywhere either. This table is the
authoritative list — it is read off the files, not off the prose.

| Host | Backend port | Frontend port | Backend health path | Frontend health path | Source |
|---|---|---|---|---|---|
| **Render** | `10000` | `10000` | `/health` | `/` | [`render.yaml:19`](../../render.yaml), `:90`, `:105`, `:120` |
| **Self-hosted VPS (CI)** | `8000` in the container, not published | `3000` in the container; published as `${AIRE_BIND:-127.0.0.1}:${AIRE_PORT:-3000}` | `/health` | `/` | [`deploy/docker-compose.selfhosted.yml:51`](../../deploy/docker-compose.selfhosted.yml), `:94`, `:124`, `:143`, `:151` |
| **Local Docker Compose** | `8000` in the container, `8082` on the host | `3000` in the container, `3082` on the host | `/health` | `/` | [`deploy/compose/docker-compose.yml:18`](../../deploy/compose/docker-compose.yml), `:120`, `:155`, `:176` |
| **Railway — Path A** (`railway.toml`) | `$PORT` — Railway assigns it | — backend service only | `/health` | — | [`railway.toml:6`](../../railway.toml), `:7` |
| **Railway — Path B** (two GHCR services) | `8000` | `3000` | `/health` | `/` | [railway.md:42](railway.md), `:49`, `:60`, `:66` |
| **Fly.io** | `8000` | `3000` | `/health` | `/api/v1/health` | [`backend.fly.toml:12`](../../deploy/fly/backend.fly.toml), `:33`; [`frontend.fly.toml:13`](../../deploy/fly/frontend.fly.toml), `:32` |
| **Google Cloud Run** | `8000` (`--port 8000`) | `3000` (`--port 3000`) | `/health` | `/api/v1/health` | [cloud-run.md:46](cloud-run.md), `:56`, `:76`, `:77` |
| **Self-hosted PaaS panel** | `8000` (`expose`) | `3000` (`expose`) | `/health` | `/` | [`docker-compose.paas.yml:32`](../../deploy/compose/docker-compose.paas.yml), `:40`, `:54`, `:60` |
| **Kubernetes** | `8000` | — no frontend manifest | `/health` | — | [`k8s/base/backend-deployment.yaml:49`](../../k8s/base/backend-deployment.yaml), `:133` |

### Where two sources disagree, and which one wins

**Render's `10000` wins on Render.** The image listens on `8000` by default —
`EXPOSE ${PORT:-8000}` and `uvicorn … --port ${PORT:-8000}` in
[`deploy/docker/Dockerfile.backend:50-52`](../../deploy/docker/Dockerfile.backend) —
and every other recipe uses 8000. `render.yaml` sets `PORT=10000`, and the
platform's router talks to the port the service binds, so on Render the process
listens on 10000 and nothing else changes. The port belongs to the host, not to
the app: the health path is `/health` on every host.

**The frontend's health path depends on whether the probe follows redirects.**
The Next.js app answers `/` with a `307` to the locale route — the Fly recipe
says so in [`frontend.fly.toml:25-26`](../../deploy/fly/frontend.fly.toml). A
probe that follows redirects is satisfied by `/`: that is what the compose
health checks (`wget -qO- http://localhost:3000/`), Render's
`healthCheckPath: /` and Railway's `/` use. A probe that does **not** follow
redirects needs a `200`, so Fly.io and Cloud Run use `/api/v1/health` instead —
the frontend proxies that path to the backend, so it answers `200` only when the
backend is up. One rule: **the redirect-following probes use `/`, the strict
ones use `/api/v1/health`.**

**The backend serves one health handler under two paths.** `/health` and
`/api/v1/health` are the same function
([`apps/api/api/routers/monitoring.py:29-32`](../../apps/api/api/routers/monitoring.py)),
and the router is mounted without a prefix
([`apps/api/api/main.py:690`](../../apps/api/api/main.py)). Every configuration
uses `/health`; `/api/v1/health` exists for a client that only knows the API
base — the frontend's server-side proxy is such a client.

**On the self-hosted stack only the frontend is published.**
[`deploy/docker-compose.selfhosted.yml`](../../deploy/docker-compose.selfhosted.yml)
opens exactly one port, and it binds to `127.0.0.1` by default (line 151). The
backend is reachable only over the compose network, as `aire-backend:8000`.
Putting a TLS terminator in front of the published port is the deployment's own
business.

**On the self-hosted stack the health URL is yours to choose.** The CI waits
for `$DEPLOY_HEALTH_URL` to answer `200`
([`.github/workflows/deploy-selfhosted.yml:538`](../../.github/workflows/deploy-selfhosted.yml)),
so the path in that row is the default the compose file's own health check uses
— the secret can name a different one.

### What the CI probes

The deploy workflow does not invent its own paths: the backend probe is
`$RENDER_BACKEND_URL/health`
([`.github/workflows/deploy.yml:554`](../../.github/workflows/deploy.yml) and
`:593`) and the frontend probe is the frontend's root (`:960`), which accepts
the `307` as well as a `200`. The smoke test that follows reads the backend's
`/health` and expects `{"status":"healthy"}` (`:1122`).

---

## See also

- [../../DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md) — the variants and the feature matrix.
- [DEPLOYMENT.md](DEPLOYMENT.md) — the main deployment guide.
- [deploy.md](deploy.md) — the short version.
