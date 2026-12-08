"""One-off: seed data/changes.json from the dataset's git history.

Streaming changes are normally recorded by each refresh (npp/changes.py). This replays the
committed data/movies.json snapshots, the last one of each US day, so the feature starts with the
changes we already observed instead of an empty list.

    git fetch --depth=80 origin main
    python tools/backfill_changes.py origin/main
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from npp import changes, pipeline  # noqa: E402


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def main(ref: str = "HEAD") -> None:
    ny = ZoneInfo("America/New_York")
    last_of_day: dict[str, str] = {}
    for line in reversed(git("log", ref, "--format=%H %cI", "--", "data/movies.json").splitlines()):
        sha, when = line.split()
        last_of_day[datetime.fromisoformat(when).astimezone(ny).date().isoformat()] = sha
    days = sorted(last_of_day)
    history = changes.load(pipeline.CHANGES)
    prev = None
    for day in days:
        snap = json.loads(git("show", f"{last_of_day[day]}:data/movies.json"))
        if prev is not None:
            events, dropped = changes.diff(prev, snap, day)
            history = changes.merge(history, events, day)
            print(f"{day}: {len(events)} changes" + (f" ({dropped})" if dropped else ""))
        prev = snap
    changes.save(pipeline.CHANGES, history)
    print(f"saved {len(history)} events to {pipeline.CHANGES}")


if __name__ == "__main__":
    main(*sys.argv[1:])
