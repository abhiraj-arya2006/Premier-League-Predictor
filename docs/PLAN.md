# Premier League Match Outcome Predictor: Project Plan

Status: **built** (approved 30 December 2026)

> Changes made while building: recent points were dropped as an input because Elo already covers results, the backtest score was the same without them, and they made the "Why" text misleading. The model is retrained from the results on each update instead of being saved to a file. `matchpredictor/service.py` was added to connect the parts.

**Goal:** a local web page showing home win / draw / away win probabilities for upcoming Premier League games, with an honest record of how past predictions turned out.

**Architecture:** match results are downloaded and saved locally, then turned into pre-match features. A trained model converts those into three probabilities. A Streamlit page shows them and saves each one before kickoff so it can be scored later.

**Tech stack:** Python 3.12, pandas, scikit-learn, XGBoost, requests, pytest (all installed); Streamlit (to install).

---

## 1. Design

### What you will see

```
Upcoming | Track record | How good is it?
-----------------------------------------
Leeds vs Everton              Fri 1 Jan
Home 41%  |  Draw 28%  |  Away 31%
Why: better recent form, home advantage
```
(Numbers above are an illustration, not a prediction.)

- **Upcoming:** next round's games, probabilities and main reasons.
- **Track record:** saved predictions compared with real results.
- **How good is it?:** backtest results against a simple baseline and the bookmaker.
- **Refresh button:** fetches new results and updates the predictions.

### Data (checked on 30 December 2026)

| Source | Used for | What I found |
|---|---|---|
| football-data.co.uk | Results, shots, corners, odds | 2016/17 to 2025/26 complete (380 games each), 170 games so far in 2026/27; no gaps in shots, corners or Bet365 odds |
| Fantasy Premier League feed | Upcoming fixtures, kickoff times | 210 games were still marked unfinished |

Things the build must handle:
- football-data.co.uk refuses many simultaneous downloads, so files are fetched one at a time.
- Five current clubs are named differently in the two sources (for example "Spurs" and "Tottenham").
- Expected goals (xG) exist only for this season, so version one uses shots on target instead.

### Target to aim for

Log loss is the main score: **lower is better**, and it punishes confident wrong predictions.

| Season | Simple baseline: log loss / accuracy | Bet365: log loss / accuracy |
|---|---|---|
| 2022/23 | 1.051 / 48% | 0.966 / 56% |
| 2023/24 | 1.053 / 46% | 0.909 / 60% |
| 2024/25 | 1.082 / 41% | 0.971 / 54% |
| 2025/26 | 1.085 / 43% | 1.019 / 49% |
| 2026/27 so far | 1.091 / 42% | 1.031 / 48% |

The baseline gives every game the historical home/draw/away percentages.

**Success:** beat the baseline on 2025/26 and get close to Bet365. Beating Bet365 is not expected. A result far better than Bet365 would be treated as a bug, most likely leaked future information.

### Approaches considered

1. **Classifier on match features (chosen):** closest to the reel and good for learning the full machine learning process.
2. **Goals model (Poisson):** also gives scorelines; a good version two.
3. **Command-line script only:** quicker, but less pleasant to use every week.

### Not in version one

Injuries, lineups, transfers, cup games, scorelines, online hosting and betting advice. Rest days count league games only, because cup games are not in the data.

---

## 2. Skills from skillsdirectory.com

I read these pages. All four show a grade A security score, but that is the site's own automated scan. Each is a short set of written instructions.

| Skill | Used in | What it contributes |
|---|---|---|
| [Match Prediction](https://www.skillsdirectory.com/skills/aicodedecode-match-prediction) | Tasks 2, 4 | Elo ratings, walk-forward testing, odds as benchmark (the end of the page is Pro-only) |
| [Feature Engineering](https://www.skillsdirectory.com/skills/amey-thakur-feature-engineering) | Task 3 | Only use what was known before kickoff; same code for training and live use |
| [Calibrate Probabilities](https://www.skillsdirectory.com/skills/danieltomaro13-calibrate-probabilities) | Task 4 | Checking that "70%" really happens about 70% of the time |
| [Building Streamlit Dashboards](https://www.skillsdirectory.com/skills/iusztinpaul-building-streamlit-dashboards) | Task 6 | Cards, metrics and page layout |

The site's one-click install needs a paid Pro account. It isn't needed: the guidance that matters is already in the tasks below, so **nothing has to be installed**.

Skipped: the site's football betting and odds skills (wrong purpose) and its general XGBoost and scikit-learn skills (they add little here).

Already installed skills to use while building: test-driven development, verification before completion, and dataviz for the charts.

---

## 3. Rules for every task

- A feature may use only information from **before** that match's date.
- Outcome order is always `H, D, A`. Probabilities for a match add up to 1.
- Bookmaker odds are never a model input.
- 2025/26 is the final exam: it is never used to choose the model. (It was scored twice; see the README.)
- Tests use small made-up data and never the internet.
- Each task starts with failing tests, then the code, then passing tests (`python -m pytest -q`).

### Files

```
app.py                      web page
matchpredictor/data.py      download, save and clean data
matchpredictor/elo.py       team strength ratings
matchpredictor/features.py  pre-match features
matchpredictor/model.py     train, predict, explain
matchpredictor/evaluate.py  scores and backtest
matchpredictor/tracker.py   save and score live predictions
tests/                      one test file per module
data/  models/              downloaded data, trained model
```

---

## 4. Tasks

### Task 1: Data
**Produces:** `load_matches(refresh: bool) -> DataFrame` with `season, date, home, away, home_goals, away_goals, result, home_sot, away_sot, odds_h, odds_d, odds_a`, and `load_fixtures(refresh: bool) -> DataFrame` with `round, kickoff_utc, home, away`.

- [ ] Test: both date styles (`13/08/16`, `21/08/2026`) parse day-first.
- [ ] Test: "Spurs", "Man Utd", "Hull City", "Coventry City" and "Ipswich Town" map to the results-file names; an unknown club is reported on the page and given a promoted-club rating.
- [ ] Test: fixtures without a kickoff time (postponed) are left out.
- [ ] Test: if a download fails, the saved copy is used and the data is flagged as old.
- [ ] Implement with one download at a time, a 5-second connection limit, and only the current season re-downloaded on refresh.
- [ ] Check: 380 games in each of the ten full seasons.

### Task 2: Team strength (Elo)
**Produces:** `add_elo(matches) -> DataFrame`, adding `elo_home, elo_away` as they stood **before** each match.

- [ ] Test: two new teams both start at 1500; the winner gains exactly what the loser drops.
- [ ] Test: changing a match's result does not change that match's own pre-match ratings.
- [ ] Implement with K = 20 and home advantage = 60 points as starting values. Between seasons, move ratings 25% back towards 1500. Promoted clubs start at the average rating of the clubs that went down.
- [ ] Check: the current top five looks sensible to a football fan.

### Task 3: Features
**Produces:** `build_features(matches, fixtures=None) -> DataFrame`, using one code path for old and upcoming games.

Features: Elo difference; and for each team over its last 5 games: points, goals for, goals against, shots on target for and against; plus rest days (maximum 14).

- [ ] Test: averages for a hand-calculated six-game example match.
- [ ] Test (leakage): altering a match and everything after it leaves that match's features unchanged.
- [ ] Test: an upcoming fixture gets the same features as if it were a past match.
- [ ] Test: a promoted club with no history does not crash and gets missing values.

### Task 4: Model and backtest
**Produces:** `train(features, kind) -> model`, `predict(model, features) -> array (n, 3)`, `explain(model, row) -> list[str]`, `score(probs, results) -> dict`, and the command `python -m matchpredictor.evaluate`.

- [ ] Test: log loss, Brier score and accuracy against hand-calculated values.
- [ ] Test: columns are in `H, D, A` order and rows add up to 1.
- [ ] Use 2016/17 only to warm up the ratings.
- [ ] Walk forward: train on all earlier seasons, then predict 2022/23, 2023/24 and 2024/25 in turn.
- [ ] Compare logistic regression with a small XGBoost model (shallow trees, few settings). Lowest average log loss wins; if they are within 0.005, choose logistic regression because it is simpler.
- [ ] Check calibration; add a correction only if it improves the walk-forward seasons.
- [ ] Score the winner once on 2025/26 beside the baseline and Bet365, then retrain on everything to date.
- [ ] `explain`: set each feature to its typical value and report the two that move the favourite's probability most.

### Task 5: Track record
**Produces:** `save_predictions(predictions, now)`, `score_saved(matches) -> DataFrame`, stored in `data/predictions.csv`.

- [ ] Test: a prediction can be updated before kickoff but never added or changed after it.
- [ ] Test: a rescheduled match keeps one record, not two.
- [ ] Test: unplayed matches show as "pending" and don't count towards the score.

### Task 6: Web page
**Produces:** `app.py`, started with `python -m streamlit run app.py`.

- [ ] Install Streamlit.
- [ ] Build the three tabs and Refresh button, showing kickoffs in your computer's time zone.
- [ ] Show the date of the newest result, and a notice when old data is in use.
- [ ] Show a clear message when there are no upcoming games or no scored predictions yet.
- [ ] Test the page with Streamlit's own test tool, then check it in a real browser.

### Task 7: Finish
- [ ] Run all tests and a full refresh from an empty data folder.
- [ ] Write a README: how to run it, how it works, real backtest numbers and limits.

---

## 5. Most likely problems

| Problem | What should happen |
|---|---|
| Results site is down or slow to update | Use saved data and say how old it is |
| Match postponed or moved | It disappears or moves; no duplicate record |
| Newly promoted club | Sensible starting rating, no crash |
| App opened after kickoff | No prediction recorded for that match |
| Model looks too good | Investigate for leaked future information |

## 6. Decisions for you

1. Build it as described, or change something?
2. Is it OK to install Streamlit when we reach Task 6?
