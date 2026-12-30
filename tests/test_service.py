import json

import numpy as np
import pandas as pd
import pytest

from matchpredictor import service
from matchpredictor.data import DataUnavailable

T = lambda s: pd.Timestamp(s, tz="UTC")


def fixtures(rows):
    df = pd.DataFrame(rows, columns=["home", "away", "kickoff_utc"])
    df["kickoff_utc"] = pd.to_datetime(df.kickoff_utc, utc=True)
    return df.assign(fixture_id=range(len(df)), round=1, finished=False, season="1819")


def test_only_each_teams_next_game_is_shown():
    f = fixtures([("A", "B", "2027-01-01T15:00Z"), ("C", "D", "2027-01-02T15:00Z"),
                  ("B", "C", "2027-01-05T15:00Z"), ("A", "D", "2027-01-06T15:00Z")])
    out = service.next_games(f, T("2026-12-30"))
    assert list(zip(out.home, out.away)) == [("A", "B"), ("C", "D")]


def test_started_games_are_not_upcoming_and_free_up_the_next_one():
    f = fixtures([("A", "B", "2027-01-01T15:00Z"), ("B", "A", "2027-01-08T15:00Z")])
    out = service.next_games(f, T("2027-01-01T15:00"))
    assert list(zip(out.home, out.away)) == [("B", "A")]


@pytest.fixture
def league(monkeypatch, tmp_path):
    rng = np.random.default_rng(1)
    teams = list("ABCDEF")
    rows = []
    for season, year in (("1617", 2016), ("1718", 2017), ("1819", 2018)):
        day = pd.Timestamp(year=year, month=8, day=10)
        for h in teams:
            for a in teams:
                if h != a and not (season == "1819" and (h, a) == ("F", "E")):
                    hg, ag = rng.poisson(1.6), rng.poisson(1.2)
                    rows.append((season, day, h, a, hg, ag,
                                 "H" if hg > ag else "A" if ag > hg else "D", hg + 3, ag + 3,
                                 2., 3.5, 4.))
                    day += pd.Timedelta(days=3)
    m = pd.DataFrame(rows, columns=["season", "date", "home", "away", "home_goals", "away_goals",
                                    "result", "home_sot", "away_sot", "odds_h", "odds_d", "odds_a"])
    m.attrs["stale"] = []
    f = fixtures([("F", "E", "2018-12-01T15:00Z")])
    f.attrs |= {"stale": [], "unknown": []}
    monkeypatch.setattr(service, "load_matches", lambda refresh, offline=False: m)
    monkeypatch.setattr(service, "load_fixtures", lambda refresh, known_teams, offline=False: f)
    m.attrs["fixtures"] = f
    monkeypatch.setattr(service, "REPORT", tmp_path / "none.json")
    monkeypatch.setattr(service.tracker, "PATH", tmp_path / "predictions.csv")
    return m


def test_update_predicts_and_saves(league):
    state = service.update(refresh=True, now=T("2018-11-30"))
    p = state["upcoming"]
    assert len(p) == 1 and p[["p_h", "p_d", "p_a"]].sum(axis=1)[0] == pytest.approx(1)
    assert isinstance(p.reasons[0], list) and p.reasons[0]
    assert state["stale"] == [] and state["save_error"] is None
    assert state["backtest"] is None
    assert len(service.tracker.load()) == 1


def test_no_upcoming_games_is_fine(league):
    state = service.update(refresh=False, now=T("2019-06-01"))
    assert state["upcoming"].empty


def test_chosen_model_comes_from_the_backtest(league, tmp_path, monkeypatch):
    path = tmp_path / "backtest.json"
    path.write_text(json.dumps({"chosen": {"kind": "xgboost", "params": {"n_estimators": 5}}}))
    monkeypatch.setattr(service, "REPORT", path)
    seen = {}
    real = service.train
    monkeypatch.setattr(service, "train", lambda df, kind, **p: (seen.update(kind=kind, **p), real(df, kind, **p))[1])
    service.update(refresh=False, now=T("2018-11-30"))
    assert seen == {"kind": "xgboost", "n_estimators": 5}


def test_nothing_is_recorded_from_old_fixture_data(league):
    league.attrs["fixtures"].attrs["stale"] = ["fpl_fixtures.json"]
    state = service.update(refresh=False, now=T("2018-11-30"))
    assert len(state["upcoming"]) == 1 and state["stale"] == ["fpl_fixtures.json"]
    assert service.tracker.load().empty
    assert "not saved" in state["save_error"].lower()


def test_record_problem_does_not_hide_predictions(league):
    service.tracker.PATH.write_text("")
    state = service.update(refresh=False, now=T("2018-11-30"))
    assert len(state["upcoming"]) == 1 and "predictions.csv" in state["save_error"]


def test_fixture_failure_still_returns_results(league, monkeypatch):
    def boom(*a, **k):
        raise DataUnavailable("no fixtures")
    monkeypatch.setattr(service, "load_fixtures", boom)
    state = service.update(refresh=False, now=T("2018-11-30"))
    assert state["upcoming"].empty and len(state["matches"]) and "no fixtures" in state["fixtures_error"]


def test_played_games_without_results_are_counted(league):
    league.attrs["fixtures"]["finished"] = True
    assert service.update(refresh=False, now=T("2018-12-02"))["awaiting_results"] == 1


def test_long_past_kickoff_counts_as_played_even_if_the_feed_lags(league):
    assert service.update(refresh=False, now=T("2018-12-01T16:00"))["awaiting_results"] == 0
    assert service.update(refresh=False, now=T("2018-12-01T19:00"))["awaiting_results"] == 1


def test_display_only_predicts_without_saving(league):
    state = service.update(refresh=False, now=T("2018-11-30"), record=False)
    assert len(state["upcoming"]) == 1 and state["save_error"] is None
    assert not service.tracker.PATH.exists()
