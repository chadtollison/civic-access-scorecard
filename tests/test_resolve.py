import pytest

from fairsite_scorecard.models import Jurisdiction, JurisdictionType, UrlStatus
from fairsite_scorecard.resolve import (
    apply_sources,
    carry_forward_checks,
    normalize_url,
    pick_website,
)
from fairsite_scorecard.sources.overrides import Override


def j(id="2874840", website=""):
    return Jurisdiction(
        id=id,
        state="MS",
        name="Tupelo",
        type=JurisdictionType.CITY,
        county="Lee",
        counties=["Lee"],
        website=website,
    )


@pytest.mark.parametrize(
    ("raw", "out"),
    [
        ("www.Tupelo.MS.us", "https://www.tupelo.ms.us"),
        ("  https://x.gov/  ", "https://x.gov"),
        ("http://x.gov/about/", "http://x.gov/about/"),
        ("https://x.gov/?page=1", "https://x.gov?page=1"),
        ("", ""),
    ],
)
def test_normalize_url(raw, out):
    assert normalize_url(raw) == out


def test_pick_prefers_gov_then_https_then_short():
    best, others = pick_website(
        [
            "http://tupelo.example.com",
            "http://www.tupeloms.gov",
            "https://www.tupeloms.gov/x",
            "https://www.tupeloms.gov",
        ]
    )
    assert best == "https://www.tupeloms.gov"
    assert others[0] == "https://www.tupeloms.gov/x"


def test_override_beats_wikidata():
    row = j()
    apply_sources(
        [row],
        {"2874840": ["https://wrong.example.com"]},
        {"2874840": Override("2874840", "tupeloms.gov", "MML", "")},
    )
    assert (row.website, row.website_source) == ("https://tupeloms.gov", "MML")
    assert row.url_status is UrlStatus.UNCHECKED


def test_override_none_clears_site():
    row = j()
    apply_sources(
        [row],
        {"2874840": ["https://x.gov"]},
        {"2874840": Override("2874840", "none", "", "confirmed by phone")},
    )
    assert row.website == ""
    assert row.url_status is UrlStatus.NO_URL
    assert "confirmed by phone" in row.notes


def test_unknown_override_id_warns():
    warnings = apply_sources([j()], {}, {"999": Override("999", "x.gov", "", "")})
    assert warnings == ["override 999 matches no jurisdiction"]


def test_carry_forward_only_when_url_unchanged():
    old_same = j(website="https://a.gov")
    old_same.url_status, old_same.checked_at, old_same.http_status = UrlStatus.OK, "t", 200
    old_moved = j(id="2", website="https://old.gov")
    old_moved.url_status, old_moved.checked_at = UrlStatus.ERROR, "t"
    new_same, new_moved = j(website="https://a.gov"), j(id="2", website="https://new.gov")
    assert carry_forward_checks([new_same, new_moved], [old_same, old_moved]) == 1
    assert new_same.url_status is UrlStatus.OK
    assert new_same.http_status == 200
    assert new_moved.checked_at == ""
