# Study Guide: Understanding the Match Outcome Predictor

You don't need to master any of this. Aim to explain each idea in your own words. The hours are rough guesses for a beginner; skip what you know.

**Short on time?** Do the topics marked with a star. They are the heart of the project.

| # | Topic | Rough time | Helps with plan task |
|---|---|---|---|
| 1 | Python basics | 4-6 h | All |
| 2 | pandas | 4 h | 1, 3 |
| 3 | Probability basics | 1 h | 4 |
| 4 | ★ Machine learning basics | 3-4 h | 4 |
| 5 | ★ Elo ratings | 30 min | 2 |
| 6 | ★ Features and data leakage | 1 h | 3 |
| 7 | ★ Logistic regression | 1-2 h | 4 |
| 8 | XGBoost | 1-2 h | 4 |
| 9 | ★ Judging predictions | 2 h | 4, 5 |
| 10 | Streamlit | 1 h | 6 |

---

## 1. Python basics
Functions, lists, dictionaries, loops, imports, and reading an error message.
- Study: [Kaggle Learn: Python](https://www.kaggle.com/learn/python)
- You're ready when you can write a function that takes two scores and returns `"H"`, `"D"` or `"A"`.

## 2. pandas
pandas handles tables in Python. Each row of ours is one match.
- Focus on: filtering, sorting, `groupby`, `rolling` (last 5 games) and `shift` (exclude the current game).
- Study: [Kaggle Learn: Pandas](https://www.kaggle.com/learn/pandas), then the [pandas windowing guide](https://pandas.pydata.org/docs/user_guide/window.html)
- You're ready when you can calculate a team's average goals over its previous 5 games.

## 3. Probability basics
Home 50%, draw 27%, away 23% means that over 100 similar games, about 27 would be draws. So a "wrong" result doesn't prove a prediction was bad.
- Odds also contain probabilities: decimal odds of 2.00 mean about 1 / 2.00 = 50%, before removing the bookmaker's margin.

## 4. ★ Machine learning basics
The model sees old matches (**features**) and their results (**labels**), and learns the pattern. We then test it on matches it has never seen.
- Focus on: classification, training vs test data, overfitting.
- Study: [Kaggle Learn: Intro to Machine Learning](https://www.kaggle.com/learn/intro-to-machine-learning)
- Key point here: we train on the past and test on the future. Mixing the seasons randomly would be cheating.

## 5. ★ Elo ratings
Each team has a strength number. Beat a strong team and you gain a lot; beat a weak one and you gain a little.

Worked example, ignoring home advantage: a 1600 team plays a 1500 team.
- Expected score = 1 / (1 + 10^((1500 - 1600) / 400)) = **0.64**
- With K = 20, a win gives +20 x (1 - 0.64) = **+7.2** points; a loss gives 20 x (0 - 0.64) = **-12.8**.
- Study: [Elo rating system](https://en.wikipedia.org/wiki/Elo_rating_system)

## 6. ★ Features and data leakage
A feature is a clue given to the model, such as recent form. **Leakage** is accidentally giving it a clue from the future.

Example: predicting a 10 January game using the season's final average goals. That average includes games played after 10 January, so the test score looks great and real predictions fail.
- Study: [Kaggle: Data Leakage](https://www.kaggle.com/code/alexisbcook/data-leakage)
- You're ready when you can explain why shots from the match itself can't be used to predict that match.

## 7. ★ Logistic regression
It gives each feature a weight, adds them up and turns the total into probabilities. Despite the name, it predicts categories. The reel mentions *linear* regression, which predicts plain numbers and suits win/draw/loss less well.
- Study: [scikit-learn: Logistic regression](https://scikit-learn.org/stable/modules/linear_model.html#logistic-regression)
- Focus on the idea, not the formulas.

## 8. XGBoost
It builds many small decision trees, each one correcting the mistakes of those before it. It can find more complex patterns but overfits more easily, so it may not beat logistic regression on a few thousand matches.
- Study: [XGBoost: Introduction to Boosted Trees](https://xgboost.readthedocs.io/en/stable/tutorials/model.html)

## 9. ★ Judging predictions
- **Accuracy:** how often the most likely outcome happened. Simple, but ignores confidence.
- **Log loss:** punishes being confidently wrong. If the real result was given 50%, the penalty is 0.69; if it was given 10%, it is 2.30. Lower is better.
- **Brier score:** the squared distance between probabilities and what happened. Lower is better.
- **Calibration:** when the model says 60%, does it happen about 60% of the time?
- **Baseline:** a simple method we must beat for the model to be worth using.
- Study: [scikit-learn: Probability calibration](https://scikit-learn.org/stable/modules/calibration.html)

Real example: in 2025/26, Bet365's favourite won only 49% of games. That is why we don't promise 80% accuracy.

## 10. Streamlit
It turns a Python script into a web page without HTML or JavaScript.
- Study: [Streamlit: Get started](https://docs.streamlit.io/get-started)

---

## Suggested order

1. **First:** topics 3, 4 and 5, enough to follow the plan.
2. **Next:** topics 6, 7 and 9, the core of the project.
3. **Then:** topics 2 and 8.
4. **When we reach the web page:** topic 10.

Do topic 1 before everything else if you're new to Python.

## Check yourself

1. Why do we test on later seasons instead of random matches?
2. Why is "last 5 games" calculated without the current game?
3. Two models are both 50% accurate. How could one still be better?
4. Why compare with bookmaker odds but not give them to the model?
5. What would you suspect if our model reached 75% accuracy?

<details>
<summary>Answers</summary>

1. In real use we only know the past, so the test should work the same way.
2. The current game's result isn't known before kickoff; including it is leakage.
3. Its probabilities may be more trustworthy, giving a lower log loss.
4. They are a strong yardstick, and leaving them out shows what our own model learned.
5. Leakage. Even Bet365 managed 49-60% over the last four full seasons.
</details>
