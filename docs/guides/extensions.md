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
from extensions import Account, Job

router = APIRouter()

@router.get("/invoices")
async def invoices() -> list[str]:
    return []

def register(app) -> None:                          # required
    app.include_router(router, prefix="/api/v1")

async def account_created(account: Account) -> None:
    ...                                             # id, email, role, language

async def send_reports() -> None:
    ...

jobs = [Job("reports", every_seconds=3600, run=send_reports)]
```

| Part | What to know |
|---|---|
| `register(app)` | Runs after the application's own routes, so an address that is taken stays as it is. |
| Tables | Declare them on `db.database.Base`. A `migrations/` folder in the package holds their revisions, in a chain and a version table of their own. |
| `account_created(account)` | Runs after the account is stored, beside the answer: with a password, through a provider or with a link by mail. It has 30 seconds. An error is logged and changes nothing for the visitor. It is not repeated, and an account made by the demo seed is not told. |
| `jobs` | Run one after another on the thread of the scheduler, which looks once a minute. The interval counts from the start of the last run, and a restart starts it again. One that fails waits its interval and stops no other. |

In both, open a session with `db.database.standalone_session()`.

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

Replace `apps/web/src/extensions/slots.tsx` to put blocks on the pages of an agent:

```tsx
'use client';

import type { Slots } from '@/lib/extensions';

import { SellerReport } from '../acme/seller-report';

export const slots: Slots = { valuation: SellerReport };
```

| Slot | Where | What it gets |
|---|---|---|
| `listing` | the dialog of a saved listing, under its photos | `listing` |
| `client` | the card of a client, after the notes | `client`, `looksOn` |
| `valuation` | under a valuation, not on the page a seller opens from a link | `valuation`, `looksOn` |

`looksOn` is true for a viewer of the agency, who changes nothing. A block that fails while
it renders disappears, and the page stays.
