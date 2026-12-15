# Civic Access Scorecard

Accessibility scores (WCAG 2.1 AA) for local government websites, starting with
every county and incorporated city, town and village in Mississippi. Built to
show where public sites stand ahead of the ADA Title II web accessibility
deadline, and as a companion to the Civic Access remediation project.

## Status

1. **Site list** (in progress): `data/states/ms/jurisdictions.csv` / `.json`
2. Scan and score
3. Dashboard on GitHub Pages
4. Findings write-up

## The site list

`scripts/build_site_list.py --state MS` builds one row per local government:

| column | meaning |
|---|---|
| `id` | Census FIPS code (5 digits for counties, 7 for places) |
| `name`, `type` | e.g. `Tupelo`, `city`; types are county, city, town, village |
| `county` / `counties` | main county, and every county the place spans |
| `population_2024` | Census Vintage 2024 estimate |
| `website`, `website_source` | official site and where it came from (wikidata, manual, ...) |
| `url_status` | `ok`, `parked`, `blocked` (bot-blocked, check by hand), `error`, `tls_error`, `unreachable`, `no_url` |
| `http_status`, `final_url`, `checked_at` | result of the last check |
| `notes` | other candidate URLs, errors, manual notes |

Sources: U.S. Census Bureau subcounty population estimates for the list of
jurisdictions, Wikidata "official website" for URLs, and hand-checked fixes in
`data/states/ms/overrides.csv`, which always win. In overrides, put `none` in
`website` for a place confirmed to have no site.

Adding a state: add its postal code and FIPS code to `STATES` in the script.

Needs Python 3.10+ and open internet access. No dependencies.
