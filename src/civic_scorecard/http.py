"""Thin HTTP layer. Every network call in the package goes through `HttpClient`,
so tests swap in a fake and never touch the internet."""

from __future__ import annotations

import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

USER_AGENT = "civic-access-scorecard/0.1 (+https://github.com/chadtollison/civic-access-scorecard)"


@dataclass(slots=True)
class Response:
    status: int
    url: str  # final URL after redirects
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)


class HttpClient(Protocol):
    def get(
        self,
        url: str,
        *,
        timeout: float = 30,
        max_bytes: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> Response:
        """Return the response for any HTTP status. Raise OSError subclasses
        (incl. ssl.SSLError, TimeoutError, URLError) for transport failures."""
        ...


class UrllibClient:
    """Production client: urllib with retries on transient failures."""

    RETRY_STATUSES = frozenset({429, 502, 503, 504})

    def __init__(self, retries: int = 2, backoff: float = 1.5) -> None:
        self.retries = retries
        self.backoff = backoff
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )

    def get(
        self,
        url: str,
        *,
        timeout: float = 30,
        max_bytes: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> Response:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
        attempt = 0
        while True:
            try:
                with self._opener.open(req, timeout=timeout) as r:
                    body = r.read(max_bytes) if max_bytes else r.read()
                    return Response(r.status, r.geturl(), body, dict(r.headers.items()))
            except urllib.error.HTTPError as e:
                resp = Response(e.code, e.geturl() or url, b"", dict(e.headers.items()))
                if e.code not in self.RETRY_STATUSES or attempt >= self.retries:
                    return resp
            except (TimeoutError, ConnectionResetError):
                if attempt >= self.retries:
                    raise
            attempt += 1
            time.sleep(self.backoff**attempt)
