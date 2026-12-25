# GLOSSARY — one entity, one name

> The canonical name of every entity this product reasons about. The same thing
> is called the same thing in the code, the database, the interface and the
> e-mail. A change that introduces a second name for an existing value is a
> defect.
>
> Paths are relative to the repository root. Every row was read out of the tree
> — a row that names a file that does not exist is a defect in this document.

## The vocabulary of the domain

| Term | Means | Not to be confused with |
|---|---|---|
| **Property** | One flat, house or room the assistant can offer — the listing. It has a city, a price, an area, rooms, amenities, coordinates. A property built from the register (`data/rcn/rcn_catalogue.py`) says what it is in its description: its price is the price that was paid, not an asking price. | A **deed**. A property is what is *offered*; a deed is what was *transacted*. |
| **Catalogue** | The set of properties the deployment knows — the Chroma collection `properties` plus the JSON cache `.app_cache/properties.json`. It can be built from the register. It is a set of listings, keyed by the id of the listing: a listing that is there is not written twice. A **source of record** — the register — replaces the listing the catalogue holds under that id with the one the register publishes, so a deed the starosta corrects reaches the catalogue; every other source leaves the listing as it is. | The **register**. The register is the source of the prices people paid; the catalogue is the set the app answers with, and a listing of the register carries the deed it came from. |
| **Register** (Rejestr Cen Nieruchomości, RCN) | The official Polish register of transaction prices, published weekly by the state mapping office, free of charge since 13 February 2026. | A listing feed. The register carries **prices people paid**, not asking prices. |
| **Deed / PropertyTransaction** | One registered sale in the register: the address, the area, the rooms, the price, the date, the market segment. A deed reaches the catalogue two ways: as a **comparable** of a valuation, and as a **listing** of a data source of the kind *register*. It is known by what it says (`sale_key`), because the register renumbers its rows. | A property. A deed becomes a **comparable**; a comparable becomes a **valuation**. |
| **Comparable** | A deed used as evidence for a valuation — matched on city, district, area, rooms and period. | A neighbour. |
| **Valuation** | What a flat is worth, answered from the register, with its comparables, its sample size, its period and its comparison area. | An asking price. A valuation is never an asking price. |
| **Place / City / District** | Where a thing is: a city with its districts, a district with its figures. | An **address**. The address names a door; the place names a market. |
| **Town** (of the register) | The deeds under one name whose counties lie together (`services/register_towns.py`). Two towns of one name are two towns, and the agent says which by its **county** (*powiat*). | A **Place** with a page: see below. |
| **Priced place** | A city, a town or a county (*powiat*) with a page of prices: at least 100 resales in two years (`services/register_places.py`). The eight cities of `data/places.py` have one with any sale, and they alone have districts. | A **city** of the demo catalogue, which has listings and no deeds. |
| **Neighbourhood index** | A measured score for a district, computed from OpenStreetMap features — never from a hash. | A score the model made up. |
| **Visitor** | An anonymous person, identified by the `visitor_id` cookie (365 days). Their interactions become a lead. | A **user**. A visitor has no account. |
| **User** | A person with an account: JWT bearer, favourites, saved searches, buyer memory. | A visitor. |
| **Lead** | A scored contact — a captured waitlist signup or a tracked interaction — with its scoring breakdown and its funnel column. | An **agent**. |
| **Agent** | A user with the role `agent`: they say so at sign-up, or later with "Start as an agent". They get a **workspace**. Saying so opens nothing of anybody else. | An **agent profile** — the entry in the public directory, with its listings, inquiries and deals. An agent has none until one is made, and only a *verified* one counts in the figures of the office. |
| **Agency** | The agents of an installation who see each other's agent properties, and nothing else of each other. There is one, opened by whoever runs the installation; an extension can allow several. A person joins with a link (an **invitation**) that works once. The interface calls it *Agency*, *Biuro*, *Агентство*. | `AgentProfile.agency_name` — what an agent wrote about themselves in the public directory. It proves nothing. |
| **Member** | A person of the agency, with a role in it: **owner** (lets people in, changes roles, reads the figures), **agent** (works with their own), **viewer** (reads, and changes nothing in a workspace). | The role of the **user** (`user`, `agent`, `admin`), which says whether they have a workspace at all. |
| **Agent property** | A property an agent brought from a sheet or wrote by hand. It is not in the catalogue, the public search or the assistant; its agent searches it, and their colleagues in the **agency** can read it. A **number** (`reference`) is one property of one agent. The interface calls it a *listing*. | An **agent listing** — a line of a public profile that points at a property of the catalogue. |
| **Photo** (of an agent property) | A picture an agent put to their property: a `photo` or a `plan` (a floor plan). The first one is the **cover**. | A **document** of the vault. |
| **Location precision** | How much of the address a client is told: `exact`, `street`, `district` or `city`. | The coordinates of a property of the catalogue. |
| **Hand-over** | An owner of the agency gives the agent properties of one **member** to another. | An **assignment** of a lead. |
| **Record key** | In a file of agent properties: which property a row was when it went out. | The agent's own number, which can change. |
| **Shortlist** | The agent properties an agent picked for one client, behind one link. The client opens the link without an account and says what they **like**; the agent takes the link back when they want. | A **collection** — a user's own folder of favourites, which nobody else opens. |
| **Client** | Somebody an agent works for, on a card only that agent reads. An **enquiry** or a request for a viewing opens the card by itself, found by the e-mail address; the agent adds the others. A client is *open*, *won* or *lost*. | A **lead** — a visitor of the site, found by a cookie and given a score. A **user**: a client needs no account. |
| **Wants** | What a client looks for: limits (offer, cities, types, price, area, rooms, what it must have, districts ruled out) and wishes (districts and extras they would like). The interface calls it *Looks for*. | **Buyer memory** — what the assistant learned about a buyer who has an account. An agent does not read it. |
| **Match** | A listing that keeps every limit of a client. A **near match** misses one limit by at most a tenth (one room for rooms), or does not say whether it keeps one. Wishes decide the order, then the lower price. | A search result: a search has no near ones and gives no reasons. |
| **Next step** | What an agent does next for an open client, and the day. The database refuses an open client without the day. Until the agent decides, a new enquiry has today as its day and no words. | A **viewing**, which has an hour and was asked for by the client. |
| **Today** | The clients an agent has to do something for on this day, each once, with every reason: an enquiry without an answer, a viewing asked for, a viewing on this day, a next step that is due. | The saved-search digest. |
| **Valuation** (of an agent) | What a flat is worth from the twenty registered sales most like it, with all of them listed. It keeps the deeds and not the numbers: those follow from the deeds. | The valuation page of the site and the **CMA**, which compares listings of the catalogue. An appraisal by a certified valuer (*operat szacunkowy*). |
| **Left out** | A deed the agent does not compare with, always with a reason the reader sees. | A deed that is merely less alike and waits to take its place. |
| **Letterhead** | The company, name, contacts and logo at the head of an agent's reports. | The **agent profile** of the public directory. |
| **Deal** | A transaction an agent closed, with its **commission**. | A deed. A deal is commercial; a deed is a register entry. |
| **SavedSearch** | A stored search that keeps running — it watches for new matches and for price drops. | A **FilterPreset** (a stored set of filters, run once). |
| **Collection** | A named folder of favourites, each with a note. | A **collection of documents** (the document vault). |
| **Buyer memory** | The durable facts about a buyer: the budget, the ruled-out areas, the liked listings. | The **preferences** profile (the model's ranking boosts for a session). |
| **Slot** | The named position of a link — `hero_search`, `exit_studio`, `studio_strip`, `footer`, … It travels with the click, so the funnel can say *which* CTA did it. | The **campaign** (`oss`, `studio`, `propvector`) and the **medium** (`landing`, `landing_mobile`, `app`). |
| **Data source** | A registered place properties come from — a file upload, a URL, a portal API, the register. It has a sync history and a health score. A source of the kind *register* names the city it reads and the window it reads: `config {city, since?, limit?}` — the limit is at most 10 000 sales, because the deployment holds the listings it read in memory while the sync runs. | A **bulk job** (one run of one import). |
| **Bulk job** | One import or export run: its kind, its status, its progress, its records processed. | A data source. |

## Where each entity lives

| Entity | SQLAlchemy model · table | Frontend | API |
|---|---|---|---|
| Property | **no table** — `data/schemas.py` `Property`; Chroma collection `properties`; `.app_cache/properties.json`; a register-backed one is built by `data/rcn/rcn_catalogue.py` | `Property` (`apps/web/src/lib/types/`) | `GET /api/v1/properties`, `POST /api/v1/search` |
| PropertyTransaction (deed) | `PropertyTransaction` · `property_transactions` | — (read through the valuation tool) | `POST /api/v1/tools/valuation`, a data source of the kind *register* |
| User | `User` · `users` | `useAuth` context | `POST /api/v1/auth/*` |
| OAuth account | `OAuthAccount` · `oauth_accounts` | `OAuthButtons` | `POST /api/v1/auth/oauth/*` |
| Refresh / reset / verification token | `RefreshToken` · `refresh_tokens`, `PasswordResetToken` · `password_reset_tokens`, `EmailVerificationToken` · `email_verification_tokens` | — | `api/routers/auth_jwt/` (`/api/v1/auth/*`) |
| Visitor | — (the `visitor_id` cookie + `lead_interactions`) | `visitor-tracking.ts` | `POST /api/v1/leads/track` |
| Lead | `Lead` · `leads` | `lead-board.tsx` | `/api/v1/leads` |
| Lead interaction | `LeadInteraction` · `lead_interactions` | — | `POST /api/v1/leads/track` |
| Lead score | `LeadScore` · `lead_scores` | `lead-format.ts` | `/api/v1/leads` |
| Agent | `AgentProfile` · `agent_profiles` | `agent-card.tsx` | `/api/v1/agents` |
| Agency · member · invitation | `Agency` · `agencies`, `AgencyMember` · `agency_members`, `AgencyInvitation` · `agency_invitations` | `agency-view.tsx`, `join-view.tsx` | `/api/v1/agency` |
| Agent property | `AgentProperty` · `agent_properties` | `workspace-view.tsx`, `listing-dialog.tsx` | `/api/v1/me/properties` |
| Photo of an agent property | `AgentPropertyPhoto` · `agent_property_photos` | `listing-photos.tsx`, `photo-gallery.tsx` | `/api/v1/me/properties/{id}/photos` |
| Shortlist · its lines | `Shortlist` · `shortlists`, `ShortlistItem` · `shortlist_items` | `shortlist-view.tsx`, `shared-shortlist.tsx` | `/api/v1/shortlists` |
| Client · note | `Client` · `clients`, `ClientNote` · `client_notes` | `clients-view.tsx`, `client-view.tsx` | `/api/v1/me/clients` |
| Wants · match | `Client.wants` (`services/matching.py`) | `wants-dialog.tsx`, `client-matches.tsx` | `/api/v1/me/clients/{id}/wants`, `/matches` |
| Today | — (`services/today.py`) | `today-view.tsx` | `/api/v1/me/today` |
| Valuation · letterhead | `DeedValuation` · `deed_valuations`, `AgentBrand` · `agent_brands` (`services/deed_valuation.py`, `services/valuation_pdf.py`, `services/deed_backtest.py`) | `valuations-view.tsx`, `valuation-report.tsx`, `brand-dialog.tsx` | `/api/v1/me/valuations`, `/api/v1/me/brand` |
| Agent listing | `AgentListing` · `agent_listings` | `agent-listings-ledger.tsx` | `/api/v1/agents` |
| Agent inquiry | `AgentInquiry` · `agent_inquiries` | `contact-agent-form.tsx` | `/api/v1/agents` |
| Viewing appointment | `ViewingAppointment` · `viewing_appointments` | `schedule-viewing-dialog.tsx` | `/api/v1/agents` |
| Agent assignment · goal | `AgentAssignment` · `agent_assignments`, `AgentGoal` · `agent_goals` | `agent-filters.tsx` | `/api/v1/agents` |
| Deal · commission | `Deal` · `deals`, `Commission` · `commissions` | — | `/api/v1/agents` |
| Saved search | `SavedSearchDB` · `saved_searches` | `save-search-button.tsx` | `/api/v1/saved-searches` |
| Collection | `CollectionDB` · `collections` | `favorites` page | `/api/v1/collections` |
| Favourite | `FavoriteDB` · `favorites` | `heart-button.tsx` | `/api/v1/favorites` |
| Filter preset | `FilterPresetDB` · `filter_presets` | `preset-selector.tsx` | `/api/v1/filter-presets` |
| Document | `DocumentDB` · `documents` | `document-list.tsx` | `/api/v1/documents` |
| Document template | `DocumentTemplateDB` · `document_templates` | — | `/api/v1/documents` |
| Signature request · signed document | `SignatureRequestDB` · `signature_requests`, `SignedDocumentDB` · `signed_documents` | — | `/api/v1/signatures` |
| Buyer memory fact | `BuyerMemoryFact` · `buyer_memory_facts` | `settings/buyer-memory` | `/api/v1/me/buyer-memory` |
| Preference profile | `UserPreferenceProfile` · `user_preference_profiles` | — | `/api/v1/profile` |
| Notification preference | `NotificationPreferenceDB` · `notification_preferences` | `settings/notification` | `/api/v1/settings/notifications` |
| Push subscription | `PushSubscription` · `push_subscriptions` | — | `/api/v1/push` |
| Data source | `DataSourceDB` · `data_sources` | `source-ledger.tsx` | `/api/v1/data-sources` |
| Data source sync history | `DataSourceSyncHistory` · `data_source_sync_history` | `connector-ledger.tsx` | `/api/v1/data-sources/{id}/history` |
| Bulk job | `BulkJob` · `bulk_jobs` | `job-ledger.tsx` | `/api/v1/bulk-jobs` |
| Price snapshot | `PriceSnapshot` · `price_snapshots` | `price-history-chart.tsx` | `/api/v1/properties/{id}/price-history` |
| Market anomaly | `MarketAnomaly` · `market_anomalies` | `anomaly-list.tsx` | `/api/v1/anomalies` |
| Ranking config | `RankingConfig` · `ranking_configs` | — | `/api/v1/ranking` |
| A/B experiment · assignment | `ABExperiment` · `ab_experiments`, `ABExperimentAssignment` · `ab_experiment_assignments` | — | `services/ab_testing_service.py` |
| Search event · interaction · feedback | `SearchEvent` · `search_events`, `SearchResultInteraction` · `search_result_interactions`, `SearchFeedback` · `search_feedback` | `search-feedback` | `POST /api/v1/feedback` |
| User activity event | `UserActivityEvent` · `user_activity_events` | `usage-activity-chart.tsx` | `/api/v1/user-activity` |
| CMA report | `CMAReportDB` · `cma_reports` | `cma-wizard.tsx` | `/api/v1/cma` |
| Task model preference | `TaskModelPreference` · `task_model_preferences` | `task-model` | `/api/v1/model-preferences`, `/api/v1/settings/model-preferences` |
| Audit log entry | `AuditLogEntry` · `audit_log_entries` | — | `GET /api/v1/audit` |

## The names that are not tables

| Name | Where it lives |
|---|---|
| **Provider** | one LLM vendor (`apps/api/models/providers/`) — 17 of them; the deployment picks one per request |
| **Route** | the API prefix under `/api/v1` (`apps/api/api/routers/`) — one module per domain |
| **Document (RAG)** | a LangChain `Document` in the knowledge store — a *different* thing from the document vault above |
| **Capability** | one key of `GET /api/v1/capabilities` — what the running deployment can actually do |
| **Deploy** | the self-hosted server (`deploy-selfhosted.yml`), rolled by a release tag; the public address runs on it |
| **Release** | a `vX.Y.Z` tag — it publishes the images and rolls the server; the tag is cut only after the CI on that commit is green |

## The Polish words

One term has one translation in the interface, the letters and the PDF. The reader is a Polish
estate agent or their client, so the word is the one an agent says.

| Term | Polish | Not |
|---|---|---|
| Agent | agent | pośrednik (the word of the statute; the interface and the letters say *agent*) |
| Agency | biuro | agencja |
| Workspace | panel agenta | miejsce pracy (a place of employment) |
| Listing, agent property | oferta | ogłoszenie, listing |
| Property | nieruchomość; a flat is a mieszkanie | posiadłość |
| Client | klient | |
| Enquiry | zapytanie; the text in it is a wiadomość | |
| Viewing | prezentacja | oglądanie, wizyta |
| Shortlist | lista ofert | zestawienie, selekcja |
| Next step | następny krok | |
| Lead | lead | |
| Deal, commission | transakcja, prowizja | |
| Register of prices | Rejestr Cen Nieruchomości; afterwards *rejestr* | |
| Deed, registered sale | transakcja; the paper is the akt notarialny | sprzedaż (as a noun for one deed) |
| Comparable sale | porównywalna transakcja | |
| Resale, developer sales | rynek wtórny, rynek pierwotny | |
| Middle price | mediana | średnia (it is not the mean) |
| Floor area | powierzchnia | metraż, obszar |
| Price per square metre | cena za m² | |
| Monthly costs | czynsz administracyjny | czynsz (that is the rent) |
| Agency agreement | umowa pośrednictwa | |
| County, voivodeship, town | powiat, województwo, miejscowość | |
| Valuation of an agent, and its report | analiza cen; on paper *Analiza cen transakcyjnych* | wycena, oszacowanie, wartość |
| Its number | orientacyjna cena | szacunkowa wartość |
| Valuation page of the site | wycena | operat |

**Why an agent's report is not a *wycena*.** Whoever states the value of a property (*dokonuje
określenia wartości nieruchomości*) without the licence of a valuer is fined up to PLN 50,000
(art. 198 of the Act on Real Estate Management). An agent may say what was paid nearby and what
follows from it for the price they ask. So the report speaks of prices and never of value, and
says that it is not an *operat szacunkowy*. A lawyer has not confirmed this reading.
