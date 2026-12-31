"""U.S. Census Bureau subcounty population estimates: the source of truth for
*which* jurisdictions exist (see docs/adr/0001).

File layout: https://www2.census.gov/programs-surveys/popest/technical-documentation/file-layouts/2020-2024/SUB-EST2024.pdf
Summary levels used:
  050  county
  162  incorporated place (whole)
  157  county part of an incorporated place
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict

from fairsite_scorecard.config import StateConfig
from fairsite_scorecard.http import HttpClient
from fairsite_scorecard.models import Jurisdiction, JurisdictionType

URL_TEMPLATE = (
    "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/"
    "cities/totals/sub-est2024_{fips}.csv"
)
POP_COLUMN = "POPESTIMATE2024"
# Functional status codes for places that are not active governments.
# F fictitious, I inactive, N nonfunctioning, S statistical.
INACTIVE_FUNCSTAT = frozenset({"F", "I", "N", "S"})
BALANCE_OF_COUNTY = "99990"


class CensusFormatError(ValueError):
    pass


def fetch(state: StateConfig, http: HttpClient) -> str:
    resp = http.get(URL_TEMPLATE.format(fips=state.fips), timeout=60)
    if resp.status != 200:
        raise CensusFormatError(f"Census download failed: HTTP {resp.status}")
    # Census publishes these files in Latin-1 (accented place names).
    return resp.body.decode("latin-1")


def parse(text: str, state: StateConfig) -> list[Jurisdiction]:
    rows = list(csv.DictReader(io.StringIO(text)))
    required = {"SUMLEV", "STATE", "COUNTY", "PLACE", "FUNCSTAT", "NAME", POP_COLUMN}
    if not rows or not required <= rows[0].keys():
        missing = sorted(required - set(rows[0] if rows else {}))
        raise CensusFormatError(f"missing columns: {missing}")
    rows = [r for r in rows if r["STATE"] == state.fips]

    county_names: dict[str, str] = {}
    out: list[Jurisdiction] = []
    for r in rows:
        if r["SUMLEV"] != "050":
            continue
        short = r["NAME"].removesuffix(" County")
        county_names[r["COUNTY"]] = short
        out.append(
            Jurisdiction(
                id=state.fips + r["COUNTY"],
                state=state.code,
                name=r["NAME"],
                type=JurisdictionType.COUNTY,
                county=short,
                counties=[short],
                population_2024=int(r[POP_COLUMN]),
            )
        )

    parts: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for r in rows:
        if r["SUMLEV"] == "157" and r["PLACE"] != BALANCE_OF_COUNTY:
            county = county_names.get(r["COUNTY"], r["COUNTY"])
            parts[r["PLACE"]].append((int(r[POP_COLUMN]), county))

    for r in rows:
        if r["SUMLEV"] != "162" or r["FUNCSTAT"] in INACTIVE_FUNCSTAT:
            continue
        name, ptype = split_place_name(r["NAME"], state.place_types)
        # Largest county share first; ties broken by name so output is deterministic.
        cparts = sorted(parts.get(r["PLACE"], []), key=lambda p: (-p[0], p[1]))
        counties = [c for _, c in cparts]
        out.append(
            Jurisdiction(
                id=state.fips + r["PLACE"],
                state=state.code,
                name=name,
                type=ptype,
                county=counties[0] if counties else "",
                counties=counties,
                population_2024=int(r[POP_COLUMN]),
            )
        )
    return out


def split_place_name(full: str, place_types: tuple[str, ...]) -> tuple[str, JurisdictionType]:
    """'Bay St. Louis city' -> ('Bay St. Louis', CITY). Unknown suffix -> OTHER, name kept whole."""
    for suffix in place_types:
        if full.endswith(" " + suffix):
            try:
                return full[: -len(suffix) - 1], JurisdictionType(suffix)
            except ValueError:
                return full[: -len(suffix) - 1], JurisdictionType.OTHER
    return full, JurisdictionType.OTHER
