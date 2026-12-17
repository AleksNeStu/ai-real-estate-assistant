# Deploying with a self-hosted PaaS panel

[Coolify](https://coolify.io) is an open-source, self-hosted PaaS panel. You
install it on your own VPS, point it at this repository (or at a compose file),
and it builds, routes a domain and issues HTTPS certificates for you. It runs
Docker Compose stacks, so the full feature set of the
[VPS variant](../../DEPLOYMENT_VARIANTS.md) is available. Other panels that
deploy a Docker Compose stack work the same way - the compose file below is the
part that matters, not the panel.

The stack is described by one file:
[`deploy/compose/docker-compose.paas.yml`](../../deploy/compose/docker-compose.paas.yml).
It uses the pre-built GHCR images (no build on your server), publishes no host
ports, and leaves routing to the panel.

That file is **not** a copy of
[`docker-compose.quick.yml`](../../deploy/compose/docker-compose.quick.yml): it
publishes no host ports and sets no fixed container names — the panel's reverse
proxy routes the domain to the frontend's `expose: 3000`, and two copies of the
stack can coexist — it takes the image tag from `${AIRE_IMAGE_TAG:-latest}` so a
panel can pin a release, it makes `API_ACCESS_KEY` required instead of defaulting
it to `dev-secret-key`, and it leaves the resource limits and the logging driver
to the panel. The recipe uses the `paas` file for exactly that reason: the panel
assigns the domain and issues the certificate, so nothing may bind a host port.

## Verification status

| Part | Status |
|------|--------|
| `docker-compose.paas.yml` validates (`docker compose config`) | verified 2026-12-11 |
| The stack starts from the GHCR images; backend, frontend and Redis report healthy; `GET /api/v1/health` answers through the frontend proxy | verified 2026-12-11, local Docker |
| The panel steps below (UI labels, domain assignment) | **not run on a live panel**; written from the Coolify docs |

If a panel step differs from what you see, the compose file is the source of
truth and the panel docs win over this page. Corrections are welcome.

## Prerequisites

- A VPS with Docker and a running self-hosted panel (>= 2 GB RAM recommended;
  see the sizing table in [DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md#vps--dedicated-server--full-functionality)).
  Coolify needs Docker Compose 2.25 or later on the server.
- A domain whose DNS points at the server.
- `API_ACCESS_KEY`: generate one with `openssl rand -hex 32`.
- Optional: one LLM provider key (see `.env.example`). Without a key the stack
  runs in demo mode on the built-in MockLLM (`DEMO_MODE=true`, the default here).

## Environment variables

Set these in the panel's environment editor.

| Variable | Required | Notes |
|----------|----------|-------|
| `API_ACCESS_KEY` | yes | Shared by backend and frontend; the stack refuses to start without it |
| `CORS_ALLOW_ORIGINS` | recommended | Your public frontend URL, e.g. `https://realty.example.com`. Defaults to `*` |
| `DEMO_MODE` | no | `true` by default (MockLLM). Set `false` and add a provider key for real answers |
| `DEFAULT_PROVIDER` | no | `minimax` by default; match it to the key you set |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `MINIMAX_API_KEY` | one if `DEMO_MODE=false` | Provider keys |
| `AIRE_IMAGE_TAG` | no | Pin a release such as `v5.7.4`. Defaults to `latest` |

## Coolify

1. **Project -> New resource -> Docker Compose** (Git repository source, or paste
   the file as a raw compose definition).
2. For a Git source, set the repository and the compose file path to
   `deploy/compose/docker-compose.paas.yml`.
3. Add the environment variables above.
4. Assign your domain to the **frontend** service (container port `3000`). Leave
   the backend and Redis without a domain.
5. Deploy.

On another panel, the equivalent is: add a Compose service whose source is this
repository and whose compose path is `deploy/compose/docker-compose.paas.yml`, set
the same variables, give the `frontend` service the domain on port `3000`, and
deploy. The compose file is the contract; the panel's own labels differ.

## Verify

```bash
curl -fsS https://your-domain.example.com/api/v1/health
# {"status":"healthy", ...}
```

Then open the domain: the UI loads, and demo mode answers without any provider key.

## Data and upgrades

- ChromaDB lives in the `chroma_data` named volume and Redis in `redis_data`;
  both survive redeploys. Schedule volume backups in the panel.
- To upgrade, change `AIRE_IMAGE_TAG` (or redeploy `latest`) and redeploy.
- The default database is SQLite inside the backend container's filesystem. For
  durable relational data, use the `postgres` profile from
  [`docker-compose.yml`](../../deploy/compose/docker-compose.yml) as described in
  [DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md).

## Troubleshooting

- **"set API_ACCESS_KEY" on deploy:** the variable is missing in the panel.
- **502 from the proxy:** the domain points at the wrong service or port; it must
  target `frontend` on `3000`.
- **Browser CORS errors:** set `CORS_ALLOW_ORIGINS` to the exact public origin.

---

## See also

- [README.md](README.md) — the deployment index: every host, the ports and the health checks.
- [DEPLOYMENT_VARIANTS.md](../../DEPLOYMENT_VARIANTS.md) — the variants and the feature matrix.
- [railway.md](railway.md) · [fly.md](fly.md) · [cloud-run.md](cloud-run.md) — the other platform recipes.
