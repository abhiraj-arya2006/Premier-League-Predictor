import pandas as pd
import pytest

from matchpredictor import daily, service
from matchpredictor.data import DataUnavailable


@pytest.fixture
def job(monkeypatch, tmp_path):
    monkeypatch.setattr(service, "LAST_UPDATE", tmp_path / "last_update.txt")
    monkeypatch.setattr(daily, "DATA_DIR", tmp_path)

    def go(*outcomes):
        left, waits = list(outcomes), []

        def update(refresh, record):
            assert refresh and record
            value = left.pop(0)
            if isinstance(value, Exception):
                raise value
            return {"stale": [], "fixtures_error": None, "save_error": None, "upcoming": []} | value

        monkeypatch.setattr(service, "update", update)
        return daily.main(wait=waits.append), waits
    return go


def test_good_run_notes_the_time(job):
    assert job({}) == (0, [])
    assert pd.Timestamp.now(tz="UTC") - service.last_update() < pd.Timedelta(minutes=1)


def test_failed_download_is_tried_again(job):
    code, waits = job(DataUnavailable("offline"), {"fixtures_error": "down"}, {})
    assert code == 0 and len(waits) == 2


@pytest.mark.parametrize("bad", [{"save_error": "x"}, {"fixtures_error": "x"}, DataUnavailable("x")])
def test_repeated_failure_is_reported_and_not_noted_as_updated(job, bad):
    code, _ = job(bad, bad, bad)
    assert code == 1 and service.last_update() is None


def test_old_file_is_a_failure_but_a_season_not_started_is_not(job, tmp_path):
    old = {"stale": ["results_2627.csv"]}
    assert job(old)[0] == 0  # never downloaded: the new season has no file yet
    (tmp_path / "results_2627.csv").write_text("saved earlier")
    assert job(old, old, old)[0] == 1
