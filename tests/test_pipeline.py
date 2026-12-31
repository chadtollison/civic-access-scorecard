"""End to end through the real pipeline and CLI, with a fake network."""

import csv
import json

from fairsite_scorecard import pipeline, store, validate
from fairsite_scorecard.http import Response
from fairsite_scorecard.models import UrlStatus


def test_build_check_roundtrip(ms, fake_http):
    ms.data_dir.mkdir(parents=True)
    (ms.data_dir / "overrides.csv").write_text(
        "id,name,website,source,notes\n2804780,Beauregard,none,called clerk,\n"
    )

    rows = pipeline.build(ms, fake_http)
    by = {r.id: r for r in rows}
    assert by["2874840"].website == "https://www.tupeloms.gov"
    assert by["2804780"].url_status is UrlStatus.NO_URL
    assert validate.check(ms, rows) == []

    fake_http.route("https://www.tupeloms.gov", Response(200, "https://www.tupeloms.gov/", b"ok"))
    fake_http.route("https://www.baystlouis-ms.gov", Response(403, "x"))
    fake_http.route("http://www.leecoms.com", Response(200, "x", b"Buy this domain"))
    pipeline.check(ms, fake_http, workers=1)

    meta, reread = store.read(ms.data_dir)
    by = {r.id: r for r in reread}
    assert by["2874840"].url_status is UrlStatus.OK
    assert by["2804020"].url_status is UrlStatus.BLOCKED
    assert by["28081"].url_status is UrlStatus.PARKED
    assert "built_at" in meta
    assert "checked_at" in meta

    # rebuilding keeps checks for unchanged URLs
    pipeline.build(ms, fake_http)
    _, again = store.read(ms.data_dir)
    assert {r.id: r for r in again}["2874840"].url_status is UrlStatus.OK


def test_output_is_deterministic_and_csv_matches_json(ms, fake_http):
    pipeline.build(ms, fake_http)
    first = (ms.data_dir / "jurisdictions.json").read_text()
    doc = json.loads(first)
    assert [j["type"] for j in doc["jurisdictions"]][:3] == ["county"] * 3
    with (ms.data_dir / "jurisdictions.csv").open() as f:
        csv_ids = [r["id"] for r in csv.DictReader(f)]
    assert csv_ids == [j["id"] for j in doc["jurisdictions"]]

    pipeline.build(ms, fake_http)
    second = json.loads((ms.data_dir / "jurisdictions.json").read_text())
    doc.pop("built_at"), second.pop("built_at")
    assert doc == second


def test_wikidata_outage_degrades_gracefully(ms, fake_http):
    fake_http.route("https://query.wikidata.org/", Response(503, ""))
    rows = pipeline.build(ms, fake_http)
    assert all(r.website == "" for r in rows)
    meta, _ = store.read(ms.data_dir)
    assert meta["sources"] == ["census:sub-est2024"]
