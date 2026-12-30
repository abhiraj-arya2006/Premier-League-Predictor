"""Download, save and clean match results and upcoming fixtures."""
import io
import json
import os
import time
from pathlib import Path

import pandas as pd
import requests

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RESULTS_URL = "https://football-data.co.uk/mmz4281/{}/E0.csv"
FPL_URL = "https://fantasy.premierleague.com/api/"
SESSION = requests.Session()  # one reused connection: the results site limits new ones
FIRST_SEASON = 2016
GAMES_PER_SEASON = 380
RESULTS_MAX_AGE = 6 * 3600   # seconds before an unfinished season is downloaded again
FIXTURES_MAX_AGE = 3600      # kickoff times move, and the prediction lock relies on them
FIXTURE_COLUMNS = ["fixture_id", "round", "kickoff_utc", "home", "away", "finished"]

COLUMNS = {
    "Date": "date", "HomeTeam": "home", "AwayTeam": "away",
    "FTHG": "home_goals", "FTAG": "away_goals", "FTR": "result",
    "HST": "home_sot", "AST": "away_sot",
    "B365H": "odds_h", "B365D": "odds_d", "B365A": "odds_a",
}

# Fantasy Premier League name -> football-data.co.uk name (only where they differ)
TEAM_NAMES = {
    "Spurs": "Tottenham", "Man Utd": "Man United", "Hull City": "Hull",
    "Coventry City": "Coventry", "Ipswich Town": "Ipswich",
    "Leicester City": "Leicester", "Luton Town": "Luton", "Norwich City": "Norwich",
    "Sheffield Utd": "Sheffield United", "Stoke City": "Stoke",
    "Swansea City": "Swansea", "Cardiff City": "Cardiff",
}


class DataUnavailable(RuntimeError):
    """A download failed and there is no saved copy to fall back on."""


def current_season(today: pd.Timestamp) -> str:
    """Season code such as '2627'. A new season starts in August."""
    start = today.year if today.month >= 8 else today.year - 1
    return f"{start % 100:02d}{(start + 1) % 100:02d}"


def season_codes(today: pd.Timestamp) -> list[str]:
    last = 2000 + int(current_season(today)[:2])
    return [f"{y % 100:02d}{(y + 1) % 100:02d}" for y in range(FIRST_SEASON, last + 1)]


def _usable(path: Path, check) -> bytes | None:
    """The saved copy, or None if it is missing or damaged."""
    try:
        raw = path.read_bytes()
        check(raw)
        return raw
    except (OSError, ValueError, KeyError):
        return None


def fetch(url, path: Path, refresh: bool, check, stale: list, max_age=None,
          offline: bool = False) -> bytes:
    """Return the file, downloading if asked, missing, damaged or older than `max_age` seconds.

    `check` must raise if the content is unusable, so a broken download never
    replaces a good saved copy. Falling back to an old saved copy adds its name
    to `stale`. `offline` only reads the saved copy.
    """
    saved = _usable(path, check)
    if offline:
        if saved is None:
            raise DataUnavailable(f"There is no usable saved copy of {path.name}.")
        return saved
    if saved is not None and not refresh:
        if max_age is None or time.time() - path.stat().st_mtime <= max_age:
            return saved
    error = None
    for attempt in range(2):
        try:
            response = SESSION.get(url, timeout=(5, 20))
            response.raise_for_status()
            check(response.content)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(response.content)
            os.replace(tmp, path)
            return response.content
        except (requests.RequestException, OSError, ValueError, KeyError) as exc:
            error = exc
            if attempt == 0:
                time.sleep(1)
    if saved is not None:
        stale.append(path.name)
        return saved
    raise DataUnavailable(f"Could not download {path.name} and no usable saved copy exists: {error}")


def parse_results(raw: bytes, season: str) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig", encoding_errors="replace")
    df = df[list(COLUMNS)].rename(columns=COLUMNS)  # KeyError if this is not a results file
    df = df[df.result.isin(["H", "D", "A"])].copy()
    df["date"] = pd.to_datetime(df.date, dayfirst=True, format="mixed")
    df[["home_goals", "away_goals"]] = df[["home_goals", "away_goals"]].astype(int)
    df.insert(0, "season", season)
    return df.reset_index(drop=True)


def parse_fixtures(raw_fixtures: bytes, raw_teams: bytes, known_teams: set) -> pd.DataFrame:
    """Fixtures with a confirmed kickoff. Finished ones are kept because the
    results file can lag behind. `df.attrs['unknown']` lists unrecognised clubs."""
    known = set(known_teams) | set(TEAM_NAMES.values())
    names = {t["id"]: TEAM_NAMES.get(t["name"], t["name"]) for t in json.loads(raw_teams)["teams"]}
    rows = [
        {"fixture_id": f["id"], "round": f["event"], "kickoff_utc": f["kickoff_time"],
         "home": names[f["team_h"]], "away": names[f["team_a"]], "finished": f["finished"]}
        for f in json.loads(raw_fixtures) if f["kickoff_time"]
    ]
    df = pd.DataFrame(rows, columns=FIXTURE_COLUMNS)
    df["kickoff_utc"] = pd.to_datetime(df.kickoff_utc, utc=True)
    df["season"] = [current_season(k) for k in df.kickoff_utc]
    df = df.sort_values(["kickoff_utc", "fixture_id"]).reset_index(drop=True)
    df.attrs["unknown"] = sorted((set(df.home) | set(df.away)) - known)
    return df


def _games_saved(path: Path, code: str) -> int:
    try:
        return len(parse_results(path.read_bytes(), code))
    except (OSError, ValueError, KeyError):
        return 0


def load_matches(refresh: bool = False, today: pd.Timestamp | None = None,
                 offline: bool = False) -> pd.DataFrame:
    """All results since 2016/17, oldest first. `df.attrs['stale']` lists old files used."""
    codes = season_codes(today or pd.Timestamp.now())
    stale, frames = [], []
    for code in codes:
        path = DATA_DIR / f"results_{code}.csv"
        saved = _games_saved(path, code)

        def check(raw, code=code, saved=saved):
            if len(parse_results(raw, code)) < saved:
                raise ValueError("the download has fewer games than the saved copy")

        unfinished = saved < GAMES_PER_SEASON  # this season, or one saved before it ended
        try:
            raw = fetch(RESULTS_URL.format(code), path, refresh and unfinished, check, stale,
                        RESULTS_MAX_AGE if unfinished else None, offline)
        except DataUnavailable:
            if code == codes[-1] and frames:  # a new season's file may not exist yet
                stale.append(path.name)
                continue
            raise
        frame = parse_results(raw, code)
        if len(frame):
            frames.append(frame)
    if not frames:
        raise DataUnavailable("The results files contain no games.")
    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values("date", kind="stable").reset_index(drop=True)
    df.attrs["stale"] = stale
    return df


def load_fixtures(refresh: bool = False, known_teams: set | None = None,
                  offline: bool = False) -> pd.DataFrame:
    """This season's fixtures with a confirmed kickoff time."""
    stale = []

    def is_json(key):
        def check(raw):
            content = json.loads(raw)
            if not (isinstance(content, list) if key is None else key in content):
                raise ValueError("unexpected fixtures feed")
        return check

    teams = fetch(FPL_URL + "bootstrap-static/", DATA_DIR / "fpl_teams.json",
                  refresh, is_json("teams"), stale, FIXTURES_MAX_AGE, offline)
    fixtures = fetch(FPL_URL + "fixtures/", DATA_DIR / "fpl_fixtures.json",
                     refresh, is_json(None), stale, FIXTURES_MAX_AGE, offline)
    if known_teams is None:
        matches = load_matches(offline=offline)
        known_teams = set(matches.home) | set(matches.away)
    df = parse_fixtures(fixtures, teams, known_teams)
    df.attrs["stale"] = stale
    return df
