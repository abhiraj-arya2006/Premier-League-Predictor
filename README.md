# Premier League Match Outcome Predictor

Predicts home win / draw / away win chances for upcoming Premier League games, explains why, and keeps an honest record of how it does. For learning, not betting advice.

## Run it

```powershell
python -m pip install -r requirements.txt
```

```powershell
python -m streamlit run app.py
```

The page opens at http://localhost:8501. Press **Refresh data** after each round to fetch new results, retrain and predict the next games.

Old data is also downloaded again automatically when you open the page.

While this computer keeps the record (see "Going live"), predictions are saved only while the app is open, and only for games that are next for both teams. So open it **after one round finishes and before the next one starts**. They live in `data/predictions.csv`, which can't be recreated: keep it, and don't edit it. The previous version is kept beside it as `predictions.backup.csv`.

## Going live

Two parts: GitHub runs the update once a day, and Streamlit Community Cloud shows the page.

- `.github/workflows/daily.yml` runs `python -m matchpredictor.daily` every morning, then saves the new data and predictions back to the project. GitHub marks the run as failed if something couldn't be updated.
- A copy of the project **without** `record-here.txt` only displays: it downloads nothing, saves nothing and has no Refresh button. That file is never uploaded, so the online page is display-only.
- Once the daily job works online, delete `record-here.txt` here too. Otherwise this computer and GitHub keep two different track records.

## How it works

1. **Data:** results since 2016/17 from football-data.co.uk, fixtures from the Fantasy Premier League feed.
2. **Team strength:** an Elo rating updated after every match.
3. **Features:** rating difference, plus each team's last-five averages for goals and shots on target (for and against) and rest days. Only information from before kickoff is used.
4. **Model:** logistic regression. It was compared with XGBoost on three seasons and did better.
5. **Track record:** each prediction is saved before kickoff, locked, then scored.

## The page

The look comes from the "Fixture reader" design made in Kombai. Colours, styles and layout are in `matchpredictor/theme.py`; club badges are listed in `matchpredictor/clubs.py` (a club that isn't listed gets a plain marker). Badges load from the Premier League's server, so they need an internet connection. Fonts are in `.streamlit/config.toml` and load from Google Fonts.

## Results

Log loss (lower is better) / how often the favourite was right:

| Season | This model | Simple baseline | Bet365 |
|---|---|---|---|
| 2022/23 | 0.977 / 53% | 1.051 / 48% | 0.966 / 56% |
| 2023/24 | 0.920 / 58% | 1.053 / 46% | 0.909 / 60% |
| 2024/25 | 0.978 / 54% | 1.082 / 41% | 0.971 / 54% |
| **2025/26 (final test)** | **1.036 / 48%** | 1.085 / 43% | 1.019 / 49% |

The first three seasons were used to choose the model. The final test was scored twice: one input (recent points) was removed after the first run because it made the explanations misleading. That choice was based on the first three seasons; the final-test score went from 1.034 to 1.036.

### Tried and not kept: expected goals (xG)

Tested on 30 December 2026 with Understat's xG for 2019/20 to 2024/25. Last-five averages of xG for and against were compared with the current inputs on 2022/23 to 2024/25 (2024/25 up to 11 April, where the xG data ends). The rule, set beforehand, was to keep xG only if it improved average log loss by at least 0.002.

| Inputs (C = 0.1) | Log loss |
|---|---|
| **Current** | **0.9599** |
| Current plus xG | 0.9609 |
| xG instead of goals | 0.9620 |
| xG instead of goals and shots | 0.9626 |

The differences are small enough to be chance, so this shows no benefit rather than proving xG is useless. 2025/26 was not used. Longer averages were not tried.

Rebuild these numbers:

```powershell
python -m matchpredictor.evaluate
```

## Limits

- It doesn't know about injuries, lineups, transfers, managers or cup games.
- Results can take a day or more to appear in the source, so the page tells you when played games are missing.
- If a newly promoted club has a different name in the two sources, the page shows a notice naming it and uses a typical promoted-club rating. Fix it by adding the name to `TEAM_NAMES` in `matchpredictor/data.py`.

## Credits and ownership

The MIT licence covers this project's code only.

- **Club badges** are trademarks of their clubs. They load from the Premier League's server, are not stored here, and are used only to identify the teams.
- **Match results and odds** come from [football-data.co.uk](https://football-data.co.uk), and fixtures from the Fantasy Premier League feed. They belong to their owners.

This is a non-commercial learning project. It is not affiliated with or endorsed by the Premier League, any club or any bookmaker.

## Tests

```powershell
python -m pytest -q
```
