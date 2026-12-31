from fairsite_scorecard import cli


def test_unknown_state_exits_2(capsys):
    assert cli.main(["summary", "--state", "ZZ"]) == 2
    assert "not configured" in capsys.readouterr().err


def test_config_has_mississippi():
    from fairsite_scorecard.config import get_state

    assert get_state("ms").fips == "28"


def test_read_commands_on_built_dataset(ms, fake_http, monkeypatch, capsys):
    from fairsite_scorecard import pipeline

    pipeline.build(ms, fake_http)
    monkeypatch.setattr(cli, "get_state", lambda _code: ms)

    assert cli.main(["validate", "--state", "MS"]) == 0
    assert "0 problems" in capsys.readouterr().out

    assert cli.main(["summary", "--state", "MS"]) == 0
    assert "7 jurisdictions" in capsys.readouterr().out

    assert cli.main(["review", "--state", "MS"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("id,name")
    assert any("Beauregard" in line and "no_url" in line for line in out)


def test_read_commands_without_dataset(ms, monkeypatch):
    monkeypatch.setattr(cli, "get_state", lambda _code: ms)
    assert cli.main(["summary", "--state", "MS"]) == 1
