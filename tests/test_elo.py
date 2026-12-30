import pandas as pd
import pytest

from matchpredictor.elo import add_elo, current_ratings


def matches(rows):
    df = pd.DataFrame(rows, columns=["season", "date", "home", "away", "result"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_start_equal_and_points_are_exchanged():
    m = matches([("1617", "2016-08-13", "A", "B", "H")])
    out = add_elo(m)
    assert out.loc[0, ["elo_home", "elo_away"]].tolist() == [1500, 1500]
    r = current_ratings(m)
    # home expectation with +60 points = 0.5855, so a win earns 20 * 0.4145
    assert r["A"] - 1500 == pytest.approx(8.290, abs=0.001)
    assert r["A"] + r["B"] == pytest.approx(3000)


def test_own_result_does_not_change_pre_match_rating():
    rows = [("1617", "2016-08-13", "A", "B", "H"), ("1617", "2016-08-20", "B", "A", "H")]
    changed = [rows[0], rows[1][:4] + ("A",)]
    pd.testing.assert_frame_equal(
        add_elo(matches(rows))[["elo_home", "elo_away"]],
        add_elo(matches(changed))[["elo_home", "elo_away"]])


def test_new_season_regresses_and_promoted_club_gets_relegated_average():
    rows = [("1617", "2016-08-13", "A", "B", "H"), ("1617", "2016-08-20", "A", "C", "H"),
            ("1718", "2017-08-13", "A", "D", "H"), ("1718", "2017-08-14", "B", "D", "H")]
    m = matches(rows)
    end = current_ratings(m[m.season == "1617"])
    out = add_elo(m)
    assert out.elo_home[2] == pytest.approx(1500 + 0.75 * (end["A"] - 1500))
    # C went down, D came up
    assert out.elo_away[2] == pytest.approx(1500 + 0.75 * (end["C"] - 1500))


def test_unplayed_match_gets_rating_but_changes_nothing():
    m = matches([("1617", "2016-08-13", "A", "B", "H"), ("1617", "2016-08-20", "A", "B", None)])
    assert add_elo(m).elo_home[1] == pytest.approx(current_ratings(m.iloc[:1])["A"])
    assert current_ratings(m) == current_ratings(m.iloc[:1])
