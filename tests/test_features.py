import pandas as pd
import pytest

from matchpredictor.features import FEATURES, build_features

COLS = ["season", "date", "home", "away", "home_goals", "away_goals", "result",
        "home_sot", "away_sot"]


def make(rows):
    df = pd.DataFrame(rows, columns=COLS)
    df["date"] = pd.to_datetime(df["date"])
    return df


def history():
    return make([
        ("2627", "2026-08-01", "A", "E", 9, 0, "H", 9, 1),
        ("2627", "2026-08-08", "C", "A", 0, 2, "A", 2, 5),
        ("2627", "2026-08-15", "A", "D", 1, 1, "D", 4, 4),
        ("2627", "2026-08-22", "B", "A", 3, 0, "H", 6, 1),
        ("2627", "2026-08-29", "A", "C", 2, 1, "H", 5, 3),
        ("2627", "2026-09-05", "D", "A", 0, 1, "A", 2, 3),
        ("2627", "2026-09-15", "A", "B", 0, 0, "D", 1, 1),
    ])


def test_last_five_averages_by_hand():
    row = build_features(history()).iloc[6]
    assert row.home_gf5 == pytest.approx(6 / 5)          # 2,1,0,2,1
    assert row.home_ga5 == pytest.approx(5 / 5)          # 0,1,3,1,0
    assert row.home_sotf5 == pytest.approx(18 / 5)       # 5,4,1,5,3
    assert row.home_sota5 == pytest.approx(17 / 5)       # 2,4,6,3,2
    assert row.home_rest == 10
    assert row.away_rest == 14                           # B last played 24 days ago
    assert row.away_gf5 == pytest.approx(3)


def test_changing_this_and_later_matches_leaves_features_alone():
    before = history()
    after = before.copy()
    after.loc[4:, ["home_goals", "away_goals", "home_sot", "away_sot"]] = 7
    after.loc[4:, "result"] = "A"
    a, b = build_features(before), build_features(after)
    pd.testing.assert_frame_equal(a.loc[:4, FEATURES], b.loc[:4, FEATURES])
    assert not a.loc[5, FEATURES].equals(b.loc[5, FEATURES])


def test_upcoming_fixture_gets_same_features_as_a_past_match():
    h = history()
    fixtures = pd.DataFrame({
        "season": ["2627"], "finished": [False], "fixture_id": [1], "round": [7], "home": ["A"], "away": ["B"],
        "kickoff_utc": pd.to_datetime(["2026-09-15T19:00:00Z"], utc=True)})
    past = build_features(h).iloc[[6]][FEATURES].reset_index(drop=True)
    upcoming = build_features(h.iloc[:6], fixtures)
    upcoming = upcoming[upcoming.result.isna()][FEATURES].reset_index(drop=True)
    pd.testing.assert_frame_equal(past, upcoming)


def test_late_kickoff_uses_uk_date():
    fixtures = pd.DataFrame({
        "season": ["2627"], "finished": [False], "fixture_id": [1], "round": [7], "home": ["A"], "away": ["B"],
        "kickoff_utc": pd.to_datetime(["2026-09-14T23:30:00Z"], utc=True)})
    out = build_features(history().iloc[:6], fixtures)
    assert out[out.result.isna()].date.iloc[0] == pd.Timestamp("2026-09-15")


def test_fixture_already_in_results_is_not_duplicated():
    fixtures = pd.DataFrame({
        "season": ["2627"], "finished": [False], "fixture_id": [1], "round": [7], "home": ["A"], "away": ["B"],
        "kickoff_utc": pd.to_datetime(["2026-09-15T14:00:00Z"], utc=True)})
    assert len(build_features(history(), fixtures)) == 7


def test_new_club_has_missing_form_not_a_crash():
    row = build_features(history()).iloc[0]
    assert pd.isna(row.home_gf5) and row.elo_diff == 0


def pending(rows):
    df = pd.DataFrame(rows, columns=["season", "home", "away", "kickoff_utc"])
    df["kickoff_utc"] = pd.to_datetime(df.kickoff_utc, utc=True)
    return df.assign(fixture_id=range(len(df)), round=1, finished=True)


def test_games_awaiting_results_count_for_rest_but_not_form():
    h = history().iloc[:6]
    waiting = pending([("2627", "A", t, f"2026-09-{d}T14:00Z")
                       for t, d in (("B", 10), ("C", 14), ("D", 18), ("E", 22), ("F", 26), ("G", 29))])
    out = build_features(h, waiting)
    last = out[out.away == "G"].iloc[0]
    assert last.home_rest == 3
    assert last.home_gf5 == pytest.approx(6 / 5)  # still the last five games with results


def test_new_season_fixture_between_same_teams_is_kept_and_ratings_regress():
    h = history()
    out = build_features(h, pending([("2728", "A", "B", "2027-08-14T14:00Z")]))
    new = out[out.season == "2728"]
    assert len(new) == 1
    from matchpredictor.elo import current_ratings
    r = current_ratings(h)
    assert new.elo_diff.iloc[0] == pytest.approx(0.75 * (r["A"] - r["B"]))
