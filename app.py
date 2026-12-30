"""Premier League match outcome predictor. Run: python -m streamlit run app.py"""
from zoneinfo import ZoneInfo

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from matchpredictor import service, theme, tracker
from matchpredictor.data import DataUnavailable
from matchpredictor.evaluate import baseline_probs, bookmaker_probs, score

st.set_page_config(page_title="Premier League predictor", page_icon=":material/sports_soccer:",
                   layout="wide")

CLASSES = ["H", "D", "A"]
WHO = {"model": ("Our model", "Results, goals, shots on target and rest days"),
       "bookmaker": ("Bet365", "The bookmaker's odds, turned into chances"),
       "baseline": ("Simple baseline", "The same average chances for every game")}
FACTS = (("Strength rating (Elo)", "elo_{}", "{:.0f}"),
         ("Goals scored, last 5", "{}_gf5", "{:.1f}"),
         ("Goals conceded, last 5", "{}_ga5", "{:.1f}"),
         ("Shots on target, last 5", "{}_sotf5", "{:.1f}"),
         ("Shots on target faced, last 5", "{}_sota5", "{:.1f}"))


@st.cache_data(ttl=300, show_spinner="Updating predictions...")
def get_state(version: int, _refresh: bool, record: bool) -> dict:
    return service.update(_refresh, record=record)


def local(ts: pd.Timestamp):
    try:
        zone = ZoneInfo(st.context.timezone)  # the visitor's, not the server's
    except (TypeError, ValueError, KeyError):
        zone = None  # unknown, so this computer's
    return ts.to_pydatetime().astimezone(zone)


def full_day(ts: pd.Timestamp) -> str:
    t = local(ts)
    return f"{t:%A} {t.day} {t:%B}"


def whole_percentages(p) -> list[int]:
    """Round to whole numbers that still add up to 100."""
    raw = np.asarray(p, dtype=float) * 100
    out = np.floor(raw).astype(int)
    for i in np.argsort(out - raw)[: 100 - out.sum()]:
        out[i] += 1
    return out.tolist()


def favourite(game) -> int:
    return int(np.argmax([game.p_h, game.p_d, game.p_a]))


def percentages(game) -> list[int]:
    return whole_percentages([game.p_h, game.p_d, game.p_a])


def outcome(game, i: int) -> str:
    return (f"{game.home} win", "Draw", f"{game.away} win")[i]


def game_list(games: pd.DataFrame, group: str, right, panel) -> str:
    """The reader's list, with a heading for each day. The first game starts open."""
    days = [full_day(k) for k in games.kickoff_utc]
    out = []
    for i, (g, heading) in enumerate(zip(games.itertuples(), days)):
        if i == 0 or heading != days[i - 1]:
            out.append(theme.day(heading, days.count(heading)))
        out.append(theme.item(group, i == 0, f"{local(g.kickoff_utc):%H:%M}",
                              theme.teams(g.home, g.away, favourite(g)), right(g), panel(g),
                              under=theme.slim_bar(percentages(g))))
    return theme.reader("".join(out))


def match_facts(game) -> list[tuple]:
    facts = []
    for name, column, style in FACTS:
        pair = [getattr(game, column.format(side), None) for side in ("home", "away")]
        if all(pd.notna(v) for v in pair):
            facts.append((name, *(style.format(v) for v in pair)))
    return facts


def show_upcoming(state) -> None:
    games = state["upcoming"]
    games = games[games.kickoff_utc > pd.Timestamp.now(tz="UTC")]
    if games.empty:
        st.info("No upcoming games with a confirmed kickoff time yet.")
        return
    st.html(theme.key("Percentages, with kickoffs in your local time"))

    def panel(g):
        detail = f"{full_day(g.kickoff_utc)}, {local(g.kickoff_utc):%H:%M}"
        if pd.notna(getattr(g, "round", None)):
            detail += f", round {int(g.round)}"
        return (theme.head(theme.versus(g.home, g.away), detail) + '<div class="r-body">'
                + theme.chances(g.home, g.away, percentages(g), favourite(g))
                + theme.reasons(g.reasons) + theme.facts(g.home, g.away, match_facts(g))
                + "<p>This can still change with new results. It locks at kickoff.</p></div>")

    st.html(game_list(games, "upcoming", lambda g: theme.chips(percentages(g)), panel))


def show_record(state) -> None:
    try:
        record = tracker.score_saved(state["matches"])
    except tracker.RecordError as error:
        st.error(str(error))
        return
    if record.empty:
        st.info("No saved predictions yet. They are saved automatically before each kickoff.")
        return

    done = record[record.status != "pending"].sort_values("kickoff_utc", ascending=False)
    pending = record[record.status == "pending"].sort_values("kickoff_utc")
    if done.empty:
        st.markdown(f"{len(record)} predictions saved. Scores appear once results are in.")
    else:
        ours = score(done[["p_h", "p_d", "p_a"]].to_numpy(dtype=float), done.result)
        history = state["matches"][state["matches"].season < done.season.min()]
        base = score(baseline_probs(history, len(done)), done.result)
        a, b, c = st.columns(3)
        a.metric("Predictions scored", ours["n"])
        b.metric("Favourite was right", f"{ours['accuracy']:.0%}")
        c.metric("Log loss (lower is better)", f"{ours['log_loss']:.3f}")
        note = f"Simple baseline on the same games: {base['log_loss']:.3f}."
        if done[["odds_h", "odds_d", "odds_a"]].notna().all(axis=None):
            note += f" Bet365: {score(bookmaker_probs(done), done.result)['log_loss']:.3f}."
        if len(done) < 50:
            note += " Too few games to judge the model yet; expect big swings."
        st.caption(note)

    matches = state["matches"]
    goals = {}
    if "home_goals" in matches:
        goals = {(m.season, m.home, m.away): f"{m.home} {m.home_goals}–{m.away_goals} {m.away}"
                 for m in matches[matches.season.isin(done.season)].itertuples()}

    def panel(g):
        if g.status == "pending":
            after = "<p>Waiting for the result. The prediction locks at kickoff.</p>"
        else:
            after = theme.result(outcome(g, CLASSES.index(g.result)),
                                 goals.get((g.season, g.home, g.away), ""), g.status)
        saved = local(g.predicted_at)
        return (theme.head(theme.versus(g.home, g.away),
                           f"Saved {saved.day} {saved:%b}, {saved:%H:%M}")
                + '<div class="r-body">'
                + theme.chances(g.home, g.away, percentages(g), favourite(g)) + after + "</div>")

    shown = pd.concat([part for part in (done, pending) if len(part)])
    if len(done):
        choice = st.segmented_control("Show", ["All", "Right", "Wrong", "Pending"], default="All",
                                      label_visibility="collapsed")
        status = {"Right": "correct", "Wrong": "wrong", "Pending": "pending"}.get(choice)
        shown = shown[shown.status == status] if status else shown
    if shown.empty:
        st.info("No predictions here yet.")
        return
    st.html(theme.key("Kickoffs in your local time"))
    st.html(game_list(shown, "record", lambda g: theme.tag(g.status), panel))


def show_quality(state) -> None:
    report = state["backtest"]
    if not report:
        st.info("No backtest yet. Run this in a terminal: python -m matchpredictor.evaluate")
        return

    final = report["final_test"]
    label = lambda s: f"20{s[:2]}/{s[2:]}"
    seasons = report["validation"] + [final]

    def panel(r):
        last = r is final
        about = ("This season wasn't used to choose the model." if last
                 else "This season was used to help choose the model.")
        return (theme.head(label(r["season"]) + (" final test" if last else ""),
                           f"{r['model']['n']} games")
                + '<div class="r-body">'
                + theme.score_table([(*WHO[k], f"{r[k]['accuracy']:.0%}", f"{r[k]['log_loss']:.3f}")
                                     for k in WHO])
                + f"<br><p>{about} Log loss also checks confidence: being sure and wrong "
                "costs the most.</p></div>")

    st.html(theme.reader(theme.day("Our model by season") + "".join(
        theme.item("season", r is final, "", f"<b>{label(r['season'])}</b>",
                   f'<span class="r-tag">{r["model"]["accuracy"]:.0%} right</span>', panel(r))
        for r in reversed(seasons)), short=True))

    rows = pd.DataFrame([
        {"Season": label(r["season"]), "Who": name, "Log loss": r[k]["log_loss"],
         "Accuracy": r[k]["accuracy"]}
        for r in seasons for k, (name, _) in WHO.items()])
    names = [name for name, _ in WHO.values()]
    left, right = st.columns(2)
    with left.container(border=True, key="seasons_chart"):
        st.markdown("#### Log loss by season")
        st.caption("Further left is better. The simple baseline is what any model should beat.")
        st.altair_chart(alt.Chart(rows).mark_point(size=130, filled=True, opacity=1).encode(
            x=alt.X("Log loss:Q", title="Log loss", scale=alt.Scale(zero=False, padding=20),
                    axis=alt.Axis(format=".2f", tickCount=5)),
            y=alt.Y("Season:N", title=None),
            color=alt.Color("Who:N", legend=alt.Legend(orient="top", title=None),
                            scale=alt.Scale(domain=names, range=[theme.HOME, theme.AWAY, "#8F8579"])),
            shape=alt.Shape("Who:N", scale=alt.Scale(domain=names,
                                                     range=["circle", "diamond", "square"])),
            tooltip=["Season", "Who", alt.Tooltip("Log loss", format=".3f"),
                     alt.Tooltip("Accuracy", title="Favourite right", format=".0%")],
        ).properties(height=300, background="#FFFFFF"), width="stretch")
    with right.container(border=True, key="calibration_chart"):
        st.markdown("#### Can you trust the percentages?")
        st.caption("When it says 65%, it should happen about 65% of the time. Dots on the line mean it does.")
        bins = pd.DataFrame([b for b in report["calibration"] if b["n"] >= 20])
        line = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(
            color=theme.MUTED, strokeDash=[4, 4], strokeWidth=1).encode(x="x:Q", y="y:Q")
        dots = alt.Chart(bins).mark_circle(size=130, opacity=1, color=theme.HOME).encode(
            x=alt.X("predicted:Q", title="Model said", axis=alt.Axis(format="%", tickCount=5)),
            y=alt.Y("happened:Q", title="Actually happened", axis=alt.Axis(format="%", tickCount=5)),
            tooltip=[alt.Tooltip("predicted", title="Model said", format=".0%"),
                     alt.Tooltip("happened", title="Happened", format=".0%"),
                     alt.Tooltip("n", title="Predictions")])
        st.altair_chart((line + dots).properties(height=300, background="#FFFFFF"), width="stretch")

    with st.expander("Log loss as a table"):
        st.dataframe(rows.pivot(index="Season", columns="Who", values="Log loss")[names]
                     .style.format("{:.3f}"), width="stretch")
    with st.expander("How it was tested, and its limits"):
        st.markdown(
            "- The three earlier seasons were used to choose the model. Each season was predicted "
            "using only the seasons before it.\n"
            f"- {label(final['season'])} was scored twice: recent points were removed as an input "
            "after the first run, because they made the explanations misleading. The score went "
            "from 1.034 to 1.036.\n"
            "- The model doesn't know about injuries, lineups, transfers, managers or cup games.\n"
            "- Results can take a day or more to appear in the source data.")


def problems(state, record: bool, updated) -> list[str]:
    out = []
    if not record:
        if updated is None or pd.Timestamp.now(tz="UTC") - updated > pd.Timedelta(hours=36):
            out.append("The daily update hasn't finished recently, so this page may be out of date.")
    elif state["stale"]:
        out.append("Couldn't download the latest data, so older saved data is being used. "
                   "Try again in a few minutes.")
    if state["fixtures_error"]:
        out.append(f"Upcoming games are unavailable. {state['fixtures_error']}")
    if state["awaiting_results"]:
        n = state["awaiting_results"]
        out.append(f"{n} played game{'s are' if n > 1 else ' is'} not in the results yet, "
                   "so predictions don't include them.")
    if state["unknown"]:
        out.append(f"No past results found for {', '.join(state['unknown'])}, so a typical promoted-club "
                   "rating is used. If the club has played here before, add its name to TEAM_NAMES "
                   "in matchpredictor/data.py.")
    if state["save_error"]:
        out.append(state["save_error"])
    return out


def main() -> None:
    st.html(theme.CSS)
    record = service.RECORD_HERE.exists()  # otherwise the page only displays
    with st.container(horizontal=True, horizontal_alignment="distribute",
                      vertical_alignment="center"):
        st.title("Premier League predictor", anchor=False, width="content")
        refresh = record and st.button("Refresh data", type="primary")
    version = st.session_state.setdefault("version", 0)
    if refresh:
        version = st.session_state.version = version + 1
        get_state.clear()
    try:
        state = get_state(version, refresh, record)
    except (DataUnavailable, ValueError) as error:
        st.error(f"Could not load the data. {error}")
        return

    latest = state["latest_result"]
    updated = None if record else service.last_update()
    facts = [f"Results up to {latest.day} {latest:%B %Y}",
             f"{len(state['matches']):,} matches since 2016/17",
             "For learning, not betting advice"]
    if updated is not None:
        facts.insert(1, f"Updated {full_day(updated)}, {local(updated):%H:%M}")
    st.html(theme.meta(facts))
    notice = st.empty()  # always present, so the tabs keep their place when it fills
    messages = problems(state, record, updated)
    if messages:
        notice.warning("\n\n".join(messages))
    upcoming, history, quality = st.tabs(["Upcoming", "Track record", "How good is it?"])
    with upcoming:
        show_upcoming(state)
    with history:
        show_record(state)
    with quality:
        show_quality(state)


main()
