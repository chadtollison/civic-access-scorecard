import io
import urllib.error

from fairsite_scorecard.http import UrllibClient


class _Resp(io.BytesIO):
    status = 200
    headers = {}  # noqa: RUF012

    def geturl(self):
        return "https://final.gov/"


def test_retries_transient_status_then_succeeds(monkeypatch):
    client = UrllibClient(retries=2, backoff=0)
    calls = []

    def fake_open(req, timeout):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, None)
        return _Resp(b"hello")

    monkeypatch.setattr(client._opener, "open", fake_open)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    r = client.get("https://x.gov")
    assert (r.status, r.url, r.body) == (200, "https://final.gov/", b"hello")
    assert len(calls) == 2


def test_permanent_error_status_is_returned_not_raised(monkeypatch):
    client = UrllibClient(retries=2, backoff=0)

    def fake_open(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "nope", {}, None)

    monkeypatch.setattr(client._opener, "open", fake_open)
    assert client.get("https://x.gov").status == 404
