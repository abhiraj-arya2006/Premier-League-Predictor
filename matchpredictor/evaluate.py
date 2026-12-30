"""Score predictions and run the backtest: python -m matchpredictor.evaluate"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from matchpredictor.data import load_matches
from matchpredictor.features import build_features
from matchpredictor.model import CLASSES, predict, train

REPORT = Path(__file__).resolve().parent.parent / "models" / "backtest.json"
WARM_UP = "1617"                       # only used to settle the ratings
VALIDATION = ["2223", "2324", "2425"]  # used to choose the model
FINAL_TEST = "2526"                    # scored once, after choosing
SIMPLER_WINS_WITHIN = 0.005
CANDIDATES = [("logistic", {"C": c}) for c in (0.003, 0.01, 0.1)] + [
    ("xgboost", {"n_estimators": n, "max_depth": d}) for n in (60, 120) for d in (2, 3)]


def _outcomes(results) -> np.ndarray:
    return np.array([CLASSES.index(r) for r in results])


def score(probs: np.ndarray, results) -> dict:
    y = _outcomes(results)
    picked = np.clip(probs[np.arange(len(y)), y], 1e-15, 1)
    return {"n": len(y),
            "log_loss": float(-np.log(picked).mean()),
            "brier": float(((probs - np.eye(3)[y]) ** 2).sum(axis=1).mean()),
            "accuracy": float((probs.argmax(axis=1) == y).mean())}


def bookmaker_probs(df: pd.DataFrame) -> np.ndarray:
    inverse = 1 / df[["odds_h", "odds_d", "odds_a"]].to_numpy(dtype=float)
    return inverse / inverse.sum(axis=1, keepdims=True)


def baseline_probs(history: pd.DataFrame, n: int) -> np.ndarray:
    rates = history.result.value_counts(normalize=True)[CLASSES].to_numpy()
    return np.tile(rates, (n, 1))


def calibration_table(probs: np.ndarray, results) -> list[dict]:
    """How often things given a certain probability really happened."""
    happened = np.eye(3)[_outcomes(results)].ravel()
    given = probs.ravel()
    bins = np.minimum((given * 10).astype(int), 9)
    return [{"predicted": float(given[bins == b].mean()),
             "happened": float(happened[bins == b].mean()),
             "n": int((bins == b).sum())} for b in range(10) if (bins == b).any()]


def training_rows(features: pd.DataFrame) -> pd.DataFrame:
    return features[features.result.notna() & (features.season > WARM_UP)]


def season_predictions(features, season, kind, params) -> tuple[np.ndarray, pd.DataFrame]:
    """Train on every earlier season, then predict this one."""
    rows = training_rows(features)
    test = rows[rows.season == season]
    return predict(train(rows[rows.season < season], kind, **params), test), test


def _temper(p, t):
    q = p ** t
    return q / q.sum(axis=1, keepdims=True)


def temperature_gain(folds: list) -> float:
    """Log-loss gain from rescaling confidence, fitted only on earlier folds."""
    gains = []
    for i in range(1, len(folds)):
        earlier = np.vstack([p for p, _ in folds[:i]])
        results = [r for _, t in folds[:i] for r in t.result]
        best = min(np.arange(0.7, 1.31, 0.05),
                   key=lambda t: score(_temper(earlier, t), results)["log_loss"])
        p, test = folds[i]
        gains.append(score(p, test.result)["log_loss"]
                     - score(_temper(p, best), test.result)["log_loss"])
    return float(np.mean(gains))


def choose(rows: list[dict]) -> dict:
    best = min(rows, key=lambda r: r["log_loss"])
    simple = min((r for r in rows if r["kind"] == "logistic"), key=lambda r: r["log_loss"])
    return simple if simple["log_loss"] - best["log_loss"] <= SIMPLER_WINS_WITHIN else best


def compare(features, season, kind, params) -> dict:
    p, test = season_predictions(features, season, kind, params)
    history = features[features.season < season]
    return {"season": season, "model": score(p, test.result),
            "baseline": score(baseline_probs(history, len(test)), test.result),
            "bookmaker": score(bookmaker_probs(test), test.result)}


def run_backtest(features: pd.DataFrame) -> dict:
    rows = []
    for kind, params in CANDIDATES:
        folds = [season_predictions(features, s, kind, params) for s in VALIDATION]
        losses = [score(p, t.result)["log_loss"] for p, t in folds]
        rows.append({"kind": kind, "params": params, "log_loss": float(np.mean(losses))})
    chosen = choose(rows)
    kind, params = chosen["kind"], chosen["params"]
    folds = [season_predictions(features, s, kind, params) for s in VALIDATION]
    return {
        "chosen": {"kind": kind, "params": params},
        "candidates": rows,
        "temperature_gain": temperature_gain(folds),
        "calibration": calibration_table(np.vstack([p for p, _ in folds]),
                                         [r for _, t in folds for r in t.result]),
        "validation": [compare(features, s, kind, params) for s in VALIDATION],
        "final_test": compare(features, FINAL_TEST, kind, params),
    }


def main():
    report = run_backtest(build_features(load_matches()))
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for r in sorted(report["candidates"], key=lambda r: r["log_loss"]):
        print(f"{r['log_loss']:.4f}  {r['kind']} {r['params']}")
    print("Chosen:", report["chosen"])
    print(f"Gain from confidence correction: {report['temperature_gain']:+.4f}")
    for r in report["validation"] + [report["final_test"]]:
        print(r["season"], "  ".join(
            f"{who} {r[who]['log_loss']:.3f}/{r[who]['accuracy']:.0%}"
            for who in ("model", "baseline", "bookmaker")))
    for b in report["calibration"]:
        print(f"said {b['predicted']:.0%}  happened {b['happened']:.0%}  (n={b['n']})")


if __name__ == "__main__":
    main()
