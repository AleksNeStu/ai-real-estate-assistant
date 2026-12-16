# Directory Submissions — Plan + Templates

> **Status:** Draft. Operator to submit manually per Rule 1.
> **Cadence:** One submission per day. Don't batch — directory editors
> notice bulk submissions and reject as spam.

---

## The submission URLs, checked on 2026-11-16 and re-measured on 2026-12-02

Every URL below was opened in a real browser (not with a command-line client,
which several of them answer with a bot-protection status):

| Directory | URL in this file | Where it lands | State |
|---|---|---|---|
| There's An AI For That | `theresanaiforthat.com/submit` | `/launch/` — "Launch Your AI Tool" | open |
| FutureTools | `futuretools.io/submit-a-tool` | the submission form | open — it takes a submission without an account; the Cloudflare challenge on the submit button is the one human step (2026-11-21, re-checked 2026-12-02: the form still loads without an account) |
| BetaList | `betalist.com/submit` | `/submissions/new` | open |
| AIcyclopedia | `aicyclopedia.com/submit` | `/submit-your-ai-tool/` | **403 from this network** — the site's own navigation links to exactly this path, so the URL is right and the block is on our side of the fence (IP or region). If it refuses the operator's browser too, the tier-3 entry goes through the site's contact form instead. |
| Product Hunt | `producthunt.com/posts/new` | `/login?origin=/posts/new` | open, needs a signed-in maker account — re-checked 2026-12-02, the redirect to the sign-in page is still where it lands |
| Hacker News | `news.ycombinator.com/submit` | the login form | open, needs a signed-in account — the account `aleksnestu` exists (created 2026-11-16, karma 1, no submissions) |
| Reddit | `reddit.com/r/rsideproject` | the subreddit | the four drafts are ready; there is no account to post from yet (measured 2026-12-02: signed out, no `u/ai-real-estate-assistant`) |
| the demo | `demo.propvectorai.com/en` | the demo | 200 |
| the repository | `github.com/AleksNeStu/ai-real-estate-assistant` | the repository | 200 |

Every one of these needs a signed-in account, and each account belongs to the
operator. The templates below are ready to paste.

---

## Tier 1 — Submit first (high-impact, AI-focused)

### There's An AI For That (theresanaiforthat.com)

- **URL:** https://theresanaiforthat.com/submit
- **Priority:** ⭐⭐⭐ (primary AI directory, SEO authority)
- **Cadence:** Submit Day +3 (after Show HN settles)
- **Eligibility:** Open to all AI tools
- **Review time:** 1-7 days

**Submission template:**

```
Name: AI Real Estate Assistant
Tagline (≤ 100 chars): Free property valuation on official notarial
prices — open source
Category: Real Estate
Pricing: Free (open-source) | Paid hosted tier (propvectorai.com)
URL: https://demo.propvectorai.com/en
GitHub: https://github.com/AleksNeStu/ai-real-estate-assistant
Description: Open-source property search and valuation. Value any
address against Poland's official register of notarial prices and see
the comparable sales, the sample and the period behind the number.
Ask in natural language ("2-bedroom apartment in Kraków under 500k")
and get matched listings; the assistant remembers your budget and what
you ruled out. FastAPI + Next.js 16 + ChromaDB. 19 LLM providers with
automatic fallback chain. UI in 9 languages (en/pl/ru maintained).
MIT-licensed.
```

### FutureTools.io (futuretools.io)

- **URL:** https://www.futuretools.io/submit-a-tool
- **Priority:** ⭐⭐⭐ (high-traffic AI directory)
- **Cadence:** Submit Day +5
- **Eligibility:** Open to all AI tools
- **Review time:** 3-14 days

**Submission template:**

```
Tool name: AI Real Estate Assistant
URL: https://demo.propvectorai.com/en
GitHub: https://github.com/AleksNeStu/ai-real-estate-assistant
Category: AI Agents / Real Estate
Pricing: Free (open-source) | Paid (hosted tier)
Description: Open-source property search and valuation. Value any address
against Poland's official register of notarial prices — the answer names
the sample size, the period and lists the comparable sales. Natural
language queries with automatic filter extraction; it remembers your
budget and what you ruled out, and applies both to the next search. Hybrid
semantic + keyword retrieval. Multi-provider LLM fallback. UI in 9
languages (en/pl/ru maintained). MIT-licensed.
```

**The form's own fields (measured 2026-11-21; the form is server-rendered, so
the values below are the ones it accepts):**

| Field | Value |
|---|---|
| Your Name | Aleksandr Nesterovich |
| Tool Name * | AI Real Estate Assistant |
| Tool URL * | https://demo.propvectorai.com/en |
| Short Description * | the template's description with the GitHub line appended — the form has no GitHub field of its own |
| Category * | `other` — the list has no real-estate bucket, so "Other" is the honest choice |
| Pricing * | `freemium` — the README's own Free $0 / Pro $29 / Enterprise table |
| Your Email * | a.v.nesterovich@gmail.com (the publishing account's primary address) |
| newsletter_opt_in | leave unchecked |

**One human step is left.** The submit button answers *"Please complete the
captcha before submitting"* — the page carries a Cloudflare challenge, and the
agent does not clear challenges (Rule 306 gate 3). Nothing was sent: the form
was filled, not submitted.

### AIcyclopedia (aicyclopedia.com)

- **URL:** https://aicyclopedia.com/submit
- **Priority:** ⭐⭐ (growing directory, niche AI focus)
- **Cadence:** Submit Day +7
- **Eligibility:** Open
- **Review time:** 3-10 days

**Submission template:**

```
Tool: AI Real Estate Assistant
URL: https://demo.propvectorai.com/en
Category: Real Estate / Property Tech
Short description: Open-source property search and valuation. Value an
address against Poland's official register of notarial prices, with the
comparable sales listed. Natural-language queries; it remembers your
budget and what you ruled out. MIT-licensed, self-hostable.
Tags: real-estate, AI, open-source, FastAPI, Next.js, ChromaDB,
  multi-language, property-search, valuation
```

---

## Tier 2 — Submit next (broader reach)

### Product Hunt (producthunt.com)

- **URL:** https://www.producthunt.com/posts/new
- **Priority:** ⭐⭐⭐ (highest single-day traffic source)
- **Cadence:** Tue/Wed, 12:01am PT (see `product-hunt.md`)
- **Eligibility:** Open
- **Review time:** Same-day launch

See `product-hunt.md` for full draft.

### BetaList (betalist.com)

- **URL:** https://betalist.com/submit
- **Priority:** ⭐⭐ (early-adopter audience)
- **Cadence:** Submit Day +10
- **Eligibility:** Open to all startups
- **Review time:** 1-2 weeks

**Submission template:**

```
Startup name: AI Real Estate Assistant
URL: https://demo.propvectorai.com/en
Tagline: Property valuation on official notarial prices — open source, MIT
Description: Open-source property search and valuation platform. Value any
address against Poland's official register of notarial prices — the answer
shows the sample size, the period and the comparable sales. Built with
FastAPI + Next.js 16 + ChromaDB. Multi-provider LLM fallback chain. It
remembers your budget and what you ruled out. UI in 9 languages (en/pl/ru
maintained). Founders: AleksNeStu (solo developer)
```

### Hacker News — Show HN (news.ycombinator.com)

- **URL:** https://news.ycombinator.com/show
- **Priority:** ⭐⭐⭐ (highest-quality developer audience)
- **Cadence:** Tue/Wed 8-10am UTC
- **Eligibility:** Open
- **Review time:** Real-time (HN front page ranking)

See `show-hn.md` for full draft.

---

## Tier 3 — Open-source focused (low priority but signals)

### GitHub Topics Boosters

- [awesome-open-source-ai](https://github.com/topics/awesome-list) — submit via PR
- [awesome-real-estate](https://github.com/topics/awesome-list) — submit via PR
- [FastAPI Awesome](https://github.com/mjhea0/awesome-fastapi) — submit via PR
- [Next.js Examples](https://github.com/vercel/next.js/tree/canary/examples) — submit via PR

**Template for PR submission to awesome-* lists:**

```
## AI Real Estate Assistant

[AI Real Estate Assistant](https://github.com/AleksNeStu/ai-real-estate-assistant)
is an open-source property search and valuation platform. It values any
address against Poland's official register of notarial prices and lists the
comparable sales behind the number. Built with FastAPI + Next.js 16 +
ChromaDB. Multi-provider LLM routing with automatic fallback chain.
It remembers your budget and what you ruled out. UI in 9 languages
(en/pl/ru maintained). MIT-licensed.
- Live demo: https://demo.propvectorai.com/en
- Architecture: https://github.com/AleksNeStu/ai-real-estate-assistant/blob/dev/docs/architecture/large-saas-overview.md
```

---

## Tier 4 — Skip / low value

| Directory | Skip reason |
|---|---|
| OpenAI GPT Store | Requires hosted-only product (we have demo + hosted). Could qualify via PropVector AI; not via the open-source repo. |
| AI Tool Tracker | Aggregator, low direct traffic. |
| Toolify | Aggregator, low SEO value. |
| There's An AI For That (Tier 2 submission) | Already in Tier 1. |

---

## Tracking sheet (operator's local task list)

| Directory | Submitted | Approved | Live URL | Notes |
|---|---|---|---|---|
| There's An AI For That | _ | _ | _ | |
| FutureTools.io | _ | _ | _ | The form is filled and the values stick; the Cloudflare challenge is the one human step (re-checked 2026-12-02 — the form still loads without an account) |
| AIcyclopedia | _ | _ | _ | 403 from this network; the operator's browser may still reach it |
| Product Hunt | _ | _ | _ | See product-hunt.md; `/posts/new` redirects to the sign-in page (2026-12-02) |
| BetaList | _ | _ | _ | Drafted through BetaList's own agent API; unclaimed, the claim link is in the gitignored `.env.local` |
| Show HN | _ | _ | _ | See show-hn.md; the account `aleksnestu` exists but HN restricts Show HNs from new accounts (2026-12-02) |
| Reddit | _ | _ | _ | The four drafts are ready; no account to post from yet (2026-12-02) |
| awesome-open-source-ai | _ | _ | _ | PR pending |
| awesome-real-estate | _ | _ | _ | PR pending |
| FastAPI Awesome | _ | _ | _ | PR pending |
| Next.js Examples | _ | _ | _ | PR pending |

## Submission etiquette

- One submission per directory per day (don't batch)
- Read each directory's submission guidelines before submitting
- Use the templates above; don't rewrite per directory (saves time)
- Reply politely to any rejection emails — editors remember polite submitters
- If rejected: ask why, fix, resubmit 30 days later

## After each approval

- [ ] Add directory link to the README's "Ideas, forks, and other ways to work with us" section
- [ ] Add directory badge to og-image (if high-value)
- [ ] Track in the sheet above (Submitted → Approved → Live URL)
- [ ] Note any learnings (e.g., "AIcyclopedia wanted 3 screenshots, not 1")
