# Deployment Variants

This document describes the supported deployment variants of the AI Real Estate Assistant, what features are available in each, and the trade-offs you should know about before choosing one.

> **TL;DR — Local Docker and VPS deployments run the full feature set. A constrained single host (512 MB per service) runs a subset of features by default.** If you want full functionality locally, use Docker Compose. If you want full functionality for real users, use a VPS.

---

## Variants at a glance

| Variant | Where it runs | Best for | Memory per service | All features? |
|---------|----------------|----------|--------------------|---------------|
| **Local Docker** | Your workstation | Contributors, evaluators, demos | 1 GB backend + 256 MB frontend (configurable) | ✅ Yes |
| **Self-hosted VPS** | A server you own | Real users, custom domain | Whatever your server has (≥ 2 GB recommended) | ✅ Yes |
| **Render** | Render's free plan — the CI deploys it | Public demo link, marketing | 512 MB | ⚠️ Partial — see matrix |
| **Constrained single host** | Any other host with 512 MB per service | The same profile, off Render | 512 MB | ⚠️ Partial — see matrix |

**Render and the self-hosted VPS are the two variants the CI deploys** — see
[the deployment index](docs/deployment/README.md). Render's free plan and the
constrained single host are the same profile (512 MB per service, a partial
feature set); Render is named on its own row because it is the host the CI
rolls out on every green push.

Two further options exist, and neither is a variant of its own: **Kubernetes
manifests** ([`k8s/base/`](k8s/base/) and [`k8s/production/`](k8s/production/)),
which orchestrate the backend on any cluster, and the **platform recipes**
below, which run the same published images on a host the CI does not touch.

---

## Feature availability matrix

| Feature | Local Docker | VPS | Constrained single host | Notes |
|---------|--------------|-----|-------------|-------|
| Conversational AI (hosted LLM) | ✅ | ✅ | ✅ | Requires an API key for OpenAI / Anthropic / Google / etc. |
| Conversational AI (local Ollama) | ✅ via `--profile local-llm` | ✅ | ❌ OOMs at 512 MB | Needs 4–8 GB RAM for a useful model |
| Vector search (ChromaDB) | ✅ persistent volume | ✅ | ⚠️ in-memory only | `VECTOR_PERSIST_ENABLED=false`; disk is ephemeral |
| Web search (SearXNG) | ✅ via `--profile internet` | ✅ | ❌ | `INTERNET_ENABLED=false` |
| PostgreSQL | ✅ via `--profile postgres` | ✅ | ❌ SQLite only | SQLite is the default in the compose files |
| OAuth (Google) | ✅ | ✅ | ✅ | Requires `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` envs |
| SMTP / email | ✅ | ✅ | ✅ | Requires `SMTP_*` envs |
| Notifications scheduler | ✅ | ✅ | ✅ | Conditional on env config |
| Uptime monitor | ✅ | ✅ | ⚠️ (no scheduler) | Use an external monitor (UptimeRobot, Better Stack) |
| Demo mode (MockLLM) | ✅ | ✅ | ✅ | Toggleable from the UI |
| Response cache (Redis) | ✅ | ✅ | ❌ not provisioned | Backend env is set, but no Redis service runs alongside |
| Persistent sessions | ✅ via volumes | ✅ | ❌ ephemeral filesystem | The instance restarts on every deploy |
| GPU acceleration (Ollama) | ✅ via `--profile local-llm,gpu` | ✅ | ❌ | Local development only; needs NVIDIA Container Toolkit |
| Multi-worker backend | ✅ | ✅ | ⚠️ tight at 512 MB | Set `WEB_CONCURRENCY=1` |

Legend: ✅ supported · ⚠️ supported with caveats · ❌ not supported / disabled

The third column describes the **constrained single host**, and Render's free
plan is exactly that — the [blueprint](render.yaml) pins the same knobs
the constrained recipe below lists (`WEB_CONCURRENCY=1`,
`VECTOR_PERSIST_ENABLED=false`, `CACHE_ENABLED=false`,
`UPTIME_MONITOR_ENABLED=false`, `ENABLE_NOTIFICATIONS=false`).

---

## Local Docker — full functionality

The baseline deployment runs the entire stack on a single machine. Optional profiles add services (local LLM, web search, GPU, PostgreSQL) without changing the core stack.

### Core services (always on)

- **Backend** — FastAPI on host port `8082` → container `8000`
- **Frontend** — Next.js on host port `3082` → container `3000`
- **Redis** — host port `16379` → container `6379` (response cache, session storage)

### Optional profiles

| Profile flag | Adds | When to use |
|--------------|------|-------------|
| `--profile local-llm` | Ollama (CPU) | You want a local LLM and don't have a GPU |
| `--profile local-llm,gpu` | Ollama (NVIDIA GPU) | You have an NVIDIA GPU + Docker NVIDIA toolkit |
| `--profile internet` | SearXNG (web search) | You want the agent to search the web |
| `--profile postgres` | PostgreSQL 16 | You want a production-grade DB instead of SQLite |

Profiles compose with each other. For example, `docker compose ... --profile local-llm --profile internet up -d` starts Ollama and SearXNG alongside the core services.

### Quick start

```bash
# 1. Configure
cp .env.example .env
# Edit .env — at minimum set API_ACCESS_KEY and one LLM provider key

# 2. Start core services
docker compose -f deploy/compose/docker-compose.yml up -d

# 3. Open
# Frontend: http://localhost:3082
# Backend:  http://localhost:8082
# API docs: http://localhost:8082/docs
```

For **pre-built GHCR images** (no local build):

```bash
docker compose -f deploy/compose/docker-compose.quick.yml up -d
```

For a **production-style overlay** (stricter rate limits, Sentry, no seed data):

```bash
docker compose \
  -f deploy/compose/docker-compose.yml \
  -f deploy/compose/docker-compose.prod.yml \
  --profile postgres up -d
```

See [LOCAL_DEMO.md](LOCAL_DEMO.md) for the scripted demo path (auto-seeded data), and [QUICKSTART.md](QUICKSTART.md) for the three common ways to run locally.

### Why local Docker is the recommended baseline

- No memory ceiling below whatever your machine has
- No egress restrictions (SearXNG, HuggingFace, Google APIs all reachable)
- Persistent volumes for ChromaDB, sessions, audit logs, notifications
- Profiles let you turn features on or off without editing files
- The same compose files work on a VPS — only the network exposure changes

---

## VPS / dedicated server — full functionality

A VPS runs the same Docker Compose stack as local Docker, but exposed to the public internet through a reverse proxy and a real domain. There are no feature compromises relative to local Docker; the only differences are operational (HTTPS, persistent host, monitoring).

### Recommended server sizing

| Workload | vCPU | RAM | Disk |
|----------|------|-----|------|
| Hosted LLM only (OpenAI / Anthropic / Google) | 2 | 4 GB | 40 GB |
| Hosted LLM + web search (SearXNG) | 2 | 6 GB | 40 GB |
| Hosted LLM + web search + local Ollama (llama3.2:3b) | 4 | 16 GB | 60 GB |
| Hosted LLM + web search + PostgreSQL | 2 | 8 GB | 80 GB |

These are floors. Always leave 30 % RAM headroom for the OS and spikes.

### Deployment outline

1. Provision a Linux VPS (Ubuntu 22.04+ recommended)
2. Install Docker Engine + the Compose plugin
3. Clone the repository and configure `.env` for production (`ENVIRONMENT=production`, real `API_ACCESS_KEY`, real `CORS_ALLOW_ORIGINS`)
4. Put a reverse proxy in front of the frontend (Caddy, Traefik, or Nginx) for HTTPS via Let's Encrypt
5. Start the stack:

   ```bash
   docker compose \
     -f deploy/compose/docker-compose.yml \
     -f deploy/compose/docker-compose.prod.yml \
     --profile postgres up -d
   ```

6. Point your domain's DNS at the server
7. Verify: `curl https://your-domain.com/api/v1/health`

The Caddy example in [docs/guides/deployment.md](docs/guides/deployment.md) walks through the full setup. Kubernetes manifests in [`k8s/base/`](k8s/base/) and [`k8s/production/`](k8s/production/) are an alternative for clusters.

### What you get

- ✅ Every feature in the matrix above
- ✅ Real domain + automatic HTTPS
- ✅ Persistent data (Postgres, ChromaDB on disk, sessions, audit logs)
- ✅ Multi-day uptime without cold starts
- ✅ Custom resource limits sized to your server

---

## Render — the CI-deployed platform variant

Render runs the backend and the frontend as two web services, and it is the host
the CI deploys on its own. The blueprint is [`render.yaml`](render.yaml): the
backend service `realestate-api` and the frontend service `realestate-web`, each
built by the platform from the repository's own Dockerfiles.

**Render's free plan caps each service at 512 MB**, so Render runs the
[constrained single host](#constrained-single-host--limited-functionality)
profile — the same knobs, the same partial feature set. The blueprint pins them
(`WEB_CONCURRENCY=1`, `VECTOR_PERSIST_ENABLED=false`, `CACHE_ENABLED=false`,
`UPTIME_MONITOR_ENABLED=false`, `ENABLE_NOTIFICATIONS=false`,
`SEED_ON_STARTUP=false`), because a single uvicorn worker is what fits under the
cap.

### What the CI does on a push

`.github/workflows/deploy.yml` waits for a green CI run on `dev` or `main`,
triggers a deploy through the Render API, waits for that deploy to settle
(the service keeps answering from the previous build while a new one is
building), warms the container — the free tier hibernates after ~15 minutes of
idle and answers `503` with a `Retry-After` on the first request — polls the
health path, and finishes with a smoke test.

Both services set `autoDeployTrigger: 'off'`. The platform's own auto-deploy
built the same commit a second time on every push, and the Hobby plan's 500
build minutes a month were spent in days.

### Ports and health

The backend binds `PORT=10000` — the platform's router talks to that port — and
the frontend binds the same one. The health paths are the backend's `/health`
and the frontend's `/`; the full contract, with the files it is read from, is in
[the deployment index](docs/deployment/README.md#ports-and-health-checks).

The browser never talks to the backend: the frontend's `BACKEND_API_URL` points
at the API service and the Next.js route handler proxies `/api/v1/*` server-side,
injecting the API key.

### The recipe

[docs/deployment/DEPLOYMENT.md](docs/deployment/DEPLOYMENT.md) walks through the
setup, and [docs/deployment/README.md](docs/deployment/README.md) is the index of
every host.

---

## Constrained single host — limited functionality

The public demo at <https://demo.propvectorai.com> runs on a single host with a persistent database
and a persistent vector index, so its catalogue survives a restart.

The rest of this section is the **recipe for a much tighter budget** — a host that gives each service
**512 MB RAM**. If you are deploying your own copy on a machine that small, the feature set and the
environment recipe below are what you get. It is not a description of the hosted demo.

### What works on a 512 MB host

- Conversational AI with any hosted LLM provider (OpenAI, Anthropic, Google, etc.)
- Demo mode (MockLLM)
- OAuth login (if Google env vars are set)
- SMTP / email (if SMTP env vars are set)
- The full chat, search, favorites, and lead-management UI

### What is **not** available at 512 MB (and why)

| Feature | Status | Why |
|---------|--------|-----|
| Local LLM (Ollama) | ❌ | Would OOM at 512 MB; needs 4–8 GB for a useful model |
| Web search (SearXNG) | ❌ | `INTERNET_ENABLED=false`; saves ~1 GB for the agent process |
| Persistent ChromaDB | ⚠️ in-memory only | `VECTOR_PERSIST_ENABLED=false`; the disk is ephemeral |
| Redis cache | ❌ | Not provisioned; the backend is configured for Redis but no service runs alongside |
| PostgreSQL | ❌ | SQLite only; ephemeral disk |
| Uptime monitor worker | ❌ | Use an external monitor (UptimeRobot, Better Stack) |
| GPU acceleration | ❌ | The host has no GPU |
| Multi-worker backend | ⚠️ tight at 512 MB | Set `WEB_CONCURRENCY=1` to avoid OOM |

### Constrained-single-host memory configuration (demo mode)

Set the env vars below so the service can boot and stay under 512 MB. This is the "demo" recipe — the app runs, the demo flows work, but a lot of optional features are intentionally turned off.

| Env var | Value | Why |
|---------|-------|-----|
| `DEMO_MODE` | `true` | Use `MockLLM` instead of real provider calls. **No external LLM API needed for the demo flow.** |
| `INTERNET_ENABLED` | `false` | Don't start SearXNG. Saves the agent process ~1 GB it would otherwise need for the search worker. |
| `SEED_ON_STARTUP` | `true` | Populate demo data on first boot so the chat and search UIs have something to show. |
| `VECTOR_PERSIST_ENABLED` | `false` | ChromaDB stays in-memory; no disk writes. |
| `WEB_CONCURRENCY` | `1` | **Single uvicorn worker.** Default would spawn 2+, each duplicating the FastAPI + LangChain + ONNX runtime heap (~400 MB / worker). 2 workers OOMs immediately at 512 MB. |
| `UPTIME_MONITOR_ENABLED` | `false` | Don't start the in-process uptime monitor worker. Use an external service (UptimeRobot, Better Stack) for actual monitoring. |
| `ENABLE_NOTIFICATIONS` | `false` | Don't start the notifications scheduler — another background worker that holds heap resident. |
| `DB_POOL_SIZE` | `3` | Smaller SQLAlchemy pool (default 10) — each connection holds memory. |
| `DB_MAX_OVERFLOW` | `3` | Match the smaller pool ceiling. |
| `CHROMA_INDEXING_WORKERS` | `1` | Single-threaded ChromaDB indexing. |
| `POOL_MAX_WORKERS` | `2` | Smaller global thread pool. |
| `CACHE_ENABLED` | `false` | Don't try to initialize the response cache (no Redis sidecar exists). |

**Net effect of the knobs above:** the backend boots in ~250–350 MB of RSS (vs. ~600–800 MB with defaults), which fits under the 512 MB cap with ~150–250 MB of headroom for request bursts. The frontend is a Next.js standalone build (~150 MB RSS) and fits well within the same plan.

**Trade-off:** in this mode, the demo can't answer questions that need real LLM reasoning, real embeddings, or real web search. The UI works end-to-end (chat, search, favorites, leads) but the LLM replies are scripted (MockLLM). For a diploma demo, that's usually fine — the goal is to show the architecture and UX, not the model quality.

### How to deploy on a constrained single host

See [docs/deployment/DEPLOYMENT.md](docs/deployment/DEPLOYMENT.md) for step-by-step instructions. The env vars in the table above are the source of truth for the constrained-single-host configuration.

### When a constrained single host is the right choice

- You want a public URL that anyone can hit without setting up Docker
- Marketing screenshots, link sharing, a "look, it works" demo
- A cheap staging environment to verify a PR end-to-end
- A **diploma / coursework demo** — the configured knobs (DEMO_MODE, no Ollama, no SearXNG, single worker) keep the service under 512 MB so the full UI is reachable end-to-end on a small host. The trade-off is that the LLM replies are scripted (MockLLM), not real. See "Constrained-single-host memory configuration" above.

### When a constrained single host is the wrong choice

- Real users with real traffic (the memory cap is not production-ready)
- You need vector search, web search, or a local LLM
- You need a persistent database (anything user-generated will be lost on the next deploy)

For those workloads, use a VPS.

---

## Documented recipes (manual cookbooks)

These run the same two published images on a host the CI does not touch. Each
recipe states what was verified and what was not; the shared port and
health-check contract is in
[the deployment index](docs/deployment/README.md#ports-and-health-checks).

| Host | Recipe | What you run | What to know |
|------|--------|--------------|--------------|
| **Railway** | [docs/deployment/railway.md](docs/deployment/railway.md) | Two GHCR services — or one Nixpacks service built from `apps/api` | The frontend reaches the backend over Railway's private network, so only the frontend gets a domain |
| **Fly.io** | [docs/deployment/fly.md](docs/deployment/fly.md) | Two Fly apps from [`deploy/fly/`](deploy/fly/) | Each app stops when idle, so the first request after a pause waits for a cold start |
| **Google Cloud Run** | [docs/deployment/cloud-run.md](docs/deployment/cloud-run.md) | Two serverless services from the GHCR images | Scales to zero; Cloud Run caches a moving tag such as `latest` for up to an hour, so pin a version |
| **Self-hosted PaaS panel (Coolify)** | [docs/deployment/coolify.md](docs/deployment/coolify.md) | One compose file, [`deploy/compose/docker-compose.paas.yml`](deploy/compose/docker-compose.paas.yml) | The panel routes the domain and issues the certificate; the compose file is the contract, not the panel |

### Frontend only

**Vercel** — the repository carries a root [`vercel.json`](vercel.json), an
[`apps/web/vercel.json`](apps/web/vercel.json) and the
[`scripts/deployment/vercel.ps1`](scripts/deployment/vercel.ps1) helper. There is
**no recipe** in this folder and no CI deploy: Vercel builds and serves the
Next.js frontend, and the backend stays where you already run it.

### Manifests only

**Kubernetes** — the manifests live in [`k8s/base/`](k8s/base/) (the backend
deployment, its service and its probes) and [`k8s/production/`](k8s/production/)
(the ingress, the horizontal pod autoscaler, the Redis deployment). They cover
the backend; there is no frontend manifest, and the CI does not apply them.

---

## Choosing the right variant

| Your goal | Use this |
|-----------|----------|
| Try the app quickly without setting up anything | The public demo (click the demo link) |
| Try the app locally with no build step | `docker-compose.quick.yml` |
| Develop or evaluate locally with full features | `docker-compose.yml` (with optional profiles) |
| Develop locally with GPU-accelerated Ollama | `docker-compose.yml` + `--profile local-llm,gpu` |
| Host for real users on your own infrastructure | The self-hosted VPS — `docker-compose.yml` + `docker-compose.prod.yml` overlay, or the CI's own roll-out |
| Let the CI host it for you, on a platform | Render (the CI deploys it on every green push) |
| Host on a Kubernetes cluster | The [`k8s/base/`](k8s/base/) and [`k8s/production/`](k8s/production/) manifests |
| Public staging link for a PR / demo | Constrained single host (acknowledge feature limits) |

If you are unsure, start with `docker-compose.quick.yml` locally — it pulls pre-built images, takes about a minute, and gives you the full feature set without any compilation.

---

## Related docs

- [QUICKSTART.md](QUICKSTART.md) — three ways to run the app
- [LOCAL_DEMO.md](LOCAL_DEMO.md) — local demo scripts (auto-seeded data)
- [container naming](deploy/compose/docker-compose.yml) — container naming convention
- [docs/deployment/README.md](docs/deployment/README.md) — the deployment index: every host, the ports, the health checks
- [docs/deployment/DEPLOYMENT.md](docs/deployment/DEPLOYMENT.md) — main deployment guide
- [docs/deployment/coolify.md](docs/deployment/coolify.md) — Coolify (self-hosted PaaS panel)
- [docs/deployment/cloud-run.md](docs/deployment/cloud-run.md) — Google Cloud Run (experimental, two services)
- [docs/deployment/fly.md](docs/deployment/fly.md) — Fly.io (experimental, two apps)
- [docs/deployment/railway.md](docs/deployment/railway.md) — Railway (two paths: Nixpacks or two image services)
- [docs/guides/deployment.md](docs/guides/deployment.md) — Docker + Caddy VPS guide
- [docs/guides/local-development.md](docs/guides/local-development.md) — local dev workflow
- [docs/guides/troubleshooting.md](docs/guides/troubleshooting.md) — common issues
- [deploy/compose/docker-compose.yml](deploy/compose/docker-compose.yml) — local / VPS compose baseline
- [deploy/compose/docker-compose.quick.yml](deploy/compose/docker-compose.quick.yml) — pre-built-image variant
- [deploy/compose/docker-compose.prod.yml](deploy/compose/docker-compose.prod.yml) — production overlay
- [deploy/compose/docker-compose.gpu.yml](deploy/compose/docker-compose.gpu.yml) — GPU overlay (local dev only)
- [k8s/base/](k8s/base/) — Kubernetes manifests: the backend deployment, its service, its probes
- [k8s/production/](k8s/production/) — Kubernetes manifests: the ingress, the HPA, the Redis deployment
