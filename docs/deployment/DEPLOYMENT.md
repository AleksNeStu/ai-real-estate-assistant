# Deployment Guide

This guide covers deploying the AI Real Estate Assistant.

## Prerequisites

Before deploying, ensure you have:

- A GitHub repository with the code
- Generated `API_ACCESS_KEY` (run: `openssl rand -hex 32`)
- Docker and Docker Compose (for local/containerized deployment)
- A host with a domain and TLS (for a public deployment)

---

## Architecture Overview

```
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│   Browser       │──────│  Frontend       │──────│  Backend        │
└─────────────────┘      │  Next.js App    │      │  FastAPI        │
                         │  /api/v1/*      │      │  Port 10000     │
                         └─────────────────┘      └─────────────────┘
```

**Key:** The frontend proxies all `/api/v1/*` requests server-side, injecting the API key. The browser never sees backend credentials.

That diagram is the platform-hosted (Render) topology, where the backend binds `10000` (`render.yaml`). The Docker Compose stack has the same shape with the backend on `8000` inside the container and `8082` on the host — the full port and health-check contract is in [the deployment index](README.md#ports-and-health-checks).

---

## Environment Variables

| Variable | Description | Where to Set |
|----------|-------------|-------------|
| `API_ACCESS_KEY` | Backend authentication key | Backend host + Frontend |
| `BACKEND_API_URL` | Backend endpoint URL | Frontend only (server-side) |
| `NEXT_PUBLIC_API_URL` | Frontend API prefix (`/api/v1`) | Frontend (build time) |
| `OPENAI_API_KEY` | LLM provider key | Backend |
| `CORS_ALLOW_ORIGINS` | Allowed origins | Backend |

---

## Docker Compose Deployment

### Step 1: Clone and Configure

```bash
git clone https://github.com/AleksNeStu/ai-real-estate-assistant.git
cd ai-real-estate-assistant
cp deploy/compose/.env.example deploy/compose/.env
# Edit deploy/compose/.env with your keys
```

The compose files resolve their variables from the `.env` **next to them** —
`deploy/compose/.env`, because that is the compose project's directory — and
not from the repository root.

### Step 2: Start Services

```bash
docker compose -f deploy/compose/docker-compose.yml up -d

# Check status
docker compose -f deploy/compose/docker-compose.yml ps

# View logs
docker compose -f deploy/compose/docker-compose.yml logs -f
```

### Step 3: Verify

```bash
# Backend health (host port 8082 -> container port 8000)
curl http://localhost:8082/health

# Frontend (host port 3082 -> container port 3000)
open http://localhost:3082
```

Both host ports are variables — `BACKEND_HOST_PORT` and `FRONTEND_HOST_PORT` —
so use the values your `.env` actually carries.

### The two optional profiles, and what they were proved to do

The compose file carries two profiles that the default stack leaves out. Both
were run on **2026-12-13** on a workstation (Docker 29.10.1), and both are
recorded here with the command, the answer and the date — a claim without a
transcript is a claim.

| Profile | What it starts | Proved on 2026-12-13 |
|---|---|---|
| `local-llm` | An Ollama container that pulls `llama3.2:3b` and answers **on the machine** — no API key, no internet, no cost. | yes — the chat endpoint answered a property question, and the response named the provider: `"provider": "ollama"`, 5 catalogue sources, 49.6 s on CPU |
| `internet` | A SearXNG container the web-research agent searches through, next to a provider that answers from the internet. | yes — the same question answered from Groq: `"provider": "groq"`, 5 catalogue sources, 31.0 s |

**The local model, answering.** The stack was started with the profile and the
local model forced, so nothing could answer from the internet by accident:

```bash
DEFAULT_PROVIDER=ollama FREE_TIER_PROVIDER_CASCADE=ollama \
  docker compose -f deploy/compose/docker-compose.yml --profile local-llm up -d

curl -sX POST http://localhost:8083/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What properties are available in Krakow? Give me the address and the price."}'
```

The deployment reported `"provider": "ollama"` and `"choices": [{"id": "ollama",
"label": "Ollama (Local)", "region": "local"}]` — the local runtime was the
only choice it offered. The answer carried the real catalogue: `ul.
Zwierzyniecka 3, Zwierzyniec, Kraków — 864 000 PLN` and `ul. Styczna 74,
Bronowice, Kraków — 195 000 PLN`, with five sources behind it.

**A provider from the internet, answering.** The same stack with the search
container and a provider that lives on the internet:

```bash
INTERNET_ENABLED=true DEFAULT_PROVIDER=groq FREE_TIER_PROVIDER_CASCADE=groq \
  docker compose -f deploy/compose/docker-compose.yml --profile internet up -d
```

The response named `"provider": "groq"` and the same two Kraków addresses, and
the backend logged the model it answered with. The deployment's
`DEFAULT_MODEL` still named another provider's model, and the log says what
happened:

```text
Provider 'groq' does not serve model 'MiniMax-M3.1-Flash' (Model
'MiniMax-M3.1-Flash' not available. Available: openai/gpt-oss-20b,
openai/gpt-oss-120b, qwen/qwen3.6-27b, qwen/qwen3.8-27b); answering with
'openai/gpt-oss-20b' instead.
```

**One model id, many providers.** A deployment names **one** default model
(`DEFAULT_MODEL`) and may answer from several providers — and a model id
belongs to one of them. When the named model is not one the chosen provider
serves, the provider's own first choice answers instead of the request
failing: the same rule that already applies when nothing is named. The
providers that pull their models on demand (Ollama) and the local runtime
accept every id, so this never touches them. The log line above is that
fallback, and the answer behind it was HTTP 200.

**The provider keys reach the container.** Every provider the product offers
can be configured on this stack: the backend's environment carries all of
them, under the names `apps/api/.env.example` documents. The guard
`apps/api/tests/unit/models/test_provider_catalogue.py` fails when one of
them is missing from a compose file.

### The smoke script, and the profiles

`scripts/docker/compose_smoke.py` builds the stack, waits for it to be
healthy and tears it down. It takes `--profile`, so the two profiles above are
smoke-tested the same way the default stack is:

```bash
python scripts/docker/compose_smoke.py --profile local-llm --build --keep-up
```

---

## Self-Hosted Deployment

The repository ships the Docker Compose stack; you run it on your own host.

### The quick way — the published images

The release workflow publishes an image per release tag, for `linux/amd64`
and `linux/arm64`. `deploy/docker-compose.selfhosted.yml` runs exactly those
images, so you do not build anything:

```bash
curl -O https://raw.githubusercontent.com/AleksNeStu/ai-real-estate-assistant/main/deploy/docker-compose.selfhosted.yml
cat > .env <<'ENV'
API_ACCESS_KEY=change-me
JWT_SECRET_KEY=change-me
SECURITY_PEPPER=change-me
ENV
# The stack keeps its database and its audit log in ./state, and its vector
# index in ./chroma_db. The backend runs as uid 999 and cannot write a
# root-owned directory, so these have to be writable for that user.
mkdir -p state chroma_db
chmod -R a+rwX state chroma_db
docker compose -f docker-compose.selfhosted.yml up -d
```

Pin the version you want — a floating tag makes the running code unknowable:

```bash
AIRE_IMAGE_TAG=5.1.8 docker compose -f docker-compose.selfhosted.yml up -d
```

A fork publishes under its own name; point the stack at those images with
`AIRE_IMAGE_REPO=ghcr.io/<owner>/<repo>`.

### The automated way — CI deploys for you

`.github/workflows/deploy-selfhosted.yml` does the whole thing on every
release tag: it connects over SSH, pulls the pinned images, restarts the
stack and checks the health endpoint. Give it the following repository
secrets and there is nothing left to do by hand:

| Secret | What it is |
|---|---|
| `DEPLOY_SSH_KEY` | the private key of a deploy user (PEM, no passphrase) |
| `DEPLOY_HOST` | hostname or IP of the server |
| `DEPLOY_USER` | the user to connect as |
| `DEPLOY_PORT` | SSH port (optional, default 22) |
| `DEPLOY_PATH` | the directory that holds the deployment |
| `DEPLOY_COMPOSE_FILE` | the compose file in that directory (optional) |
| `DEPLOY_HEALTH_URL` | a URL that answers 200 once the stack is up (optional) |

The server keeps its own configuration — the workflow only replaces the
images and restarts the stack. Put the compose file and a `.env` with the
access key, the JWT secret and the pepper in `DEPLOY_PATH`, and the file
permissions so that the deploy user can read the `.env`.

### The manual way — build the images yourself

If you would rather build from source than pull a published image:

### Step 1: Build the backend image

```bash
cd apps/api
docker build -f ../../deploy/docker/Dockerfile.backend -t ai-real-estate-backend .
```

### Step 2: Build the frontend image

```bash
cd apps/web
docker build -f ../../deploy/docker/Dockerfile.frontend -t ai-real-estate-frontend .
```

### Step 3: Start the stack

```bash
cp deploy/compose/.env.example deploy/compose/.env
# Edit deploy/compose/.env with your keys

docker compose -f deploy/compose/docker-compose.yml up -d
```

### Environment variables

Backend:

```bash
ENVIRONMENT=production
API_ACCESS_KEY=<your-key>
OPENAI_API_KEY=sk-...
CORS_ALLOW_ORIGINS=https://your-frontend.example.com
```

Frontend:

```bash
BACKEND_API_URL=https://your-backend.example.com
API_ACCESS_KEY=<same-key-as-backend>
NEXT_PUBLIC_API_URL=/api/v1
```

### Step 4: Put a reverse proxy in front

Terminate TLS with Caddy, Traefik, or Nginx and point your domain at the frontend.
See [docs/guides/deployment.md](../guides/deployment.md) for the Caddy walkthrough.

### Known Limitations (constrained single host)

- A 512 MB cap is not enough for a local LLM, web search, or a multi-worker backend
- The disk is ephemeral — anything user-generated is lost on the next deploy
- Use a persistent volume and a real database for anything load-bearing

---

## Post-Deployment Verification

```bash
# Backend health
curl https://your-backend.example.com/health

# Auth test
curl -X POST https://your-frontend.example.com/api/v1/verify-auth \
  -H "X-API-Key: $API_ACCESS_KEY"
```

---

## Troubleshooting

### CORS Errors

1. Verify `CORS_ALLOW_ORIGINS` includes your frontend URL
2. Check `ENVIRONMENT=production` is set

### 502 Bad Gateway

- The backend may still be starting up (wait 2-3 min)
- Check the backend container logs

### Build Failures

- Verify all environment variables are set
- Check the build logs

---

## Related

- [DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md) — comparison of Local Docker, VPS, and the constrained single host (feature matrix)
- [Docker Deployment Guide](../guides/deployment.md)
- [CI/CD Pipeline](../guides/ci-cd.md)
- [Troubleshooting](../guides/troubleshooting.md)
