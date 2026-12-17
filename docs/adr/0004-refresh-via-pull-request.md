# 4. Scheduled refreshes open a pull request, never commit to main

Status: accepted · 2026-12

## Decision
The monthly workflow rebuilds and re-checks, then opens a PR with the diff and a
summary. A person merges it.

## Consequences
A transient outage (a city site down for a day, Wikidata vandalism) can't
silently change published rankings.
