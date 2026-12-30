"""The look of the page: colours, the stylesheet and the HTML pieces it styles.

Fonts and Streamlit's own colours are set in .streamlit/config.toml.

Each page is a reader: a list on the left and the chosen item on the right. It is
built from <details> elements that share a name, so the browser keeps one open at
a time without reloading. On a phone the chosen item opens under its row instead.
"""
from html import escape

from matchpredictor.clubs import badge_url, colours

INK, MUTED, RULE = "#231E1A", "#6A5F57", "#E3D3C6"
SAND, PETAL, WELL = "#E6C2AA", "#EDDCD2", "#FAEADC"
# Home and away stay distinct for colour-blind readers; the draw is a pale middle.
HOME, DRAW, AWAY = "#00806B", "#E6C2AA", "#B5491B"
OUTCOMES = (("home", "Home win"), ("draw", "Draw"), ("away", "Away win"))
RIGHT, WRONG = "#17663A", "#9C2A1B"

CSS = f"""
<style>
.block-container {{ max-width: 1240px; padding-top: 4.5rem; padding-bottom: 4rem; }}
.stApp h1 {{ font-size: 38px; font-weight: 600; }}
.stApp [data-testid="stCaptionContainer"] {{ opacity: 1; color: {MUTED}; }}
[data-testid="stBaseButton-primary"] {{ box-shadow: 3px 3px 0 rgba(35,30,26,.18); }}

[role="tablist"] {{ gap: 6px; }}
[role="tab"] {{ background: #FFF9F4; padding: 9px 20px; border-radius: 8px 8px 0 0; }}
[role="tab"] p {{ font-size: 16px; font-weight: 500; }}
[role="tab"][aria-selected="true"] {{ background: {INK}; border-radius: 0; padding-right: 30px;
  clip-path: polygon(0 0, calc(100% - 15px) 0, 100% 15px, 100% 100%, 0 100%); }}
[role="tab"][aria-selected="true"] p {{ color: #FFF1E6; }}
[role="tab"]:focus-visible {{ outline: 3px solid {AWAY}; outline-offset: -3px; }}

.st-key-seasons_chart, .st-key-calibration_chart, [data-testid="stExpander"] details {{ background: #FFF; }}

.r-meta {{ display: flex; flex-wrap: wrap; gap: 4px 28px; font-size: 14px; color: {MUTED}; }}
.r-home {{ background: {HOME}; color: #FFF; }} .r-draw {{ background: {DRAW}; color: {INK}; }}
.r-away {{ background: {AWAY}; color: #FFF; }}
.r-key {{ display: flex; flex-wrap: wrap; gap: 4px 18px; font-size: 14px; color: {MUTED}; }}
.r-key i {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 7px;
  vertical-align: -1px; }}

/* The panel floats beside the list, so the height must leave room for the tallest one. */
.r-reader {{ position: relative; min-height: 760px; color: {INK}; font-variant-numeric: tabular-nums; }}
.r-short {{ min-height: 440px; }}
.r-short .r-item > summary {{ grid-template-columns: minmax(0, 1fr) auto; }}
.r-time:empty {{ display: none; }}
.r-list {{ width: 36%; max-height: 900px; overflow-y: auto; background: #FFF; border-radius: 12px;
  padding: 6px 12px 12px; box-shadow: 3px 3px 0 rgba(35,30,26,.08); }}
.r-day {{ display: flex; justify-content: space-between; align-items: baseline; padding: 14px 8px 6px;
  font-family: 'Rokkitt', serif; font-size: 19px; font-weight: 600; }}
.r-day span {{ font-family: 'Asap', sans-serif; font-size: 13.5px; font-weight: 400; color: {MUTED}; }}
.r-item > summary {{ display: grid; grid-template-columns: 46px minmax(0, 1fr) auto; gap: 10px;
  align-items: center; padding: 9px 10px; border-radius: 8px; cursor: pointer; list-style: none; }}
.r-item > summary::-webkit-details-marker {{ display: none; }}
.r-item > summary:hover {{ background: {WELL}; }}
.r-item > summary:focus-visible {{ outline: 2px solid {INK}; outline-offset: -2px; }}
.r-item[open] > summary {{ background: {SAND}; box-shadow: 0 2px 0 rgba(35,30,26,.2); }}
.r-time {{ font-size: 13.5px; color: {MUTED}; }} .r-item[open] .r-time {{ color: {INK}; }}
.r-teams {{ font-size: 15.5px; line-height: 1.32; }} .r-teams span, .r-teams b {{ display: block; }}
.r-teams b, .r-tag b {{ font-weight: 700; }}
.r-club {{ display: inline-block; width: 11px; height: 13px; margin-right: 7px; vertical-align: -1px;
  border: 1px solid rgba(35,30,26,.45); border-radius: 2px 2px 5px 5px; }}
.r-badge {{ display: inline-block; width: 20px; height: 20px; margin-right: 8px; object-fit: contain;
  vertical-align: -4px; }}
.r-teams .r-club {{ margin: 0 12px 0 4px; }}
.r-head h2 span {{ white-space: nowrap; }}
.r-head .r-badge {{ width: 42px; height: 42px; margin: 0 10px 0 0; vertical-align: middle; }}
.r-slim {{ grid-column: 2 / -1; display: flex; gap: 2px; height: 5px; margin-top: -3px; }}
.r-slim span {{ min-width: 2px; border-radius: 1px; }}
.r-item[open] > summary .r-slim .r-draw {{ background: #FFF6EE; }}
.r-chips {{ display: flex; gap: 4px; }}
.r-chips span {{ width: 36px; padding: 3px 0; border-radius: 6px; text-align: center; font-size: 13px;
  font-weight: 600; }}
.r-chips .r-draw {{ box-shadow: inset 0 0 0 1px rgba(35,30,26,.18); }}
.r-tag {{ font-size: 14px; font-weight: 600; color: {MUTED}; white-space: nowrap; }}
.r-tag.r-ok {{ color: {RIGHT}; }} .r-tag.r-no {{ color: {WRONG}; }}
.r-item[open] > summary .r-tag {{ color: {INK}; }}

.r-panel {{ position: absolute; top: 0; right: 0; width: calc(64% - 24px); background: #FFF;
  border-radius: 12px; overflow: hidden; box-shadow: 3px 3px 0 rgba(35,30,26,.08); }}
.r-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
  gap: 6px 28px; background: {PETAL}; border-bottom: 1px solid #A3958B; padding: 18px 24px; }}
.r-head h2 {{ font-family: 'Rokkitt', serif; font-size: 32px; font-weight: 600; line-height: 1.1;
  margin: 0; padding: 0; }}
.r-head div {{ font-size: 15px; }}
.r-body {{ padding: 24px; font-size: 15px; line-height: 1.5; }}
.r-body p {{ margin: 0; color: {MUTED}; font-size: 14px; }}
.r-big {{ display: grid; align-items: end; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
.r-big div {{ color: {MUTED}; font-size: 15px; }}
.r-big strong {{ display: block; font-family: 'Rokkitt', serif; font-size: 78px; font-weight: 400;
  line-height: .95; letter-spacing: -.02em; }}
.r-big small {{ font-size: 30px; }}
.r-big .r-pick {{ color: {INK}; font-weight: 600; }} .r-big .r-pick strong {{ font-weight: 700; }}
.r-bar {{ display: flex; gap: 3px; height: 26px; margin: 14px 0 22px; }}
.r-bar span {{ min-width: 2px; border-radius: 2px; }}
.r-well {{ background: {WELL}; border-radius: 12px; padding: 16px 20px; margin-bottom: 14px; }}
.r-well ul {{ margin: 4px 0 0; padding-left: 20px; }}
.r-well h3 {{ font-family: 'Rokkitt', serif; font-size: 36px; font-weight: 600; line-height: 1.1;
  margin: 2px 0; padding: 0; }}
.r-table {{ width: 100%; border-collapse: collapse; color: {INK}; margin-top: 8px; }}
.r-table th, .r-table td {{ text-align: right; padding: 6px 0 6px 14px; border: 0;
  border-top: 1px solid #DCC8B8; font-weight: 400; }}
.r-table th:first-child {{ text-align: left; padding-left: 0; }}
.r-table thead th {{ border: 0; font-weight: 600; vertical-align: bottom; }}
.r-table td {{ font-weight: 600; }}
.r-score td {{ font-family: 'Rokkitt', serif; font-size: 25px; }}
.r-score .r-us th {{ font-weight: 700; }}
.r-score small {{ display: block; color: {MUTED}; font-size: 13.5px; font-weight: 400; }}

@media (max-width: 1200px) {{ .r-short {{ min-height: 500px; }} }}
@media (min-width: 961px) {{ .r-item[open] > summary {{ pointer-events: none; }} }}
@media (max-width: 960px) {{
  .stApp h1 {{ font-size: 30px; }}
  [role="tablist"] {{ gap: 4px; }}
  [role="tab"] {{ padding: 8px 10px; }} [role="tab"] p {{ font-size: 15px; }}
  [role="tab"][aria-selected="true"] {{ padding-right: 18px; }}
  .r-reader, .r-short {{ min-height: 0; }}
  .r-list {{ width: auto; max-height: none; padding: 4px 8px 10px; }}
  .r-panel {{ position: static; width: auto; margin: 6px 0 12px; border: 1px solid {RULE}; box-shadow: none; }}
  .r-head {{ padding: 12px 16px; }} .r-head h2 {{ font-size: 24px; }}
  .r-body {{ padding: 16px; }} .r-big strong {{ font-size: 50px; }} .r-big small {{ font-size: 20px; }}
  .r-big div {{ font-size: 13.5px; }} .r-head .r-badge {{ width: 30px; height: 30px; margin-right: 6px; }} .r-well {{ padding: 14px; }}
}}
</style>
"""


def meta(items: list[str]) -> str:
    return '<div class="r-meta">' + "".join(f"<span>{escape(i)}</span>" for i in items) + "</div>"


def key(note: str) -> str:
    """What the colours mean, in the order the percentages appear."""
    swatches = "".join(f'<span><i class="r-{css}"></i>{name}</span>' for css, name in OUTCOMES)
    return f'<div class="r-key">{swatches}<span>{escape(note)}</span></div>'


def day(text: str, games: int = 0) -> str:
    count = f"<span>{games} game{'s' if games > 1 else ''}</span>" if games else ""
    return f'<div class="r-day">{escape(text)}{count}</div>'


def reader(items: str, short: bool = False) -> str:
    return f'<div class="r-reader{" r-short" if short else ""}"><div class="r-list">{items}</div></div>'


def item(group: str, chosen: bool, left: str, name: str, right: str, panel: str,
         under: str = "") -> str:
    """A row in the list, and the panel it opens. All but `group` and `left` are HTML."""
    return (f'<details class="r-item" name="{group}"{" open" if chosen else ""}><summary>'
            f'<span class="r-time">{escape(left)}</span><span class="r-teams">{name}</span>{right}{under}'
            f'</summary><div class="r-panel">{panel}</div></details>')


def club(name: str) -> str:
    """The club's badge, or its colours if we have no badge for it."""
    if url := badge_url(name):
        return f'<img class="r-badge" src="{url}" alt="">'
    first, second = colours(name)
    return (f'<i class="r-club" aria-hidden="true" '
            f'style="background:linear-gradient(90deg,{first} 50%,{second} 50%)"></i>')


def slim_bar(pcts: list[int]) -> str:
    """The same split as the big bar, small enough to compare games down the list."""
    parts = "".join(f'<span class="r-{css}" style="flex:{n} 0 0"></span>'
                    for (css, _), n in zip(OUTCOMES, pcts))
    return f'<span class="r-slim" aria-hidden="true">{parts}</span>'


def teams(home: str, away: str, pick: int) -> str:
    """Both names, with the predicted winner in bold."""
    return "".join(f"<b>{club(n)}{escape(n)}</b>" if pick == i else f"<span>{club(n)}{escape(n)}</span>"
                   for i, n in ((0, home), (2, away)))


def chips(pcts: list[int]) -> str:
    return '<span class="r-chips">' + "".join(
        f'<span class="r-{css}">{n}</span>' for (css, _), n in zip(OUTCOMES, pcts)) + "</span>"


def tag(status: str) -> str:
    text, css = {"correct": ("✓ Right", " r-ok"), "wrong": ("✗ Wrong", " r-no")}.get(
        status, ("Pending", ""))
    return f'<span class="r-tag{css}">{text}</span>'


def versus(home: str, away: str) -> str:
    return f"<span>{club(home)}{escape(home)}</span> v <span>{club(away)}{escape(away)}</span>"


def head(title: str, detail: str) -> str:
    """The panel's heading. `title` is HTML."""
    return f'<div class="r-head"><h2>{title}</h2><div>{escape(detail)}</div></div>'


def chances(home: str, away: str, pcts: list[int], pick: int) -> str:
    """The three big percentages over one proportional bar."""
    names = (f"{home} win", "Draw", f"{away} win")
    numbers = "".join(f'<div{" class=r-pick" if i == pick else ""}>{escape(name)}'
                      f"<strong>{n}<small>%</small></strong></div>"
                      for i, (name, n) in enumerate(zip(names, pcts)))
    spoken = ", ".join(f"{name} {n}%" for name, n in zip(names, pcts))
    bar = "".join(f'<span class="r-{css}" style="flex:{n} 0 0"></span>'
                  for (css, _), n in zip(OUTCOMES, pcts))
    return (f'<div class="r-big">{numbers}</div>'
            f'<div class="r-bar" role="img" aria-label="{escape(spoken)}">{bar}</div>')


def reasons(items: list[str]) -> str:
    return ('<div class="r-well">Why the model leans this way<ul>'
            + "".join(f"<li>{escape(r)}</li>" for r in items) + "</ul></div>")


def facts(home: str, away: str, rows: list[tuple]) -> str:
    if not rows:
        return ""
    body = "".join(f"<tr><th>{escape(name)}</th><td>{escape(h)}</td><td>{escape(a)}</td></tr>"
                   for name, h, a in rows)
    return (f'<div class="r-well"><table class="r-table"><thead><tr><th></th><th>{escape(home)}</th>'
            f"<th>{escape(away)}</th></tr></thead><tbody>{body}</tbody></table></div>")


def result(title: str, detail: str, status: str) -> str:
    return (f'<div class="r-well">Actual result<h3>{escape(title)}</h3>{escape(detail)} '
            f"{tag(status)}</div>")


def score_table(rows: list[tuple]) -> str:
    """Rows of (name, explanation, favourite right, log loss); the first is our model."""
    body = "".join(
        f'<tr{" class=r-us" if i == 0 else ""}><th>{escape(name)}<small>{escape(about)}</small></th>'
        f"<td>{right}</td><td>{loss}</td></tr>" for i, (name, about, right, loss) in enumerate(rows))
    return ('<table class="r-table r-score"><thead><tr><th></th><th>Favourite was right</th>'
            f"<th>Log loss (lower is better)</th></tr></thead><tbody>{body}</tbody></table>")
