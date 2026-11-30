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
        catalog.save(pipeline.CATALOG, pipeline.fetch())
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
