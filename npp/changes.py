"""Streaming changes: which movies just arrived on, or just left, a major US streaming service.

Nobody publishes this for free, but we already have it: every refresh saves where each movie
streams (US data from JustWatch, via TMDB). Comparing today's dataset with yesterday's tells us
"Elf left Netflix on Dec 3" or "Klaus arrived on Hulu on Dec 2", as facts we observed ourselves.

What this is NOT: advance warnings ("leaving Dec 15"). Those dates come from licensed sources.

Rules that keep it honest:
- Only the 1-tap services people browse by (site.SERVICES: Netflix, Prime Video, Disney+, Hulu,
  Max, Peacock, Paramount+, AMC+, Apple TV). Long-tail channels flicker in and out of JustWatch.
- A movie has to be in both datasets: a movie that newly joined the catalog didn't "arrive" anywhere.
- If a suspiciously large share of the catalog changes at once, it's almost surely a data glitch
  (an empty API response, a JustWatch outage), so the whole batch is dropped and the run log says so.
- Events older than KEEP_DAYS fall off, so data/changes.json stays small.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

KEEP_DAYS = 60          # how long an event stays in data/changes.json
SHOW_DAYS = 21          # how long it's shown on the site
SUSPECT_SHARE = 0.25    # more than this share of shared movies changing at once = glitch, drop the batch
MIN_FOR_SUSPECT = 40    # ...but only judge the share when at least this many movies changed


def service_set(m: dict) -> set[str]:
    from .site import services   # lazy: site imports the whole page layer
    return {k for k in services(m) if k != "free"}


def diff(old: list[dict], new: list[dict], day: str) -> tuple[list[dict], str | None]:
    """(events, why_dropped). Each event: {"date", "tmdb_id", "service", "change": "added"|"left"}."""
    before = {r["tmdb_id"]: r for r in old}
    events: list[dict] = []
    moved = 0
    shared = 0
    for r in new:
        o = before.get(r["tmdb_id"])
        if o is None or "providers" not in o:
            continue
        shared += 1
        a, b = service_set(o), service_set(r)
        if a != b:
            moved += 1
        events += [{"date": day, "tmdb_id": r["tmdb_id"], "service": s, "change": "added"} for s in sorted(b - a)]
        events += [{"date": day, "tmdb_id": r["tmdb_id"], "service": s, "change": "left"} for s in sorted(a - b)]
    if moved >= MIN_FOR_SUSPECT and shared and moved / shared > SUSPECT_SHARE:
        return [], f"dropped {len(events)} changes: {moved} of {shared} movies changed service at once (likely a data glitch)"
    return events, None


def merge(history: list[dict], events: list[dict], today: str) -> list[dict]:
    """Add today's events to the history, drop old ones, and collapse flip-flops.

    A second refresh on the same day compares against the dataset the first run already saved, so it only
    sees what changed since then: today's earlier events are kept, never replaced. A movie that leaves a
    service and comes back the same day (or the reverse) cancels out: nothing changed for a visitor.
    """
    cutoff = (date.fromisoformat(today) - timedelta(days=KEEP_DAYS)).isoformat()
    keep = [e for e in history if e["date"] >= cutoff]
    opposite = {"added": "left", "left": "added"}
    for ev in events:
        key = (ev["date"], ev["tmdb_id"], ev["service"])
        undo = next((e for e in keep if (e["date"], e["tmdb_id"], e["service"]) == key
                     and e["change"] == opposite[ev["change"]]), None)
        if undo is not None:
            keep.remove(undo)
        elif not any((e["date"], e["tmdb_id"], e["service"], e["change"]) == (*key, ev["change"]) for e in keep):
            keep.append(ev)
    return sorted(keep, key=lambda e: (e["date"], e["tmdb_id"], e["service"], e["change"]))


def recent(history: list[dict], today: date, days: int = SHOW_DAYS) -> list[dict]:
    """Events from the last `days`, newest first, minus any that a later event undid
    (it left Netflix on the 2nd and came back on the 4th: only "added on the 4th" is still true)."""
    cutoff = (today - timedelta(days=days)).isoformat()
    latest: dict[tuple[int, str], dict] = {}
    for e in sorted(history, key=lambda e: e["date"]):
        latest[(e["tmdb_id"], e["service"])] = e
    return sorted((e for e in latest.values() if e["date"] >= cutoff and e["date"] <= today.isoformat()),
                  key=lambda e: (e["date"], e["tmdb_id"]), reverse=True)


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text()) if path.exists() else []


def save(path: Path, history: list[dict]) -> None:
    """One event per line, so each refresh is a small readable git diff."""
    path.write_text("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in history) + ("\n" if history else "") + "]\n")
