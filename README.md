<div align="center">
  <img src="apps/web/public/logo.svg" width="96" alt="AI Real Estate Assistant" />
</div>

# AI Real Estate Assistant

**Ask in natural language. Get matched listings.**

An open-source conversational assistant for property search, financial analysis
and market insight. Ask for *"2-bedroom apartment in Kraków under 500k"* and it
answers from a semantic index over your own catalogue — with 19 LLM providers,
a toolbelt behind the chat (mortgage, comparison, ROI, valuation) and nine
languages.

MIT licensed, an open landing page and a free account for the app itself, and
it runs on your own server as happily as it runs on a managed platform.

[![Python](https://img.shields.io/badge/Python-3.12+-blue?style=flat&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Web-Next.js_16-000000?style=flat&logo=next.js&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6.x-3178C6?style=flat&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![CI](https://github.com/AleksNeStu/ai-real-estate-assistant/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AleksNeStu/ai-real-estate-assistant/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Live Demo](https://img.shields.io/badge/Demo-Live-success?style=flat)](https://demo.propvectorai.com/)

## By the numbers

Counted from the repository itself by `scripts/metrics/collect_metrics.py`, so
every number here is a reading and not a remembering — the registry grew a
provider and this table followed. The same numbers, with the day they were
measured, are published on the site:
[demo.propvectorai.com/en/metrics](https://demo.propvectorai.com/en/metrics).

| Measure | What it is |
|---|---|
| `19` LLM providers | 17 answer over the internet with a key, 2 run on your own machine (Ollama and any OpenAI-compatible runtime) |
| `9` deployment targets | Render, a self-hosted VPS, local Docker Compose, Railway, Fly.io, Google Cloud Run, a self-hosted PaaS panel, Vercel and Kubernetes — 3 of them deployed by the CI on its own |
| `9` languages | English, Polish, Russian, German, Spanish, Italian, Portuguese, Turkish, Ukrainian |
| `7` deployment recipes · `5` compose files · `7` workflows | the documents, the stacks and the pipeline that ship it |

## Live demo

<div align="center">

### [**Try the live demo →**](https://demo.propvectorai.com/)

**The landing page is open — the app asks for a free account**

</div>

![The landing page at demo.propvectorai.com](assets/screenshots/home-dark.png)

**Six seconds of the demo** — the landing, the search with its results, the
assistant answering with its sources:

![Six seconds of the demo](assets/clips/demo-6s.gif)

The master is [`assets/clips/demo-6s.mp4`](assets/clips/demo-6s.mp4) — the same
six seconds as a video file.

Everything is live — no keys, no setup, and the account is free:

- **Natural-language search** — ask *"2-bedroom apartment in Kraków under 500k"* and get matched listings
- **A real toolbelt behind the chat** — mortgage calculator, rent-vs-buy, ROI, TCO, valuation with a multi-year price forecast
- **Interactive maps** — clustered markers with area analytics
- **`9` languages** — English, Polish, Russian, German, Spanish, Italian, Portuguese, Turkish, Ukrainian
- **Honest about its limits** — the demo answers with a model we pay for, so it costs nothing to explore, and falls back to a local one if the hosted one is unreachable; a real deployment uses the provider key you bring

The assistant answers with the catalogue in front of it, and shows where every
number came from:

![The assistant answering at demo.propvectorai.com](assets/screenshots/chat-dark.png)

**And the application behind it** — the same design system, the same tokens,
the same ledger:

| | |
|---|---|
| ![The search with its filters and map](assets/screenshots/search-dark.png) | ![The market trends with its indicators](assets/screenshots/market-trends-dark.png) |
| **Search** — the query, the filters and the map in one screen, the results as a ledger of prices | **Market trends** — the indicators, the price curve and the districts that moved |
| ![The tools of the assistant](assets/screenshots/tools-dark.png) | ![The market of a city](assets/screenshots/city-overview-dark.png) |
| **Tools** — the mortgage, the comparison, the valuation and the neighbourhood, in the chat | **City overview** — the market of a city, district by district |
| ![The agent directory](assets/screenshots/agents-dark.png) | ![The knowledge base](assets/screenshots/knowledge-dark.png) |
| **Agents** — the directory of the agents and their listings | **Knowledge** — the documents the assistant reads, and what it found in them |

**Go straight to a part of it:**

| Route | What it does |
|---|---|
| [`/en/search`](https://demo.propvectorai.com/en/search) | Semantic search over the demo catalogue, with filters and a map |
| [`/en/chat`](https://demo.propvectorai.com/en/chat) | The chat and its tools — mortgage, ROI, comparison |
| [`/en/city-overview`](https://demo.propvectorai.com/en/city-overview) | Per-city market analytics |
| [`/en/documents`](https://demo.propvectorai.com/en/documents) | Upload and query your own files |
| [`/en/agents`](https://demo.propvectorai.com/en/agents) | The agent directory and their listings |

## The design

**The interface this project is being ported to — the design, not the product.**
The screens below are a static prototype of the next version of the interface,
with no live data, no account and no model behind it. **They are not
screenshots of the running application** — the screens in
[Live demo](#live-demo) are, and those are the ones that show the product as it
runs today.

What the two share is the palette: the same tokens, out of
[`apps/web/src/app/globals.css`](apps/web/src/app/globals.css), in the light
theme and in the dark one. The comparison between them is therefore between two
renderings of one design, and not between two designs.

| | |
|---|---|
| ![The landing of the design](assets/design/Landing-dark.png) | ![The search of the design](assets/design/Search-dark.png) |
| **Landing** — five steps of the real interface, from a sentence to the official price | **Search** — the query, the filters and the map in one screen |
| ![The assistant of the design](assets/design/Chat-dark.png) | ![The mobile screens of the design](assets/design/Mobile-dark.png) |
| **Assistant** — the conversation, its tool calls and the ledger of the matches | **Mobile** — the key screens at 390 |

The full reference set — the analytics, the market trends, the valuation, the
CMA wizard, the knowledge base, the sign-in — is in
[`assets/design/`](assets/design), and both sets of images come out of one
capture pipeline —
`node scripts/utils/take_screenshots.js <page> dark <folder> -dark` — so the
live screens and the reference are captured the same way.

## What it does

| | |
|---|---|
| **Conversational search** | Natural-language queries with automatic filter extraction; hybrid semantic + keyword retrieval over ChromaDB with MMR reranking |
| **Financial tools** | Mortgage calculator, rent-vs-buy, ROI, TCO, comparative market analysis, AI valuation with a multi-year forecast |
| **Neighbourhood one-liner** | An AI summary of a district's character, lifestyle and accessibility, on every property page |
| **Maps** | Clustered markers, area comparisons, city-overview analytics |
| **Localisation** | `9` languages with EU AI Act compliance labels on AI output |
| **Security** | OWASP-hardened: rate limiting, audit logging, SSRF protection, dual-mode auth (API key + JWT), progressive security pipeline in CI |

## Why developers pick this

1. **Multi-provider LLM routing** — `19` providers with an automatic fallback
   chain; a per-request provider selection by header or parameter, no code
   change to switch models.
2. **Hybrid RAG + vector search** — a query-complexity classifier routes
   between RAG-only, hybrid RAG with enhancement, and agent-with-tools;
   ChromaDB with MMR reranking for the retrieval.
3. **A complete reference stack** — FastAPI + Next.js `16` + ChromaDB, Docker
   Compose and Kubernetes, CI that ships the images, and a self-host deploy
   path you can point at your own server.

## Tech stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI (Python `3.12+`) |
| Frontend | Next.js `16` + React `19` + TypeScript `6` |
| Vector DB | ChromaDB (semantic search + MMR reranking) |
| Relational DB | PostgreSQL / SQLite |
| LLM providers | OpenAI, Anthropic, Google, Grok, DeepSeek, MiniMax, OpenRouter, Together AI, Fireworks AI, HuggingFace, Groq, Mistral, Qwen, ZAI, Moonshot, OpenCode, NVIDIA NIM, Ollama, and any OpenAI-compatible runtime on your own machine |
| Container | Docker / Docker Compose / Kubernetes |
| CI/CD | GitHub Actions (CI, GHCR images, deploy) |
| Monitoring | Uptime Kuma + structured logs |

## Architecture

```mermaid
graph LR
    UI["Next.js Frontend"] --> Proxy["API Proxy"]
    Proxy --> API["FastAPI Backend"]
    API --> QA["Query Analyzer"]
    QA -->|Simple| RAG["RAG Engine"]
    QA -->|Complex| Agent["Hybrid Agent"]
    Agent --> Tools["Tools"]
    RAG --> VDB[("ChromaDB")]
    Tools --> LLM["AI Providers"]
    API --> DB[("PostgreSQL / SQLite")]
```

Full system design: [docs/architecture/large-saas-overview.md](docs/architecture/large-saas-overview.md).

## Quick start

One command, no API key:

```bash
curl -fsSL https://raw.githubusercontent.com/AleksNeStu/ai-real-estate-assistant/main/scripts/install/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/AleksNeStu/ai-real-estate-assistant/main/scripts/install/install.ps1 | iex
```

The installer clones the repository, writes the `.env` with a generated API key
and database password, creates the state directories, starts the stack, waits
for the health check and prints the URL it started. The assistant answers with
the built-in demo model; put a provider key in `deploy/compose/.env` and set
`DEMO_LLM_MODE=false` to use a real one.

Doing it by hand is eight lines:

```bash
git clone https://github.com/AleksNeStu/ai-real-estate-assistant.git
cd ai-real-estate-assistant

# Docker, demo mode, no API keys required
cp deploy/compose/.env.example deploy/compose/.env
# The backend runs as uid 999 and writes its state into these directories.
# On Linux Docker creates them as root, so they need write access for that
# user; on macOS and Windows Docker's own permissions already allow it.
mkdir -p deploy/compose/{chroma_db,data/audit,.preferences,.notifications,.sessions,uploads}
chmod -R a+rwX deploy/compose/{chroma_db,data/audit,.preferences,.notifications,.sessions,uploads}
docker compose -f deploy/compose/docker-compose.yml up --build
# Frontend: http://localhost:3082 · API: http://localhost:8082/docs
```

On Windows, `.\scripts\docker\start.ps1` does the same thing with the ports
assigned for you. For the manual path (uv + npm), the API reference and the
verification scripts, see the [5-minute quickstart](docs/development/QUICKSTART_5MIN.md).

## The sample sheet

Fourteen invented listings — Polish cities, prices in PLN, addresses on a
street that does not exist — ship with the repository, so the import chain has
something to read before you have a feed of your own.

| File | What it is |
|---|---|
| [`samples/properties-sample.xlsx`](samples/properties-sample.xlsx) | the workbook, one sheet named `Listings` |
| [`samples/properties-sample.csv`](samples/properties-sample.csv) | the same fourteen rows as text |

Import it through the admin panel: **Admin → Data sources → Import Data →
Upload File**, pick the file, and the panel names the source. On a deployment
that has accounts, the admin screen asks for one first. The backend reads
`.xlsx`, `.xls`, `.ods` and `.csv`; a deployment that can read fewer of them
says so on the same panel.

Or over the API:

```bash
curl -X POST "http://localhost:8082/api/v1/admin/ingest/upload" \
  -H "X-API-Key: $API_ACCESS_KEY" \
  -F "file=@samples/properties-sample.xlsx" \
  -F "sheet_name=Listings" \
  -F "source_name=sample sheet"
```

The upload is the creation of a data source: the deployment keeps the file it
read under `uploads/sources/`, and the ledger carries a source that reads it —
so the same sheet can be synced again later.

The header names the schema fields, so the loader maps them without guessing.
The ones that matter: `city` is the field that has to be there, `title` and
`description` are the text, `price` and `currency` are the money, `rooms`,
`bathrooms`, `area_sqm`, `floor` and `year_built` are the numbers, and the
amenities are `yes` or `no`. The full column list is in the
[API reference](docs/api/API_REFERENCE.md).

Two rules the loader does not make obvious. A cell left empty arrives as a
missing number, and a missing number in a money field drops the listing —
write `0` where there is no deposit. And a column the schema does not know is
kept as an extra field and ignored, so a sheet with a column of your own still
loads.

The file is regenerated by one command:

```bash
python scripts/utils/generate_sample_spreadsheet.py
```

## Deploy it your way

There is a live deployment of this project — the demo above runs the release
images, with a seeded catalogue and a model the studio pays for, on a server
its maintainer controls. You do not have to stop there: the same images are
published on every release, and they are supported on Render and on your own
VPS, with manual recipes for Railway, Fly.io, Cloud Run and a self-hosted PaaS
panel — see [docs/deployment/README.md](docs/deployment/README.md).

| | A hosted platform | Your own VPS | The published images |
|---|---|---|---|
| **What you need** | an account on the platform | a machine with Docker and a spare gigabyte of RAM | a machine with Docker |
| **What you do** | one click, the platform builds and serves it | copy one compose file, `docker compose up -d` | pull two images, point them at your own secrets |
| **Who builds it** | the platform | you — or CI, on every release tag | you, or CI |
| **Your data** | on the platform | on your disk, in your country | on your disk, in your country |
| **Best for** | a demo, a trial, a first look | production, on your own terms | an existing setup that already runs containers |

### On a hosted platform, one click

[![Deploy to Render](https://img.shields.io/badge/Deploy%20to%20Render-46b3a0?style=for-the-badge&logo=render&logoColor=white)](https://render.com/deploy?repo=https://github.com/AleksNeStu/ai-real-estate-assistant)

The blueprint in [`render.yaml`](render.yaml) declares the web service and the
API, the build steps and the health check. The one-click button deploys the
repository as it stands — for your own account, the platform builds it. The
platform's own auto-deploy is off (`autoDeployTrigger: 'off'`), so a change
that reaches the maintained deployment arrives through the pipeline: the CI
builds the images and [`deploy.yml`](.github/workflows/deploy.yml) rolls them
onto the services on every green run.

### On your own VPS server

[`deploy/docker-compose.selfhosted.yml`](deploy/docker-compose.selfhosted.yml)
is the whole stack: a FastAPI backend and a Next.js frontend, one persistent
volume, one published port. It needs no paid model key to answer.

```bash
curl -O https://raw.githubusercontent.com/AleksNeStu/ai-real-estate-assistant/main/deploy/docker-compose.selfhosted.yml
cat > .env <<'ENV'
API_ACCESS_KEY=change-me
JWT_SECRET_KEY=change-me
SECURITY_PEPPER=change-me
ENV
docker compose -f docker-compose.selfhosted.yml up -d
```

Put a TLS terminator in front of it — a reverse proxy, a load balancer, a
tunnel — and never expose the port raw.

### With CI instead of a terminal

This repository also ships a
[self-host deploy workflow](.github/workflows/deploy-selfhosted.yml). Give it a
deploy key and the address of your server as repository secrets, and every
release tag rolls your machine onto the new images by itself. Nothing about
your host is stored in this repository — the host, the user, the port and the
path are all secrets you set yourself.

### Or just pull the images

Every release publishes both images to GitHub Container Registry, multi-arch
(amd64 and arm64), under the release's own tag and under `latest`:

```bash
docker pull ghcr.io/aleksnestu/ai-real-estate-assistant/backend:latest
docker pull ghcr.io/aleksnestu/ai-real-estate-assistant/frontend:latest
```

The full guide — the memory footprint per setup, the published tags and the
Kubernetes variant — is in the [deployment guide](docs/deployment/DEPLOYMENT.md).

<!-- HOSTED-FUNNEL-START -->
## The hosted version, and what comes next

This repository is the free, open-source version of the product. It is complete
enough to run, to read, to extend and to put in front of your own users — and
it stays that way.

The paid version is being built right now on top of the same engine, as
**PropVector AI**. The split is deliberate and it does not change with the
roadmap: everything in the left column is a thing in the tree you can run
today, not a promise; the right column is what the hosted tier adds on top.

| Capability | Open source (this repo) | Hosted (PropVector AI) |
|---|---|---|
| Conversational property Q&A over your own data | Free | Included |
| **Official notarial transaction prices** (Rejestr Cen Nieruchomości) | Free | Included |
| Valuation with its evidence — comparables, sample size, period | Free | Included |
| Bring your own LLM keys (`19` providers), local Ollama | Free | Included |
| Hybrid vector + keyword search (ChromaDB) with MMR reranking | Free | Included |
| Buyer memory — budget, ruled-out areas, liked listings | Free | Included |
| Accounts, favourites, saved searches | Free | Included |
| Price-drop and new-match alerts on saved searches | Free | Included |
| Neighbourhood index measured from OpenStreetMap features | Free | Included |
| Lead scoring, agent board and funnel | Free | Included |
| Enrichment pipeline and data adapters | Free | Included |
| Live listing feeds (a real feed, not the register) | — | Pro |
| More countries | — | Pro |
| Alerts against the live feeds, at scale | — | Pro |
| AI CRM with bi-directional sync, CRM connectors | — | Pro / Enterprise |
| SSO, MFA, white-label, self-host support contract, SLAs | — | Enterprise (custom) |

The register is the free tier's substance: it is published weekly by the state
mapping office and, since 13 February 2026, it is free of charge for everyone —
so charging for it would be selling a public record behind a paywall. What the
hosted tier sells is what the register is not: live listing feeds, in more
countries, with the CRM around them.

**Free `$0`** · **Pro `$29/mo`** · **Enterprise (custom)** — the tiers reflect the
public roadmap and may move before launch.

[PropVector AI](https://propvectorai.com) is launching soon; the landing
page ships alongside billing. The fastest way to reach the maintainer today
is to [open a Discussion](https://github.com/AleksNeStu/ai-real-estate-assistant/discussions)
with the `[Commercial]` prefix.

### More from the studio

The same team builds these.

| | |
|---|---|
| **[PropVector AI](https://propvectorai.com)** | The hosted version of this project — live data, accounts, AI CRM, enterprise tiers. |
| **[EU AIGap](https://euaigap.co)** | EU AI Act self-assessment for teams that ship AI: classify a system, find the gaps, export the documents. |
| **[NestLab Tech](https://nestlab.tech)** | The studio itself — workflow automation, custom AI software and EU AI Act readiness for clients. |
| **[CheckCV](https://checkcv.co)** · **[TuneCV](https://tunecv.co)** | AI resume analysis and ATS optimisation. |
| **[PoznajSiebie](https://poznajsiebie.pl)** | Self-knowledge through attachment styles — in Polish. |

### Ideas, forks, and other ways to work with us

The backlog of this repository is written in the open, and suggestions are read
and used — a feature request, a provider we do not support yet, a language we
have not translated, a bug you hit while running it on your own server. All of
it is welcome, and none of it needs to be filed as a formal proposal first.

- **Suggest something** — [open an issue](https://github.com/AleksNeStu/ai-real-estate-assistant/issues).
  Ideas, use cases, "I wish it did X" are all legitimate issues.
- **Build on top of it** — fork it, change it, ship it under your own name. The
  licence is MIT; you do not need to ask.
- **Talk to us first** — a [Discussion](https://github.com/AleksNeStu/ai-real-estate-assistant/discussions)
  is the right place for a feature you would like to shape, a deployment you
  would like help with, or a partnership.
- **Work with the studio** — NestLab Tech builds products like this one for
  clients: [workflow automation, custom AI software, EU AI Act readiness](https://nestlab.tech/services?utm_source=github&utm_medium=referral&utm_campaign=product_showcase&utm_content=readme).
<!-- HOSTED-FUNNEL-END -->

## Questions people actually ask

**Can I run it on my own server?**
Yes — that is what the project is for. One compose file, or let this
repository's CI do it: give the [self-host deploy workflow](.github/workflows/deploy-selfhosted.yml)
a key and an address as repository secrets, and every release tag rolls your
machine onto the new images. See [Deploy it your way](#deploy-it-your-way).

**Do I need a paid API key?**
Not to look around. The demo answers with a model we pay for, so it costs
nothing to explore, and a local model takes over when the hosted one is
unreachable. For real answers you bring your own key — any of `19` providers, or
a local Ollama — and the app falls back to the next one when a provider fails.

**What is the difference to the hosted version?**
The engine is the same. The hosted tier adds live listing feeds, in more
countries, and the CRM around them — bi-directional sync, connectors, SSO/MFA,
white-label and SLAs — see [PropVector AI](https://propvectorai.com).

**Which languages?**
Nine in the interface: English, Polish, Russian, German, Spanish, Italian,
Portuguese, Turkish and Ukrainian. The documentation is English-first.

**Is the data mine?**
Yes, for anything you run yourself: SQLite plus a ChromaDB index on a volume
you own, in your country, behind your own authentication.

**Can I use it commercially?**
MIT. Fork it, change it, ship it. The hosted version is the commercial path
for teams that want the managed pieces instead of running the stack.

## Documentation

| Doc | Description |
|---|---|
| [5-minute quickstart](docs/development/QUICKSTART_5MIN.md) | The shortest path from a clone to a running app |
| [Deployment guide](docs/deployment/DEPLOYMENT.md) | Docker, Kubernetes, the self-host stack and the CI deploy |
| [Architecture](docs/architecture/large-saas-overview.md) | System design, data flow, deployment |
| [API reference](docs/api/API_REFERENCE.md) | All endpoints with examples |
| [User guide](docs/user/USER_GUIDE.md) | How to use the assistant |
| [Testing guide](docs/testing/TESTING_GUIDE.md) | Writing and running tests |
| [Contributing](CONTRIBUTING.md) | Development workflow |
| [Security policy](SECURITY.md) | Reporting and hardening |
| [Changelog](CHANGELOG.md) | Version history — what changed, and when |

## Testing

```powershell
.\scripts\testing\test-fast.ps1     # quick test (3-5 min), during development
.\scripts\testing\test-ci.ps1       # full CI (8-12 min), before a commit
```

```bash
./scripts/testing/test-fast.sh      # the same, on Linux and macOS
./scripts/testing/test-ci.sh
```

Backend: pytest with xdist and a coverage gate that can fail — 84 % for the
unit suite, 50 % for the integration suite, and the coverage of the files a
change touches on top of that. Frontend: Jest, with a coverage gate over the
whole frontend — the library layers, the components and the pages — and a
separate floor for each of them. Security: Gitleaks, Semgrep, Bandit,
Trivy, CodeQL. Full details in the
[testing guide](docs/testing/TESTING_GUIDE.md).

### What the pipeline runs

| Job | Where it runs | What it proves |
|---|---|---|
| `backend-tests` | every push and pull request | the backend's unit and integration suites, with the coverage floors above |
| `compose-stack` | every push and pull request | the same suite against the stack the pipeline builds — the seeded catalogue and the local mock provider (so no key and no answer leaves the runner): it proves the transport and the app's behaviour, not the provider |
| `backend-resilience` | every push and pull request | the fallback chain and the degradation answer, proved with a provider that fails locally — no outage, no key |
| `api-contract` · `cli-tests` | every push and pull request | a change that breaks the published contract or the command-line client fails the pipeline |
| `frontend-tests` · `lighthouse` | every push and pull request | the frontend's suites and the performance, accessibility and layout budgets |
| `gitleaks` · `secret-validation` · `security-sast` | every push and pull request | no secret in the tree, no unsafe pattern in the changed files |

**A green pull request says nothing about which provider answers.** The
pull-request suite mocks the provider, so it proves the transport, the
middleware and the app's behaviour — not the model behind them. The demo's
real-model claim has its own proof:
`apps/api/tests/e2e_backend/test_real_provider.py` asks the stack a question
the mock cannot answer and asserts the answer is not one of the mock's canned
sentences. It runs only where a backend is named (`E2E_BASE_URL`) and that
backend promises a real model (`E2E_REQUIRE_REAL_PROVIDER=1`), and a local
Ollama is a real model with no key and no bill:

```bash
make e2e-real-provider
```

### What the pipeline does not run

The p95 and the load suites are **not** in the pull-request path, and that is a
decision rather than an omission: a percentile measured on a shared runner is a
measurement of the runner, not of the product. They run on demand, against a
backend you name:

```bash
make perf-budget          # the budget the product is measured against
make benchmark-search     # the search p95
make benchmark-chat       # the chat p95
make load-test            # the concurrent load
```

`PERF_BASE_URL` says which backend to measure. The budget is **search p95 ≤ 2.0 s,
chat p95 ≤ 8.0 s, health p95 ≤ 0.1 s, success rate ≥ 99 %**.

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for the
workflow, and the [code of conduct](.github/CODE_OF_CONDUCT.md) for the terms.

1. Fork → `git checkout -b feature/short-description`
2. Run the checks locally (`make ci`)
3. Commit: `type(scope): message`
4. Open a PR against `dev`

`dev` is the working branch, `main` is the stable one.

## License

MIT — see [LICENSE](LICENSE).

## Support

If this project saved you a weekend, you can say so here:

[![GitHub Sponsors](https://img.shields.io/badge/GitHub%20Sponsors-Sponsor-ea4aaa?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/AleksNeStu)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-ffdd00?style=for-the-badge&logo=buymeacoffee&logoColor=000000)](https://www.buymeacoffee.com/AleksNeStu)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-Support-ff5f5f?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/AleksNeStu)

**Commercial and partnership work** — deployment help, customisation, CRM
integration, or building the next version together — goes through the studio
that maintains this project:

<div align="center">

**[NestLab Tech](https://nestlab.tech?utm_source=github&utm_medium=readme&utm_campaign=support&utm_content=readme)** ·
[Services](https://nestlab.tech/services?utm_source=github&utm_medium=readme&utm_campaign=support&utm_content=readme) ·
[PropVector AI](https://propvectorai.com?utm_source=github&utm_medium=readme&utm_campaign=support&utm_content=readme)

</div>

Or open a [Discussion](https://github.com/AleksNeStu/ai-real-estate-assistant/discussions)
with the `[Commercial]` prefix and it reaches the same team.

---

<div align="center">

**Star this repo if you find it helpful — it is what makes the next version possible.**

Made with Python, FastAPI and Next.js.

Copyright © 2025-2026 [Alex Nesterovich](https://github.com/AleksNeStu)

</div>
