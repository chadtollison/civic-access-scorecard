"""Check that each website resolves to a live page, and classify the result."""

from __future__ import annotations

import concurrent.futures as cf
import re
import ssl
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from fairsite_scorecard.http import HttpClient, Response
from fairsite_scorecard.models import Jurisdiction, UrlStatus

BROWSER_HEADERS = {"Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"}
MAX_BODY = 200_000

# Phrases seen on domain-parking and for-sale pages. Lapsed city domains are a
# real failure mode, and they return HTTP 200, so status alone isn't enough.
PARKED_PATTERN = re.compile(
    r"domain (?:is )?for sale|buy this domain|this domain (?:has expired|may be for sale)"
    r"|parked (?:free|domain)|sedoparking|hugedomains|dan\.com|afternic",
    re.I,
)
BLOCKED_STATUSES = frozenset({401, 403, 429})


@dataclass(frozen=True, slots=True)
class CheckResult:
    status: UrlStatus
    http_status: int | None
    final_url: str
    detail: str = ""


def classify(resp: Response) -> CheckResult:
    if resp.status in BLOCKED_STATUSES:
        return CheckResult(UrlStatus.BLOCKED, resp.status, resp.url)
    if resp.status >= 400:
        return CheckResult(UrlStatus.ERROR, resp.status, resp.url)
    text = resp.body.decode("utf-8", "replace")
    if PARKED_PATTERN.search(text):
        return CheckResult(UrlStatus.PARKED, resp.status, resp.url)
    return CheckResult(UrlStatus.OK, resp.status, resp.url)


def check_one(url: str, http: HttpClient, timeout: float = 25) -> CheckResult:
    try:
        resp = http.get(url, timeout=timeout, max_bytes=MAX_BODY, headers=BROWSER_HEADERS)
    except ssl.SSLError as e:
        return CheckResult(UrlStatus.TLS_ERROR, None, "", _short(e))
    except OSError as e:  # URLError, TimeoutError, ConnectionError are all OSError
        reason = getattr(e, "reason", e)
        if isinstance(reason, ssl.SSLError):
            return CheckResult(UrlStatus.TLS_ERROR, None, "", _short(reason))
        return CheckResult(UrlStatus.UNREACHABLE, None, "", _short(reason))
    return classify(resp)


def check_all(
    jurisdictions: Iterable[Jurisdiction],
    http: HttpClient,
    *,
    workers: int = 16,
    only_stale: bool = False,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """Check every jurisdiction that has a website, updating it in place.
    With only_stale, skip ones that already have a check result. Returns count checked."""
    todo = [j for j in jurisdictions if j.website and not (only_stale and j.checked_at)]
    stamp = now().strftime("%Y-%m-%dT%H:%M:%SZ")
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        for j, res in zip(todo, pool.map(lambda j: check_one(j.website, http), todo), strict=True):
            j.url_status, j.http_status = res.status, res.http_status
            j.final_url, j.checked_at = res.final_url, stamp
            j.notes = [n for n in j.notes if not n.startswith("check: ")]
            if res.detail:
                j.notes.append("check: " + res.detail)
    return len(todo)


def _short(e: object) -> str:
    return f"{type(e).__name__}: {e}"[:160]
