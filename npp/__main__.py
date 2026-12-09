"""Command line: python -m npp {fetch|score|build|all|fail|airings|drift}"""
from __future__ import annotations

import argparse
import sys

import os

from . import airings, catalog, changes, holidays, leaving, pipeline, score, seasons, site
from .http import Http


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="npp", description=__doc__)
    ap.add_argument("command", choices=["fetch", "score", "build", "all", "fail", "airings", "drift"])
    ap.add_argument("reason", nargs="?", default="validation failed", help="for fail: why the run was rejected; for drift: the drift file")
    ap.add_argument("--new", action="store_true", help="for fail: this run has no log line yet, add one")
    args = ap.parse_intermixed_args(argv)   # "fail --new <reason>": options between positionals (Python 3.11)

    # The licensed data files live in a private repo (tools/licensed_data.py). Without them every command
    # would quietly see an empty catalog: build an empty site, or "add" every movie on the next refresh.
    if args.command not in ("fail", "drift") and not pipeline.CATALOG.exists():   # those two only write the run log
        print(f"{pipeline.CATALOG.relative_to(pipeline.ROOT)} is missing. Licensed data lives in a private repo;"
              " get it with: python tools/licensed_data.py pull", file=sys.stderr)
        return 2

    if args.command in ("fetch", "all"):
        old = catalog.load(pipeline.CATALOG)
        try:
            records, stats = pipeline.fetch(old)
        except Exception as e:  # log the failure honestly, then fail the job
            pipeline.append_run(pipeline.run_entry(old, old, {}, status="failed", error=f"{type(e).__name__}: {e}"))
            raise
        # streaming changes ("left Netflix", "arrived on Hulu"), observed by comparing with the last dataset
        day = seasons.today_us().isoformat()
        events, dropped = changes.diff(old, records, day)
        changes.save(pipeline.CHANGES, changes.merge(changes.load(pipeline.CHANGES), events, day))
        stats["streaming_changes"] = len(events)
        if dropped:
            stats["streaming_changes_dropped"] = dropped
        # advance "leaving Netflix Dec 31" dates (Streaming Availability API, free plan: 1,000 requests a month)
        sa = Http(pipeline.CACHE / "leaving", ttl_seconds=20 * 3600, min_interval=0.5)
        stats |= leaving.run(sa, os.environ.get("SA_RAPIDAPI_KEY", "").strip(), records, pipeline.LEAVING,
                             seasons.today_us())
        # Thanksgiving and Hanukkah (Brent, Dec 9 2026): their own data file; a failure keeps the saved one
        hol, hstats = pipeline.fetch_holidays(records)
        if hol:   # next to the catalog file (tests point that at a temp folder, so they never touch data/)
            holidays.save(hol, pipeline.CATALOG.with_name("holidays.json"))
        stats |= hstats
        entry = pipeline.run_entry(old, records, stats)
        pipeline.append_run(entry)
        catalog.save(pipeline.CATALOG, records)
        pipeline.log(f"run log: {entry}")
    if args.command == "score":
        records = catalog.load(pipeline.CATALOG)
        cur = pipeline.load_curation()
        pipeline.finalise(records, cur)
        catalog.save(pipeline.CATALOG, records)
        hol_path = pipeline.CATALOG.with_name("holidays.json")
        if saved := holidays.load(hol_path):   # re-apply curation and scores to the holiday movies too
            means = score.catalog_means(records)
            for recs in saved.values():
                holidays.finalise(recs, cur, means)
            holidays.save(saved, hol_path)
        pipeline.log(f"re-scored {len(records)} movies")
    if args.command == "fail":
        pipeline.log(f"run log: {pipeline.mark_last_failed(args.reason, new=args.new)}")
    if args.command == "drift":
        from pathlib import Path
        entry = pipeline.note_drift(Path(args.reason))
        pipeline.log(f"data drift noted in the run log: {entry.get('data_drift')}" if entry else "no data drift")
    if args.command == "airings":
        entry = airings.run()
        pipeline.log(f"airings run log: {entry}")
        if entry["status"] == "failed":
            return 1
    if args.command in ("build", "all"):
        n = site.build(catalog.load(pipeline.CATALOG))
        pipeline.log(f"built {n} movie pages into {site.DIST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
