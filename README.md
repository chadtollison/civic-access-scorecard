# Civic Access Scorecard

[![CI](https://github.com/chadtollison/civic-access-scorecard/actions/workflows/ci.yml/badge.svg)](https://github.com/chadtollison/civic-access-scorecard/actions/workflows/ci.yml)

Open, reproducible accessibility scores (WCAG 2.1 AA) for local government
websites, starting with every county and incorporated municipality in
Mississippi. Under the DOJ's ADA Title II rule, state and local governments must
meet WCAG 2.1 AA online; this project measures where they stand.

Companion to [Civic Access](https://github.com/chadtollison), which does the
remediation work.

## Roadmap

| Stage | Output | Status |
|---|---|---|
| 1. Site list | `data/states/<st>/jurisdictions.json` | pipeline done; first MS run pending |
| 2. Scan & score | per-site WCAG results and scores | planned |
| 3. Dashboard | GitHub Pages, filter and compare by metric | planned |
| 4. Findings | public write-up | planned |

## Quick start

```bash
make install              # Python 3.11+, runtime has no third-party dependencies
make build STATE=MS       # Census + Wikidata + overrides -> data/states/ms/
make links STATE=MS       # check every website resolves
make review STATE=MS      # CSV of rows that need a human
make check                # lint, types, tests (what CI runs)
```

## How it works

```
Census sub-county estimates ──┐
  (which governments exist)   │
Wikidata P856 ────────────────┼─► resolve ─► jurisdictions.json ─► link check ─► review
  (candidate websites)        │              (+ .csv copy)          (status per URL)
overrides.csv ────────────────┘
  (human-verified, always wins)
```

Each stage reads and writes the dataset on disk, so stages re-run independently
and every run produces a reviewable git diff. A monthly workflow refreshes the
data and opens a pull request rather than committing directly.

More detail: [architecture](docs/architecture.md) ·
[decision records](docs/adr/) · [data schema](schema/jurisdictions.schema.json) ·
[contributing](CONTRIBUTING.md)

## Data

One row per jurisdiction, keyed by Census GEOID. Key fields:

| field | meaning |
|---|---|
| `id` | Census GEOID (5 digits county, 7 digits place). Stable key across runs |
| `type` | county, city, town, village |
| `county`, `counties` | main county; all counties spanned (largest share first) |
| `population_2024` | Census Vintage 2024 estimate |
| `website`, `website_source` | official site and where it came from |
| `url_status` | `ok`, `parked`, `blocked`, `error`, `tls_error`, `unreachable`, `no_url`, `unchecked` |

`blocked` usually means bot protection in front of a live site, so it's flagged
for a person to check rather than treated as down. `parked` catches lapsed
domains that now serve a for-sale page with HTTP 200.

Found a wrong URL? [Open an issue](../../issues/new?template=wrong-website.yml)
or add a row to `data/states/<st>/overrides.csv` with a source.

## Adding a state

Add a table to [`config/states.toml`](config/states.toml) (postal code, FIPS
code, place types) and run `make build STATE=XX`. No code changes.
