"""Stages of the site-list pipeline. Each stage reads and writes the dataset on
disk, so stages can be re-run independently and every run leaves a reviewable diff.

    build  : Census + Wikidata + overrides -> jurisdictions.json   (no site traffic)
    check  : link-check every website, update statuses in place
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import UTC, datetime

from fairsite_scorecard import linkcheck, resolve, store
from fairsite_scorecard.config import StateConfig
from fairsite_scorecard.http import HttpClient
from fairsite_scorecard.models import Jurisdiction
from fairsite_scorecard.sources import census, overrides, wikidata

log = logging.getLogger(__name__)
OVERRIDES_NAME = "overrides.csv"


def build(state: StateConfig, http: HttpClient, *, use_wikidata: bool = True) -> list[Jurisdiction]:
    log.info("census: downloading %s", state.code)
    rows = census.parse(census.fetch(state, http), state)
    log.info("census: %d jurisdictions", len(rows))

    wd: dict[str, list[str]] = {}
    sources = ["census:sub-est2024"]
    if use_wikidata:
        try:
            wd = wikidata.parse(wikidata.fetch(state, http))
            sources.append("wikidata:P856")
            log.info("wikidata: %d jurisdictions with a website", len(wd))
        except Exception as e:  # Wikidata is best-effort; overrides still apply
            log.warning("wikidata unavailable, continuing without it: %s", e)

    ov = overrides.load(state.data_dir / OVERRIDES_NAME)
    if ov:
        sources.append(f"overrides:{len(ov)}")
    for w in resolve.apply_sources(rows, wd, ov):
        log.warning(w)

    _, previous = store.read(state.data_dir)
    carried = resolve.carry_forward_checks(rows, previous)
    log.info("kept %d previous link checks for unchanged URLs", carried)

    store.write(
        state.data_dir,
        state.code,
        rows,
        {
            "built_at": _now(),
            "sources": sources,
        },
    )
    return rows


def check(
    state: StateConfig, http: HttpClient, *, workers: int = 16, only_stale: bool = False
) -> list[Jurisdiction]:
    meta, rows = store.read(state.data_dir)
    if not rows:
        raise FileNotFoundError(f"no dataset in {state.data_dir}; run `build` first")
    n = linkcheck.check_all(rows, http, workers=workers, only_stale=only_stale)
    log.info("checked %d URLs", n)
    meta["checked_at"] = _now()
    meta.pop("state", None)
    meta.pop("schema_version", None)
    store.write(state.data_dir, state.code, rows, meta)
    return rows


def summarize(rows: list[Jurisdiction]) -> str:
    by_type = Counter(str(r.type) for r in rows)
    by_status = Counter(str(r.url_status) for r in rows)
    review = sum(r.url_status.needs_review for r in rows)
    lines = [
        f"{len(rows)} jurisdictions: " + ", ".join(f"{n} {t}" for t, n in sorted(by_type.items())),
        "url status: " + ", ".join(f"{s}={n}" for s, n in by_status.most_common()),
        f"need human review: {review}",
    ]
    return "\n".join(lines)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
