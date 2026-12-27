# Adding functions without changing the shared files

Your own distribution of this application can add routes, tables, pages, blocks and
background work and still take every update by a plain merge: it adds files and replaces two
small ones that are here for that. With nothing added, nothing changes.

## The API

`EXTENSIONS=acme,other.package` names Python packages that lie on the import path. A package
is loaded when the service starts, and one that cannot be loaded stops the start.

```python
# acme/__init__.py
from fastapi import APIRouter
from extensions import Account, Agency, Job

router = APIRouter()

@router.get("/invoices")
async def invoices() -> list[str]:
    return []

def register(app) -> None:                          # required
    app.include_router(router, prefix="/api/v1")

async def account_created(account: Account) -> None:
    ...                                             # id, email, role, language

async def account_deleted(account: Account) -> None:
    ...                                             # the same, and the row is gone

async def agency_closed(agency: Agency) -> None:
    ...                                             # id

async def may_open_agency(session, user) -> bool:
    return True

async def may_join_agency(session, agency_id, user) -> bool:
    return await members_of(session, agency_id) < 10

async def send_reports() -> None:
    ...

jobs = [Job("reports", every_seconds=3600, run=send_reports)]
```

| Part | What to know |
|---|---|
| `register(app)` | Runs after the application's own routes, so an address that is taken stays as it is. |
| Tables | Declare them on `db.database.Base`. A `migrations/` folder in the package holds their revisions, in a chain and a version table of their own. |
| `account_created(account)` | Runs after the account is stored, beside the answer: with a password, through a provider or with a link by mail. It has 30 seconds. An error is logged and changes nothing for the visitor. It is not repeated, and an account made by the demo seed is not told. |
| `account_deleted(account)` | The same after a person deleted their account. What the package keeps under the id or the address is its own to remove. A foreign key to `users.id` with `ON DELETE CASCADE` does it without the event. An account the demo seed removes is not told. |
| `agency_closed(agency)` | The same after an owner closed the agency, or its only owner deleted their account. The people keep their accounts and their listings. |
| `may_open_agency(session, user)` | Whether this person opens an agency. Without it an installation has one agency, and its administrator opens it. With it there can be several, each with an id of its own, and an administrator is asked about like anybody else. It is also asked to show the form, so it writes nothing. |
| `may_join_agency(session, agency_id, user)` | Whether this person, who has a valid link, joins. Without it everybody with a link does. After a refusal the link still works. |
| `jobs` | Run one after another on the thread of the scheduler, which looks once a minute. The interval counts from the start of the last run, and a restart starts it again. One that fails waits its interval and stops no other. |

In a job, and in the three that tell of something, open a session with
`db.database.standalone_session()`.

An event can be lost: the service may stop between the commit and the handler. A package
that has to know compares its rows with `users` and `agencies` in a job once a day.

The two decisions get the session of the request, before anything of it is written. Only
`True` is a yes, every package that has the function has to say it, and an error is logged
and refuses. They are asked one at a time: while one person is being asked about, nobody
else joins that agency, and nobody else opens one. So a count of the rows is right, and two
people never take the last place together. The others wait meanwhile, so read your tables
and call no other service.

Do not assume that there is one agency, that its id is `agency`, or that whoever owns it
runs the installation. An agency that was opened before the package came keeps its id.

## The web application

Replace `apps/web/src/extensions/index.ts`:

```ts
import type { Extensions } from '@/lib/extensions';

export const extensions: Extensions = {
  nav: { main: [], more: [], workspace: [{ href: '/reports', label: 'acme.reports' }] },
  publicRoutes: ['/widget'],
  accountRoutes: ['/reports'],
  sitemap: [],
  framing: [{ route: '/widget', origins: ['https://agency.example'] }],
  messages: async (locale) => ({ acme: (await import(`../acme/messages/${locale}.json`)).default }),
};
```

The pages are files of your own under `src/app/[locale]/`. A page that is listed in neither
`publicRoutes` nor `accountRoutes` asks for a sign-in.

`framing` names the pages another site may show in a frame, and which sites. Everything else
stays closed to frames. The API answers with `X-Frame-Options: DENY` whatever is written
here, so the page itself has to be a page of the web application. The build stops at a route
or an origin it cannot read.

A distribution that is a product of its own says so in the same file. Each of these can be left out:

| Field | What it does |
|---|---|
| `site` | The name, the publisher, the title, the description and the `llms.txt` of the site, instead of the demo's; `image` is the picture of a link to it. The link to this repository leaves the bar, the sign-in page shows no plans, and the data for search engines names no licence and no price. An address that is listed nowhere answers 404 and does not ask for a sign-in, so list every page. |
| `locales` | The languages the site speaks, such as `['pl', 'en']`. English is always one. |
| `defaultLocale` | The language a visitor is sent to when the address names none, instead of English. The browser is not asked then, and a language the visitor chose is kept. It is also the `x-default` of every page. |
| `unlisted` | Pages people use and a search engine should not list, such as `['/tools']`. They and the pages under them open as before and answer with `X-Robots-Tag: noindex, follow`; the sitemap and `llms.txt` leave them out. |
| `pages` | A page of your own at an address of the application: `{ '/': '/welcome', '/terms': '/our-terms' }`. The visitor sees the first address, so the page names that one as its canonical, and the second is listed in `publicRoutes`. |
| `without` | Pages of the application you do not have, such as `['/search', '/showcase']`. They and the pages under them answer 404, and the bar, the menus, the sitemap and `llms.txt` leave them out. The API behind them stays. |
| `wording` | Texts of the application you say differently, per language, in the shape of `messages/en.json`. A key the application does not have is ignored, and so is a text with other placeholders. |

The sitemap of a distribution with a `site` names every language of a page. When two sites of
one owner publish the same place pages, set `PLACE_PAGES_ORIGIN` (`https://example.com`) and
`PLACE_PAGES_LOCALES` (`pl,en`) in the environment of the one that is the copy: its place pages
name the other site as the original and leave its sitemap.

Replace `apps/web/src/extensions/slots.tsx` to put blocks on the pages of an agent:

```tsx
'use client';

import type { Slots } from '@/lib/extensions';

import { SellerReport } from '../acme/seller-report';

export const slots: Slots = { valuation: SellerReport };
```

| Slot | Where | What it gets |
|---|---|---|
| `footer` | the end of every page, instead of the application's own footers | nothing |
| `listing` | the dialog of a saved listing, under its photos | `listing` |
| `client` | the card of a client, after the notes | `client`, `looksOn` |
| `valuation` | under a valuation, not on the page a seller opens from a link | `valuation`, `looksOn` |
| `place` | on the public page of a town, a district or a county, under its figures | `place`, `locale` |

`looksOn` is true for a viewer of the agency, who changes nothing. A block that fails while
it renders disappears, and the page stays.
