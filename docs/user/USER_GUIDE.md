# User Guide - PropVector AI Demo

## Appearance

Use the theme button (moon/sun) in the top navigation to switch between Light and Dark mode. Your
selection is saved in your browser.

## Settings

Open **Settings** from the top navigation to manage:
- **Identity**: Set the email address used to scope settings (saved locally in your browser).
- **Default Model**: Choose the provider/model used by the Assistant for responses. For local providers (e.g., Ollama), the page shows whether the runtime is reachable and includes an error hint when it is not. Use **Refresh Catalog** after starting your local runtime to re-check status.
- **Notifications**: Configure digest frequency and optional Expert Mode / product updates.

## Notifications & Digests

The PropVector AI Demo helps you stay on top of the market with personalized email digests.
Whether you're a homebuyer looking for your dream house or an investor monitoring market trends,
our digests provide the insights you need.

Notification settings and labels follow your selected app language. Email content is currently sent in English.
Email delivery requires SMTP configuration on the backend. If SMTP is not configured, preferences
are still saved but no emails will be sent.

### Quiet Hours
If you enable quiet hours, instant alerts that would normally be emailed immediately are queued and delivered after quiet hours end.
If you are running the system as an operator, you can confirm the current queue size via `GET /api/v1/admin/notifications-stats` (requires `X-API-Key`).
You can also confirm the backend build/runtime metadata via `GET /api/v1/admin/version` (requires `X-API-Key`).

### Consumer Digest
Designed for homebuyers and renters, the Consumer Digest highlights:
- **New Matches**: Properties matching your saved searches that were added since your last update.
- **Top Picks**: A curated selection of high-quality listings relevant to your preferences.
- **Price Drops**: Significant price reductions on properties you might be interested in.
- **Saved Search Status**: A quick summary of how many new matches each of your saved searches has found.

**Frequency**: Daily or Weekly (customizable in Settings).

### Expert Digest
Designed for investors and real estate professionals, the Expert Digest includes everything in the Consumer Digest plus:
- **Market Trends**: Directional price trends (up/down) and percentage changes for your key cities.
- **City Indices**: Average price data and inventory status for top markets.
- **YoY Analysis**: Top gaining and declining areas year-over-year.

**How to Enable**:
1. Go to **Settings > Notifications**.
2. Select your preferred **Digest Frequency** (Daily/Weekly).
3. Toggle **Expert Mode** to receive advanced market analytics.

### Managing Saved Searches
To ensure your digest contains relevant properties:
1. Use the **Search** tab to define your criteria (Location, Price, Rooms, etc.).
2. Click **Save Search** and give it a memorable name (e.g., "2-bed in Downtown").
3. These searches will automatically feed into your digest.
4. For map-based searches, you can narrow results by geo radius or a bounding box area.

## The Workspace of an Agent

Tick "I am an estate agent" when you sign up, or open **Workspace** in the account
menu and choose "Start as an agent". The menu under your name then has every page of
it: your listings, leads, documents, analytics and the agency.

1. **Import a spreadsheet**, CSV or XLSX, up to 2,000 rows and 20 MB. You see what
   would come in before anything is added:
   - what each column is read as. Headers in English, Polish and Russian are known;
     for any other, choose what the column holds. Only the city is required.
   - how many listings are new, and how many are here already. Those stay as they
     are, unless you ask to change them to what the file says. An empty cell never
     deletes anything.
   - every row that would stay out, and every cell that could not be read, with its
     number. Nothing is filled in for you.

   To try it, take [`samples/properties-sample.csv`](../../samples/properties-sample.csv).
2. **Add a listing** by hand, or **edit** one. A saved listing can have up to 20
   photos, floor plans among them (JPEG, PNG or WebP); the first one is the cover.
   What a phone writes into a picture, the place included, is removed.
   - *Monthly costs*: what the owner or the tenant pays every month on top of the
     price or the rent, in the currency of the listing.
   - *What a client sees of the address*: all of it, the street without the number,
     the district, or the city. If you choose nothing, the client sees the district.
     Where the number cannot be told from the name of the street, the street is
     hidden as well.
   - *Last confirmed on*: the day you last checked that all of it is still true. After
     30 days the list says how long ago that was. The client sees the date.
3. **Search** by words in any spelling, and by filters. A listing that does not state
   a fact is not found by it: without a price it is under no price. What you change
   is found at once.
4. **Create a shortlist** of the listings that fit a client, and copy its link.
5. The client opens the link without an account, sees the photos and presses "I like
   it". They see neither your own number for the listing nor the name you gave the
   shortlist, and of the address only what you chose.
6. What they like appears in the shortlist. "Take the link back" turns the link
   off at once; the next one is new. A listing you delete leaves its shortlists.
7. **Export** takes everything out: a workbook, a table (CSV), or an archive with the
   workbook and all photos. Each of them can be imported again without a loss, here
   or into another account. The archive brings the photos of the listings that are
   new; keep the page open until they are all back. You can change your numbers in the
   file: the column *Record key* says which listing a row is.

The listings you bring here are not in the public search. You see them, and so do
your colleagues when you are in an agency.

### Clients and Today

*Today* in the account menu is the list to start the day with: who waits for an
answer, who asks for a viewing, whose viewing is today, and whose next step is due. Each
client is there once, with every reason. Who waits comes first.

- Whoever writes to you or asks for a viewing from your public page gets a card by
  themselves. You add everybody else under *Clients*.
- An open client always has a next step and a day for it. When you answer, you say what
  comes next, or that it is over.
- The answer starts as a draft made of the message and the listing. No model writes it.
  Change it, open it in your own mail or copy it. The application sends nothing; what you
  wrote stays on the card.
- Under *Looks for* you say once what the client wants. The listings that keep every
  limit are shown with the reasons, yours and those of your colleagues.
  - A listing that misses one limit by a little is shown apart, with by how much: up to
    a tenth of the price or the area, one room, or one thing it must have. So is one that
    does not say: a missing price is a question and not a match.
  - What the client would like decides the order and hides nothing.
  - Tick what suits and create a shortlist. It belongs to the client, and their card says
    what was sent and what they like. A "yes" puts them on *Today*.
- A client is found by a name, an address or a number, with accents or without.
- Only you read your clients, also in an agency. Deleting one deletes the notes,
  their shortlists and everything they sent.

### Valuations

*Valuations* says what a flat is worth from sales in the public price register, for
places whose register this installation has loaded: see
[Loading the price register](../guides/price-register.md).

- Write the city, the street, the number and the area. The twenty sales most like the flat
  are taken: up to 5 km away, up to 30% larger or smaller, from the last two years. The
  estimate is their middle price per square metre times the area.
- When several towns have the name, you are asked which county it is. A street that only one
  of them has answers that by itself.
- Every sale is listed with its date, price and deed. If you know that one is not
  comparable, leave it out and say why. The next one takes its place, and whoever reads the
  report reads your reason.
- With fewer than eight sales there is no number. When the register has no sale of the town
  at all, the report says why: 141 of 380 counties publish theirs without the town.
- *Letterhead* sets your company, contacts and logo. The report goes out as a PDF in Polish
  or English, or as a link. It is information about the market and not an appraisal by a
  certified valuer.
- The report says how far such estimates were from real prices in the same county. To
  measure your own register, run `python -m services.deed_backtest` in `apps/api`.

### An Agency

In an agency, colleagues see each other's listings. Clients, leads, shortlists, valuations and documents
stay with the agent they belong to.

| | Owner | Agent | Viewer |
|---|---|---|---|
| Reads the listings of colleagues | yes | yes | yes |
| Works with their own listings, shortlists and leads | yes | yes | reads only |
| Makes links, changes roles, takes people out, closes the agency | yes | no | no |
| Hands the listings of one person over to another | yes | no | no |
| Reads the figures of the whole team, and the e-mail addresses in it | yes | no | no |

An installation has one agency, and whoever runs the installation opens it: put your
address into `ADMIN_EMAILS`, sign in, start as an agent and open **Agency** in the
menu. Nobody becomes a colleague by signing up. An owner makes a link for each person
and sends it themselves, so no mail server is needed. A link works once, for seven
days, and can be taken back.

Nobody changes the listing of a colleague, not even an owner. When somebody leaves,
an owner hands their listings over to another agent, photos included. A listing whose
number the other one has already stays where it is, and shortlists that were sent keep
showing what they showed.

Anybody can leave at any time and keeps everything that is theirs. The last owner
makes somebody else an owner first, or closes the agency; nobody loses a listing.

## Data Sources

The Community Edition focuses on local-first workflows:
- **Local datasets**: Properties indexed in the local vector store (ChromaDB) for search and tools.
- **Optional connectors**: Some integrations are available as CE-safe webhooks/stubs and can be enabled via environment flags.
- **Optional developer features**: Some non-API helper modules may require extra Python packages and are not needed for normal UI/API usage.

## Market Analytics

Market analytics are exposed in two places:
- **Tools**: Price analysis and comparisons are available under **Analytics & Tools**.
- **Email digests** (optional): If SMTP is configured, weekly/daily digests can include an Expert section with trends.

## Exporting Data

You can export property listings and search results for offline analysis or sharing.

### Supported Formats
- **PDF**: Best for sharing and printing. Includes summary statistics and a clean table of properties.
- **Excel/CSV**: Best for further analysis in spreadsheet software.
- **JSON**: Best for developers and data integration.
- **Markdown**: Best for text-based notes and documentation.

### How to Export
1. Perform a search or view your saved properties.
2. Click the **Export** button in the sidebar or results view.
3. Select your desired format (e.g., "PDF Report").
4. The file will be generated and downloaded automatically.

## Chat Interface

The AI-powered chat interface allows you to search for properties using natural language.

### Local Run (Docker)
- Ensure Docker Desktop is installed
- Copy environment: `Copy-Item .env.example .env`
- Start: `docker compose up -d --build`
- Optional smoke (build + health checks): `python scripts\docker\compose_smoke.py --ci` (the same smoke test runs in CI; checks `/api/v1/verify-auth` when `API_ACCESS_KEY` or `API_ACCESS_KEYS` is set)
- Alternative (auto-detect Docker vs local): `.\scripts\dev\start.ps1` (more options in `docs/scripts/LOCAL_DEVELOPMENT.md`)
- Open UI: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`
- OpenAPI schema: `http://localhost:8000/openapi.json` (repo snapshot: `docs/api/openapi.json`)
- Generated endpoint index (repo): `docs/api/API_REFERENCE.generated.md`

Operator note:
- Rotate/revoke API keys safely via `API_ACCESS_KEYS` (staged rotation). See `docs/SECURITY.md` for the runbook.
- For production deployments, the web app expects `NEXT_PUBLIC_API_URL=/api/v1` and proxies server-side to `BACKEND_API_URL` (set this in your hosting env; production requires it and rejects localhost).
- CI runs security checks (Bandit + pip-audit). Local equivalents: `python -m bandit -r api agents ai analytics config data i18n models notifications rules scripts tools utils vector_store workflows -lll -iii` and `python -m pip_audit -r requirements.txt`.

### How to Use
1. Navigate to the **Chat** tab.
2. Type your request (e.g., "Find me a 2-bedroom apartment in Warsaw under 3000 PLN").
3. The AI will analyze your request, search the database, and present the best matches.
4. You can ask follow-up questions or refine your criteria conversationally.

### Streaming Responses (SSE)
For real-time streaming from the assistant:
- In API mode, set `"stream": true` in `POST /api/v1/chat`
- Optional debug trace: set `"include_intermediate_steps": true` to receive a tool trace in the final `event: meta` payload.
- The response uses `text/event-stream` with message deltas as JSON lines: `data: {"content":"<text-delta>"}`
- After the assistant finishes streaming text, the server emits a final metadata event: `event: meta` with `data: {"sources":[...],"sources_truncated":false,"session_id":"..."}`
- The stream finishes with `data: [DONE]`
- For direct API calls, include the `X-API-Key` header (see API Reference). The web app proxies API calls server-side, so the browser does not embed the API key (proxy uses `API_ACCESS_KEY` or the first entry in `API_ACCESS_KEYS`; keys are trimmed and empty entries are ignored).
- Contributors: do not place API keys in public client env vars; the repo enforces this via `python scripts\security\forbidden_tokens_check.py`.
- The UI progressively renders assistant messages, shows a Retry button on errors, and displays Sources (when available)
- Sources are displayed with a human-friendly title (derived from source metadata) plus a compact metadata summary and content preview
- The UI displays `request_id` on both success and error paths (when available) to help correlate with server logs (derived from `X-Request-ID`)
- When reporting a bug to operators, include the `request_id` from the UI whenever possible.
- Sources may be truncated (count and per-item content length) to keep payloads safe for clients
- UI debug mode: open `/chat?debug=1` to render the server-provided intermediate tool trace (useful for troubleshooting web research).

## Search Filters

Use the filters sidebar on the Search page to narrow results:
- Min/Max Price: Enter numbers to constrain price range
- Minimum Rooms: Specify the minimum number of rooms
- Property Type: Choose from Apartment, House, Studio, Loft, Townhouse, Other

Tips:
- Enter a query first (the Search button is disabled until you do).
- Filters combine with your text query for hybrid ranking
- Min Price must be less than or equal to Max Price
- Click “Clear Filters” to reset and broaden results

Neutral/empty states:
- Before the first search, the page shows a neutral prompt to enter a query
- After a search with zero matches, the page shows “No results found”

### Map View
- Use the **List / Map** toggle above results to switch views.
- The map renders markers only for listings that include `latitude` and `longitude`.
- The UI shows a “mappable” count (e.g., `3 / 10`) to indicate how many results can be plotted.
- When many results are present, markers are clustered into count bubbles; zoom in to see individual properties.
- Click a cluster bubble to zoom into that area (fit-to-bounds, capped) and reveal individual markers.
- If no results include coordinates, the map view shows a “No mappable results” message.

## Geo Search

Use geo filters to target a specific area:
- Radius: provide latitude, longitude, and radius (km)
- Bounding Box: provide min/max lat and min/max lon

Example (client payload):
```json
{
  "query": "apartments with balcony",
  "lat": 50.0647,
  "lon": 19.9450,
  "radius_km": 3.0,
  "sort_by": "price",
  "sort_order": "asc"
}
```

## Sorting

Use Sorting to order results:
- Sort By: Relevance, Price, Price per m², Area (m²), Year Built
- Order: Ascending or Descending

Sorting works together with filters and semantic relevance.

## Login (Email Code)

For accounts-enabled deployments, you can log in using a one-time email code:
- Request a code: `POST /api/v1/auth/request-code` with your email
- Enter the 6-digit code to verify: `POST /api/v1/auth/verify-code`
- The server returns a `session_token`; include it in subsequent requests with `X-Session-Token`
- In development, the API returns the code inline for testing

## CORS

For local development, all origins are allowed.
For production, set:
```powershell
$env:ENVIRONMENT="production"
$env:CORS_ALLOW_ORIGINS="https://yourapp.com,https://your-app.example.com"
```

**Production safety:** The backend validates that:
- `CORS_ALLOW_ORIGINS` is set (not empty)
- `CORS_ALLOW_ORIGINS` does NOT contain wildcard `*`

If production is configured with wildcard or empty CORS origins, the application will fail to start with a clear error message. This prevents accidental deployment with overly permissive CORS.

The backend will only allow these origins.
When the API is called cross-origin from a browser, the backend exposes `X-Request-ID` via
`Access-Control-Expose-Headers` so client code can read it for support and troubleshooting.

## Quality & Stability
- The app enforces backend quality gates (lint, types, custom rules) to improve reliability.
- If requests fail due to rate limits or validation, try again after the suggested reset time.
- Contributors: run CI parity commands from `docs/testing/TESTING_GUIDE.md` on Windows PowerShell.
- For contributors, run backend checks locally:
  - `python -m pytest`
  - `python -m pytest -q tests\integration\test_rule_engine_clean.py`
  - `python -m ruff check .`
  - `python -m mypy`

## Financial Tools

### Mortgage Calculator
Plan your budget effectively with our integrated Mortgage Calculator.

**Features**:
- **Monthly Payment**: Calculate your estimated monthly mortgage payment.
- **Total Interest**: See how much interest you'll pay over the life of the loan.
- **Cost Breakdown**: Visualize the split between principal and interest.

**How to Use**:
1. Navigate to the **Analytics & Tools** tab.
2. Scroll to the **Mortgage Calculator** section.
3. Enter the **Property Price**, **Down Payment**, **Interest Rate**, and **Loan Term**.
4. Click **Calculate** to view detailed results.

### Prompt Templates
Generate ready-to-use text for common real estate workflows (listing descriptions, buyer emails).

**How to Use**:
1. Navigate to the **Analytics & Tools** tab.
2. Scroll to **Prompt Templates**.
3. Pick a template (e.g., “Buyer follow-up email”).
4. Fill in the required fields (marked with `*`) and click **Generate**.
5. Copy the output and paste it into your email/client workflow.

### API Tools
If you are using the API (FastAPI), the same tool capabilities are available over HTTP:
- Compare properties by IDs
- Basic price analysis for a query
- Basic location lookup for a property ID
Endpoints that depend on the server configuration:
- Valuation estimate: `POST /api/v1/tools/valuation` (requires `VALUATION_MODE=simple` and vector
  store available)
- CRM contact sync: `POST /api/v1/tools/crm-sync-contact` (requires `CRM_WEBHOOK_URL` to be set)

### Models & Costs (API)
If you are building a client that needs to display available models/providers (and token pricing where applicable):
- `GET /api/v1/settings/models` returns provider + model metadata, including context windows,
  capabilities, and pricing (when available).
In the web app, you can view this under **Settings > Models & Costs**.
For local providers (e.g., Ollama), the response includes `runtime_available` and
`available_models`, and the UI shows setup steps when the local runtime is not detected.
You can also click **Test Connection** for a local provider to run a targeted runtime check (without refreshing the whole catalog).

### API Export
To export search results or specific property IDs via the API (and from the web app UI):
- `POST /api/v1/export/properties` supports `format`: `csv`, `xlsx`, `json`, `md`, `pdf`
- Web app:
  - **Search**: pick export format, optionally provide a comma-separated column list, then click **Export**
  - **Tools > Compare**: enter IDs, then click **Export** (uses the same endpoint)
- Example (export by search with sorting):
  ```json
  {
    "format": "xlsx",
    "search": {
      "query": "2 bedroom apartment in Krakow",
      "limit": 25,
      "filters": { "city": "Krakow" },
      "alpha": 0.7,
      "sort_by": "price",
      "sort_order": "asc"
    }
  }
  ```
 - Example (export by IDs with column selection + locale-friendly CSV):
  ```json
  {
    "format": "csv",
    "property_ids": ["prop1", "prop2"],
    "columns": ["id", "city", "price"],
    "include_header": true,
    "csv_delimiter": ";",
    "csv_decimal": ","
  }
  ```

## Local RAG (Community Edition)

You can upload your own notes to enable question answering over your content.

- Supported file types in CE: `.txt`, `.md`
- Supported with optional install: `.pdf` (`pip install pypdf`), `.docx` (`pip install python-docx`)
- If nothing is indexed (e.g., only PDFs without optional deps), the API returns `422` with details.
- Upload limits (max files / max bytes) are enforced by the backend; oversized files are reported in `errors`.
- If total payload exceeds the configured limit, the API returns `413` and indexes nothing.

### Using the Web App
1. Open the **Knowledge** tab in the top navigation.
2. In **Upload**, select one or more files and click **Upload**.
3. In **Ask**, enter a question and click **Ask**.
4. The answer is shown along with **Citations** (source + chunk index, plus optional PDF page / DOCX paragraph) for traceability.
5. If you want to start fresh, click **Clear knowledge** to remove all indexed documents.

### Upload Flow
1. Use a client or cURL to call `POST /api/v1/rag/upload` with form-data `files`.
2. The server chunks your documents and indexes them locally.
3. Response includes how many chunks were indexed.

Example (PowerShell):
```powershell
$form = @{
  files = Get-Item .\notes.md
}

Invoke-RestMethod `
  -Uri "http://localhost:8000/api/v1/rag/upload" `
  -Method Post `
  -Headers @{ "X-API-Key" = "dev-secret-key" } `
  -Form $form
```

### Ask Questions
- Call `POST /api/v1/rag/qa` with a JSON body:
  ```json
  { "question": "What is Krakow known for?", "top_k": 5 }
  ```
- Optional: include `provider` / `model` to override the selection for this request.
- Response includes `answer`, `citations`, and `llm_used` (plus the effective `provider` / `model`).

Tip: If no model is configured, the API returns a snippet from the most relevant chunks.

### Reset Knowledge
If you want to remove all indexed documents without restarting the app, call `POST /api/v1/rag/reset`.
