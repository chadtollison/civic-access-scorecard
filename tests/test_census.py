import pytest

from fairsite_scorecard.models import JurisdictionType
from fairsite_scorecard.sources import census


def test_parses_counties_and_places(census_text, ms):
    rows = {r.id: r for r in census.parse(census_text, ms)}
    assert set(rows) == {"28045", "28081", "28117", "2803700", "2804020", "2874840", "2804780"}
    assert rows["28081"].name == "Lee County"
    assert rows["28081"].type is JurisdictionType.COUNTY
    assert rows["28081"].population_2024 == 83712


def test_place_suffix_becomes_type(census_text, ms):
    rows = {r.id: r for r in census.parse(census_text, ms)}
    assert (rows["2804020"].name, rows["2804020"].type) == ("Bay St. Louis", JurisdictionType.CITY)
    assert rows["2804780"].type is JurisdictionType.VILLAGE


def test_multi_county_place_lists_largest_county_first(census_text, ms):
    baldwyn = next(r for r in census.parse(census_text, ms) if r.name == "Baldwyn")
    assert baldwyn.counties == ["Prentiss", "Lee"]
    assert baldwyn.county == "Prentiss"


def test_skips_inactive_places_and_county_balances(census_text, ms):
    names = {r.name for r in census.parse(census_text, ms)}
    assert "Ghost" not in names
    assert not any("Balance" in n for n in names)


def test_rejects_unexpected_layout(ms):
    with pytest.raises(census.CensusFormatError, match="missing columns"):
        census.parse("A,B\n1,2\n", ms)


@pytest.mark.parametrize(
    ("full", "expected"),
    [
        ("Tupelo city", ("Tupelo", JurisdictionType.CITY)),
        ("Bay St. Louis city", ("Bay St. Louis", JurisdictionType.CITY)),
        ("Weird Place", ("Weird Place", JurisdictionType.OTHER)),
    ],
)
def test_split_place_name(full, expected):
    assert census.split_place_name(full, ("city", "town", "village")) == expected
