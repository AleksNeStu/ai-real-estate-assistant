# Community Health Metrics

## Overview

This document defines the community health metrics tracked for the AI Real Estate Assistant Community Edition (CE). These metrics align with the project roadmap goals and help measure project growth and engagement.

## Target Metrics (Roadmap Goals)

| Metric | Target | Timeline | Current (2026-12-02) | Status |
|--------|--------|----------|------------------------|--------|
| GitHub Stars | >= 100 | 6 months post-launch | 330 | Reached |
| First External PR Merged | >= 1 | 3 months post-launch | 1 — PR #348, merged 2026-10-20 | Reached |
| Doc Site Visits Growth | Month-over-month increase | Ongoing | 543 views / 203 uniques (14 days) | Measured, no trend yet |
| GitHub Issues (good first issue) | >= 5 open at any time | Ongoing | 1 open issue, and it carries the label | Not met — but the first entry point is now open (#418) |
| Fork Count | >= 20 | 6 months post-launch | 117 | Reached |
| Contributors (external) | >= 3 | 6 months post-launch | 3 | Reached |

Two of the targets are met and two are not, and the two that are not are the
same gap seen from two sides: an outside account has had a pull request merged
(#348, 2026-10-20) and three outside accounts are on the contributor list, but
the tracker held **zero** open issues until 2026-11-21, so a newcomer had no
entry point to pick up. Issue #418 ("Community: Add Telegram Connector for
Saved Searches", labelled `good first issue`) is the first one — one entry
point is not a funnel. The outside contributors (`stephenalexbrowne`, `Jwrede`,
`Krabbi`) came in with their own pull requests or commits rather than from an
issue. The newest snapshot, `2026-W51`, reads 330 stars, 117 forks and seven
contributors — six named logins plus one anonymous commit — of whom three are
outside accounts.

## The project's own numbers

The community's numbers above say how the project is **received**. These say
what it **is**, and they are collected by machine, because a number somebody
remembers rots: the provider registry grew a provider and the public copy
kept saying the old count.

`scripts/metrics/collect_metrics.py` reads the numbers off the files that
carry them and writes them into `apps/web/src/lib/metrics/data.json`:

| Number | Read from |
|---|---|
| LLM providers, hosted and local | `apps/api/models/provider_factory.py` — the registry, the one list of providers |
| Operational surfaces a provider has to reach | `docs/architecture/llm-integration.md` — the review matrix |
| Deployment targets, and the ones the CI deploys | `docs/deployment/README.md` — the review matrix |
| Deployment recipes · compose files · workflows · languages | the folders they live in |

The snapshot is committed, and the drift guard
(`apps/web/src/lib/__tests__/public-surfaces-truth.test.ts`) fails when it
stops agreeing with the files it was collected from — so the numbers on the
public surfaces cannot go stale. Re-run the collector after a change:

```bash
python scripts/metrics/collect_metrics.py            # write the snapshot
python scripts/metrics/collect_metrics.py --check     # fail when it drifted
```

**Where the numbers are published.** The page `/[locale]/metrics` renders them
— the product's own numbers with the file each was read from, the community's
numbers with the day they were measured — and it carries them as JSON-LD for
the machines that read a page. A measurement that could not be read is shown
as *not measured*, never as a zero: a zero is a measurement, a missing one is
not.

The community's numbers in the snapshot (stars, forks, watchers, open issues)
are the ones that change by themselves. They are measured when the collector
runs and stamped with that date, so a stale star count is visibly stale
rather than quietly wrong.

## Weekly Tracking

### GitHub Repository Metrics

Collected weekly (every Monday) from GitHub Insights:

| Metric | Source | Collection Method |
|--------|--------|-------------------|
| Stars | `github.com/AleksNeStu/ai-real-estate-assistant` | Manual or GitHub API |
| Forks | GitHub Insights | Manual or GitHub API |
| Open Issues | GitHub Issues tab | Manual |
| Closed Issues (weekly) | GitHub Insights | Manual |
| Open PRs | GitHub PRs tab | Manual |
| Merged PRs (weekly) | GitHub Insights | Manual |
| Unique Contributors | GitHub Contributors graph | Manual |

> **There is no collection workflow in this repository.** The `community-metrics`
> workflow was removed together with `star-history` on 2026-08-15, and this
> repository is frozen for demo purposes, so adding one back would be new code
> rather than a fix. Until that changes, the weekly snapshot is collected by
> hand and committed — see [Automation Opportunities](#automation-opportunities).

### Collection via GitHub CLI

```bash
# Stars and forks
gh repo view AleksNeStu/ai-real-estate-assistant --json stargazerCount,forkCount

# Open issues with "good first issue" label
gh issue list --repo AleksNeStu/ai-real-estate-assistant --label "good first issue" --state open

# Recent PRs
gh pr list --repo AleksNeStu/ai-real-estate-assistant --state all --limit 10

# Contributors
gh api repos/AleksNeStu/ai-real-estate-assistant/contributors --jq '.[].login'
```

## External PR Tracking

Track every community pull request:

| Data Point | Description |
|------------|-------------|
| PR Number | GitHub PR # |
| Author | GitHub username |
| Opened Date | When the PR was submitted |
| Merged Date | When it was merged (or "Open"/"Closed") |
| Time to Merge | Days from open to merge |
| Issue Link | Associated issue number |
| Category | Connector / UI / Docs / Bug fix |

### Time-to-First-Review SLA

- External PRs should receive initial review within **48 hours**
- Follow-up review within **24 hours** after author response
- Target merge within **7 days** for "good first issue" PRs

## Monthly Community Health Report

A monthly report is generated using the template at `docs/community/monthly-report-template.md`.

Reports are stored at: `docs/community/reports/YYYY-MM.md`

The first report is [`reports/2026-11.md`](./reports/2026-11.md).

### Key Monthly Indicators

1. **Star Growth Rate**: New stars this month / total stars
2. **PR Velocity**: Average time from PR open to merge
3. **Issue Resolution Rate**: Issues closed / issues opened
4. **Community Engagement**: Unique commenters on issues/PRs
5. **Documentation Visits**: (if analytics enabled) Page views on docs

## Data Storage

- Weekly snapshots: `docs/community/metrics/<ISO-week>.json` and the
  human-readable `<ISO-week>.md` next to it
- Latest snapshot pointer: `docs/community/metrics/latest.json` (a copy of the
  most recent week, not a frozen legacy file)
- Monthly reports: `docs/community/reports/YYYY-MM.md` — the directory is
  created when the first report is written from
  `docs/community/monthly-report-template.md`
- No external analytics services required (GitHub-native)

### Current Snapshots

| File | Week | Note |
|------|------|------|
| `docs/community/metrics/2026-W18.json` / `.md` | 2026-W18 | Superseded — it carried placeholder zeroes from a workflow that could not read the repository |
| `docs/community/metrics/2026-W45.json` / `.md` | 2026-W45 | The first snapshot collected directly from the GitHub API (321 stars, 119 forks, 706 views / 272 uniques over 14 days) |
| `docs/community/metrics/2026-W46.json` / `.md` | 2026-W46 | 322 stars |
| `docs/community/metrics/2026-W47.json` / `.md` | 2026-W47 | 323 stars |
| `docs/community/metrics/2026-W48.json` / `.md` | 2026-W48 | 325 stars, 117 forks, the first snapshot to read the star timeline back in full |
| `docs/community/metrics/2026-W49.json` / `.md` | 2026-W49 | 325 stars, 117 forks, one open issue, 24 impressions and the site's first click over the 28-day Search Console window (read with `dataState=all`), and the first non-empty referrer split |
| `docs/community/metrics/2026-W50.json` / `.md` | 2026-W50 | 325 stars, 117 forks, 655 views / 202 uniques over a window that advanced, 51 impressions and 35 page rows over the 28-day Search Console window, the first Russian query row, and the two release-wave points of v5.4.0 folded in |
| `docs/community/metrics/2026-W51.json` / `.md` | 2026-W51 | The newest: 330 stars, 117 forks, 543 views / 203 uniques, 257 impressions and 170 page rows over the 28-day Search Console window, the nine named sitemap exclusion types, and the completed v5.4.0 release wave |
| `docs/community/metrics/latest.json` | 2026-W51 | Copy of the newest week |

> **On the week names.** The file names follow this repository's own weekly
> sequence. The ISO week of the collection date has drifted one step behind
> since `2026-W47`: `2026-W45` was collected on 2026-11-08 (ISO W45),
> `2026-W46` on 2026-11-11 (ISO W46), `2026-W47` on 2026-11-15 (ISO W46),
> `2026-W48` on 2026-11-20 (ISO W47), `2026-W49` on 2026-11-21 (ISO W47),
> `2026-W50` on 2026-11-23 (ISO W48) and `2026-W51` on 2026-12-02 (ISO W49).
> Each snapshot records its `iso_week_of_collection` in the JSON, so both the
> sequence name and the calendar week are readable.
>
> `2026-W51` was also **one cycle late**: the schedule is every Monday, and
> the Monday of 2026-11-30 was not collected.

## Star History and Growth-Metrics Data

The `star-history` workflow, its `render_star_history.py` script and the orphan
branch it pushed were removed on 2026-08-15:

1. The `GH_STAR_TOKEN` fine-grained PAT lacked the `Starring: Read` scope needed
   for the GraphQL `stargazers` query (verified empirically — returns
   `FORBIDDEN: Resource not accessible by personal access token`).
2. The workflow's `git switch --orphan star-history` + `git push --force` pattern
   created a fresh orphan branch every run, silently destroying previously-pushed
   SVGs.

The `README.md` no longer embeds a star-history chart, and the `community-metrics`
workflow that wrote `growth-metrics.json` went with it. Star growth is now
recorded in the weekly snapshots described above, and the repository has no
orphan branches (`dev` and `main` only).

### Weekly snapshot schema

`docs/community/metrics/<ISO-week>.json`:

```json
{
  "collected_at": "2026-11-08T17:32:48.536Z",
  "repository": "AleksNeStu/ai-real-estate-assistant",
  "week": "2026-W45",
  "repo_stats": {
    "stars": 321,
    "forks": 119,
    "watchers": 6,
    "open_issues": 0,
    "license": "MIT",
    "default_branch": "dev",
    "language": "Python"
  },
  "issue_stats": {
    "open_by_label": { "bug": 0, "enhancement": 0, "good first issue": 0, "help wanted": 0, "question": 0 },
    "total_open": 0
  },
  "pr_stats": { "open_prs": 0, "total_merged": null },
  "contributors": { "total": 6 },
  "star_growth": {
    "new_stars_1d": 0,
    "new_stars_7d": 1,
    "new_stars_30d": 8,
    "baseline_2026_07_20": 284
  },
  "traffic": {
    "window_days": 14,
    "views": 706,
    "unique_visitors": 272,
    "referrers": [{ "referrer": "github.com", "count": 122, "uniques": 84 }]
  }
}
```

`pr_stats.total_merged` is `null` when the count could not be resolved
reliably — a null is honest, a zero would not be.

The snapshots also carry the blocks the schema above does not list, because the
measurement produced them: `star_curve_monthly` (new stars per calendar
month), `fork_state` (the repository counter against the network list),
`indexing` (the Search Console reading), `release_wave` (the due points of a
release wave, folded in when one is running), and `iso_week_of_collection`
with `week_naming_note`. `docs/community/metrics/2026-W51.json` is the
reference for their shape.

### GitHub Traffic Data Limitations

**Important:** GitHub traffic endpoints (`/traffic/views`, `/traffic/popular/referrers`) have specific constraints:

1. **Rolling 14-day window**: Traffic data covers only the last 14 days. Historical trends cannot be reconstructed from a single snapshot.
2. **Domain-level attribution**: Referrer data identifies source domains only (e.g., `github.com`, `google.com`). Individual pages or UTM parameters are not exposed.
3. **Campaign correlation**: GitHub does not provide campaign attribution. Correlating traffic spikes to specific posts, shares, or events requires external tracking (e.g., UTM parameters on outgoing links).
4. **Traffic errors**: 403/404/429 responses are expected for some configurations (the traffic endpoints need push access to the repository). When the endpoints fail, the collector writes the snapshot **without** the `traffic` block rather than writing zeroes — a missing block means "not measured", a zero would mean "measured, nothing came in".

## Automation Opportunities

Future improvements (contributions welcome):

- [ ] GitHub Action to collect weekly metrics automatically — *the collection
      workflow was removed on 2026-08-15; restoring it is new code, which this
      frozen demo repository does not take. Until the repository is unfrozen,
      the snapshot is collected by hand and committed.*
- [ ] Dashboard generation from snapshot data
- [ ] Slack/Discord notification on milestones
- [ ] Badge integration (stars, contributors) in README
