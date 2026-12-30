import numpy as np
import pandas as pd
import pytest

from matchpredictor.evaluate import bookmaker_probs, calibration_table, score
from matchpredictor.features import FEATURES
from matchpredictor.model import GROUPS, explain, predict, train


def toy(n=600):
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.normal(size=(n, len(FEATURES))), columns=FEATURES)
    df["elo_diff"] *= 100
    noisy = df.elo_diff + rng.normal(scale=60, size=n)
    df["result"] = np.where(noisy > 40, "H", np.where(noisy < -40, "A", "D"))
    return df


def test_scores_by_hand():
    out = score(np.array([[.5, .3, .2], [.1, .2, .7]]), ["H", "D"])
    assert out["log_loss"] == pytest.approx((-np.log(.5) - np.log(.2)) / 2)
    assert out["brier"] == pytest.approx(((.25 + .09 + .04) + (.01 + .64 + .49)) / 2)
    assert out["accuracy"] == 0.5 and out["n"] == 2


@pytest.mark.parametrize("kind", ["logistic", "xgboost"])
def test_probabilities_are_in_h_d_a_order(kind):
    df = toy()
    model = train(df, kind)
    strong, weak = df.iloc[[0]].copy(), df.iloc[[0]].copy()
    strong["elo_diff"], weak["elo_diff"] = 250, -250
    p = predict(model, pd.concat([strong, weak]))
    assert p.shape == (2, 3)
    assert p.sum(axis=1) == pytest.approx([1, 1])
    assert p[0].argmax() == 0 and p[1].argmax() == 2


@pytest.mark.parametrize("kind", ["logistic", "xgboost"])
def test_missing_form_is_accepted(kind):
    df = toy()
    row = df.iloc[[0]].copy()
    row[[c for c in FEATURES if c != "elo_diff"]] = np.nan
    assert np.isfinite(predict(train(df, kind), row)).all()


def test_explain_names_the_favoured_team():
    df = toy()
    row = df.iloc[[0]].copy()
    row["elo_diff"], row["home"], row["away"] = -250, "Leeds", "Arsenal"
    reasons = explain(train(df, "logistic"), row)
    assert 1 <= len(reasons) <= 2
    assert reasons[0] == "Overall strength favours Arsenal"


def test_bookmaker_margin_is_removed():
    p = bookmaker_probs(pd.DataFrame({"odds_h": [1.9], "odds_d": [3.8], "odds_a": [3.8]}))
    assert p[0] == pytest.approx([.5, .25, .25])


def test_calibration_counts_every_probability_once():
    table = calibration_table(np.array([[.5, .3, .2], [.0, .0, 1.]]), ["H", "A"])
    assert sum(r["n"] for r in table) == 6


def test_every_feature_belongs_to_exactly_one_reason():
    grouped = [c for columns in GROUPS.values() for c in columns]
    assert sorted(grouped) == sorted(FEATURES)


def balanced(**values):
    row = pd.DataFrame([{c: 0. for c in FEATURES} | {"home_rest": 7., "away_rest": 7.}])
    return row.assign(home="Leeds", away="Arsenal", **values)


class Always:
    """A model that likes the home side whenever anything is not typical."""
    typical_ = pd.Series({c: 1. for c in FEATURES})

    def predict_proba(self, x):
        up = .02 * (x.to_numpy() != 1).sum(axis=1)
        return np.column_stack([.4 + up, np.full(len(x), .2), .4 - up])


def test_reasons_that_contradict_the_facts_are_not_given():
    # equal rest, away side stronger and in better form: none may be credited to Leeds
    row = balanced(elo_diff=-50., away_gf5=2., away_sotf5=5.)
    assert explain(Always(), row) == ["No single factor stands out"]


def test_reason_given_when_facts_agree():
    assert "Rest favours Leeds" in explain(Always(), balanced(away_rest=3.))
