# 3. Automated URLs are candidates; human-verified overrides are authority

Status: accepted · 2026-12

## Context
No single authoritative, machine-readable directory of Mississippi city and
county websites exists. Wikidata has many, but quality varies: stale domains,
tourism sites listed as the official site, deep links.

## Decision
- Wikidata supplies candidate URLs, ranked: government TLD, then https, then
  shortest.
- Every URL is link-checked and its outcome recorded (`url_status`).
- `overrides.csv` holds human-verified corrections with a citation in `source`
  and always wins. `none` records a confirmed absence of a website.

## Consequences
- Publishing a score against the wrong site would be unfair to that
  government, so every row is traceable to a source and a check result.
- The review queue (`fairsite-scorecard review`) is the human workload, and it
  shrinks permanently as overrides accumulate.
