"""Shared helpers for the Dec 11 2026 accuracy, coverage and reliability audit (docs/audit-2026-12-11/).

Rank = position among published main-list movies (featured, not Secretly Christmas), most popular first: the same
order tools/tag_audit_export.py uses, so "ranks 1501+" here means what it meant in the tag audits and deep checks.
TMDB popularity moves daily, so a rank is only exact for the pinned data commit (data/licensed.lock).

Nothing here writes licensed text: reports hold counts, TMDB ids, titles, years and our own tags only.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "docs" / "audit-2026-12-11"
BANDS = [("1-100", 1, 100), ("101-300", 101, 300), ("301-1000", 301, 1000), ("1001-1500", 1001, 1500),
         ("1501-2500", 1501, 2500), ("2501+", 2501, 10**9)]


def movies() -> list[dict]:
    return json.loads((DATA / "movies.json").read_text())


def curation() -> dict:
    return json.loads((DATA / "curation.json").read_text())


def curation_log() -> list[dict]:
    with (DATA / "curation-log.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def ranked(ms: list[dict]) -> list[dict]:
    """Published main-list movies, most popular first, each given m["_rank"] (1-based)."""
    pool = [m for m in ms if m.get("featured") and not m.get("secretly")]
    pool.sort(key=lambda m: (-(m.get("popularity") or 0), m["tmdb_id"]))
    for i, m in enumerate(pool, 1):
        m["_rank"] = i
    return pool


def band_of(rank: int) -> str:
    for name, lo, hi in BANDS:
        if lo <= rank <= hi:
            return name
    raise ValueError(rank)


def group(m: dict) -> str:
    """Rank band for a published main-list movie, else which other bucket it sits in."""
    if m.get("_rank"):
        return band_of(m["_rank"])
    if m.get("featured") and m.get("secretly"):
        return "secretly"
    return "unpublished"


def lock() -> dict:
    return json.loads((DATA / "licensed.lock").read_text())
