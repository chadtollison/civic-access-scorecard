# 2. Standard library only at runtime

Status: accepted · 2026-12

## Context
The pipeline downloads a CSV, runs one SPARQL query, and makes a few hundred
HTTP GETs. Contributors may be civic-tech volunteers on locked-down machines.

## Decision
No third-party runtime dependencies. Dev tools (pytest, ruff, mypy) are
optional extras.

## Consequences
- `pip install -e .` works anywhere with Python 3.11+, with no supply-chain
  surface for the data pipeline.
- We write a small HTTP wrapper instead of using `requests`/`httpx`. It is
  behind a protocol, so swapping in `httpx` later is a one-file change.
- Stage 2 (accessibility scanning) will need a real browser engine. That stage
  gets its own dependencies and does not change this decision for stage 1.
