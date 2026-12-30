from html import unescape
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from matchpredictor import service, tracker
from matchpredictor.data import DataUnavailable

APP = str(Path(__file__).resolve().parent.parent / "app.py")
KICKOFF = pd.Timestamp("2099-01-01T20:00", tz="UTC")


def state(games=True, stale=(), backtest=None, **extra):
    upcoming = pd.DataFrame([{"home": "Leeds", "away": "Nott'm Forest", "kickoff_utc": KICKOFF,
                              "p_h": .335, "p_d": .335, "p_a": .33, "reasons": ["Rest favours Leeds"]}])
    matches = pd.DataFrame([
        {"season": s, "home": "Leeds", "away": "Everton", "result": r, "date": pd.Timestamp(d),
         "odds_h": 2., "odds_d": 4., "odds_a": 4.}
        for s, r, d in (("2425", "H", "2025-01-01"), ("2425", "D", "2025-01-02"),
                        ("2425", "A", "2025-01-03"), ("2526", "H", "2026-01-01"))])
    return {"matches": matches, "upcoming": upcoming if games else upcoming.iloc[:0],
            "latest_result": matches.date.max(), "stale": list(stale), "backtest": backtest,
            "unknown": [], "awaiting_results": 0, "save_error": None, "fixtures_error": None} | extra


@pytest.fixture
def run(monkeypatch, tmp_path):
    import streamlit as st
    monkeypatch.setattr(tracker, "PATH", tmp_path / "predictions.csv")
    monkeypatch.setattr(service, "RECORD_HERE", tmp_path / "record-here.txt")
    monkeypatch.setattr(service, "LAST_UPDATE", tmp_path / "last_update.txt")
    service.RECORD_HERE.touch()

    def go(value):
        st.cache_data.clear()
        calls = []

        def update(refresh, record):
            calls.append(refresh)
            assert record == service.RECORD_HERE.exists()
            if isinstance(value, Exception):
                raise value
            return value

        monkeypatch.setattr(service, "update", update)
        app = AppTest.from_file(APP, default_timeout=30).run()
        assert not app.exception
        return app, calls
    return go


def html(app):
    return unescape(" ".join(h.proto.body for h in app.get("html")))


def test_page_shows_games_and_empty_messages(run):
    app, _ = run(state())
    assert "Leeds</b><span>" in html(app) and "Nott'm Forest</span>" in html(app) and "<li>Rest favours Leeds</li>" in html(app)
    assert "Leeds win 34%, Draw 33%, Nott'm Forest win 33%" in html(app)
    text = " ".join(i.value for i in app.info)
    assert "No saved predictions yet" in text and "No backtest yet" in text


def test_no_games_message(run):
    app, _ = run(state(games=False))
    assert any("No upcoming games" in i.value for i in app.info)


def test_stale_notice_and_refresh_button(run):
    app, calls = run(state(stale=["results_2627.csv"]))
    assert app.warning
    app.button[0].click().run()
    assert calls == [False, True]


def test_data_failure_shows_an_error_not_a_crash(run):
    app, _ = run(DataUnavailable("offline"))
    assert "offline" in app.error[0].value


def test_scored_prediction_shows_metrics(run):
    tracker.save_predictions(pd.DataFrame([{
        "season": "2526", "home": "Leeds", "away": "Everton",
        "kickoff_utc": pd.Timestamp("2026-01-01T15:00", tz="UTC"), "p_h": .5, "p_d": .3, "p_a": .2}]),
        pd.Timestamp("2025-12-30", tz="UTC"))
    value = state()
    value["matches"] = value["matches"].assign(home_goals=2, away_goals=0)
    app, _ = run(value)
    assert [m.value for m in app.metric] == ["1", "100%", "0.693"]
    assert "<h3>Leeds win</h3>Leeds 2–0 Everton" in html(app) and "✓ Right" in html(app)


def test_backtest_tab(run):
    s = {"n": 380, "log_loss": 1.0, "brier": .6, "accuracy": .5}
    season = {"season": "2526", "model": s, "baseline": s, "bookmaker": s}
    app, _ = run(state(backtest={"final_test": season, "validation": [season | {"season": "2425"}],
                                 "calibration": [{"predicted": .5, "happened": .5, "n": 50}]}))
    assert not app.exception and "Bet365" in html(app) and html(app).count("<td>50%</td>") == 6


def test_rows_have_badges_and_a_chance_bar(run):
    text = html(run(state())[0])
    assert "badges/2.svg" in text  # Leeds
    assert 'class="r-slim" aria-hidden="true"><span class="r-home" style="flex:34 0 0">' in text


def test_club_without_a_badge_gets_a_plain_marker(run):
    value = state()
    value["upcoming"]["home"] = "Atlantis"
    assert "#B9ABA0" in html(run(value)[0])


def test_track_record_can_be_filtered(run):
    tracker.save_predictions(pd.DataFrame([{
        "season": "2526", "home": "Leeds", "away": "Everton",
        "kickoff_utc": pd.Timestamp("2026-01-01T15:00", tz="UTC"), "p_h": .5, "p_d": .3, "p_a": .2}]),
        pd.Timestamp("2025-12-30", tz="UTC"))
    app, _ = run(state())
    app.segmented_control[0].set_value("Wrong").run()
    assert "No predictions here yet" in " ".join(i.value for i in app.info)
    app.segmented_control[0].set_value("Right").run()
    assert "Everton</span></h2>" in html(app)


def test_opened_game_shows_the_numbers_behind_it(run):
    value = state()
    value["upcoming"] = value["upcoming"].assign(elo_home=1600.4, elo_away=1500., home_gf5=1.8, away_gf5=.6)
    text = html(run(value)[0])
    assert "<td>1600</td><td>1500</td>" in text and "<td>1.8</td><td>0.6</td>" in text
    assert "conceded" not in text  # numbers that are missing are left out


def test_names_are_shown_as_text_not_code(run):
    value = state()
    value["upcoming"]["home"] = "<img src=x>"
    app, _ = run(value)
    assert not any("<img src=x>" in h.proto.body for h in app.get("html"))


def test_problems_are_explained_without_hiding_the_page(run):
    tracker.PATH.write_text("")
    app, _ = run(state(save_error="Not saved: close it", awaiting_results=3, unknown=["Atlantis"]))
    text = app.warning[0].value
    assert "Not saved: close it" in text and "3 played games" in text and "Atlantis" in text
    assert "predictions.csv" in app.error[0].value
    assert "Nott'm Forest</span></h2>" in html(app)


def test_game_that_has_kicked_off_is_not_shown_as_upcoming(run):
    value = state()
    value["upcoming"]["kickoff_utc"] = pd.Timestamp("2020-01-01", tz="UTC")
    app, _ = run(value)
    assert any("No upcoming games" in i.value for i in app.info)


def test_online_copy_only_displays(run):
    service.RECORD_HERE.unlink()
    service.LAST_UPDATE.write_text(pd.Timestamp.now(tz="UTC").isoformat())
    app, _ = run(state(stale=["results_2728.csv"]))
    assert not app.button and not app.warning
    assert "Updated " in html(app)


def test_online_copy_says_when_the_daily_update_stopped(run):
    service.RECORD_HERE.unlink()
    service.LAST_UPDATE.write_text("2020-01-01T05:00:00+00:00")
    app, _ = run(state())
    assert "daily update" in app.warning[0].value


def test_times_use_the_visitors_time_zone(run, monkeypatch):
    from streamlit.runtime.context import ContextProxy
    monkeypatch.setattr(ContextProxy, "timezone", property(lambda self: "Asia/Kolkata"))
    assert "01:30" in html(run(state())[0])  # 20:00 UTC
