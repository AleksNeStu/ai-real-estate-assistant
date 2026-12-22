# Growth Experiments and Public Metadata Record

> **What this file is.** The record of the repository's public metadata and of
> the growth experiments run against it. Every row here was read back from
> GitHub or from the live deployment — this is a measured state, not a plan.
> Drafts and the publication plan live in [`docs/marketing/`](../marketing/README.md);
> the metric definitions live in [`METRICS.md`](./METRICS.md).

## Live public metadata

Read via the GitHub REST API on 2026-12-01:

| Field | Value |
|-------|-------|
| **Description** (read 2026-12-01) | `Open-source AI real estate assistant: RAG + vector search over your own listings, 18 LLM providers, FastAPI + Next.js. Run it on your own server with Docker, or try the live demo.` (179 chars) |
| **Homepage** | `https://demo.propvectorai.com` |
| **Topics** (17) | `ai-assistant`, `artificial-intelligence`, `chatbot`, `chromadb`, `docker`, `fastapi`, `langchain`, `llm`, `nextjs`, `open-source`, `property-search`, `python`, `rag`, `real-estate`, `self-hosted`, `typescript`, `vector-search` |
| **Default branch** | `dev` |
| **Stars / Forks / Watchers** | 330 / 117 / 6 |
| **Open issues / Open PRs** | 1 / 8 — the issue is #418 (`good first issue`, `help wanted`); the eight open pull requests are Dependabot bumps |
| **Contributors** | 7 (the owner, `dependabot[bot]`, `github-actions[bot]`, `dev-scaler`, two outside contributors — `stephenalexbrowne`, `Jwrede` — and one anonymous commit, `Krabbi`) |

The repository holds **19 LLM providers** today — the generic local runtime
joined the roster on 2026-12-13, beside Ollama. The description read back on
2026-12-01 still names the eighteen it carried then; changing it is the
operator's, and it is one line in the repository settings.

**The prepared replacement** (172 characters, and every number in it is one
the repository itself publishes — `scripts/metrics/collect_metrics.py` reads
the provider registry and the deployment index):

```text
Open-source PropVector AI Demo: RAG + vector search over your own listings, 19 LLM providers, 8 deployment targets. Run it anywhere with Docker, or try the live demo.
```

```bash
gh repo edit AleksNeStu/ai-real-estate-assistant --description "Open-source PropVector AI Demo: RAG + vector search over your own listings, 19 LLM providers, 8 deployment targets. Run it anywhere with Docker, or try the live demo."
```

Publishing under the operator's identity is Rule 306 gate 4, so the command is
prepared and the click is theirs.

## How the metadata got here

| Date | Change | Source of the record |
|------|--------|----------------------|
| 2026-07-21 | Read back 20 topics and a 133-char description; proposed a 13-topic shortlist and a 124-char description | `.superpowers/sdd/progress.md` (Task 5) |
| 2026-07-21 | The 13-topic shortlist and the 124-char description were applied to the public repository | `.superpowers/sdd/progress.md` (Task 8) |
| 2026-07-21 | The social preview card was regenerated from its SVG source, with the decaying star count removed | `.superpowers/sdd/progress.md` (Task 5) |
| 2026-07-21 | A second card variant was added next to the live one | `.superpowers/sdd/progress.md` (Task 8) |
| 2026-11-08 | Read back for this record: 17 topics, a 179-char description naming the 16 providers, the vector search and the Docker path | GitHub REST API |
| 2026-11-21 | Read back for this record: the description now names the 17 providers, the repository carries 325 stars and 117 forks, one open issue and no open pull requests | GitHub REST API |
| 2026-12-01 | Read back for this record: 330 stars, 117 forks, 6 watchers, one open issue and eight open Dependabot pull requests, seven contributors (six named, one anonymous) | GitHub REST API |

The current description says what a visitor can verify in the README — the
provider count, the retrieval stack and the two ways to run it — and nothing
that decays.

## Social preview

| File | Role |
|------|------|
| `.github/social-preview.svg` | Source of the live card |
| `.github/social-preview.png` | **The live card** — 1280×640, the canvas GitHub reads |
| `.github/social-preview-v2.svg` / `.png` | A wording variant, kept as a source; not published (it still carries the draft `v2` chip) |

The PNG is generated from the SVG by `.runtime/render.mjs` (sharp), so a wording
change is an edit to the SVG and a re-render — never a hand-painted PNG.

### What the card claims, and what backs it up (checked 2026-11-08)

| On the card | Evidence |
|-------------|----------|
| HYBRID RAG — RAG + VECTOR SEARCH | `agents/hybrid_agent/` — retrieval plus the ChromaDB vector store |
| 8,000+ TESTS | 7,033 backend tests collected by pytest, 1,309 frontend Jest tests, 182 Playwright end-to-end tests |
| 80%+ coverage | Backend 85.10% — the union of the unit and integration coverage artifacts of CI run 42502491594; frontend 85.18% of lines |
| 9 LANGUAGES | `en`, `pl`, `ru`, `de`, `es`, `it`, `pt`, `tr`, `uk` |
| WCAG 2.1 — AA audited | `ACCESSIBILITY.md` (audit of 2026-05-09: 69 fixes across 15 components, 3 documented map-component limitations), `jest-axe` suites under `apps/web/src/components/ui/__tests__/`, Lighthouse accessibility 92 on the live demo |
| MIT License · Live Demo · FastAPI · Next.js · ChromaDB | `LICENSE`, the demo URL, the stack |

Two of those claims were corrected on 2026-11-08: the card used to read
**"90%+ backend coverage"** (the real figure is 85.10%) and **"AA compliant"**
(the audit itself documents three components where full compliance needs an
architectural change). Both now say what is true.

## Growth experiment ledger

| Experiment | Window | Outcome | Verdict |
|------------|--------|---------|---------|
| Public metadata (description, homepage, topics) | 2026-07-21 → now | Applied and read back; the repository front page shows the 179-char description, 17 topics and the demo link | keep |
| Evergreen social preview (no star count on the card) | 2026-07-21 → now | The card carries no decaying number; the star count was replaced by test and coverage figures, which grow | keep — re-check the numbers at each release |
| Hosted star-history chart | 2026-07 → 2026-08-15 | Removed: the PAT lacked the `Starring: Read` scope, and the workflow's orphan-branch pattern destroyed its own history | stopped — the README carries no star-history chart |
| Weekly metrics workflow | 2026-08-15 → now | Removed together with star-history; the weekly snapshot is collected by hand and committed | manual — see [`METRICS.md`](./METRICS.md) |
| Indexing the demo | 2026-07-22 → 2026-11-16 | robots.txt was flipped to index/follow for a star-attraction test, then reversed (the demo served a Disallow-all robots.txt and `X-Robots-Tag: noindex, nofollow`). On 2026-11-16 the operator lifted it for good: the product is the open-source funnel, and a demo no search engine can find is a demo nobody arrives at | done — the demo is indexable on its canonical host `former-demo.invalid`; the first impressions arrived on 2026-11-17 — 24 impressions over four days (1 on the 17th, 1 on the 18th, 1 on the 19th, 21 on the 20th), the site's first click on the 20th, an average position of 33.9 — with both sitemaps submitted and no errors |
| Pre-launch checks on the live demo | 2026-11-08 | Tour, try-these chips, lead capture with redaction, and og:image all verified against the running deployment | passed |
| Dependency auto-merge | 2026-06 → 2026-11-11 | The workflow never merged anything, for two reasons: it waited 60 s for the PR's CI checks to appear and gave up before they existed, and it ran on `pull_request_target` while the merge action reads the bump's type only on `pull_request` — so the update type arrived empty and the action refused with "Semver bump '' is invalid!". Both fixed on 2026-11-11; eight bumps merged the same day | fixed — a safety net, not a silent failure |

## What the traffic says

Fourteen days to 2026-11-30 (the window the traffic API still serves): 543
views, 203 unique visitors, +11 stars in thirty days — 0.37 a day.

| Referrer | Unique visitors | Reading |
|----------|-----------------|---------|
| github.com | 54 | The repository's own traffic — people who already found it |
| Google | 22 | Organic — the first measurable referral the repository has had |
| Bing | 3 | A search engine |
| ashishpatel26.github.io | 3 | A single visitor |
| t.co | 3 | One visitor, through social |
| yandex.ru | 2 | A search engine |
| discuss.pytorch.kr | 2 | A single discussion thread |
| former-demo.invalid | 2 | The demo's own address — new to the split |
| search.brave.com | 2 | A search engine |
| m.facebook.com | 1 | One visitor, through social |

The aocr.org referrer that carried 81 of the 262 unique visitors in the W46
window is gone, and the studio's own `nestlab.tech` has left the split. The
demo's own address has entered it — which is what an index is for. This split
was measured on 2026-12-01; the release-wave collector read the same rolling
window a day earlier and got 512 views / 206 uniques.

The first wave of TaskMaster #14 targets 10 stars a day — about 27 times the
current rate. At the conversion this window actually shows (11 stars against
203 unique visitors) that is roughly 185 unique visitors a day, or a channel
of a different kind (Hacker News, Product Hunt, a directory that actually
converts). The full snapshot is in
[`metrics/2026-W51.md`](./metrics/2026-W51.md).

## What the stars and forks are doing

**The star count has never fallen.** Read from the stargazer timestamps, the
whole history is 330 stars, and the newest is dated 2026-11-30 — the day
before this collection. June 2026 carried 73 of them in one month — more than
the five months before it combined — and what followed was not decline but the
return to the ordinary rate: 18, 20, 7, 8, 11 a month. November carried 11,
the first double-digit month since July, and the five stars of the last seven
days (six in fourteen) are the best run since July.

**Forks are clones, not contributions.** The counter says 117, the network list
returns 124 — 117 owned by a user account, 7 by an organization — and four were
created in the last 30 days. Five of them are no longer empty: four of the
oldest hold a star each, one holds a fork. The number that says whether
somebody took the work further is the contributor count, and that stands at 7
— the owner, two bots, the mirror account, two outside contributors and one
anonymous commit.

**The index has only just started.** The demo has been indexable since
2026-11-16; the property carries no search data before 2026-11-11, and the demo
was `noindex` until the 16th. The site has produced its first impressions ever
— 257 over the 28-day window, 238 of them in November alone — and its first
two clicks, on 2026-11-20 (`https://former-demo.invalid/en/property/prop-0038`,
position 6) and 2026-11-30
(`https://former-demo.invalid/tr/property/prop-0038`, position 2); the query
behind either of them is not one Google discloses. The average position is
29.9. Both sitemaps are submitted without errors, and the product's own
sitemap now lists 282 `<loc>` entries — one per path, with ten `xhtml:link`
alternates each. The Pages report names nine exclusion types for 306
not-indexed pages. Fifteen days of impressions is the start of a channel, not a
result.

## What is deliberately not done here

- **Publishing.** Every channel is its own confirmation-gated task and it is
  executed by the operator under their own name. The drafts, the checklists and
  the reply templates are in [`docs/marketing/`](../marketing/README.md).
- **A metrics collection workflow.** That is new code in a repository frozen for
  demo purposes, so it is not taken; the weekly snapshot is collected by hand.
- **Indexing the demo.** Done, on 2026-11-16: the deployment no longer sets
  `SEARCH_INDEXING=false` (the guard in `apps/web/src/lib/indexing.ts`) and no
  longer mounts a Disallow-all `robots.txt` over the product's own file, so
  the pages are indexable and a crawler reads the product's own robots.txt —
  the one that explicitly invites the AI crawlers. The canonical host is
  `former-demo.invalid`; the apex `former-domain.invalid` carries the index of the
  domain. The procedure, and the one-command undo, are in
  [`SEO_INDEXING_SETUP.md`](./SEO_INDEXING_SETUP.md) and in the deployment
  notes.
