# Contributing

## Setup
```bash
python3 -m venv .venv && . .venv/bin/activate
make install
pre-commit install   # optional
make check
```

## Fixing a website
Add or edit a row in `data/states/<st>/overrides.csv`:

```csv
id,name,website,source,notes
2874840,Tupelo,https://www.tupeloms.gov,MS Municipal League directory 2026,
2804780,Beauregard,none,Called town clerk 2026-12-18,No website
```

`id` is the GEOID from `jurisdictions.csv`. `source` is required in review:
say how you know. Then `make build links validate`.

## Code changes
- Network access only through `HttpClient`; tests must run offline.
- New source? Add `sources/<name>.py` with a pure `parse` and a `fetch`, plus
  a fixture and tests.
- Changing the output shape? Update `schema/`, bump `SCHEMA_VERSION`, and note
  it in `CHANGELOG.md`.
- Significant design decision? Add an ADR in `docs/adr/`.
