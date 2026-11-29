# Incident — the lead status and lead score routes had no ownership check

**Date received:** 2026-11-29
**Reported by:** @Atto-t, privately, through the channel in `SECURITY.md`
**Reported against:** `2034890909f0d99922840f5e2dbc2c4a3349aa79`
**Class:** Broken Object Level Authorization (BOLA / IDOR) with PII exposure
**Status:** fixed on `dev`, not yet released

## What was reported

Two lead endpoints authenticated the caller with `Depends(get_current_active_user)` and then acted
on whatever lead id the request named:

- `PATCH /api/v1/leads/{lead_id}/status`
- `GET /api/v1/leads/{lead_id}/score`

Both neighbours in the same router — `GET /api/v1/leads/{lead_id}` and `PATCH /api/v1/leads/{lead_id}` —
already checked the caller's role and the lead's primary assignment. The two endpoints above did not,
so any signed-in account (a self-registered `role="user"` included) could move a lead that belonged to
another agent, write a status-change note into it, read its score breakdown and factors, and read the
lead's name, e-mail address and phone number out of the status response body.

## What was verified

The claim was confirmed by reading the code at the reported commit: neither endpoint carried a role
check or an assignment check, while the sibling endpoints in the same file did. The service layer
(`services/lead_tracking.py`, `services/lead_scoring.py`) carries no authorization of its own, so the
router was the only place the check could live.

The review that answered the report also found two neighbours of the same hole, which were fixed in
the same pass:

- `POST /api/v1/leads/{lead_id}/assign` let any `role="agent"` move any lead to any other agent,
  although the endpoint's own description says it is admin-only.
- `POST /api/v1/agent-analytics/deals` let any `role="agent"` open a deal against any lead id in the
  database; the lead was never even loaded.

## What was changed

- `apps/api/api/deps/auth.py` — one `ensure_lead_access(user, session, lead_id)` function holds the
  rule: admins and superusers may act on any lead, everybody else only on a lead whose primary active
  assignment names them.
- `apps/api/api/routers/leads.py` — the two copies of that rule became calls to it; the status route
  and the score route call it now; the assignment route enforces the admin-only role its description
  already claimed.
- `apps/api/api/routers/agent_analytics.py` — a deal may only be opened on a lead the caller owns,
  and the lead has to exist.

The check runs before the change, so a caller who does not own a lead neither moves it nor writes a
status-change interaction into it. A caller who does not own a lead is refused whether or not the lead
is there, so the refusal does not tell them which lead ids exist.

## Tests

`apps/api/tests/unit/test_leads_router.py` — `TestLeadObjectLevelAuthorization`: the status route and
the score route answer 403 to a caller who does not own the lead, and the service methods that would
have performed the read or the write are asserted not to have been called; the assigned agent and the
administrator are answered normally; the sibling `GET /leads/{id}` keeps its 403.

`apps/api/tests/unit/test_agent_analytics_router.py` — `TestCreateDeal`: a deal may not be opened on
another agent's lead, and an administrator is told when the lead does not exist.

## Disclosure

The reply was drafted for the operator to send. It confirms receipt, names the channel, gives the
acknowledgement window, states that there is no paid bug bounty, offers the credit and keeps the report
confidential until the fix is released. It names no endpoint, no severity and no date.

The credit goes into `CHANGELOG.md` under `## [Unreleased]`.

There is no ban, no CVE request and no GitHub Security Advisory in this pass.

## The reply, as drafted for the operator to send

> Subject: Re: [SECURITY] AI Real Estate Assistant
>
> Hello Atto-t,
>
> Thank you for the report, and for sending it privately and in accordance with our
> published policy. It reached the right place, it is complete — the description, the
> affected code and the steps to reproduce were all there — and I am confirming receipt.
>
> Here is what happens next:
>
> - Every report gets an acknowledgement within five business days. This one has it now.
> - We investigate what you sent and may come back with a question if something is unclear.
> - We develop and test a fix, and we coordinate the public disclosure with you after the
>   fix is released.
> - You will be credited. Say the word if you would rather be credited under a different
>   name or not at all.
> - Everything you sent stays confidential until a fix is released.
>
> There is no paid bug bounty for this project, so there is no reward to promise you —
> the credit is what we can give.
>
> If you have anything else, please reply to this address: a.v.nesterovich@gmail.com,
> with the subject `[SECURITY] AI Real Estate Assistant`. A report is complete when it
> carries the description, the steps to reproduce, the potential impact and, if you have
> one, a suggested fix.
>
> Thank you again for the time you put into it.
>
> Alex Nesterovich
> AI Real Estate Assistant
