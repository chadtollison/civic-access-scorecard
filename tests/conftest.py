from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from fairsite_scorecard.config import StateConfig
from fairsite_scorecard.http import Response

FIXTURES = Path(__file__).parent / "fixtures"


@dataclass
class FakeHttp:
    """Routes URLs to canned responses. A route value may be a Response, or an
    exception instance to raise. Unrouted URLs fail the test loudly."""

    routes: dict[str, Response | BaseException] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)

    def route(self, prefix: str, value: Response | BaseException) -> None:
        self.routes[prefix] = value

    def get(self, url, *, timeout=30, max_bytes=None, headers=None):  # type: ignore[no-untyped-def]
        self.calls.append(url)
        for prefix, value in sorted(self.routes.items(), key=lambda kv: -len(kv[0])):
            if url.startswith(prefix):
                if isinstance(value, BaseException):
                    raise value
                return value
        raise AssertionError(f"unexpected request: {url}")


@pytest.fixture
def ms(tmp_path: Path) -> StateConfig:
    return StateConfig(
        code="MS",
        name="Mississippi",
        fips="28",
        place_types=("city", "town", "village"),
        data_root=tmp_path,
    )


@pytest.fixture
def census_text() -> str:
    return (FIXTURES / "census_ms_sample.csv").read_text(encoding="latin-1")


@pytest.fixture
def wikidata_payload() -> dict:  # type: ignore[type-arg]
    return json.loads((FIXTURES / "wikidata_ms_sample.json").read_text())


@pytest.fixture
def fake_http(census_text: str, wikidata_payload: dict) -> FakeHttp:  # type: ignore[type-arg]
    h = FakeHttp()
    h.route("https://www2.census.gov/", Response(200, "", census_text.encode("latin-1")))
    h.route("https://query.wikidata.org/", Response(200, "", json.dumps(wikidata_payload).encode()))
    return h
