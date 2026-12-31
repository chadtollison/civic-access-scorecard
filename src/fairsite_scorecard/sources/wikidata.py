"""Wikidata 'official website' (P856), joined to Census records on FIPS/GEOID.

Wikidata is a *candidate* source, not an authority (see docs/adr/0003): every URL
it supplies is link-checked, and hand-verified overrides always win.
"""

from __future__ import annotations

import json
import urllib.parse
from collections import defaultdict
from typing import Any

from fairsite_scorecard.config import StateConfig
from fairsite_scorecard.http import HttpClient

ENDPOINT = "https://query.wikidata.org/sparql"

# P882 = FIPS 6-4 county code (5 digits), P774 = FIPS 55-3 / GNIS place code (7 digits).
QUERY_TEMPLATE = """
SELECT ?item ?fips ?site WHERE {{
  {{ ?item wdt:P882 ?fips . FILTER(STRSTARTS(?fips, "{fips}") && STRLEN(?fips) = 5) }}
  UNION
  {{ ?item wdt:P774 ?fips . FILTER(STRSTARTS(?fips, "{fips}") && STRLEN(?fips) = 7) }}
  ?item p:P856 ?stmt .
  ?stmt ps:P856 ?site .
  FILTER NOT EXISTS {{ ?stmt wikibase:rank wikibase:DeprecatedRank }}
}}
"""


def build_query(state: StateConfig) -> str:
    return QUERY_TEMPLATE.format(fips=state.fips)


def fetch(state: StateConfig, http: HttpClient) -> dict[str, Any]:
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": build_query(state), "format": "json"})
    resp = http.get(url, timeout=120, headers={"Accept": "application/sparql-results+json"})
    if resp.status != 200:
        raise RuntimeError(f"Wikidata query failed: HTTP {resp.status}")
    result: dict[str, Any] = json.loads(resp.body)
    return result


def parse(payload: dict[str, Any]) -> dict[str, list[str]]:
    """SPARQL JSON -> {geoid: [url, ...]}, de-duplicated, order preserved."""
    sites: dict[str, list[str]] = defaultdict(list)
    for b in payload.get("results", {}).get("bindings", []):
        geoid, url = b["fips"]["value"], b["site"]["value"].strip()
        if url and url not in sites[geoid]:
            sites[geoid].append(url)
    return dict(sites)
