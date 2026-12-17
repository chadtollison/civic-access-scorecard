# 1. Census is the source of truth for which jurisdictions exist

Status: accepted · 2026-12

## Context
We need a complete list of every county and incorporated municipality. Options
were the state municipal league directory, the Secretary of State's Blue Book,
Wikipedia, or Census data.

## Decision
Use the Census Bureau's subcounty population estimates (Vintage 2024). The
GEOID becomes our primary key.

## Consequences
- Complete and machine-readable for every state in the same format, so adding a
  state is a config change.
- Gives population and multi-county membership for free.
- GEOIDs are stable, so later stages (scans, dashboard) join on `id` instead of
  fuzzy-matching names.
- Census does not publish websites, so URLs need a separate source (ADR 3).
- A newly incorporated or dissolved town lags until the next vintage. Overrides
  can note this; we accept the lag.
