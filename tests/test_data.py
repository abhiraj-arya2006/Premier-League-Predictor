import json
import os
import time

import pandas as pd
import pytest
import requests

from matchpredictor import data

HEADER = "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HST,AST,B365H,B365D,B365A\n"


def csv(date, home="Arsenal", away="Chelsea"):
    return (HEADER + f"E0,{date},{home},{away},2,1,H,6,3,1.5,4,7\n").encode()


@pytest.mark.parametrize(
    "text,expected", [("13/08/16", "2016-08-13"), ("05/08/2022", "2022-08-05")]
)
def test_dates_parse_day_first(text, expected):
    df = data.parse_results(csv(text), "1617")
    assert df.date.iloc[0] == pd.Timestamp(expected)
    assert df.loc[0, ["home", "away", "home_goals", "result", "home_sot"]].tolist() == [
        "Arsenal", "Chelsea", 2, "H", 6]


def test_offline_reads_the_saved_copy_and_never_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr(data.SESSION, "get", lambda *a, **k: pytest.fail("downloaded"))
    path = tmp_path / "old.csv"
    path.write_bytes(b"saved")
    os.utime(path, (0, 0))
    assert data.fetch("url", path, True, lambda raw: None, [], 1, offline=True) == b"saved"
    with pytest.raises(data.DataUnavailable):
        data.fetch("url", tmp_path / "none.csv", False, lambda raw: None, [], offline=True)


def test_rows_without_a_result_are_dropped():
    raw = csv("21/08/2026") + b"E0,22/08/2026,Leeds,Everton,,,,,,2,3,4\n,,,,,,,,,,,\n"
    assert len(data.parse_results(raw, "2627")) == 1


def fpl(fixtures, names):
    teams = [{"id": i + 1, "name": n} for i, n in enumerate(names)]
    return json.dumps(fixtures).encode(), json.dumps({"teams": teams}).encode()


def fixture(h, a, kickoff="2027-01-01T20:00:00Z", finished=False, id=1):
    return {"id": id, "event": 19, "kickoff_time": kickoff, "team_h": h, "team_a": a,
            "finished": finished}


@pytest.mark.parametrize("fpl_name,name", [
    ("Spurs", "Tottenham"), ("Man Utd", "Man United"), ("Hull City", "Hull"),
    ("Coventry City", "Coventry"), ("Ipswich Town", "Ipswich")])
def test_club_names_are_mapped(fpl_name, name):
    raw = fpl([fixture(1, 2)], [fpl_name, "Arsenal"])
    df = data.parse_fixtures(*raw, known_teams={name, "Arsenal"})
    assert df.home.iloc[0] == name


def test_unknown_club_is_kept_and_reported():
    raw = fpl([fixture(1, 2)], ["Atlantis FC", "Arsenal"])
    df = data.parse_fixtures(*raw, known_teams={"Arsenal"})
    assert df.home[0] == "Atlantis FC" and df.attrs["unknown"] == ["Atlantis FC"]


def test_mapped_promoted_club_is_known_before_its_first_result():
    raw = fpl([fixture(1, 2)], ["Coventry City", "Arsenal"])
    df = data.parse_fixtures(*raw, known_teams={"Arsenal"})
    assert df.home[0] == "Coventry" and df.attrs["unknown"] == []


def test_postponed_left_out_but_finished_kept_until_results_arrive():
    raw = fpl([fixture(1, 2, None, id=1), fixture(2, 1, finished=True, id=2),
               fixture(1, 2, id=3)], ["Arsenal", "Chelsea"])
    df = data.parse_fixtures(*raw, known_teams={"Arsenal", "Chelsea"})
    assert dict(zip(df.fixture_id, df.finished)) == {2: True, 3: False}
    assert str(df.kickoff_utc.dt.tz) == "UTC"


def test_fixture_season_comes_from_its_kickoff():
    raw = fpl([fixture(1, 2, "2027-08-14T14:00:00Z")], ["Arsenal", "Chelsea"])
    assert data.parse_fixtures(*raw, known_teams=set()).season[0] == "2728"


def test_failed_download_uses_saved_copy_and_flags_it(tmp_path, monkeypatch):
    path = tmp_path / "x.csv"
    path.write_bytes(b"saved")

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(data.SESSION, "get", boom)
    stale = []
    assert data.fetch("http://x", path, refresh=True, check=lambda b: None, stale=stale) == b"saved"
    assert stale == ["x.csv"]


def test_failed_download_without_saved_copy_raises(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(data.SESSION, "get", boom)
    with pytest.raises(data.DataUnavailable):
        data.fetch("http://x", tmp_path / "x.csv", refresh=False, check=lambda b: None, stale=[])


def test_bad_download_never_overwrites_saved_copy(tmp_path, monkeypatch):
    path = tmp_path / "x.csv"
    good = csv("21/08/2026")
    path.write_bytes(good)

    class Page:
        content = b"<html>maintenance</html>"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(data.SESSION, "get", lambda *a, **k: Page())
    stale = []
    out = data.fetch("http://x", path, True, lambda b: data.parse_results(b, "2627"), stale)
    assert out == good and path.read_bytes() == good and stale == ["x.csv"]


@pytest.mark.parametrize("day,code", [
    ("2026-12-30", "2627"), ("2027-05-20", "2627"), ("2027-08-15", "2728")])
def test_current_season(day, code):
    assert data.current_season(pd.Timestamp(day)) == code


def season_file(n):
    return (HEADER + "E0,05/08/2022,A,B,1,0,H,3,2,2,3,4\n" * n).encode()


def serve(monkeypatch, content):
    class Page:
        def raise_for_status(self):
            pass
    Page.content = content
    urls = []
    monkeypatch.setattr(data.SESSION, "get", lambda url, **k: (urls.append(url), Page())[1])
    monkeypatch.setattr(data.time, "sleep", lambda s: None)
    return urls


def age(path, hours):
    t = time.time() - hours * 3600
    os.utime(path, (t, t))


def seasons(tmp_path, monkeypatch, sizes):
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    for code in data.season_codes(pd.Timestamp("2026-12-30")):
        (tmp_path / f"results_{code}.csv").write_bytes(season_file(sizes.get(code, 380)))


def test_only_unfinished_seasons_are_downloaded_again(tmp_path, monkeypatch):
    seasons(tmp_path, monkeypatch, {"2526": 379, "2627": 170})
    urls = serve(monkeypatch, season_file(380))
    data.load_matches(refresh=True, today=pd.Timestamp("2026-12-30"))
    assert [u.split("/")[-2] for u in urls] == ["2526", "2627"]


def test_shortened_download_is_rejected(tmp_path, monkeypatch):
    seasons(tmp_path, monkeypatch, {"2627": 170})
    serve(monkeypatch, season_file(40))
    df = data.load_matches(refresh=True, today=pd.Timestamp("2026-12-30"))
    assert (df.season == "2627").sum() == 170
    assert df.attrs["stale"] == ["results_2627.csv"]


def test_old_file_is_downloaded_without_pressing_refresh(tmp_path, monkeypatch):
    path = tmp_path / "x"
    path.write_bytes(b"old")
    urls = serve(monkeypatch, b"new")
    args = ("http://x", path, False, lambda b: None, [])
    assert data.fetch(*args, max_age=3600) == b"old" and not urls
    age(path, 2)
    assert data.fetch(*args, max_age=3600) == b"new"


def test_old_file_keeps_warning_while_offline(tmp_path, monkeypatch):
    path = tmp_path / "x"
    path.write_bytes(b"old")
    age(path, 2)

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(data.SESSION, "get", boom)
    monkeypatch.setattr(data.time, "sleep", lambda s: None)
    for _ in range(2):
        stale = []
        data.fetch("http://x", path, False, lambda b: None, stale, max_age=3600)
        assert stale == ["x"]


def test_damaged_saved_file_is_replaced(tmp_path, monkeypatch):
    path = tmp_path / "x.csv"
    path.write_bytes(b"junk")
    serve(monkeypatch, season_file(3))
    raw = data.fetch("http://x", path, False, lambda b: data.parse_results(b, "2627"), [])
    assert raw == season_file(3)


def test_new_season_file_not_published_yet(tmp_path, monkeypatch):
    seasons(tmp_path, monkeypatch, {"2627": 0})
    serve(monkeypatch, season_file(0))
    df = data.load_matches(today=pd.Timestamp("2026-12-30"))
    assert df.season.max() == "2526"
