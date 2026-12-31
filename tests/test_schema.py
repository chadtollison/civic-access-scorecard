"""The JSON schema is the published contract; keep it in lockstep with the model."""

import json
from dataclasses import fields
from pathlib import Path

from fairsite_scorecard.models import Jurisdiction, JurisdictionType, UrlStatus
from fairsite_scorecard.store import SCHEMA_VERSION

SCHEMA = json.loads(
    (Path(__file__).parents[1] / "schema" / "jurisdictions.schema.json").read_text()
)
ITEM = SCHEMA["properties"]["jurisdictions"]["items"]


def test_schema_fields_match_model():
    assert set(ITEM["properties"]) == {f.name for f in fields(Jurisdiction)}


def test_schema_enums_match_model():
    assert ITEM["properties"]["type"]["enum"] == [t.value for t in JurisdictionType]
    assert ITEM["properties"]["url_status"]["enum"] == [s.value for s in UrlStatus]


def test_schema_version_matches_writer():
    assert SCHEMA["properties"]["schema_version"]["const"] == SCHEMA_VERSION
