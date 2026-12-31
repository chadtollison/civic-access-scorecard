from fairsite_scorecard.sources import wikidata


def test_parse_groups_and_dedupes(wikidata_payload):
    sites = wikidata.parse(wikidata_payload)
    assert sites["2874840"] == ["https://www.tupeloms.gov/", "http://tupelo.example.com/home"]
    assert sites["28081"] == ["http://www.leecoms.com/"]


def test_query_is_scoped_to_state(ms):
    q = wikidata.build_query(ms)
    assert '"28"' in q
    assert "P882" in q
    assert "P774" in q
    assert "DeprecatedRank" in q


def test_parse_empty():
    assert wikidata.parse({}) == {}
