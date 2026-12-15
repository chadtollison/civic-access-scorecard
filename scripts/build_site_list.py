#!/usr/bin/env python3
"""Build the list of local governments (counties + incorporated places) for a
state, with population and official website URL, then check each URL.

Sources:
  * U.S. Census Bureau Vintage 2024 subcounty population estimates
    (counties, incorporated places, and the county parts of each place).
  * Wikidata "official website" (P856), matched on FIPS codes.
  * data/states/<st>/overrides.csv: hand-checked corrections, which always win.

Usage:
  python3 scripts/build_site_list.py --state MS            # build + check URLs
  python3 scripts/build_site_list.py --state MS --no-check # skip URL checks

Standard library only.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import io
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STATES = {
    # postal: (FIPS, name)  -- add a line to support another state
    "MS": ("28", "Mississippi"),
}

CENSUS_URL = (
    "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/"
    "cities/totals/sub-est2024_{fips}.csv"
)
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
USER_AGENT = "civic-access-scorecard/0.1 (public accessibility research)"

PLACE_SUFFIXES = ("city", "town", "village")

FIELDS = [
    "id", "state", "name", "type", "county", "counties", "population_2024",
    "website", "website_source", "url_status", "http_status", "final_url",
    "checked_at", "notes",
]


def fetch(url: str, timeout: int = 60, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ---------------------------------------------------------------- Census
def load_census(fips: str) -> list[dict]:
    raw = fetch(CENSUS_URL.format(fips=fips)).decode("latin-1")
    rows = list(csv.DictReader(io.StringIO(raw)))

    counties = {}  # county fips -> name
    out = []
    for r in rows:
        if r["SUMLEV"] == "050":
            name = r["NAME"]
            counties[r["COUNTY"]] = name.removesuffix(" County")
            out.append({
                "id": f"{fips}{r['COUNTY']}",
                "name": name,
                "type": "county",
                "county": name.removesuffix(" County"),
                "counties": name.removesuffix(" County"),
                "population_2024": int(r["POPESTIMATE2024"]),
            })

    # county parts of each incorporated place (SUMLEV 157)
    parts: dict[str, list[tuple[int, str]]] = {}
    for r in rows:
        if r["SUMLEV"] == "157" and r["PLACE"] != "99990":
            parts.setdefault(r["PLACE"], []).append(
                (int(r["POPESTIMATE2024"]), counties.get(r["COUNTY"], r["COUNTY"]))
            )

    for r in rows:
        # 162 = incorporated place; skip fictitious/inactive/statistical
        if r["SUMLEV"] != "162" or r["FUNCSTAT"] in ("F", "I", "N", "S"):
            continue
        name = r["NAME"]
        ptype = next((s for s in PLACE_SUFFIXES if name.endswith(" " + s)), "")
        if not ptype:
            # e.g. consolidated or unusual names; keep but flag
            ptype = "place"
        short = name[: -len(ptype) - 1] if ptype != "place" else name
        cparts = sorted(parts.get(r["PLACE"], []), reverse=True)
        out.append({
            "id": f"{fips}{r['PLACE']}",
            "name": short,
            "type": ptype,
            "county": cparts[0][1] if cparts else "",
            "counties": "; ".join(c for _, c in cparts),
            "population_2024": int(r["POPESTIMATE2024"]),
        })
    return out


# ---------------------------------------------------------------- Wikidata
SPARQL = """
SELECT ?item ?fips ?site WHERE {
  { ?item wdt:P774 ?fips . FILTER(STRSTARTS(?fips, "%(st)s") && STRLEN(?fips) = 7) }
  UNION
  { ?item wdt:P882 ?fips . FILTER(STRSTARTS(?fips, "%(st)s") && STRLEN(?fips) = 5) }
  ?item p:P856 ?st_site .
  ?st_site ps:P856 ?site .
  FILTER NOT EXISTS { ?st_site wikibase:rank wikibase:DeprecatedRank }
}
"""


def load_wikidata_sites(fips: str) -> dict[str, list[str]]:
    q = SPARQL % {"st": fips}
    url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"})
    data = json.loads(fetch(url, timeout=120, headers={"Accept": "application/sparql-results+json"}))
    sites: dict[str, list[str]] = {}
    for b in data["results"]["bindings"]:
        sites.setdefault(b["fips"]["value"], []).append(b["site"]["value"])
    return sites


# ---------------------------------------------------------------- overrides
def load_overrides(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r.get("id")}


# ---------------------------------------------------------------- URL check
_ctx = ssl.create_default_context()


class _NoRedirectLimit(urllib.request.HTTPRedirectHandler):
    max_redirections = 10


_opener = urllib.request.build_opener(
    _NoRedirectLimit, urllib.request.HTTPSHandler(context=_ctx)
)

PARKED = re.compile(
    r"domain (is )?for sale|buy this domain|parked free|godaddy\.com/park|"
    r"this domain has expired|sedoparking|hugedomains",
    re.I,
)


def check_url(url: str) -> dict:
    res = {"http_status": "", "final_url": "", "url_status": "", "error": ""}
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; civic-access-scorecard/0.1)",
            "Accept": "text/html,*/*",
        })
        with _opener.open(req, timeout=25) as r:
            body = r.read(200_000).decode("utf-8", "replace")
            res["http_status"] = str(r.status)
            res["final_url"] = r.geturl()
            res["url_status"] = "parked" if PARKED.search(body) else "ok"
    except urllib.error.HTTPError as e:
        res["http_status"] = str(e.code)
        res["final_url"] = e.geturl() or ""
        # 401/403 often = bot blocking on a live site; flag for a human look
        res["url_status"] = "blocked" if e.code in (401, 403, 429) else "error"
    except ssl.SSLError as e:
        res["url_status"] = "tls_error"
        res["error"] = str(e)[:120]
    except Exception as e:  # DNS failure, timeout, refused...
        res["url_status"] = "unreachable"
        res["error"] = f"{type(e).__name__}: {e}"[:120]
    return res


# ---------------------------------------------------------------- main
def normalize(url: str) -> str:
    url = url.strip()
    if url and not re.match(r"https?://", url):
        url = "http://" + url
    return url


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="MS")
    ap.add_argument("--no-check", action="store_true")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    st = args.state.upper()
    fips, _ = STATES[st]
    outdir = ROOT / "data" / "states" / st.lower()
    outdir.mkdir(parents=True, exist_ok=True)

    print(f"Census: loading {st}...", file=sys.stderr)
    rows = load_census(fips)
    print(f"  {sum(r['type']=='county' for r in rows)} counties, "
          f"{sum(r['type']!='county' for r in rows)} places", file=sys.stderr)

    print("Wikidata: loading official websites...", file=sys.stderr)
    try:
        wd = load_wikidata_sites(fips)
    except Exception as e:
        print(f"  Wikidata failed ({e}); continuing without it", file=sys.stderr)
        wd = {}
    overrides = load_overrides(outdir / "overrides.csv")

    for r in rows:
        r["state"] = st
        r["website"], r["website_source"], r["notes"] = "", "", ""
        cands = wd.get(r["id"], [])
        if cands:
            # prefer https and .gov / .ms.us style domains
            cands.sort(key=lambda u: (".gov" not in u and ".ms.us" not in u, not u.startswith("https")))
            r["website"], r["website_source"] = normalize(cands[0]), "wikidata"
            if len(cands) > 1:
                r["notes"] = "other candidates: " + " ".join(cands[1:])
        o = overrides.get(r["id"])
        if o:
            ow = (o.get("website") or "").strip()
            if ow.lower() == "none":
                r["website"], r["website_source"] = "", "manual: no site found"
            elif ow:
                r["website"] = normalize(ow)
                r["website_source"] = (o.get("source") or "").strip() or "manual"
            if o.get("notes"):
                r["notes"] = o["notes"]

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    todo = [r for r in rows if r["website"]]
    for r in rows:
        r.update(url_status="no_url" if not r["website"] else "unchecked",
                 http_status="", final_url="", checked_at="")
    if not args.no_check and todo:
        print(f"Checking {len(todo)} URLs...", file=sys.stderr)
        with cf.ThreadPoolExecutor(args.workers) as ex:
            for r, res in zip(todo, ex.map(lambda r: check_url(r["website"]), todo)):
                r.update(url_status=res["url_status"], http_status=res["http_status"],
                         final_url=res["final_url"], checked_at=now)
                if res["error"]:
                    r["notes"] = (r["notes"] + "; " if r["notes"] else "") + res["error"]

    rows.sort(key=lambda r: (r["type"] != "county", r["name"]))
    with (outdir / "jurisdictions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    (outdir / "jurisdictions.json").write_text(
        json.dumps({"state": st, "generated_at": now,
                    "sources": ["U.S. Census Bureau Vintage 2024 subcounty estimates",
                                "Wikidata P856 (official website)", "manual overrides"],
                    "jurisdictions": [{k: r.get(k, "") for k in FIELDS} for r in rows]},
                   indent=1), encoding="utf-8")

    from collections import Counter
    print(Counter(r["url_status"] for r in rows), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
