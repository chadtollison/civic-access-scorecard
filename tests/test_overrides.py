import pytest

from fairsite_scorecard.sources import overrides

HEADER = "id,name,website,source,notes\n"


def test_missing_file_is_empty(tmp_path):
    assert overrides.load(tmp_path / "nope.csv") == {}


def test_loads_rows(tmp_path):
    p = tmp_path / "o.csv"
    p.write_text(
        HEADER + "2874840,Tupelo,https://tupeloms.gov,MML directory,\n"
        "2804780,Beauregard,none,called town hall 2026-12,\n"
    )
    o = overrides.load(p)
    assert o["2874840"].website == "https://tupeloms.gov"
    assert o["2804780"].confirms_no_site


def test_rejects_duplicate_ids(tmp_path):
    p = tmp_path / "o.csv"
    p.write_text(HEADER + "1,a,,,\n1,b,,,\n")
    with pytest.raises(overrides.OverrideError, match="duplicate"):
        overrides.load(p)


def test_rejects_wrong_header(tmp_path):
    p = tmp_path / "o.csv"
    p.write_text("id,url\n1,x\n")
    with pytest.raises(overrides.OverrideError, match="header"):
        overrides.load(p)
