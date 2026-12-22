# SEO Indexing Setup — Google Search Console, Bing and IndexNow

**Target:** `https://demo.propvectorai.com/`
**Scope:** Public procedure only. No tokens, API keys, or credentials anywhere in this guide.
**Evidence storage:** `docs/community/private-evidence/` (gitignored — never commit screenshots or exports).

> **The demo is indexed.** Pages answer `200` with no `X-Robots-Tag`, and the
> product's own `robots.txt` allows crawling and names the AI crawlers it
> invites. The switch that takes a deployment out of the index is in §5.
>
> **One address.** `demo.propvectorai.com` is the only host of the demo: the
> canonical URLs, the `hreflang` cluster, `og:url`, the sitemap, `robots.txt`,
> `llms.txt` and `security.txt` all name it. The value comes from the
> repository variable `SITE_URL` (`NEXT_PUBLIC_SITE_URL` at build time). The
> demo's earlier address is retired: it no longer resolves and belongs to other
> products, so nothing here submits, monitors or redirects it.

---

## 1. Google Search Console

The verified **domain property `sc-domain:propvectorai.com`** covers every
subdomain, so it covers the demo. No extra URL-prefix property is needed.

To add a property from scratch (a fork, a customer):

1. Open [Google Search Console](https://search.google.com/search-console) and click **Add property**.
2. Select **Domain** and enter your domain.
3. Add the TXT record Google shows (`google-site-verification=<token>`) at your DNS provider.
4. Keep the record: removing it un-verifies the property.

### Submit the sitemap

In **Sitemaps**, enter the full URL (a domain property does not guess the host):

```
https://demo.propvectorai.com/sitemap.xml
```

The sitemap names each path once, in English, and carries the other locales as
`hreflang` alternates. Locales that are not `<loc>` entries are still found
through those alternates.

### What to read weekly

| Section | What to look for |
|---|---|
| **Pages** | "Soft 404", "Duplicate without user-selected canonical" and "Not found (404)" are defects. "Alternate page with proper canonical tag" is the locales working as designed. |
| **Core Web Vitals** | LCP, INP, CLS. |
| **URL Inspection** | "URL is unknown to Google" on a new page is a state, not an error. "Blocked by robots.txt" and "noindex" are errors. |

A service account can submit a sitemap with
`PUT webmasters/v3/sites/{siteUrl}/sitemaps/{sitemapUrl}`. The site URL is part
of the path; a POST to the collection answers 404. Adding a user to a property
is a console action: the API has no `users` resource.

---

## 2. Bing Webmaster Tools

`https://demo.propvectorai.com/` is added and verified, and its sitemap is
submitted. For a fork: **Add site** → verify by DNS → **Sitemaps** → paste the
full sitemap URL. Bing re-fetches a sitemap within 24–48 hours; use **URL
Inspection** for a page that cannot wait.

---

## 3. IndexNow

The key file is served from `apps/web/public/<key>.txt`. After a successful
roll, the self-hosted deploy workflow reads the live sitemap and submits its
URLs to `api.indexnow.org`. The key is public by design: it proves control of
the host and grants nothing else. A failed submission is a warning in the run
and never fails the deploy.

---

## 4. Availability

The demo runs on one shared host. Occasional `503` answers during a deploy are
possible, and search engines read frequent ones as a quality signal. Point an
uptime monitor at `https://demo.propvectorai.com/`.

---

## 5. The indexing switch

| Knob | Where | Indexed | Not indexed |
|---|---|---|---|
| `SEARCH_INDEXING` | the deployment's runtime environment | unset | `false` — `apps/web/src/lib/indexing.ts` adds `X-Robots-Tag: noindex, nofollow` to every page |
| `robots.txt` | the image (`apps/web/public/robots.txt`) | the product's own file | an override mounted over it |

Both are runtime settings: no rebuild. Recreate the frontend container on the
tag that is already running after changing either. To read the state:

```bash
curl -sI https://demo.propvectorai.com/en | grep -i x-robots-tag   # any output => not indexed
curl -s  https://demo.propvectorai.com/robots.txt | head -3        # "Disallow: /" => not indexed
curl -s  https://demo.propvectorai.com/sitemap.xml | grep -c "<loc>"
```

Indexing a deployment is the operator's decision.
