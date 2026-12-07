---
intent: "Round 03 design tier — the wording, layout and visual direction the critique, the audit and the cinematic lens found on the landing, plus the spec amendments they propose."
product: "ai-real-estate-assistant"
tier: design
status: "executed under Anthropic on 2026-12-07 — the outcome is recorded at the end of this file"
read:
  - "docs/design/impeccable-rounds/03.md"
  - "docs/design/impeccable-rounds/02.md"
  - "DESIGN.md"
  - "PRODUCT.md"
  - "docs/design-system/index.html"
verify_findings:
  landing_1440: "0 rendered findings (line-length) — was 3"
  listing_1440: "0 rendered findings (line-length) — was 2"
  landing_390: "0"
  listing_390: "0"
  static_detector: "0"
  drift: "none — check_design_system.js exits 0"
  frontend_gate: "tsc exit 0 · eslint 0 errors · Jest 191 suites / 2036 passed / 1 skipped"
  critique_before: "20/40 (32 findings: 1 P0, 6 P1, 13 P2, 12 P3)"
  audit_before: "10/20 (24 findings: 1 P0, 6 P1, 9 P2, 8 P3)"
  cinematic_before: "16 fail, 19 pass, 2 not checked"
open_decisions:
  - "Dark by default, or the visitor keeps choosing (CG-01..06, CG-12) — a DESIGN.md amendment."
  - "The depth layer, edge mask, product replay, sticky scene, scroll reveal and texture (CG-20/22/23/24/25/27) — a bolder world, or not."
  - "The waitlist and the footer: a consent checkbox with its wording, or the honest contact-request wording that A8 already sends."
  - "The tour on the marketing routes and its copy (P1)."
  - "The hero on phones: the stacked form, the type step-down, the trimmed lede (P1)."
  - "The knowledge-page template (CG-31..33): a measure, a TOC rail, callouts — for `/en/knowledge` only."
  - "`text-wrap: balance` on h1/h2 (CG-15) — a typeset decision."
relaunch: 'pwsh "E:\nestlab-repo\nest-solo\infra\llmproxy\scripts\exec\cc-anthropic-original.ps1"'
resume: "Read this file, then `docs/design/impeccable-rounds/03.md` — the verify tier is done and the fixes are on `dev` (unpushed)."
blocking:
  - "The live demo still serves the released v5.9.0 build; the round's fixes reach it only after a release roll."
  - "Rule 371: the DESIGN tier runs on Anthropic only. The session that wrote this packet ran on minimax, so the packet carried the work to an Anthropic session — see the outcome below."
---

# Round 03 — the design tier, handed over

The VERIFY tier ran on `dev` and is done: the code now does what DESIGN.md, PRODUCT.md, WCAG and the
recorded decisions already say (see the round file's **Applied** table — A1..A18, one commit on
`dev`, no push).

What is left is the part only a design session may decide: the wording, the layout choices, the
visual direction. It is collected here, with the evidence that produced it.

## The list

| # | P | Finding | Where |
|---|---|---|---|
| B1 | P1 | The tour on the marketing routes and its copy | tour |
| B2 | P1 | The hero form is stacked on phones; the hero type steps down; the lede is trimmed | hero |
| B3 | P1 | The cookie banner covers the CTA and the search field at 390 (assessment B) | cookie notice |
| B4 | P2 | The first viewport holds 25 interactive elements | landing |
| B5 | P2 | "6 matches / Open all 6" against 3 rows | landing |
| B6 | P2 | The mortgage assumptions are visible | landing |
| B7 | P2 | The demo poster is stale; the clip is illegible at 390; the play button runs under reduced motion | demo clip |
| B8 | P2 | `ink` outranks `action` in dark | tokens |
| B9 | P2 | Two adjacent H2s say the same thing | landing |
| B10 | P2 | The compare table at 390 | compare table |
| B11 | P1/P2 | The waitlist success state and the consent wording | waitlist + footer |
| B12 | P2 | 22 links open in a new tab | landing |
| B13 | P3 | The footer's locale codes as links, the licence pill, the date format | footer |
| B14 | P3 | The demo banner is truncated at 390 | banner |
| B15 | P3 | The same three facts are told four times | landing |
| B16 | P3 | The FAQ's cost and privacy entries | FAQ |
| B17 | P3 | Jargon in the hero stats and in the `parsed` chip | landing |
| B18 | P3 | The copy button on the install block | open-source block |
| B19 | P2 | The studio strip's URL column | studio strip |

## The spec amendments the cinematic lens proposes

These contradict or extend DESIGN.md, so they are not fixes — they are `/design-improve` material.

| Check | Proposal | What it touches |
|---|---|---|
| CG-01/03/04/05/06/12 | Dark by default, a theme cookie with no flash, `color-scheme`, the `theme-color` pair, colour variables | "Both themes. The visitor chooses" — a statement in DESIGN.md |
| CG-20/22/23/24/25/27 | The depth layer, the edge mask, the product replay, the sticky scene, the scroll reveal, the texture | A bolder world than the spec describes |
| CG-31/32/33 | The article measure, the TOC rail, the callout | A knowledge-page template (`/en/knowledge`) |
| CG-15 | `text-wrap: balance` on h1/h2 | A typeset decision |

## The frames the next session inherits

- The critic's own verdict on the landing was **20/40 (Acceptable)**; the audit's **10/20**. The
  deterministic half is now clean — the rendered detector reads 0 on landing and listing at 1440
  and 390, the static detector 0, the token file no drift. What is left is judgement.
- The rules the fixes obeyed, so the design tier does not undo them: WCAG 2.4.7 (focus visible),
  2.5.8 (24px target), 1.3.1 (table relationships), 3.3.1 / 4.1.3 (announced states),
  2.1.1 (keyboard), 1.4.11 (non-text contrast). A16 also means the page asks the deployment
  about itself once, and the anonymous visitor is asked for no account at all.
- The consent wording is half-decided already: A8 sends `consent_given: false` because there is no
  checkbox. B11 is where the checkbox — or the honest wording — is decided.
- Rule 371: the DESIGN tier runs on Anthropic only. The session that wrote this packet ran on
  minimax, so the packet is the output and the work is still to come.

## The outcome (2026-12-07)

The packet was executed under Anthropic — Rule 371's own backend — in a headless session
(`cc-anthropic-original.ps1 -p`). That session wrote the code and returned its report; it never
committed, pushed, tagged or touched the backlog. The work is on `dev`, in the commit that follows
the verify tier's.

**Applied: B1, B2, B3, B4, B5, B6, B7, B9, B10, B11, B12, B13, B14, B15, B16, B17, B18, B19** and
**CG-15**. Every string exists in all nine catalogues. No consent checkbox was added — A8's
`consent_given=false` stays, and B11's wording is true of it.

**Proposed, not implemented:** B8 (`ink` outranks `action` in dark — a token change, so
`/design-improve`'s), and the rest of the CG-* set — CG-01/03/04/05/06/12 (dark by default), the
depth layer and the bolder world (CG-20/22/23/24/25/27), the knowledge-page template
(CG-31..33).

**Not applied:** B11's consent checkbox (the operator's decision — the honest contact-request
wording is what A8 sends), and the CG-* set above, which contradicts DESIGN.md and is a spec change
rather than a fix.

**Measured after the design tier** (production build, the repository's own Docker stack):
rendered detector 0 on the landing at 1440 and 390, the listing at both sizes and the search at
both sizes; static detector 0; `check_design_system.js` exits 0; tsc exit 0; eslint 0 errors;
Jest 191 suites / 2 036 passed / 1 skipped.

**One finding the design tier introduced** — the new open-source title broke with a third-width
last line at 1440 (`unbalanced-heading`) — was fixed with `text-balance` and re-measured to 0.
