<div align="center">
  <img src="apps/web/public/logo.svg" width="96" alt="PropVector AI Demo" />
</div>

# PropVector AI Demo

**A price analysis the seller can work out again.**

For small estate agencies in Poland, open source. Name a flat, and it takes the
registered sales most like it, up to 20 of them, and shows each one with its
date, area and price. The indicative price is their middle price per square
metre times the area, so anybody can check the sum. The report is a PDF under
your own letterhead, or a link.

**How accurate it is, measured:** `25,297` sales in `167` counties, priced as if
they had not happened yet. Half of the estimates were within `15.8%` of the
price that was paid; in Warsaw `9.6%`, in Kraków `12.6%`
([how it was measured](docs/guides/price-register.md#how-good-the-estimates-are)).
It is not an appraisal by a licensed valuer, and `141` of `380` counties publish
their sales without the town, so a flat there cannot be analysed.

Around it: an agent's workspace, a search that takes a sentence
(*"2-bedroom apartment in Kraków under 500k"*), a chat with `19` LLM providers
and the calculators behind it, in `10` languages. MIT licensed. Search, the map,
the prices and the assistant are open without an account, and it runs on your
own server.

[![Python](https://img.shields.io/badge/Python-3.12+-blue?style=flat&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Web-Next.js_16-000000?style=flat&logo=next.js&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6.x-3178C6?style=flat&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![CI](https://github.com/AleksNeStu/ai-real-estate-assistant/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AleksNeStu/ai-real-estate-assistant/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Live Demo](https://img.shields.io/badge/Demo-Live-success?style=flat)](https://demo.propvectorai.com/)

## Live demo

<div align="center">

### [**Try the live demo →**](https://demo.propvectorai.com/)

**No signup and no keys. An account is only for what you save.**

[![Fifteen seconds of the live demo: a question, the matches on a map, a listing, the assistant with its sources](assets/clips/demo.gif)](https://demo.propvectorai.com/)

</div>

One take of the running site: a sentence becomes filters, the matches stand in
the list and on the map, a listing opens with its numbers, and the assistant
answers with its sources. As a video file:
[`assets/clips/demo.mp4`](assets/clips/demo.mp4).

- **Price analysis**: the registered sales most like a flat, every one of them listed, with a PDF; in the agent's workspace, with a free account
- **What was paid at an address**: the [quick answer](https://demo.propvectorai.com/en/valuation) from the register, without an account
- **An agent's workspace**: your listings with photos, clients, what is due today, matching, shortlists behind a link, an agency with roles
- **Natural-language search** — ask *"2-bedroom apartment in Kraków under 500k"* and get matched listings
- **One map everywhere** — every match with its price on it; point at a row and its price lights up
- **What homes really sold for** — the median and the spread per m² from Poland's official register of notarial prices, with the number of sales and the period
- **A real toolbelt behind the chat** — mortgage calculator, rent-vs-buy, ROI, TCO, valuation with a multi-year price forecast
- **Tools for an agent in your browser** — five read-only WebMCP tools: search, a listing, the official price, a city's market, a mortgage estimate
- **Honest about its limits** — the listings are a demo catalogue and past sales, not live offers; the demo answers with a model we pay for, and a real deployment uses the provider key you bring

| | |
|---|---|
| ![The search with its filters, its list and its map](assets/screenshots/search-dark.png) | ![A listing with its price, its map and its details](assets/screenshots/property-detail-dark.png) |
| **Search** — the filters read out of the sentence, the matches as a ledger of prices, the map beside them | **Listing** — the price, the monthly payment with its assumptions, the place and the facts |
| ![The official prices of Kraków](assets/screenshots/official-price-dark.png) | ![The market of every city on one map](assets/screenshots/city-overview-dark.png) |
| **Official price** — what a square metre costs in a town or a county, on how many registered sales | **Cities** — listings, medians and rents, city by city |
| ![The assistant answering with its sources](assets/screenshots/chat-dark.png) | ![The calculators the assistant calls](assets/screenshots/tools-dark.png) |
| **Assistant** — the answer, the tool it called and the sources behind it | **Tools** — the same calculators the assistant calls, by hand |

**On a phone:**

| | | |
|---|---|---|
| ![The landing on a phone](assets/screenshots/home-mobile-dark.png) | ![The map on a phone](assets/screenshots/search-mobile-dark.png) | ![The assistant on a phone](assets/screenshots/chat-mobile-dark.png) |

**Go straight to a part of it:**

| Route | What it does |
|---|---|
| [`/en/valuation`](https://demo.propvectorai.com/en/valuation) | What was paid at an address and in a city, from the register |
| [`/en/workspace`](https://demo.propvectorai.com/en/workspace) | The agent's workspace: price analysis, listings, clients, shortlists |
| [`/en/search`](https://demo.propvectorai.com/en/search) | Semantic search over the demo catalogue, with filters and a map |
| [`/en/chat`](https://demo.propvectorai.com/en/chat) | The chat and its tools — mortgage, ROI, comparison |
| [`/en/city-overview`](https://demo.propvectorai.com/en/city-overview) | Per-city market analytics |
| [`/en/knowledge`](https://demo.propvectorai.com/en/knowledge) | Upload a document and ask questions about it; nobody else can |
| [`/en/agents`](https://demo.propvectorai.com/en/agents) | The agent directory and their listings |

## By the numbers

Counted from the repository itself by `scripts/metrics/collect_metrics.py`, so
every number here is a reading and not a remembering — the registry grew a
provider and this table followed. The same numbers, with the day they were
measured, are published on the site:
[demo.propvectorai.com/en/metrics](https://demo.propvectorai.com/en/metrics).

| Measure | What it is |
|---|---|
| `19` LLM providers | 17 answer over the internet with a key, 2 run on your own machine (Ollama and any OpenAI-compatible runtime) |
| `15.8%` median error | of the price analysis, on `25,297` sales in `167` counties |
| `8` deployment targets | A self-hosted VPS, local Docker Compose, Railway, Fly.io, Google Cloud Run, a self-hosted PaaS panel, Vercel and Kubernetes — 2 of them deployed by the CI on its own |
| `10` languages | English, Polish, Russian, German, French, Spanish, Italian, Portuguese, Turkish, Ukrainian |
| `7` deployment recipes · `5` compose files · `5` workflows | the documents, the stacks and the pipeline that ship it |

## What it does

| | |
|---|---|
| **Price analysis** | Up to 20 comparable registered sales, each listed; a sale left out needs a reason; a PDF in Polish or English and a link for the seller |
| **Agent's workspace** | Listings with photos, clients, Today, matching, shortlists behind a link, an agency with roles |
| **Conversational search** | Natural-language queries with automatic filter extraction; hybrid semantic + keyword retrieval over ChromaDB with MMR reranking |
| **Financial tools** | Mortgage calculator, rent-vs-buy, ROI, TCO, comparative market analysis, AI valuation with a multi-year forecast |
| **Neighbourhood one-liner** | An AI summary of a district's character, lifestyle and accessibility, on every property page |
| **Maps** | Clustered markers, area comparisons, city-overview analytics |
| **Localisation** | `10` languages; every AI answer is labelled as AI |
| **Security** | Rate limits, a verifiable audit log, SSRF protection, accounts or an API key, and security scans on every change |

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
| Monitoring | Health and readiness endpoints, structured logs |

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

One command:

```bash
curl -fsSL https://raw.githubusercontent.com/AleksNeStu/ai-real-estate-assistant/main/scripts/install/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/AleksNeStu/ai-real-estate-assistant/main/scripts/install/install.ps1 | iex
```

The installer clones the repository, writes the `.env` with a generated API key
and database password, creates the state directories, starts the stack, waits
for the health check and prints the URL it started.

Search, the map and the calculators work at once. The assistant needs a model,
and there are three ways to give it one:

- put a key of any provider into `deploy/compose/.env` (one line, for example
  `OPENAI_API_KEY=...`) and run the start command again;
- run a local model with no key and no bill: start the stack with
  `--profile local-llm` (Ollama);
- type a key on the chat page. It stays in that browser tab, and the server does
  not store it.

Without a model the chat says so. It never answers with a prepared text.

Doing it by hand is eight lines:

```bash
git clone https://github.com/AleksNeStu/ai-real-estate-assistant.git
cd ai-real-estate-assistant

# Docker, with the demo catalogue; the assistant needs a model, see above
cp deploy/compose/.env.example deploy/compose/.env
# The backend runs as uid 999 and writes its state into these directories.
# On Linux Docker creates them as root, so they need write access for that
# user; on macOS and Windows Docker's own permissions already allow it.
mkdir -p deploy/compose/{state,chroma_db,data/audit,.preferences,.notifications,.sessions,uploads}
chmod -R a+rwX deploy/compose/{state,chroma_db,data/audit,.preferences,.notifications,.sessions,uploads}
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

Two rules the loader does not make obvious. A cell left empty stays unknown:
the listing is kept, and its page says that the fact is not provided. So never
write `0` for a number you do not know. And a column the schema does not know
is kept as an extra field and ignored, so a sheet with a column of your own
still loads.

The file is regenerated by one command:

```bash
python scripts/utils/generate_sample_spreadsheet.py
```

## Deploy it your way

There is a live deployment of this project — the demo above runs the release
images, with a seeded catalogue and a model the studio pays for, on a server
its maintainer controls. You do not have to stop there: the same images are
published on every release, and they are supported on your own
VPS, with manual recipes for Railway, Fly.io, Cloud Run and a self-hosted PaaS
panel — see [docs/deployment/README.md](docs/deployment/README.md).

| | Your own VPS | The published images |
|---|---|---|
| **What you need** | a machine with Docker and a spare gigabyte of RAM | a machine with Docker |
| **What you do** | copy one compose file, `docker compose up -d` | pull two images, point them at your own secrets |
| **Who builds it** | you — or CI, on every release tag | you, or CI |
| **Your data** | on your disk, in your country | on your disk, in your country |
| **Best for** | production, on your own terms | an existing setup that already runs containers |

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
enough to run, to read, to extend and to put in front of your own users, and it
stays that way.

**PropVector AI** is the same engine, run for you. It is planned: there is no
checkout. Every line marked *Free* is in the tree today. The six lines marked
*Planned* are what the hosted plan adds.

| Capability | Open source (this repo) | Hosted (PropVector AI) |
|---|---|---|
| Property search in a sentence, on a map | Free | Included |
| Chat over your own data, with your own keys (`19` LLM providers) or a local model | Free | Included |
| The price register of all Poland (Rejestr Cen Nieruchomości) | Free | Included |
| Price analysis with every deed and a PDF | Free | Included |
| Agent's workspace: own listings with photos, clients, Today, matching, shortlists behind a link | Free | Included |
| An agency with roles | Free | Included |
| Favourites, saved searches, alerts on new matches and price drops | Free | Included |
| Tools: mortgage, rent or buy, ROI, comparison, neighbourhood index | Free | Included |
| Listing descriptions made only of the facts on the card | — | Planned |
| A check of a listing before it is published | — | Planned |
| A weekly report for the seller | — | Planned |
| A search and an enquiry form for the agency's own website | — | Planned |
| An MCP server over the agency's listings and the register | — | Planned |
| Many agencies on one installation, run for you | — | Planned |

The hosted plan is planned at `€22` a month, or `€18` a month when a year is paid
at once, for an agency of up to `3` people, with the first `14` days free. The
price and the contents may change before it opens.

The register is a public record. The state mapping office publishes it every
week, and since 13 February 2026 it is free of charge for everyone, so nobody
pays for it here.

The demo's landing page takes an address for one e-mail when
[PropVector AI](https://propvectorai.com) opens. The fastest way to reach the
maintainer today is to [open a Discussion](https://github.com/AleksNeStu/ai-real-estate-assistant/discussions)
with the `[Commercial]` prefix.

### More from the studio

The same team builds these.

| | |
|---|---|
| **[PropVector AI](https://propvectorai.com)** | The hosted version of this project, planned: the same engine, run for you. |
| **[EU AIGap](https://euaigap.com)** | Live. EU AI Act self-assessment for teams that ship AI: classify a system, find the gaps, export the documents. |
| **[NestLab Tech](https://nestlab.tech)** | The studio itself — workflow automation, custom AI software and EU AI Act readiness for clients. |
| **[EAA Evidence](https://eaaevidence.com)** | Live. Accessibility evidence for web agencies: a statement, a WCAG 2.2 AA conformance report and a dated scan history per client site. |
| **[TuneCV](https://tunecv.co)** | Live. A free resume check against a job post, with no account, then rewrites, cover letters and an application tracker. |
| **[CheckCV](https://checkcv.co)** | Live. Bulk CV formatting for staffing agencies, in their own branding, with an audit trail. 14 days free, no card. |
| **[PoznajSiebie](https://poznajsiebie.pl)** | Self-knowledge through attachment styles — in Polish. |

### Ideas, forks, and other ways to work with us

Suggestions are welcome — a feature request, a provider we do not support yet, a language we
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

## Questions and answers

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
The engine is the same, and everything in this repository stays free. The hosted
version is planned: we run it for you, and it adds the six lines at the end of
[the comparison](#the-hosted-version-and-what-comes-next). It cannot be bought yet.

**Is it an appraisal?**
No. A price analysis lists what was paid for similar flats and what follows from
it. Only a licensed valuer states the value of a property.

**Which languages?**
Ten in the interface: English, Polish, Russian, German, French, Spanish, Italian,
Portuguese, Turkish and Ukrainian. The documentation is English-first.

**Is the data mine?**
Yes, for anything you run yourself: SQLite plus a ChromaDB index on a volume
you own, in your country, behind your own authentication.

**Can I use it commercially?**
Yes. The licence is MIT: fork it, change it, ship it. The hosted version is
planned for agencies that would rather not run it themselves.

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
| `compose-stack` | every push and pull request | the same suite against the stack the pipeline builds — the seeded catalogue and a test double for the model (so no key is needed and no question leaves the runner): it proves the transport and the app's behaviour, not the provider |
| `backend-resilience` | every push and pull request | the fallback chain and the degradation answer, proved with a provider that fails locally — no outage, no key |
| `api-contract` · `cli-tests` | every push and pull request | a change that breaks the published contract or the command-line client fails the pipeline |
| `frontend-tests` · `lighthouse` | every push and pull request | the frontend's suites and the performance, accessibility and layout budgets |
| `gitleaks` · `secret-validation` · `security-sast` | every push and pull request | no secret in the tree, no unsafe pattern in the changed files |

**A green pull request says nothing about which provider answers.** The
pull-request suite replaces the model with a test double, so it proves the transport, the
middleware and the app's behaviour — not the model behind them. The demo's
real-model claim has its own proof:
`apps/api/tests/e2e_backend/test_real_provider.py` asks the stack a question
the double cannot answer and asserts that the answer is not the double's fixed
sentence. It runs only where a backend is named (`E2E_BASE_URL`) and that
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

**Commercial and partnership work** — deployment help, customisation,
integrations, or building the next version together — goes through the studio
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

Copyright © 2025-2026 [NestLab Tech](https://nestlab.tech)

</div>
