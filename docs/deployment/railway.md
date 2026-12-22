# Deploying on Railway

[Railway](https://railway.com) runs this project in one of two ways. Both are
supported; they differ in what Railway builds and in how many services you end
up with.

| | **Path A — Nixpacks from the repository** | **Path B — two GHCR image services** |
|---|---|---|
| What Railway builds | The backend, from `apps/api`, with Nixpacks | Nothing — it pulls the published images |
| The files | [`railway.toml`](../../railway.toml) | The steps under [Path B](#path-b--two-ghcr-image-services) below |
| Services | One: the backend | Two: the backend and the frontend |
| The frontend | Runs somewhere else — Vercel, or your own host | Deployed as the second Railway service |
| The embedding model | Downloaded on first boot (the image is not pre-bundled) | Pre-bundled in the image at build time |
| Pinning a version | The commit you point Railway at | The image tag — `:latest`, or a release such as `:v5.7.4` |

**Which to choose:** take **Path B** when you want the frontend and the backend
on Railway together — it is the only path where the browser's origin and the API
share one project and one private network. Take **Path A** when you only need
the API, or when the frontend already runs somewhere else: it is the shortest
path to a backend, and there is no image to pin and no release to wait for.

## Verification status

| Part | Status |
|------|--------|
| **Path B** — the images start and pass their health checks on port 8000 / 3000 | verified 2026-12-11 on local Docker (same images) |
| **Path B** — Railway-specific steps: image source, variables, private networking, volume, domain | **not run on a live Railway project**; written from the Railway docs ([Docker image sources and variables](https://docs.railway.com/variables), [private networking](https://docs.railway.com/networking/private-networking), [templates](https://docs.railway.com/templates/create)) |
| **Path B** — one-click **Deploy on Railway** button | **not available yet**: a template must first be created in a Railway workspace; the button is added when its URL exists |
| **Path A** — the `railway.toml` recipe | **not run**: the file ships with the repository, but no Railway project has been built from it |

Railway is paid after the trial (Hobby plan, usage-based). Check
<https://railway.com/pricing> for current prices before you deploy.

## Prerequisites

- A Railway account and a new empty project.
- `API_ACCESS_KEY`: any long random value (`openssl rand -hex 32`). In a
  template, Railway can generate it: `${{secret(64, "abcdef0123456789")}}`.
- An LLM provider key for the assistant. Without one the search and the
  calculators work, and the chat asks the visitor for a key of their own.

---

## Path A — Nixpacks from the repository

[`railway.toml`](../../railway.toml) in the repository root is the whole recipe:
Nixpacks builds `apps/api`, and Railway runs one service from it.

```toml
[build]
builder = "nixpacks"
buildPath = "apps/api"

[deploy]
startCommand = "uvicorn api.main:app --host 0.0.0.0 --port $PORT"
healthcheckPath = "/health"
```

Railway reads the file when you create the service from this repository, so
there is nothing to paste into the dashboard. Set the variables the backend
needs — `API_ACCESS_KEY`, and a provider key for the assistant — and let Railway assign the port: the start command reads `$PORT`, and the
health check follows it at `/health`.

**What this path does not give you:**

- **No frontend.** The repository's `railway.toml` declares one service, the
  backend. Run the frontend on Vercel or your own host and point it at this
  service's URL.
- **No pre-bundled embedding model.** The published image downloads the
  fastembed model at build time
  ([`deploy/docker/Dockerfile.backend`](../../deploy/docker/Dockerfile.backend));
  a Nixpacks build does not, so the first boot downloads it and needs egress to
  HuggingFace. The first request after that is slower than the rest.
- **No pinned release.** The build follows the commit Railway was pointed at.

---

## Path B — two GHCR image services

Railway runs the two pre-built GHCR images as two services in one project: the
FastAPI backend and the Next.js frontend. The frontend calls the backend over
Railway's private network, so only the frontend gets a public domain. The images
are the same ones the VPS and the Coolify variant use, so nothing is built on
Railway.

### 1. Backend service

1. **New -> Docker Image**: `ghcr.io/aleksnestu/ai-real-estate-assistant/backend:latest`
   (pin a release such as `:v5.7.4` for repeatable deploys).
2. Name the service `backend`. Variables:

   | Variable | Value |
   |----------|-------|
   | `PORT` | `8000` (set it explicitly so other services can reference it) |
   | `ENVIRONMENT` | `production` |
   | `API_ACCESS_KEY` | your key |
   | `DEMO_MODE` | `true` for the seeded catalogue, `false` for your own listings |
   | `OPENAI_API_KEY` (or another provider) | your key, for the assistant |
   | `CORS_ALLOW_ORIGINS` | the frontend's public URL, set after step 2 |
   | `CACHE_ENABLED` | `false` unless you add a Redis service and set `CACHE_REDIS_URL` |

3. Settings: **Healthcheck Path** `/health`. Do **not** enable public networking.
4. Right-click the service -> **Attach Volume**, mount path `/app/chroma_db`, so
   the vector index survives redeploys.

### 2. Frontend service

1. **New -> Docker Image**: `ghcr.io/aleksnestu/ai-real-estate-assistant/frontend:latest`.
2. Name it `frontend`. Variables:

   | Variable | Value |
   |----------|-------|
   | `PORT` | `3000` |
   | `API_ACCESS_KEY` | the same key as the backend (use a reference variable) |
   | `BACKEND_API_URL` | `http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:${{backend.PORT}}/api/v1` |
   | `NEXT_PUBLIC_API_URL` | `/api/v1` |
   | `NEXT_PUBLIC_DEMO_MODE` | `true` |

3. Settings: **Healthcheck Path** `/`; **Networking -> Generate Domain** (or add
   your own domain).
4. Copy the generated URL into the backend's `CORS_ALLOW_ORIGINS` and redeploy
   the backend.

## Verify

```bash
curl -fsS https://<your-frontend-domain>/api/v1/health
# {"status":"healthy", ...}
```

## Limits and notes

- The default database is SQLite on the backend container's filesystem and does
  not survive a redeploy unless you add a Railway Postgres service and set
  `DATABASE_URL` to its `postgresql+asyncpg://` URL.
- The frontend proxies `/api/v1/*` server-side and injects `API_ACCESS_KEY`; the
  browser never sees backend credentials.
- Next.js inlines `NEXT_PUBLIC_*` values at image build time, so
  `NEXT_PUBLIC_SITE_URL` (canonical URL, sitemap) cannot be changed with a
  runtime variable. The published image uses its default.

---

## See also

- [README.md](README.md) — the deployment index: every host, the ports and the health checks.
- [the deployment variants](VARIANTS.md) — the variants and the feature matrix.
- [fly.md](fly.md) · [cloud-run.md](cloud-run.md) · [coolify.md](coolify.md) — the other platform recipes.
