"""Save predictions before kickoff and score them afterwards."""
import os
import shutil
from pathlib import Path

import pandas as pd

from matchpredictor.model import CLASSES

PATH = Path(__file__).resolve().parent.parent / "data" / "predictions.csv"
KEY = ["season", "home", "away"]  # each pairing happens once per season at each ground
COLUMNS = KEY + ["kickoff_utc", "p_h", "p_d", "p_a", "predicted_at"]


class RecordError(RuntimeError):
    """The saved predictions could not be read or written."""


def load() -> pd.DataFrame:
    if not PATH.exists():
        return pd.DataFrame(columns=COLUMNS)
    try:
        df = pd.read_csv(PATH, dtype={"season": str})[COLUMNS]
        for column in ("kickoff_utc", "predicted_at"):
            df[column] = pd.to_datetime(df[column], utc=True, format="ISO8601")
    except (OSError, ValueError, KeyError) as error:
        raise RecordError(
            f"{PATH.name} can't be read; it may have been edited or damaged. The previous "
            f"version is {_backup().name} in the same folder. ({error})") from error
    return df


def _backup() -> Path:
    return PATH.with_name(f"{PATH.stem}.backup.csv")


def save_predictions(predictions: pd.DataFrame, now: pd.Timestamp) -> None:
    """Add or update predictions, but only for matches that have not kicked off."""
    new = predictions[predictions.kickoff_utc > now].copy()
    if new.empty:
        return
    new["predicted_at"] = now
    old = load()
    replaced = set(new[KEY].itertuples(index=False, name=None))
    kept = old[[k not in replaced for k in old[KEY].itertuples(index=False, name=None)]]
    out = pd.concat([kept, new[COLUMNS]]) if len(kept) else new[COLUMNS]
    try:
        PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PATH.with_suffix(".tmp")
        out.sort_values(["kickoff_utc", "home"]).to_csv(tmp, index=False)
        if PATH.exists():
            shutil.copyfile(PATH, _backup())
        os.replace(tmp, PATH)
    except OSError as error:
        raise RecordError(
            f"Predictions were not saved. If {PATH.name} is open in Excel, close it and "
            f"reload this page. ({error})") from error


def score_saved(matches: pd.DataFrame) -> pd.DataFrame:
    """Saved predictions with the real result and a status of pending, correct or wrong."""
    saved = load()
    results = matches[KEY + ["result", "odds_h", "odds_d", "odds_a"]]
    df = saved.merge(results, on=KEY, how="left")
    if df.empty:
        return df.assign(pick=[], status=[])
    df["pick"] = [CLASSES[i] for i in df[["p_h", "p_d", "p_a"]].to_numpy().argmax(axis=1)]
    df["status"] = "pending"
    played = df.result.notna()
    df.loc[played, "status"] = (df.pick == df.result)[played].map({True: "correct", False: "wrong"})
    return df
