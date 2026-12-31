"""Choose each jurisdiction's website from candidate sources. Pure functions only."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from urllib.parse import urlsplit

from fairsite_scorecard.models import Jurisdiction, UrlStatus
from fairsite_scorecard.sources.overrides import Override

_SCHEME = re.compile(r"^https?://", re.I)
# Domain endings that signal an official government host. Lower rank = preferred.
_GOV_SUFFIXES = (".gov", ".ms.us", ".us")


def normalize_url(url: str) -> str:
    """Trim, add a scheme if missing, lowercase the host, drop a bare trailing slash."""
    url = url.strip()
    if not url:
        return ""
    if not _SCHEME.match(url):
        url = "https://" + url
    parts = urlsplit(url)
    path = "" if parts.path == "/" else parts.path
    rebuilt = f"{parts.scheme.lower()}://{parts.netloc.lower()}{path}"
    if parts.query:
        rebuilt += "?" + parts.query
    return rebuilt


def rank_candidate(url: str) -> tuple[int, int, int]:
    """Sort key: government TLD first, then https, then shorter (homepage over deep link)."""
    host = urlsplit(url).hostname or ""
    gov = next((i for i, s in enumerate(_GOV_SUFFIXES) if host.endswith(s)), len(_GOV_SUFFIXES))
    return (gov, 0 if url.startswith("https://") else 1, len(url))


def pick_website(candidates: Iterable[str]) -> tuple[str, list[str]]:
    """Return (best, others). Empty string if there are no candidates."""
    uniq = list(dict.fromkeys(normalize_url(c) for c in candidates if c.strip()))
    if not uniq:
        return "", []
    ranked = sorted(uniq, key=rank_candidate)
    return ranked[0], ranked[1:]


def apply_sources(
    jurisdictions: list[Jurisdiction],
    wikidata: Mapping[str, list[str]],
    overrides: Mapping[str, Override],
) -> list[str]:
    """Fill `website` in place. Precedence: override > wikidata. Returns warnings
    (e.g. override ids that match no jurisdiction)."""
    by_id = {j.id: j for j in jurisdictions}
    warnings = [f"override {oid} matches no jurisdiction" for oid in overrides if oid not in by_id]

    for j in jurisdictions:
        best, others = pick_website(wikidata.get(j.id, []))
        if best:
            j.website, j.website_source = best, "wikidata"
            if others:
                j.notes.append("other candidates: " + " ".join(others))

        o = overrides.get(j.id)
        if o is not None:
            if o.confirms_no_site:
                j.website, j.website_source = "", "manual: confirmed no site"
            elif o.website:
                j.website = normalize_url(o.website)
                j.website_source = o.source or "manual"
            if o.notes:
                j.notes.append(o.notes)

        j.url_status = UrlStatus.UNCHECKED if j.website else UrlStatus.NO_URL
    return warnings


def carry_forward_checks(new: list[Jurisdiction], previous: Iterable[Jurisdiction]) -> int:
    """Keep last link-check results where the URL did not change, so a rebuild
    doesn't throw away work. Returns how many were carried."""
    prev = {p.id: p for p in previous}
    carried = 0
    for j in new:
        p = prev.get(j.id)
        if p and j.website and p.website == j.website and p.checked_at:
            j.url_status, j.http_status = p.url_status, p.http_status
            j.final_url, j.checked_at = p.final_url, p.checked_at
            carried += 1
    return carried
