# Design System

The artifact of this repository: **[`index.html`](index.html)** — a static page
that shows the design system as the code implements it.

- **Palette** — every token of `apps/web/src/app/globals.css`, in both themes.
- **Type scale** — micro to display, with the real sizes, line heights and tracking.
- **Measures** — `page` (1248), `app` (1100), `read` (760), and the radius scale.
- **Components** — the 23 primitives of `apps/web/src/components/ui`,
  server-rendered from the real source.

Open the file in a browser; it needs no server and no build.

## Where it comes from

The page carries the CSS compiled by Tailwind from the product's own
`globals.css`, and its previews are server-rendered from the real component
files. A token or a class that changes in the code changes in the artifact on
the next build — nothing in the page is written by hand.

## How to rebuild it

```bash
node scripts/design/build_design_system.js
```

## How to check it for drift

```bash
node scripts/design/check_design_system.js
```

The checker reads the built page back, compares its tokens with the ones in
`globals.css`, and compares the Do/Don't below with the one in `DESIGN.md`.

## Do and don't

| Do | Don't |
|---|---|
| One teal action per screen | Two teal buttons side by side |
| Numbers, prices, routes in mono | Mono labels, caps eyebrows |
| Ledger rows for lists | A grid of identical cards for a list |
| `max-w-page` / `app` / `read` for the width | `max-w-[1100px]` written in a page |
| `text-label`, `text-app` | `text-[13px]`, `text-[14px]` |
| Tokens and utilities | Hex literals, the raw Tailwind palette (`bg-gray-500`) |
| The ink of a series for its text | The series colour as text |
| A serifless, weight-driven hierarchy | Cinzel or any decorative face |

## The pairs that pass AA

WCAG 2.2 AA is 4.5:1 for body text and 3:1 for large text and UI. Measured on
the token values, in both themes:

| Theme | Pair | Ratio | Body text (4.5:1) | Large text (3:1) |
|---|---|---|---|---|
| light | `--foreground on --background` | 19.90:1 | pass | pass |
| dark | `--foreground on --background` | 19.05:1 | pass | pass |
| light | `--foreground on --card` | 19.90:1 | pass | pass |
| dark | `--foreground on --card` | 19.05:1 | pass | pass |
| light | `--foreground on --muted` | 18.11:1 | pass | pass |
| dark | `--foreground on --muted` | 14.25:1 | pass | pass |
| light | `--muted-foreground on --background` | 5.07:1 | pass | pass |
| dark | `--muted-foreground on --background` | 7.77:1 | pass | pass |
| light | `--muted-foreground on --muted` | 4.61:1 | pass | pass |
| dark | `--muted-foreground on --muted` | 5.81:1 | pass | pass |
| light | `--primary-foreground on --primary` | 16.96:1 | pass | pass |
| dark | `--primary-foreground on --primary` | 16.96:1 | pass | pass |
| light | `--action-foreground on --action` | 5.47:1 | pass | pass |
| dark | `--action-foreground on --action` | 7.78:1 | pass | pass |
| light | `--destructive-foreground on --destructive` | 5.86:1 | pass | pass |
| dark | `--destructive-foreground on --destructive` | 7.24:1 | pass | pass |
| light | `--success-foreground on --success` | 5.41:1 | pass | pass |
| dark | `--success-foreground on --success` | 10.72:1 | pass | pass |
| light | `--warning-foreground on --warning` | 5.04:1 | pass | pass |
| dark | `--warning-foreground on --warning` | 11.78:1 | pass | pass |
| light | `--info-foreground on --info` | 5.20:1 | pass | pass |
| dark | `--info-foreground on --info` | 7.76:1 | pass | pass |
| light | `--caution-foreground on --caution` | 5.43:1 | pass | pass |
| dark | `--caution-foreground on --caution` | 8.23:1 | pass | pass |
| light | `--critical-foreground on --critical` | 8.43:1 | pass | pass |
| dark | `--critical-foreground on --critical` | 6.02:1 | pass | pass |
| light | `--chart-7-foreground on --chart-7` | 6.27:1 | pass | pass |
| dark | `--chart-7-foreground on --chart-7` | 14.09:1 | pass | pass |
| light | `--chart-1-ink on --background` | 5.48:1 | pass | pass |
| dark | `--chart-1-ink on --background` | 7.76:1 | pass | pass |
| light | `--chart-2-ink on --background` | 5.57:1 | pass | pass |
| dark | `--chart-2-ink on --background` | 10.72:1 | pass | pass |
| light | `--chart-3-ink on --background` | 5.34:1 | pass | pass |
| dark | `--chart-3-ink on --background` | 10.47:1 | pass | pass |
| light | `--chart-4-ink on --background` | 5.55:1 | pass | pass |
| dark | `--chart-4-ink on --background` | 6.73:1 | pass | pass |
| light | `--chart-5-ink on --background` | 5.36:1 | pass | pass |
| dark | `--chart-5-ink on --background` | 11.58:1 | pass | pass |
| light | `--chart-6-ink on --background` | 5.40:1 | pass | pass |
| dark | `--chart-6-ink on --background` | 7.48:1 | pass | pass |
| light | `--chart-7-ink on --background` | 5.24:1 | pass | pass |
| dark | `--chart-7-ink on --background` | 14.09:1 | pass | pass |
| light | `--chart-8-ink on --background` | 5.52:1 | pass | pass |
| dark | `--chart-8-ink on --background` | 6.63:1 | pass | pass |
| light | `--ring on --background` | 5.47:1 | pass | pass |
| dark | `--ring on --background` | 10.64:1 | pass | pass |
