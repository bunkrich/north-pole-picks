"""Export a batch of movies and their tags for an outside AI tag audit (docs/TAG-AUDIT-PROMPT.md).

Published main-list movies (not Secretly Christmas), most popular first, skipping ids already audited
(docs/tag-audit-done-ids.txt). Columns: rank, tmdb_id, title, year, first_us_release, our_tags. Titles, years
and our own tags only: no ratings, plot summaries or streaming data (licensed data stays private).

    python tools/tag_audit_export.py --count 500 --first-rank 501 --out npp-ranks-501-1000-tags.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def batch(movies: list[dict], done: set[int], count: int) -> list[dict]:
    pool = [m for m in movies if m.get("featured") and not m.get("secretly") and m["tmdb_id"] not in done]
    pool.sort(key=lambda m: (-(m.get("popularity") or 0), m["tmdb_id"]))
    return pool[:count]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--count", type=int, default=500)
    ap.add_argument("--first-rank", type=int, default=1, help="rank number printed for the first row")
    ap.add_argument("--done", type=Path, default=ROOT / "docs" / "tag-audit-done-ids.txt")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    movies = json.loads((ROOT / "data" / "movies.json").read_text())
    done = {int(x) for x in a.done.read_text().split()} if a.done.exists() else set()
    rows = batch(movies, done, a.count)
    with a.out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rank", "tmdb_id", "title", "year", "first_us_release", "our_tags"])
        for i, m in enumerate(rows, a.first_rank):
            w.writerow([i, m["tmdb_id"], m["title"], m.get("year") or "", m.get("release") or "unknown",
                        ";".join(m.get("vibes") or [])])
    print(f"wrote {len(rows)} movies to {a.out} (skipped {len(done)} already audited)")


if __name__ == "__main__":
    main()
