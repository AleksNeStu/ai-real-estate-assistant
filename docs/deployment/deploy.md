# AI Real Estate Assistant — Deployment

## Target

| Environment | Platform | Host | Domain |
|---|---|---|---|
| Development | Local (Docker Compose or local scripts) | localhost | localhost |
| Staging | Render — the CI deploys it | Render | your staging domain |
| Production | Render, or your own host | Render, or your host | your domain |

> **Frozen demo per Rule 09c.** The public repository is a demo: CI runs on every
> push and pull request to `main` and `dev` (path-filtered), and releases are
> tag-driven. The CI deploys this repository's own environments; a deployment of
> your own is a manual step.

## Build

```bash
# Backend
cd apps/api
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --host 0.0.0.0 --port 8000

# Frontend
cd apps/web
pnpm install
pnpm build
pnpm start
```

## CI/CD

- CI runs on every push and pull request to `main` and `dev`.
- Releases are tag-driven: push a `v*` tag to publish container images.
- **The CI deploys two hosts by itself.** Render — the platform-hosted services
  — is deployed on every green CI run (`.github/workflows/deploy.yml`), and a
  self-hosted server is rolled onto the published images on every release tag
  (`.github/workflows/deploy-selfhosted.yml`, over SSH). The configuration for
  both ships in this repository: [`render.yaml`](../../render.yaml),
  [`deploy/docker-compose.selfhosted.yml`](../../deploy/docker-compose.selfhosted.yml)
  and the two workflow files.
- **The platform recipes are manual cookbooks.** Railway, Fly.io, Google Cloud
  Run and the self-hosted PaaS panel are documented in this folder —
  [railway.md](railway.md), [fly.md](fly.md), [cloud-run.md](cloud-run.md),
  [coolify.md](coolify.md) — and each one is run by hand.

## See also

- [README.md](README.md) — the deployment index: every host, the ports and the health checks.
- [DEPLOYMENT.md](DEPLOYMENT.md) — the full deployment guide.
