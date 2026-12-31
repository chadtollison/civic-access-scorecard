import ssl
import urllib.error
from datetime import UTC, datetime

import pytest

from fairsite_scorecard.http import Response
from fairsite_scorecard.linkcheck import check_all, check_one, classify
from fairsite_scorecard.models import Jurisdiction, JurisdictionType, UrlStatus


@pytest.mark.parametrize(
    ("resp", "status"),
    [
        (Response(200, "u", b"<h1>City of Tupelo</h1>"), UrlStatus.OK),
        (Response(200, "u", b"This domain is for sale!"), UrlStatus.PARKED),
        (Response(200, "u", b"<a href='https://www.hugedomains.com'>"), UrlStatus.PARKED),
        (Response(403, "u"), UrlStatus.BLOCKED),
        (Response(429, "u"), UrlStatus.BLOCKED),
        (Response(404, "u"), UrlStatus.ERROR),
        (Response(500, "u"), UrlStatus.ERROR),
    ],
)
def test_classify(resp, status):
    assert classify(resp).status is status


@pytest.mark.parametrize(
    ("exc", "status"),
    [
        (ssl.SSLCertVerificationError("bad cert"), UrlStatus.TLS_ERROR),
        (urllib.error.URLError(ssl.SSLError("handshake")), UrlStatus.TLS_ERROR),
        (urllib.error.URLError("Name or service not known"), UrlStatus.UNREACHABLE),
        (TimeoutError("timed out"), UrlStatus.UNREACHABLE),
    ],
)
def test_transport_errors(fake_http, exc, status):
    fake_http.route("https://x.gov", exc)
    res = check_one("https://x.gov", fake_http)
    assert res.status is status
    assert res.detail


def test_check_all_updates_rows_and_replaces_old_check_notes(fake_http):
    fake_http.route("https://ok.gov", Response(200, "https://www.ok.gov/", b"hi"))
    fake_http.route("https://dead.gov", urllib.error.URLError("nxdomain"))
    a = Jurisdiction(
        "1",
        "MS",
        "A",
        JurisdictionType.CITY,
        "Lee",
        website="https://ok.gov",
        notes=["check: stale error", "keep me"],
    )
    b = Jurisdiction("2", "MS", "B", JurisdictionType.CITY, "Lee", website="https://dead.gov")
    c = Jurisdiction("3", "MS", "C", JurisdictionType.CITY, "Lee")  # no website
    n = check_all([a, b, c], fake_http, workers=2, now=lambda: datetime(2026, 12, 17, tzinfo=UTC))
    assert n == 2
    assert (a.url_status, a.http_status, a.final_url) == (UrlStatus.OK, 200, "https://www.ok.gov/")
    assert a.notes == ["keep me"]
    assert b.url_status is UrlStatus.UNREACHABLE
    assert b.notes[0].startswith("check: ")
    assert a.checked_at == "2026-12-17T00:00:00Z"
    assert c.checked_at == ""


def test_only_stale_skips_checked(fake_http):
    a = Jurisdiction(
        "1", "MS", "A", JurisdictionType.CITY, "Lee", website="https://ok.gov", checked_at="earlier"
    )
    assert check_all([a], fake_http, only_stale=True) == 0
    assert fake_http.calls == []
