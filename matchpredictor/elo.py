"""Elo team-strength ratings."""
import pandas as pd

START = 1500.0
K = 20.0
HOME_ADVANTAGE = 60.0
SEASON_REGRESSION = 0.25  # share of the gap to 1500 closed between seasons
SCORE = {"H": 1.0, "D": 0.5, "A": 0.0}


def _new_season(ratings: dict, teams: set) -> dict:
    """Pull ratings towards 1500; promoted clubs inherit the relegated clubs' average."""
    if not ratings:
        return {t: START for t in teams}
    relegated = [r for t, r in ratings.items() if t not in teams]
    entry = sum(relegated) / len(relegated) if relegated else START
    before = {t: ratings.get(t, entry) for t in teams}
    return {t: r + SEASON_REGRESSION * (START - r) for t, r in before.items()}


def _run(matches: pd.DataFrame):
    ratings, pre = {}, []
    season = None
    squads = {s: set(g.home) | set(g.away) for s, g in matches.groupby("season")}
    for m in matches.itertuples():
        if m.season != season:
            season = m.season
            ratings = _new_season(ratings, squads[season])
        home, away = ratings[m.home], ratings[m.away]
        pre.append((home, away))
        if m.result in SCORE:
            expected = 1 / (1 + 10 ** ((away - home - HOME_ADVANTAGE) / 400))
            change = K * (SCORE[m.result] - expected)
            ratings[m.home] += change
            ratings[m.away] -= change
    return pre, ratings


def add_elo(matches: pd.DataFrame) -> pd.DataFrame:
    """Add each team's rating as it stood before the match. Rows must be in date order."""
    pre, _ = _run(matches)
    out = matches.copy()
    out[["elo_home", "elo_away"]] = pre
    return out


def current_ratings(matches: pd.DataFrame) -> dict:
    return _run(matches)[1]
