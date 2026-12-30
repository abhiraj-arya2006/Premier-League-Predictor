"""The once-a-day update: python -m matchpredictor.daily

Fetches new data and saves predictions. The exit code is 1 if something couldn't
be updated, so GitHub reports the run as failed.
"""
import sys
import time

from matchpredictor import service
from matchpredictor.data import DATA_DIR, DataUnavailable

TRIES = 3
WAIT = 120  # seconds between tries; the results site sometimes refuses connections


def problems() -> list[str]:
    """Update everything once and list what went wrong."""
    try:
        state = service.update(refresh=True, record=True)
    except DataUnavailable as error:
        return [str(error)]
    print(f"{len(state['upcoming'])} upcoming games predicted")
    # A file that has never been downloaded belongs to a season that hasn't started.
    out = [f"{name} is out of date" for name in state["stale"] if (DATA_DIR / name).exists()]
    return out + [state[key] for key in ("fixtures_error", "save_error") if state[key]]


def main(wait=time.sleep) -> int:
    for attempt in range(TRIES):
        if attempt:
            wait(WAIT)
        found = problems()
        if not found:
            service.note_update()
            print("Updated")
            return 0
        print(f"Try {attempt + 1} of {TRIES}:", *found, sep="\n  ")
    return 1


if __name__ == "__main__":
    sys.exit(main())
