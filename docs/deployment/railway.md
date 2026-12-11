# Deploying on Railway

[Railway](https://railway.com) runs the two pre-built GHCR images as two services
in one project: the FastAPI backend and the Next.js frontend. The frontend calls
the backend over Railway's private network, so only the frontend gets a public
domain. The images are the same ones the VPS and Coolify/Dokploy variants use,
so nothing is built on Railway.

> `railway.toml` in the repository root is a separate, older recipe (Nixpacks,
> backend only, built from `apps/api`). The steps below do not use it: they
> deploy the Docker images, which include the pre-bundled embedding model and
> the same health check as every other variant.

## Verification status

| Part | Status |
|------|--------|
| The images start and pass their health checks on port 8000 / 3000 | verified 2026-12-11 on local Docker (same images) |
| Railway-specific steps: image source, variables, private networking, volume, domain | **not run on a live Railway project**; written from the Railway docs ([Docker image sources and variables](https://docs.railway.com/variables), [private networking](https://docs.railway.com/networking/private-networking), [templates](https://docs.railway.com/templates/create)) |
| One-click **Deploy on Railway** button | **not available yet**: a template must first be created in a Railway workspace; the button is added when its URL exists |

Railway is paid after the trial (Hobby plan, usage-based). Check
<https://railway.com/pricing> for current prices before you deploy.

## Prerequisites

- A Railway account and a new empty project.
- `API_ACCESS_KEY`: any long random value (`openssl rand -hex 32`). In a
  template, Railway can generate it: `${{secret(64, "abcdef0123456789")}}`.
- Optional: an LLM provider key. Without one the app runs in demo mode (MockLLM).

## Steps

### 1. Backend service

1. **New -> Docker Image**: `ghcr.io/aleksnestu/ai-real-estate-assistant/backend:latest`
   (pin a release such as `:v5.7.4` for repeatable deploys).
2. Name the service `backend`. Variables:

   | Variable | Value |
   |----------|-------|
   | `PORT` | `8000` (set it explicitly so other services can reference it) |
   | `ENVIRONMENT` | `production` |
   | `API_ACCESS_KEY` | your key |
   | `DEMO_MODE` | `true` (or `false` plus a provider key) |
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
