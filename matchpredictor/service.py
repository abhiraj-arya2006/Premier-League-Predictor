"""Everything the web page needs, in one call."""
import json

import pandas as pd

from matchpredictor import tracker
from matchpredictor.data import DATA_DIR, FIXTURE_COLUMNS, DataUnavailable, load_fixtures, load_matches
from matchpredictor.evaluate import REPORT, training_rows
from matchpredictor.features import build_features
from matchpredictor.model import explain, predict, train

# This file is never uploaded. A copy of the project without it only displays what
# the daily job saved, so there is always just one track record.
RECORD_HERE = DATA_DIR.parent / "record-here.txt"
LAST_UPDATE = DATA_DIR / "last_update.txt"


def note_update() -> None:
    LAST_UPDATE.write_text(pd.Timestamp.now(tz="UTC").isoformat(), encoding="utf-8")


def last_update() -> pd.Timestamp | None:
    """When the daily job last finished without problems."""
    try:
        return pd.Timestamp(LAST_UPDATE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def next_games(fixtures: pd.DataFrame, now: pd.Timestamp) -> pd.DataFrame:
    """Games that are the next one for both teams.

    Later games are left out because the teams' form will have changed by then.
    """
    future = fixtures[fixtures.kickoff_utc > now].sort_values("kickoff_utc", kind="stable")
    busy, keep = set(), []
    for f in future.itertuples():
        if f.home not in busy and f.away not in busy:
            keep.append(f.Index)
        busy |= {f.home, f.away}
    return future.loc[keep]


def load_backtest() -> dict | None:
    return json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.exists() else None


def update(refresh: bool, now: pd.Timestamp | None = None, record: bool = True) -> dict:
    """Load data, retrain on every result so far, predict the next games and save them.

    With `record` off, only saved data is read and nothing is downloaded or saved.
    `now` is only passed by tests; normally the clock is read again just before
    saving, so a slow download can't let a prediction in after kickoff.
    """
    def clock():
        return now if now is not None else pd.Timestamp.now(tz="UTC")

    matches = load_matches(refresh, offline=not record)
    fixtures_error = None
    try:
        fixtures = load_fixtures(refresh, set(matches.home) | set(matches.away),
                                 offline=not record)
    except DataUnavailable as error:
        fixtures_error = str(error)
        fixtures = pd.DataFrame(columns=FIXTURE_COLUMNS + ["season"])
        fixtures["kickoff_utc"] = pd.to_datetime(fixtures.kickoff_utc, utc=True)
    fixtures_stale = fixtures.attrs.get("stale", [])
    features = build_features(matches, fixtures)

    backtest = load_backtest()
    chosen = backtest["chosen"] if backtest else {"kind": "logistic", "params": {}}
    model = train(training_rows(features), chosen["kind"], **chosen["params"])

    key = ["season", "home", "away"]
    waiting = features[features.result.isna()].drop(
        columns=["kickoff_utc", "round", "finished"], errors="ignore")
    upcoming = next_games(fixtures, clock())[key + ["kickoff_utc", "round"]].merge(waiting, on=key)
    save_error = None
    if len(upcoming):
        upcoming[["p_h", "p_d", "p_a"]] = predict(model, upcoming)
        upcoming["reasons"] = [explain(model, upcoming.iloc[[i]]) for i in range(len(upcoming))]
        if record and fixtures_stale:
            save_error = ("Predictions were not saved to the track record, because kickoff times "
                          "couldn't be checked.")
        elif record:
            try:
                tracker.save_predictions(upcoming, clock())
            except tracker.RecordError as error:
                save_error = str(error)

    awaiting = features.result.isna()
    if "finished" in features:
        over = features.kickoff_utc < clock() - pd.Timedelta(hours=3)  # the feed can lag too
        awaiting &= features.finished.eq(True) | over
    return {
        "matches": matches,
        "upcoming": upcoming,
        "latest_result": matches.date.max(),
        "stale": matches.attrs.get("stale", []) + fixtures_stale,
        "unknown": fixtures.attrs.get("unknown", []),
        "awaiting_results": int(awaiting.sum()),
        "fixtures_error": fixtures_error,
        "save_error": save_error,
        "backtest": backtest,
    }
