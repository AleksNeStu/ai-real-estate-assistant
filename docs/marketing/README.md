# Marketing — Drafts Index

> **Audience:** Operator (AleksNeStu). All drafts ready for review and
> manual publishing per Rule 1 (no agent-side publishing).
> **Phase:** C of the growth plan.

---

## The house style

| File | Purpose |
|---|---|
| [materials.md](./materials.md) | The rule that every published material is **dark**, how the screenshots are made, and how the copy is written |

---

## Drafts

| File | Purpose | Channel | Cadence |
|---|---|---|---|
| [show-hn.md](./show-hn.md) | Show HN post + first comment + day-of checklist | Hacker News | Tue/Wed 8-10am UTC |
| [reddit-posts.md](./reddit-posts.md) | 4 calibrated posts (r/opensource, r/sideproject, r/programming, r/ChatGPT or r/LocalLLaMA) | Reddit | One subreddit every 3-5 days |
| [product-hunt.md](./product-hunt.md) | Tagline, description, maker-comment, asset checklist, day-of checklist | Product Hunt | Tue/Wed 12:01am PT |
| [youtube-script.md](./youtube-script.md) | 90s hero, 8min architecture deep-dive, 30s vertical; shot list | YouTube + TikTok + Shorts | Sequential over 30 days |
| [directory-submissions.md](./directory-submissions.md) | Tier 1-4 directory list with copy templates, etiquette, tracking | There's An AI For That, FutureTools, AIcyclopedia, BetaList, awesome-* PRs | One per day |

---

## Recommended launch sequence

```
Day 0  (Tue/Wed) → Show HN (HN peak hours UTC)
Day +3           → There's An AI For That
Day +5           → FutureTools.io
Day +7           → AIcyclopedia
Day +8           → r/opensource (Reddit)
Day +10          → BetaList
Day +12          → r/sideproject (Reddit)
Day +14          → 8min YouTube architecture deep-dive
Day +16          → r/programming (Reddit)
Day +20          → r/ChatGPT or r/LocalLLaMA
Day +21          → 90s YouTube hero + TikTok + Shorts cross-post
Day +30          → Product Hunt (after audiences warmed up)
```

**Why this order:**
- Show HN first because HN drives the highest-quality developer traffic
  and the fastest signal on whether the demo holds up.
- Directory submissions in parallel — they're slow but cumulative SEO.
- Reddit posts spread out to avoid cross-subreddit flagging.
- YouTube hero + shorts ready by Day +14, deep-dive on Day +14.
- Product Hunt last — momentum from HN + Reddit + YouTube + directories
  compounds. PH algorithm rewards first-4-hour engagement, easier to
  drive when you already have an audience.

---

## Pre-launch blockers (resolve before Day 0)

- [x] The current `dev` branch is published to
      `AleksNeStu/ai-real-estate-assistant` (and to the two private mirrors)
- [x] The images are rebuilt and the demo stack is redeployed, so the live
      site carries the lead capture (footer email form) and the lead-redaction
      fix. **Until that happens the demo still exposes every captured lead's
      name, email and phone number to an anonymous visitor.**
- [x] Live demo: tour appears on first visit, dismissable — checked 2026-11-08.
      `components/onboarding/Tour.tsx` shows five steps 1.5 s after mount and
      skips itself when `onboarding-tour-dismissed-v1` is set in localStorage;
      Skip and Done both dismiss it.
- [x] Live demo: try-these chips appear on landing, navigate to /search —
      checked 2026-11-08 in the browser: six chips on `/en`, each one linking
      to `/en/search?q=...`.
- [x] Live demo: the footer email field posts and the lead appears in
      `/leads` — masked for the anonymous viewer — checked 2026-11-08:
      `POST /api/v1/leads/visitor` answers 201, and the lead is listed in
      `/api/v1/leads` as `p***@invalid.example` with the name and the phone
      number masked as well.
- [x] Live demo: the capture still works — re-checked 2026-11-11:
      `POST /api/v1/leads/visitor` answers 201 and the row carries the
      address, the source, the consent and both timestamps.
- [x] Live demo: the demo can be signed into with Google — checked
      2026-11-16: `GET /api/v1/capabilities` answers `auth.jwt_enabled: true`
      and `auth.oauth.google: true`, `/en/auth/login` renders the Google
      button, and the anonymous path is still open (`demo_user_bypass:
      false`, so an anonymous visitor is not handed a synthetic user).
- [x] Live demo: the demo can be signed into with Microsoft too — checked
      2026-12-13: `GET /api/v1/capabilities` answers `auth.oauth.microsoft:
      true` next to `auth.oauth.google: true`, and `/en/auth/login` renders
      both buttons (the Entra client is registered in the studio's tenant,
      the callback points at `/api/v1/auth/oauth/callback`).
- [x] Live demo: the buyer memory is in the running build — the deployment
      serves `066f409a48662f33a9d1724a486ab476245137b4` (a commit on `dev`,
      built 2026-12-02 14:20, deploy run 46901832705; re-read 2026-12-02),
      and that commit
      carries the memory commits (`apps/api/services/buyer_memory_service.py`,
      the extractor, the steering and the filters). A signed-in buyer's
      budget, ruled-out areas and disliked listings survive a turn and shape
      the next one; an anonymous request reads and writes none.
- [x] Live demo: the valuation answers from the official register — checked
      2026-11-23 and re-checked 2026-12-02. The register of notarial
      transactions was ingested on the
      node (**884,905 registered sales**, six voivodeships, from the open GUGiK
      GeoParquet exports — the count read off the demo's own database on
      2026-12-02; it was 826,919 when the register was first ingested) and
      `POST /api/v1/tools/valuation` with
      `{"city": "Kraków", "street": "Myśliwska", "area_sqm": 60, "rooms": 3}`
      answers **959,181.85 PLN** with `source: rcn`, `confidence: high`,
      `sample_size: 24`, the comparison area `Myśliwska, Kraków`, the period
      `2025-06-18 → 2026-10-12` and 20 comparables listed with their deed
      references — the same answer on both days. **The set of cities that
      answer changed** when the register was re-ingested: on 2026-12-02
      **Poznań answers** (724,235.88 PLN, 146 registered sales,
      `2026-06-18 → 2026-10-06`) — TaskMaster #127 fixed it by falling back
      to the municipality for a TERYT without a packed street — and so does
      Gdańsk (Aleja Grunwaldzka: 692,882.56 PLN, 11 sales). Warszawa
      answers too (1,001,731.09 PLN, 134 sales), and Wrocław
      (750,000.00 PLN, 317 sales). What still
      answers 404 is a street with too few comparables, not a city:
      Gdańsk/Długa ("Only 1 registered sale(s) could be found"), Łódź,
      Szczecin. Kraków, Warszawa, Wrocław, Gdańsk and Poznań all answer.
- [x] **The anonymous chat answers — the blocker is cleared.**
      Re-checked 2026-12-08 after the provider fix: `GET /api/v1/capabilities`
      answers `llm.provider: minimax`, `llm.default_provider: minimax`,
      `llm.model: MiniMax-M3.1-Flash` — and `POST /api/v1/chat` answers a real
      question ("How many flats for sale in Kraków are under 600000 PLN?" →
      "There is **one** flat for sale in Kraków listed for under 600 000 PLN.",
      with the deed reference in the sources). The node's log shows the
      provider call (`api.minimax.io` → 200) and **no** Groq call; Groq's
      free tier stands behind MiniMax in the cascade (`minimax,groq`), so a
      provider that runs out does not take the demo with it. TaskMaster #166
      carried the measurement and the fix, and the chat frame and the
      six-second clip were re-cut from the running deployment (commit
      `4e35c1fe9`) — so the screenshot and the clip may be published.
- [x] **The waitlist keeps its promise — a capture reaches the operator.**
      Checked 2026-11-22 against the deployment
      `4491cb799a150e60fe59cfa54612069c363514b4` (the v5.5.0 tag) and re-read
      2026-12-02 against `066f409a48662f33a9d1724a486ab476245137b4` (the
      build the demo runs now):
      `GET /api/v1/capabilities` answers `email.enabled: true`,
      `lead_capture.waitlist_enabled: true`, and the rendered `/en` page shows
      the note "One e-mail at launch. Never sold, never shared." — the line
      that used to say "no e-mail is sent from here" is gone from the
      rendered page. A test capture (`POST /api/v1/leads/visitor`) stored the
      row **and** left one message in the operator's mailbox — "🕥
      High-Value Lead: Anonymous lead (Score: 0)", sent from the node itself.
      The transport lives in the node's own `.env` (`SMTP_PROVIDER`,
      `SMTP_USERNAME`, `SMTP_PASSWORD`, `LEAD_ALERT_EMAIL_TO`) and never
      enters the repository, a commit or an argv. The send is best-effort: a
      broken transport cannot fail the capture, and an hourly budget bounds
      the mail — every lead is still stored and still on the board
      (`/[locale]/leads`, signed-in).
- [x] og:image renders in Twitter Card Validator — checked 2026-11-08 and
      re-checked 2026-12-02:
      `https://demo.propvectorai.com/og-image.png` answers 200 with a PNG of
      1200×630.
- [x] Lighthouse SEO ≥ 95 on demo URL — measured 2026-11-21 with Lighthouse
      12.6.1 against the live demo: **SEO 100** on `/en` and on `/en/search`,
      with no failing SEO audit. The reading of 2026-11-08 (SEO 63 on both)
      failed on exactly one audit, `is-crawlable` ("Page is blocked from
      indexing"), and the demo was `noindex` then; it has been indexable since
      2026-11-16, and that audit now passes. The CI gate on the built
      application is stricter still (performance ≥ 0.9, accessibility ≥ 0.9,
      LCP ≤ 2500 ms, TBT ≤ 300 ms).
- [x] Lighthouse Performance ≥ 85 on demo URL — measured 2026-11-08 against
      the live demo: 87 on `/en` (83 on `/en/search`). The remaining cost is
      total blocking time (440 ms on `/en`), which the demo pays for hosting
      outside the city.
- [x] The social-preview card is a designed image (it was a cropped
      screenshot of the application) — `.github/social-preview.png`,
      1280×640, which is GitHub's own social-preview canvas. The 1200×630
      image is a different asset: the Open Graph card at
      `apps/web/public/og-image.png`. Every number on the card was checked
      against the repository on 2026-11-08 and re-counted on 2026-12-02:
      8,000+ tests (8,338 backend — 8,277 unit and integration plus 61
      end-to-end — 1,944 frontend Jest, 257 Playwright end-to-end across 35
      spec files), 9 languages, 80%+ coverage (85.1% backend over the union
      of the unit and integration suites, 85.2% frontend lines), and "WCAG 2.1
      AA audited" — `ACCESSIBILITY.md`
      records the audit and its three known map-component limitations, so the
      card no longer claims a blanket "AA compliant". The card's own "8,000+
      TESTS" still holds — the count has only grown.
- [x] The privileged viewer can see which build the demo is running — the
      commit, the build time and the deploy's run, in the footer
      (TaskMaster #73). The list lives in the repository's `ADMIN_EMAILS` /
      `ADMIN_IPS` variables and the deploy delivers it. Verified 2026-11-16:
      the live deployment answers `GET /api/v1/capabilities` with the build
      block — the commit, the build time and the run — for a privileged
      caller, and without it for anyone else. The demo runs that same
      commit, so the stamp is true of what the visitor is talking to.
      Re-read 2026-12-02 after the `dev` roll: the block answers `sha
      066f409a48662f33a9d1724a486ab476245137b4`, `built_at 02.12.2026
      14:20`, `deploy_run_id 46901832705` — the build the demo runs now.

## What changed since the drafts were written (2026-11-09 → 2026-12-13)

The five drafts were written against the deployment of 2026-11-09, were
re-verified against the v5.5.0 build on 2026-11-23, and are re-verified
against the deployment of 2026-12-02 (the build `sha 066f409a4`). The
sign-in claims were re-read on 2026-12-13, after the Microsoft client went
live.
Four things moved in the first re-verification and five more have moved
since; every draft now carries the new truth:

1. **The demo can be signed into with Google** (`v5.3.4`) — and, since
   2026-12-13, with Microsoft as well. The drafts used
   to promise *"no signup"*; the honest claim is narrower — browsing needs
   no account, and signing in switches on the buyer memory.
2. **The buyer memory shipped** (`v5.3.x`, in `dev` and in the running
   build). It was in none of the drafts. It is now the headline in all
   five, because it is the thing a competitor's demo cannot copy in a
   weekend.
3. **The launch URL is `/en`.** The bare root redirects to `/pl`, so an
   English-language audience was landing on a Polish page. Every link in
   every draft now carries the English path.
4. **The valuation answers from the official register** — the *Rejestr Cen
   Nieruchomości*, the state's open weekly publication of notarial sales.
   The register was ingested on the node on 2026-11-23 (826,919 registered
   sales then, 884,905 when the count was re-read on 2026-12-02), and
   `POST /api/v1/tools/valuation` answers with a price, the
   band, the median price per square metre, the sample size, the period and
   the comparable sales themselves. This is now the lead of the Show HN
   title, the Product Hunt tagline and the maker comment, the first Reddit
   post and the YouTube money shot — it is the one thing the demo does that
   a competitor's demo cannot fake, because the data is government open
   data and the answer shows its evidence.

### What moved since 2026-11-23

5. **The running build moved on — past v5.8.1, onto `dev`.** The drafts named
   the build the demo runs; that line was three releases behind, and the four
   files that carried it (`README.md`, `show-hn.md`, `product-hunt.md`,
   `reddit-posts.md`) were corrected on 2026-12-02 against the build the
   deployment actually serves now (`066f409a4`, ahead of the v5.8.1 tag).
6. **What the demo does not have is a much shorter list.** The Show HN
   checklist used to say that the browser valuation page, the NBP reference
   rate, the OpenStreetMap neighbourhood index and the open-source CLI
   "ship with the next release". They ship now: all four are in the running
   tree, and each one was re-measured on the live demo on 2026-12-02 —
   `/en/valuation` and `/en/valuation/krakow` answer 200;
   `POST /api/v1/tools/mortgage-calculator` without a rate answers
   1,852.46 PLN a month with `interest_rate_source: "NBP reference rate,
   published 2026-03-05"` (the node's log says the rate was fetched, and
   the bank is reachable from the node), and the TCO tool answers
   2,269.13 PLN a month all in; `POST /api/v1/tools/neighborhood-quality`
   with the coordinates of a seeded listing answers an overall score of
   40.9 and names its sources (`osm_overpass_api`,
   `geographic_coordinates`, `gios_air_quality_api`,
   `gios_noise_register_api`); and `packages/cli`
   is in the tree. What the demo still does not have
   is the hosted tier's live portal feeds.
7. **Russian is a maintained locale.** `apps/web/src/i18n/config.ts` carries
   `maintainedLocales = ['en', 'pl', 'ru']` since 2026-11-24 (TaskMaster
   #63) — "English and Polish maintained, the rest fall back to English"
   was one locale short.
8. **The register answers for Poznań.** TaskMaster #127 fixed the TERYT
   without a packed address, so five cities answer today and what still
   answers 404 is a street with too few comparables, not a city.
9. **The screenshots are the deployment's again — with no exception left.** The
   dark set was re-captured from the live demo on 2026-12-02: the sign-in
   screen now shows the sign-in buttons the drafts claim it shows, and the
   landing carries the current design. The chat frame was the exception while
   the provider was out of credit; Groq's free tier now answers, so the chat
   frame and the six-second clip were re-cut from the running deployment
   (commit `4e35c1fe9`) and no asset carries the frames of 2026-11-11 any
   more. The two sign-in frames were captured again on 2026-12-13, after the
   Microsoft client went live, so they show both buttons.

Also corrected, because they would not survive a reader checking them:
`v5.1.17` → the current build; *"the demo uses simulated AI
responses"* → the demo answers with a real provider (MiniMax's M3.1-Flash
since the 2026-12-08 re-measure, with Groq's free tier behind it in the
cascade); *"16 supported providers"* → 18; *"9 languages with
EU AI Act compliance labels"* → nine locales ship, English, Polish and
Russian are maintained, the rest fall back to English — every draft now says
so, and the two places that still carried the older wording on 2026-12-02
(`youtube-script.md`'s section heading, "two maintained", and the BetaList
template's "en/pl maintained") were corrected in the same pass; and the
*"~50k monthly demo visitors"* in the r/sideproject draft → the measured 200
unique visitors in a fortnight.

One claim was false in three drafts and is now true in a narrower form.
*"A neighbourhood index measured from OpenStreetMap features, where every
score names the map features it was computed from"* (`show-hn.md`,
`product-hunt.md`, `reddit-posts.md`) — measured on 2026-12-02, the index
answers and every score does name **its source**
(`osm_overpass_api`, `geographic_coordinates`, `gios_air_quality_api`,
`gios_noise_register_api`),
and a factor the map cannot measure carries no score and says why. But the
individual feature names are dropped on the way out: the tool computes them
(`features` in `apps/api/tools/neighborhood_tools.py`) and the response
model does not carry them (`apps/api/api/models.py` — `FactorDetail` has no
`features` field), so the answer names the source, not the features. The
drafts now say what the answer says.

## The demo IS indexed (changed 2026-11-20)

The demo was held out of the index while the product was unfinished. That
hold is over: the deployment answers no `X-Robots-Tag: noindex, nofollow`,
its `robots.txt` allows crawling (and names the AI crawlers it invites), and
the zone `kittray.com` is verified in the Search Console property
`sc-domain:kittray.com` — the first impression was recorded on 2026-11-17.

**To put it back out of the index:** set `SEARCH_INDEXING=false` in the
deployment environment. `apps/web/src/lib/indexing.ts` adds the header to every
page when the variable is exactly `false`; with it unset the pages are
indexable. The step-by-step of the original hold is in
`docs/community/SEO_INDEXING_SETUP.md`.

## Where the audience actually comes from (measured 2026-12-02)

| Metric | Value |
|--------|-------|
| Stars | 331 (+11 in the last 30 days — 0.37 a day) |
| Forks | 117 (124 in the network list) |
| Watchers | 6 |
| Open issues | 1 (plus 8 open pull requests, all Dependabot bumps) |
| Unique visitors, last 14 days | 200 |
| Views, last 14 days | 528 |
| Clones, last 14 days | 6 065 (424 unique cloners) |
| Top referrers | github.com (53 unique / 89 visits), Google (21 / 24), Bing (3), t.co (3) |

The 10-stars-a-day target of the first wave is about 27 times the current
rate. At today's traffic — 200 unique visitors in a fortnight, 11 stars over
30 days — reaching it means roughly 185 unique visitors a day at the same
conversion, or a channel of a different kind (Hacker News, Product Hunt, a
directory that converts). The traffic window served 2026-11-18 → 2026-12-01;
the full snapshot lives in `docs/community/metrics/2026-W51.md`, and these
figures were re-read from the same endpoints on 2026-12-02.

**The window moves, so the short counts move.** The 14-day traffic window
advanced by a day since the W51 collection, and the unique visitors fell by
three (203 → 200) while the views fell by fifteen — the same rolling window,
read a day later. GitHub's traffic data cannot attribute a star to a
referrer, so the split is reported as visits and never as caused stars.

**The organic column is noise — but the site is in the index now.** The demo is
indexable (see the note above); the Google traffic it brings is still
negligible because the pages are days old in the index, not because they are
excluded. The organic lever is real and it is the one that does not depend on
publishing anything.

## During-launch blockers (resolve during each post)

- [ ] Stay online 2-3 hours after Show HN
- [ ] Day-of PH launch: notify 5-10 colleagues for first-4-hour upvotes
- [ ] After each approval: add directory link to README + tracking sheet
- [ ] Before the first post: every draft points at the demo, so check that it
      answers, that the landing renders, and that the build stamp in the
      footer is the build you expect (TaskMaster #73)

## What went out on 2026-11-16, and what is still open

**Gone out**

- **LinkedIn** — the release announcement is published on Aleksandr Nesterovich's
  LinkedIn (the account the automation browser holds), carrying the demo and the
  repository links and nothing but the verified facts.
- **BetaList** — the submission is drafted through BetaList's own agent API
  (`https://betalist.com/agent`), which needs no account: the icon and three dark
  screenshots are attached and the API reports no warnings. It sits **unclaimed**,
  and the claim link is in the repository's gitignored `.env.local`
  (`BETALIST_CLAIM_URL`). The founder opens it, identifies with an e-mail, edits
  the text, picks a plan and pays — the agent never pays (Rule 252).

**Still open, and why** (every state below was re-measured on 2026-12-02)

- **Hacker News — refused by the platform, not by the draft.** The account
  `aleksnestu` exists (created for this launch; the credentials are in the
  gitignored `.env.local`), but the submission came back with HN's own notice:
  *"We're temporarily restricting Show HNs because of a massive influx, mostly by
  users who aren't yet familiar with the site or its culture... Take some time to
  get to know the community, become a good contributor, and then it will be fine
  to post an occasional Show HN."* The post is ready; the window is closed to a
  new account. Measured 2026-12-02 through HN's own API: the account was
  created 2026-11-16 (16 days old), carries **karma 1** and has **zero**
  submissions. The restriction lifts on account age and activity, not on a
  draft being ready — the account stays and grows for the day it opens.
- **There's An AI For That, FutureTools, AIcyclopedia** — the forms are reachable
  (the AI one at `/launch`, FutureTools at `/submit-a-tool`, AIcyclopedia at
  `/submit-your-ai-tool`, which answers 403 from this network although the
  site's own navigation links there), and the per-directory copy is in
  [directory-submissions.md](./directory-submissions.md). FutureTools accepts a
  submission without an account, and on 2026-11-21 the agent's pass filled the
  whole form and every value stuck — the submit button then refused with the
  page's own Cloudflare challenge ("Please complete the captcha before
  submitting"), and the agent does not clear challenges (Rule 306 gate 3).
  Nothing was sent: that one is a human click. Re-checked 2026-12-02 — the
  form still loads without an account, so the only thing standing between the
  draft and a live listing is that one challenge.
- **Reddit** — the four posts are written. Each subreddit's own rule expects the
  account to have some history, and a brand-new account posting the project's own
  launch is what the moderators remove. The posts wait for the operator's
  account. Measured 2026-12-02: the browser is signed out of Reddit and no
  `u/ai-real-estate-assistant` account exists — there is nothing to post *from*
  yet, and creating one under the project's own name is the operator's click.
- **Product Hunt** — the tagline, the description and the maker comment are
  ready; the launch needs a maker account and a Tue/Wed slot. Measured
  2026-12-02: `/posts/new` redirects to the sign-in page, so the submission
  path needs the operator's Product Hunt account.
- **YouTube** — the scripts and the shot list are ready; the recording needs a
  channel.

---

## Tracking

Each draft file contains:
- Asset checklists
- Day-of checklists
- Reply templates for common comments
- Posting cadence
- Tracking sheet (for directories)

Update `directory-submissions.md`'s tracking sheet as submissions go
live. Cross-link approvals back to the README's "Ideas, forks, and other
ways to work with us" section — that is the repository's community-facing
list, and it is the only one it has.

---

## Out of scope (intentional, deferred)

- Marketing site at `marketing.ai-real-estate-assistant.com` (separate
  Next.js project)
- Paid acquisition (per Rule 285 GTM Artefact Floor — manifest,
  pricing, financial-plan must exist first; tracked in `propvectorai`
  product, not this repo)
- Newsletter / email sequence (separate `nest-email-sequence` skill
  applies; out of session scope)
- Localization of marketing drafts into Polish / Russian / German
  (drafts are English-first; operator can translate before posting)
