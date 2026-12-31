from fairsite_scorecard.models import Jurisdiction, JurisdictionType
from fairsite_scorecard.validate import check


def row(**kw):
    base = dict(
        id="2874840",
        state="MS",
        name="Tupelo",
        type=JurisdictionType.CITY,
        county="Lee",
        counties=["Lee"],
        website="https://tupeloms.gov",
        website_source="wikidata",
    )
    return Jurisdiction(**{**base, **kw})


def test_valid_row(ms):
    assert check(ms, [row()]) == []


def test_catches_problems(ms):
    problems = check(
        ms,
        [
            row(),
            row(),  # duplicate
            row(id="2900001"),  # wrong state prefix
            row(id="28081", type=JurisdictionType.CITY),  # wrong length for a place
            row(id="2800002", counties=[]),  # orphan place
            row(id="2800003", website="tupelo"),  # malformed
            row(id="2800004", website_source=""),  # unsourced
        ],
    )
    joined = "\n".join(problems)
    for needle in ("duplicate", "state FIPS", "7 digits", "no county", "malformed", "no source"):
        assert needle in joined, needle
