import pandas as pd
import pytest

from matchpredictor import tracker

T = lambda s: pd.Timestamp(s, tz="UTC")


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(tracker, "PATH", tmp_path / "data" / "predictions.csv")


def pred(p_h=.5, kickoff="2027-01-01T20:00:00", home="Leeds"):
    return pd.DataFrame([{"season": "2627", "home": home, "away": "Everton",
                          "kickoff_utc": T(kickoff), "p_h": p_h, "p_d": .3, "p_a": .7 - p_h}])


def results(result="H"):
    return pd.DataFrame([{"season": "2627", "home": "Leeds", "away": "Everton", "result": result,
                          "odds_h": 2., "odds_d": 4., "odds_a": 4.}])


def test_updated_before_kickoff_and_locked_after():
    tracker.save_predictions(pred(.5), T("2026-12-30"))
    tracker.save_predictions(pred(.6), T("2026-12-31"))
    assert tracker.load().p_h.tolist() == [.6]
    tracker.save_predictions(pred(.1), T("2027-01-01T20:00:00"))
    assert tracker.load().p_h.tolist() == [.6]


def test_never_added_after_kickoff():
    tracker.save_predictions(pred(), T("2027-01-02"))
    assert tracker.load().empty


def test_rescheduled_match_keeps_one_record():
    tracker.save_predictions(pred(.5), T("2026-12-30"))
    tracker.save_predictions(pred(.4, kickoff="2027-02-10T19:30:00"), T("2027-01-05"))
    df = tracker.load()
    assert len(df) == 1 and df.kickoff_utc[0] == T("2027-02-10T19:30:00")


def test_other_records_survive_an_update():
    tracker.save_predictions(pred(home="Hull"), T("2026-12-30"))
    tracker.save_predictions(pred(home="Leeds"), T("2026-12-30"))
    assert set(tracker.load().home) == {"Hull", "Leeds"}


def test_scoring_marks_pending_right_and_wrong():
    tracker.save_predictions(pred(.5), T("2026-12-30"))
    assert tracker.score_saved(results().iloc[:0]).status.tolist() == ["pending"]
    assert tracker.score_saved(results("H")).status.tolist() == ["correct"]
    assert tracker.score_saved(results("D")).status.tolist() == ["wrong"]


def test_no_predictions_yet():
    assert tracker.score_saved(results()).empty


@pytest.mark.parametrize("content", ["", "season,home\n2627,Leeds\n",
    ",".join(tracker.COLUMNS) + "\n2627,Leeds,Everton,30-12-2026 19:30,.5,.3,.2,30-12-2026 10:00\n"])
def test_unreadable_record_is_named_and_never_overwritten(content):
    tracker.PATH.parent.mkdir()
    tracker.PATH.write_text(content)
    with pytest.raises(tracker.RecordError, match="predictions.csv"):
        tracker.save_predictions(pred(), T("2026-12-30"))
    assert tracker.PATH.read_text() == content


def test_previous_version_is_kept_as_backup():
    tracker.save_predictions(pred(.5), T("2026-12-30"))
    before = tracker.PATH.read_text()
    tracker.save_predictions(pred(.6), T("2026-12-31"))
    assert tracker.PATH.with_name("predictions.backup.csv").read_text() == before


def test_locked_file_gives_a_clear_error(monkeypatch):
    def locked(*a):
        raise PermissionError("in use")
    monkeypatch.setattr(tracker.os, "replace", locked)
    with pytest.raises(tracker.RecordError, match="close"):
        tracker.save_predictions(pred(), T("2026-12-30"))
