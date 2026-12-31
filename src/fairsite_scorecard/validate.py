"""Invariants the published dataset must satisfy. Run in CI on every change to data/."""

from __future__ import annotations

import re
from collections import Counter

from fairsite_scorecard.config import StateConfig
from fairsite_scorecard.models import Jurisdiction, JurisdictionType

_URL = re.compile(r"^https?://[a-z0-9.-]+\.[a-z]{2,}(/\S*)?$")


def check(state: StateConfig, rows: list[Jurisdiction]) -> list[str]:
    """Return a list of problems; empty means valid."""
    errors: list[str] = []
    ids = Counter(r.id for r in rows)
    errors += [f"duplicate id {i}" for i, n in ids.items() if n > 1]

    for r in rows:
        where = f"{r.id} {r.name}"
        if r.state != state.code:
            errors.append(f"{where}: state {r.state} != {state.code}")
        if not r.id.startswith(state.fips):
            errors.append(f"{where}: id does not start with state FIPS {state.fips}")
        expected_len = 5 if r.type is JurisdictionType.COUNTY else 7
        if len(r.id) != expected_len or not r.id.isdigit():
            errors.append(f"{where}: id must be {expected_len} digits")
        if r.population_2024 is not None and r.population_2024 < 0:
            errors.append(f"{where}: negative population")
        if r.type is not JurisdictionType.COUNTY and not r.counties:
            errors.append(f"{where}: place has no county")
        if r.website and not _URL.match(r.website):
            errors.append(f"{where}: malformed website {r.website!r}")
        if r.website and not r.website_source:
            errors.append(f"{where}: website has no source")
    return errors
