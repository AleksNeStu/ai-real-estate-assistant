# Incident — the lead status and lead score routes had no ownership check

**Date received:** 2026-11-29
**Reported by:** @Atto-t, privately, through the channel in `SECURITY.md`
**Reported against:** `2034890909f0d99922840f5e2dbc2c4a3349aa79`
**Class:** Broken Object Level Authorization (BOLA / IDOR) with PII exposure
**Status:** fixed on `dev`, released in `v5.7.4`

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

## The second pass — the sweep the report led to

The report named two endpoints; the review that answered it swept every route in `apps/api/api/routers`
that acts on an object id, and the sweep found four more places where the same reasoning was missing.
They are the same class of hole, and they are closed in the same release.

- **The public capture endpoints could reach another person's lead.** `POST /api/v1/leads/visitor` and
  `POST /api/v1/leads` are public, and they looked a lead up by the address the request carried. An
  address is not an identity: whoever knows one could find the lead that holds it, write the GDPR
  consent on it and read it back in the response. An address now names a lead only when the request
  proved that very address, and an account id is carried onto a lead only when the request proved that
  account. The tracking id the browser holds still finds the visitor's own lead — the form on the
  landing page does not change.
- **The demo switch could hand a whole deployment to a visitor.** `POST /api/v1/settings/demo` writes
  a session flag. The flag looked per-session and was not: the web frontend does not forward the
  session header, so every anonymous request of a deployment landed on the same session — and the
  synthetic demo account carries the admin role. A deployment that does not serve the demo user now
  refuses the switch, the flag is inert there, and the demo account can no longer delete a lead (the
  one write that cannot be undone).
- **The API key was an administrator on a deployment without one.** The web frontend injects the
  deployment's key into every path it forwards, so on a deployment that has no administrator account
  yet, the key opened the operator's routes for every visitor of the page. A request that came through
  the frontend now carries a marker the proxy sets and the browser cannot forge, and it never opens
  the operator's routes on the key alone. The deployment's own client still does.
- **The ranking weights were writable with the key.** The four write routes of
  `api/routers/ranking_config.py` answered to the key alone, which the page hands to every visitor.
  They now require an administrator. The frontend never called them, so no workflow broke.

A fifth question was asked and answered before anything was changed: the `GET /deals/{deal_id}` route
was reported by the sweep as a possible PII leak. It is not — the deal response carries no client
fields, and the client PII lives in the viewing appointment, which the agents router already scopes to
the caller's own agent profile. No change was made there.

### What was changed in the second pass

- `apps/api/api/deps/auth.py` — the demo session flag is honoured only on a deployment that serves the
  demo user, and a request that came through the web frontend never opens the operator's routes on the
  key alone.
- `apps/api/api/routers/settings.py` — the demo switch refuses on a deployment that does not serve the
  demo user.
- `apps/api/api/routers/leads.py` — the capture endpoints carry the merge rules, and the demo account
  cannot delete a lead.
- `apps/api/services/lead_tracking.py` — the merge lookup takes the two flags that say which key may
  name a lead that already exists.
- `apps/api/api/routers/ranking_config.py` — the four write routes require an administrator.
- `apps/web/src/app/api/v1/[...path]/route.ts` — the proxy sets the marker header. The header is not
  in the list of headers the proxy forwards, so a browser cannot put one there.

## Tests

`apps/api/tests/unit/test_leads_router.py` — `TestLeadObjectLevelAuthorization`: the status route and
the score route answer 403 to a caller who does not own the lead, and the service methods that would
have performed the read or the write are asserted not to have been called; the assigned agent and the
administrator are answered normally; the sibling `GET /leads/{id}` keeps its 403.

`apps/api/tests/unit/test_agent_analytics_router.py` — `TestCreateDeal`: a deal may not be opened on
another agent's lead, and an administrator is told when the lead does not exist.

`apps/api/tests/integration/api/test_public_surface_guards.py` — the capture endpoints: an address
does not reach another person's lead and does not write their consent; the visitor's own tracking id
does; a proven identity may name its own address; an account id the request did not prove is not
carried. The demo account is refused a deletion and a signed-in administrator is not. The key alone
does not rewrite the ranking.

`apps/api/tests/integration/api/test_lead_route_guards.py` — the structural gate: every route whose
path carries a lead id must name one of the guards. A new lead route without one fails this test.

`apps/api/tests/unit/test_auth_deps.py` — `TestTheDemoSession`: the flag does not open a deployment
that serves no demo user, it answers on one that does, and a token still wins over the demo account.

`apps/api/tests/unit/test_settings_router.py` — `TestTheDemoSwitch`: the switch is refused on a
deployment that serves no demo user and works on one that does.

`apps/api/tests/integration/api/test_admin_access_gate.py` — a request through the page does not open
the admin API with the key alone, while the deployment's own client still does.

`apps/web/src/app/api/v1/__tests__/proxy.route.test.ts` — the proxy marks every forwarded request,
and a marker sent by the browser does not survive.

## Disclosure

The reply was drafted for the operator to send. It confirms receipt, names the channel, gives the
acknowledgement window, states that there is no paid bug bounty, offers the credit and keeps the report
confidential until the fix is released. It names no endpoint, no severity and no date.

The credit goes into `CHANGELOG.md` under `## [5.7.4]`, and into the release notes of `v5.7.4`.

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
