"""Pre-match features. Every value uses only games played before the match."""
import pandas as pd

from matchpredictor.elo import add_elo

WINDOW = 5
MAX_REST = 14
# Points are left out: Elo already covers results, and adding them did not improve the backtest.
FORM = ["gf5", "ga5", "sotf5", "sota5"]
FEATURES = (["elo_diff"] + [f"home_{c}" for c in FORM + ["rest"]]
            + [f"away_{c}" for c in FORM + ["rest"]])


def _fixture_rows(matches: pd.DataFrame, fixtures: pd.DataFrame) -> pd.DataFrame:
    """Upcoming fixtures in the same shape as matches, without a result."""
    rows = fixtures.copy()
    london = rows.kickoff_utc.dt.tz_convert("Europe/London")
    rows["date"] = london.dt.tz_localize(None).dt.normalize()
    played = set(zip(matches.season, matches.home, matches.away))
    keep = [k not in played for k in zip(rows.season, rows.home, rows.away)]
    return rows[keep]


def _last_five(s: pd.Series) -> pd.Series:
    """Average of the last five games that have a result, before each row."""
    average = s.dropna().rolling(WINDOW, min_periods=1).mean()
    return average.reindex(s.index).ffill().shift(1)


def _team_form(df: pd.DataFrame) -> pd.DataFrame:
    """One row per team per match, with form from that team's previous games."""
    sides = []
    for side, other in (("home", "away"), ("away", "home")):
        sides.append(pd.DataFrame({
            "match": df.index, "side": side, "team": df[side], "date": df.date,
            "gf5": df[f"{side}_goals"], "ga5": df[f"{other}_goals"],
            "sotf5": df[f"{side}_sot"], "sota5": df[f"{other}_sot"]}))
    long = pd.concat(sides).sort_values(["date", "match"], kind="stable").reset_index(drop=True)
    long[FORM] = long[FORM].astype(float)
    by_team = long.groupby("team")
    form = by_team[FORM].transform(_last_five)
    long["rest"] = by_team.date.diff().dt.days.clip(upper=MAX_REST)
    long[FORM] = form
    return long


def build_features(matches: pd.DataFrame, fixtures: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add FEATURES to every match. Upcoming fixtures are included with no result."""
    df = matches
    if fixtures is not None and len(fixtures):
        df = pd.concat([df, _fixture_rows(matches, fixtures)], ignore_index=True)
    df = add_elo(df.sort_values("date", kind="stable").reset_index(drop=True))
    df["elo_diff"] = df.elo_home - df.elo_away
    form = _team_form(df)
    for side in ("home", "away"):
        part = form[form.side == side].set_index("match")[FORM + ["rest"]]
        df = df.join(part.add_prefix(f"{side}_"))
    return df
