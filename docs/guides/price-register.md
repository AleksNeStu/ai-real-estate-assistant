# Loading the price register

Valuations stand on the *Rejestr Cen Nieruchomości*, the public register of prices from
Polish notarial deeds. The state office publishes it as one file per voivodeship. An
installation holds the voivodeships it has loaded and answers for those.

```bash
cd apps/api
python -m data.rcn.rcn_ingest                          # the whole country
python -m data.rcn.rcn_ingest --teryt 12 --teryt 24    # two voivodeships
```

With Docker Compose: `docker compose exec backend python -m data.rcn.rcn_ingest --teryt 12`.

| Code | Voivodeship | Code | Voivodeship |
|---|---|---|---|
| 02 | dolnośląskie | 18 | podkarpackie |
| 04 | kujawsko-pomorskie | 20 | podlaskie |
| 06 | lubelskie | 22 | pomorskie |
| 08 | lubuskie | 24 | śląskie |
| 10 | łódzkie | 26 | świętokrzyskie |
| 12 | małopolskie | 28 | warmińsko-mazurskie |
| 14 | mazowieckie | 30 | wielkopolskie |
| 16 | opolskie | 32 | zachodniopomorskie |

## What it takes

Measured on 24 December 2026, six years of deeds, SQLite:

| | One voivodeship | The whole country |
|---|---|---|
| Download | 4 to 62 MB | 372 MB |
| Stored sales | 13,000 to 224,000 | 1.36 million |
| Database | up to 0.2 GB | 1.1 GB |
| Memory while loading | up to 1.3 GB | the same, one at a time |
| Time on a workstation, without the download | up to 2 minutes | 11 minutes |

The files stay in `cache/rcn`, and one that has not changed is not fetched again.

## Keeping it fresh

The files are published anew every week. Run the same command from cron: each county
becomes what its file says, so new deeds come in and corrected ones are replaced. A deed is
stored once, however often its county is published.

- One voivodeship that cannot be fetched stops no other. The command then ends with an
  error, and what was stored of it stays.
- A county that suddenly publishes less than half of its sales is not believed: what is
  stored stays, and the command says which county it is. When it is right,
  `--force` accepts it.
- `--years 3` keeps three years. Older deeds are taken out.

Versions up to 5.17 stored a deed again whenever its county was published again. The next
refresh takes the copies out by itself. It rewrites every county, so give it the memory above
and a few minutes for each big voivodeship. The application answers meanwhile; what it wants
to write waits until the county is done.

## The pages it makes

`/valuation` links a page of prices for every town and county with at least 100 resales in the
last two years, and the sitemap names them. A county that sells nearly all of its flats in one
town has no page beside that town. The whole country makes 238 pages of cities and towns and 129
of counties; one voivodeship makes its own part of them. A page goes when the sales do. The
first load shows at once; what a later one changes can take up to six hours, or a restart of
the API.

## What the register does not say

- **141 of 380 counties publish their sales without the town.** A flat there cannot be
  valued, and the report says so with the list of them. `GET /api/v1/valuations/coverage`
  gives the state of every county, and `python -m data.rcn.counties` reads the downloaded
  files again and renews the list. A county that is one city, such as Rzeszów, is not among
  them: its code names the city.
- **Some counties publish no positions**, so the sales of a whole city are compared, without
  distances.
- **Some stop publishing for months.** The report names the days its sales are from.

## How good the estimates are

`python -m services.deed_backtest` values real sales of the last nine months as if they had
not happened yet and writes [`data/rcn/accuracy.json`](../../apps/api/data/rcn/accuracy.json),
county by county. Every report quotes the line of its own county. The file in this repository
was measured on the whole country: 25,297 sales in 167 counties, half of the estimates within
15.8% of the price that was paid. Restart the API after measuring your own.
