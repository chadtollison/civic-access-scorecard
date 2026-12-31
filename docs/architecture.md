# Architecture

## Goals

1. **Reproducible.** Anyone can regenerate the published data from public
   sources with one command and get the same result.
2. **Reviewable.** Every data change lands as a git diff a human approves.
3. **Honest about uncertainty.** Every URL carries its source and its last check
   result. Nothing unverified is presented as verified.
4. **State-agnostic.** Mississippi is the first state, not a special case.

## Layout

```
src/fairsite_scorecard/
  models.py        Jurisdiction, JurisdictionType, UrlStatus. No I/O.
  config.py        Loads config/states.toml.
  http.py          HttpClient protocol + urllib implementation with retries.
  sources/
    census.py      Which jurisdictions exist, population, county membership.
    wikidata.py    Candidate official websites.
    overrides.py   Human-verified corrections.
  resolve.py       Merge sources into one website per jurisdiction. Pure.
  linkcheck.py     Fetch each site and classify the outcome.
  validate.py      Dataset invariants (CI gate).
  store.py         Deterministic, atomic JSON + CSV writer/reader.
  pipeline.py      Stage orchestration: build, check.
  cli.py           `fairsite-scorecard` entry point.
```

Dependency direction is one-way: `cli → pipeline → {sources, resolve,
linkcheck, store} → models`. Nothing below `pipeline` knows about the
filesystem layout or the command line.

## Key design choices

- **Every network call goes through `HttpClient`.** Tests inject a fake and run
  offline in well under a second; the real client adds retries with backoff for
  429/5xx.
- **Each source module splits `fetch` (network) from `parse` (pure).** Parsers
  are tested against checked-in fixtures, so an upstream format change shows up
  as a clear `CensusFormatError`, not as silently wrong data.
- **Stages communicate through the file on disk**, not in memory. `build` never
  contacts a city website; `check` never contacts Census. A failed check run
  leaves the built list intact, and a rebuild keeps previous check results for
  any URL that did not change.
- **Deterministic output.** Stable sort (counties, then places by name, then
  id), stable keys, atomic writes. A refresh that changes nothing produces an
  empty diff apart from timestamps.
- **The schema is a contract.** `schema/jurisdictions.schema.json` is what the
  scanner and dashboard code against. A test fails if the model and schema
  drift. Breaking changes bump `schema_version`.

## What comes next

Stage 2 (scanning) will consume `jurisdictions.json`, scan only rows with
`url_status == ok`, and write results keyed by the same `id`, so the dashboard
can join list and scores without fuzzy matching.
