"""Train, predict and explain."""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from matchpredictor.features import FEATURES

CLASSES = ["H", "D", "A"]
DEFAULTS = {
    "logistic": {"C": 0.1},
    "xgboost": {"n_estimators": 100, "max_depth": 2, "learning_rate": 0.05},
}
GROUPS = {
    "Overall strength favours": ["elo_diff"],
    "Recent goals and shots favour": ["home_gf5", "home_ga5", "away_gf5", "away_ga5",
                                      "home_sotf5", "home_sota5", "away_sotf5", "away_sota5"],
    "Rest favours": ["home_rest", "away_rest"],
}
MIN_EFFECT = 0.01  # smaller shifts in probability are not worth mentioning


def train(df: pd.DataFrame, kind: str, **params):
    settings = DEFAULTS[kind] | params
    if kind == "logistic":
        model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                              LogisticRegression(max_iter=2000, **settings))
    else:
        model = XGBClassifier(objective="multi:softprob", subsample=0.8, colsample_bytree=0.8,
                              min_child_weight=10, random_state=0, n_jobs=2, **settings)
    model.fit(df[FEATURES].astype(float), df.result.map(CLASSES.index).astype(int))
    model.typical_ = df[FEATURES].astype(float).median()
    return model


def predict(model, df: pd.DataFrame) -> np.ndarray:
    """Probabilities with columns in H, D, A order."""
    return np.asarray(model.predict_proba(df[FEATURES].astype(float)), dtype=float)


def _facts(row: pd.Series) -> dict:
    """The home side's plain advantage behind each reason (negative: away side's)."""
    return {
        "Overall strength favours": [row.elo_diff],
        "Recent goals and shots favour": [
            (row.home_gf5 - row.home_ga5) - (row.away_gf5 - row.away_ga5),
            (row.home_sotf5 - row.home_sota5) - (row.away_sotf5 - row.away_sota5)],
        "Rest favours": [row.home_rest - row.away_rest],
    }


def explain(model, row: pd.DataFrame) -> list[str]:
    """The two factors that shift the home-versus-away balance most.

    Each group of features is set to its typical value; the change in
    (home win - away win) shows how much it mattered and whom it favours.
    A reason is only given if the plain numbers point the same way.
    """
    def balance(x):
        p = predict(model, x)[0]
        return p[0] - p[2]

    base, facts = balance(row), _facts(row.iloc[0])
    effects = []
    for label, columns in GROUPS.items():
        neutral = row.copy()
        neutral[columns] = model.typical_[columns].to_numpy(dtype=float)
        effect = base - balance(neutral)
        agrees = [fact * effect for fact in facts[label]]
        if abs(effect) >= MIN_EFFECT and min(agrees) >= 0 and max(agrees) > 0:
            effects.append((effect, label))
    effects.sort(key=lambda e: -abs(e[0]))
    return [f"{label} {row['home' if effect > 0 else 'away'].iloc[0]}"
            for effect, label in effects[:2]] or ["No single factor stands out"]
