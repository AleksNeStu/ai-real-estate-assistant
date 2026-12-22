# Deploying on Google Cloud Run

[Cloud Run](https://cloud.google.com/run) runs the two published GHCR images as two
serverless services (backend, frontend) that scale to zero when idle. Nothing is
built: Cloud Run pulls public images from GitHub Container Registry directly
([supported registries](https://docs.cloud.google.com/run/docs/deploying)).

## Verification status

| Part | Status |
|------|--------|
| Every `gcloud run deploy` flag used below exists in `gcloud` 571.0.0 (`--help`) | verified 2026-12-11 |
| The images start and pass their health checks; `/api/v1/health` answers through the frontend proxy | verified 2026-12-11 on local Docker |
| An actual deploy to a Google Cloud project, cold-start time, cost | **not run**; no project or billing was used by the author |

Treat this as an experimental recipe until someone has run it end to end, and
report what differs.

Cloud Run has an always-free monthly quota (per its
[pricing page](https://cloud.google.com/run/pricing): the first 240,000 vCPU-seconds
and 450,000 GiB-seconds, figures based on `us-central1`). A project with billing
enabled is still required; check the page for current terms.

## Prerequisites

- A Google Cloud project with billing enabled and the `gcloud` CLI signed in.
- `API_ACCESS_KEY` (`openssl rand -hex 32`), the same on both services.
- An LLM provider key for the assistant. Without one the search and the
  calculators work, and the chat asks the visitor for a key of their own.

```bash
gcloud config set project <your-project>
gcloud services enable run.googleapis.com
REGION=europe-west1          # pick your region
TAG=latest                   # pin a release such as v5.7.4 for repeatable deploys
```

Cloud Run caches public GHCR images for up to an hour, so a moving tag such as
`latest` may serve an older build for a while; pin a version tag.

## Steps

```bash
# 1. Backend
gcloud run deploy aire-backend \
  --image ghcr.io/aleksnestu/ai-real-estate-assistant/backend:$TAG \
  --region $REGION --port 8000 \
  --memory 1Gi --cpu 1 --min-instances 0 --max-instances 2 \
  --allow-unauthenticated \
  --set-env-vars ENVIRONMENT=production,DEMO_MODE=true,VECTOR_PERSIST_ENABLED=false,CACHE_ENABLED=false,WEB_CONCURRENCY=1,API_ACCESS_KEY=<key>

BACKEND_URL=$(gcloud run services describe aire-backend --region $REGION --format='value(status.url)')

# 2. Frontend (points at the backend's URL)
gcloud run deploy aire-frontend \
  --image ghcr.io/aleksnestu/ai-real-estate-assistant/frontend:$TAG \
  --region $REGION --port 3000 \
  --memory 512Mi --cpu 1 --min-instances 0 --max-instances 2 \
  --allow-unauthenticated \
  --set-env-vars NEXT_PUBLIC_API_URL=/api/v1,NEXT_PUBLIC_DEMO_MODE=true,API_ACCESS_KEY=<key>,BACKEND_API_URL=$BACKEND_URL/api/v1

FRONTEND_URL=$(gcloud run services describe aire-frontend --region $REGION --format='value(status.url)')

# 3. Let the backend accept the frontend's origin
gcloud run services update aire-backend --region $REGION \
  --update-env-vars CORS_ALLOW_ORIGINS=$FRONTEND_URL
```

For the assistant, add a provider key to the backend: `--update-env-vars
DEFAULT_PROVIDER=openai` and `OPENAI_API_KEY`. For your own listings instead of
the seeded ones, set `DEMO_MODE=false`. Prefer Secret Manager for keys (`--set-secrets API_ACCESS_KEY=<secret>:latest`)
over plain environment variables.

## Verify

```bash
curl -fsS $BACKEND_URL/health
curl -fsS $FRONTEND_URL/api/v1/health
```

## Design choices and limits

- **Stateless by design.** The Cloud Run filesystem is in-memory and per instance:
  vectors stay in memory and the default SQLite file is lost on every restart and
  scale-to-zero. For durable data, point `DATABASE_URL` at a managed Postgres
  (`postgresql+asyncpg://...`, for example Cloud SQL); that path was not tested here.
- **The backend is public** (`--allow-unauthenticated`) and protected by
  `API_ACCESS_KEY` and CORS; the browser only talks to the frontend. Locking it
  behind IAM would need the frontend to send Google identity tokens, which the
  application does not do.
- **Cold starts.** The first request after idle waits for the container to start;
  set `--min-instances 1` to avoid it (this stops the scale-to-zero saving).
- **No Redis, no web search, no local LLM** in this variant, like the other
  hosted-container recipes in [the deployment variants](VARIANTS.md).

---

## See also

- [README.md](README.md) — the deployment index: every host, the ports and the health checks.
- [the deployment variants](VARIANTS.md) — the variants and the feature matrix.
- [railway.md](railway.md) · [fly.md](fly.md) · [coolify.md](coolify.md) — the other platform recipes.
