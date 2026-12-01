"""Command line: python -m npp {fetch|score|build|all}"""
from __future__ import annotations

import argparse
import sys

from . import catalog, pipeline, site


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="npp", description=__doc__)
    ap.add_argument("command", choices=["fetch", "score", "build", "all"])
    args = ap.parse_args(argv)

    if args.command in ("fetch", "all"):
        old = catalog.load(pipeline.CATALOG)
        try:
            records, stats = pipeline.fetch(old)
        except Exception as e:  # log the failure honestly, then fail the job
            pipeline.append_run(pipeline.run_entry(old, old, {}, status="failed", error=f"{type(e).__name__}: {e}"))
            raise
        entry = pipeline.run_entry(old, records, stats)
        pipeline.append_run(entry)
        catalog.save(pipeline.CATALOG, records)
        pipeline.log(f"run log: {entry}")
    if args.command == "score":
        records = catalog.load(pipeline.CATALOG)
        pipeline.finalise(records, pipeline.load_curation())
        catalog.save(pipeline.CATALOG, records)
        pipeline.log(f"re-scored {len(records)} movies")
    if args.command in ("build", "all"):
        n = site.build(catalog.load(pipeline.CATALOG))
        pipeline.log(f"built {n} movie pages into {site.DIST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
