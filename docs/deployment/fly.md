# Deploying on Fly.io

[Fly.io](https://fly.io) runs the two published GHCR images as two Fly apps (backend
and frontend), each in a small VM that stops when idle. The configuration lives in
[`deploy/fly/backend.fly.toml`](../../deploy/fly/backend.fly.toml) and
[`deploy/fly/frontend.fly.toml`](../../deploy/fly/frontend.fly.toml). Nothing is
built on Fly: the files point at the same images the other variants use.

## Verification status

| Part | Status |
|------|--------|
| Both `fly.toml` files parse as TOML | verified 2026-12-11 |
| The images start and pass their health checks; `/api/v1/health` answers through the frontend proxy | verified 2026-12-11 on local Docker |
| `fly deploy` with these files, the checks and auto-stop behaviour | **not run**: written from the [fly.toml reference](https://docs.fly.io/reference/configuration); `flyctl` was not available to the author |
| Persistent volume for ChromaDB | **not enabled and not tested**, see below |

Treat this page as an experimental recipe until someone has run it end to end,
and please report what differs.

Pricing: Fly bills usage. Per its docs the Free plan gives $1 of credit to start
and $5 of usage a month once a card is added; check <https://fly.io/pricing> for
current terms.

## Prerequisites

- A Fly account and `flyctl` (`fly auth login`).
- Two unique app names (Fly app names are global), for example `myname-aire-api`
  and `myname-aire-web`.
- `API_ACCESS_KEY` (`openssl rand -hex 32`), the same on both apps.
- An LLM provider key for the assistant. Without one the search and the
  calculators work, and the chat asks the visitor for a key of their own.

## Steps

```bash
# 1. Backend
fly apps create myname-aire-api
fly secrets set API_ACCESS_KEY=<key> -a myname-aire-api
fly deploy -c deploy/fly/backend.fly.toml -a myname-aire-api

# 2. Frontend (points at the backend's public URL)
fly apps create myname-aire-web
fly secrets set API_ACCESS_KEY=<key> \
  BACKEND_API_URL=https://myname-aire-api.fly.dev/api/v1 -a myname-aire-web
fly deploy -c deploy/fly/frontend.fly.toml -a myname-aire-web

# 3. Let the backend accept the frontend's origin
fly secrets set CORS_ALLOW_ORIGINS=https://myname-aire-web.fly.dev -a myname-aire-api
```

For the assistant (and `DEMO_MODE=false` for your own listings instead of the
seeded ones):

```bash
fly secrets set DEFAULT_PROVIDER=openai OPENAI_API_KEY=<key> -a myname-aire-api
```

## Verify

```bash
curl -fsS https://myname-aire-api.fly.dev/health
curl -fsS https://myname-aire-web.fly.dev/api/v1/health
```

## Design choices and limits

- **The backend is public.** Fly's private `.internal` addresses are IPv6, and the
  image starts uvicorn on `0.0.0.0` (IPv4 only), so the frontend cannot reach it
  privately without changing the container command. The backend is protected by
  `API_ACCESS_KEY` and CORS; the browser still only talks to the frontend.
- **Vectors are in memory** (`VECTOR_PERSIST_ENABLED=false`) and the SQLite file is
  on the machine's ephemeral disk, so state is lost on redeploy and on auto-stop
  restarts. This matches the "constrained single host" recipe in
  [the deployment variants](VARIANTS.md).
- **Why no volume yet.** A Fly volume is mounted root-owned (see the
  [Fly community thread](https://community.fly.io/t/no-permission-to-create-directory-in-mounted-volume/3111)),
  while the backend image runs as the non-root `appuser` and would not be able to
  write to `/app/chroma_db`. Enabling persistence needs a way to fix the mount's
  ownership, which has not been tested here.
- **Idle behaviour.** `auto_stop_machines = "stop"` with `min_machines_running = 0`
  makes the first request after idle wait for a cold start; the backend health
  check allows 40 s. Set `min_machines_running = 1` to keep it warm.
- **Frontend health check** uses `/api/v1/health`, because `/` answers a 307
  redirect. That path is proxied to the backend, so the frontend reports
  unhealthy while the backend is down.
- Images use `:latest`; replace the tag in the `[build]` section to pin a release.

---

## See also

- [README.md](README.md) — the deployment index: every host, the ports and the health checks.
- [the deployment variants](VARIANTS.md) — the variants and the feature matrix.
- [railway.md](railway.md) · [cloud-run.md](cloud-run.md) · [coolify.md](coolify.md) — the other platform recipes.
