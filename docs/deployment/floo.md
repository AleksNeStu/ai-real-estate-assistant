# Deploying on Floo

[Floo](https://getfloo.com) is a platform where your agent builds and runs
production web apps: hosting, managed Postgres, sign-in, scheduled jobs and
file storage, managed through its remote MCP server and API. This variant
runs the same two services as the Render blueprint in
[`render.yaml`](../../render.yaml) (the FastAPI backend and the Next.js
frontend), but with Floo's managed Postgres instead of the SQLite file the
constrained-host recipe falls back to, so user data survives redeploys.

Floo offers a 7-day free trial.

## Prerequisites

- A Floo account and API key
- An MCP-capable agent connected to the Floo remote MCP server at
  `https://api.getfloo.com/mcp` (Streamable HTTP, OAuth, or
  `Authorization: Bearer` with your Floo API key; see the
  [Floo MCP guide](https://getfloo.com/docs/guides/mcp))
- Generated `API_ACCESS_KEY` (run: `openssl rand -hex 32`)
- One LLM provider key (see `.env.example`)

## Architecture

| Service | Source | Notes |
|---------|--------|-------|
| Backend | `deploy/docker/Dockerfile.backend` | FastAPI, health check at `/health` |
| Frontend | `deploy/docker/Dockerfile.frontend` | Next.js, proxies `/api/v1/*` server-side |
| Database | Floo managed Postgres | Reached through `DATABASE_URL` |

The frontend proxies all `/api/v1/*` requests server-side and injects the
API key, exactly as in the other variants. The browser never sees backend
credentials.

## Steps

1. Connect your agent to the Floo MCP server (above) and point it at a
   checkout of this repository.
2. Ask the agent to create the backend app on Floo from
   `deploy/docker/Dockerfile.backend`, with a managed Postgres database
   attached, and set the backend environment variables below as secrets.
   Floo injects the database connection string; set `DATABASE_URL` to it in
   the async form the backend expects:
   `postgresql+asyncpg://user:password@host:5432/dbname`
   (the backend reads `DATABASE_URL` and only defaults to SQLite when it is
   unset, and `asyncpg` is already in `apps/api/requirements.txt`).
3. Ask the agent to create the frontend app from
   `deploy/docker/Dockerfile.frontend` and set its environment variables
   below, pointing `BACKEND_API_URL` at the deployed backend.
4. Set the backend's `CORS_ALLOW_ORIGINS` and `FRONTEND_URL` to the deployed
   frontend URL, then redeploy the backend.

## Environment variables

Backend (from `.env.example`):

```bash
ENVIRONMENT=production
API_ACCESS_KEY=<your-key>
DATABASE_URL=postgresql+asyncpg://user:password@host:5432/dbname
OPENAI_API_KEY=<redacted>          # or another provider key from .env.example
CORS_ALLOW_ORIGINS=https://your-frontend.example.com
FRONTEND_URL=https://your-frontend.example.com
CACHE_ENABLED=false           # no Redis sidecar in this variant
VECTOR_PERSIST_ENABLED=false  # ChromaDB stays in-memory; see limitations
```

Frontend (from `apps/web/.env.example`):

```bash
BACKEND_API_URL=https://your-backend.example.com/api/v1
API_ACCESS_KEY=<same-key-as-backend>
NEXT_PUBLIC_API_URL=/api/v1
NODE_ENV=production
```

## Verify

```bash
# Backend health
curl https://your-backend.example.com/health

# Frontend
open https://your-frontend.example.com
```

## Known limitations

- No Redis or SearXNG sidecar runs in this variant, so the response cache
  stays off (`CACHE_ENABLED=false`) and web search stays off unless you
  point the backend at an external instance. This matches the
  constrained-host recipe in
  [DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md).
- ChromaDB persistence needs a persistent volume; without one, keep
  `VECTOR_PERSIST_ENABLED=false` and treat the vector index as rebuildable.
  The relational data is not affected: it lives in managed Postgres.
- A local Ollama model does not run in this variant; use a hosted LLM
  provider key.
