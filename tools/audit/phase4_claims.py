"""Phase 4, step 1: turn the deep-check result pages into one flat list of claims.

    python tools/audit/phase4_claims.py <folder with the saved result pages> <output claims.json>

The result pages are raw AI research copied from Notion ("NPP deep check results"). They stay outside the repo, and
so does the claims file: it holds the AIs' own sentences. One claim = one sourced statement about one movie
(a premiere, one tag to add, one fun fact...). Each gets an id so its verdict can be tracked.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

LISTS = ("tags_add", "tags_remove", "alt_titles", "filmed_in", "scary_moments", "fun_facts", "missing_movies")
SINGLE = ("christmas", "premiere", "certification", "set_in", "based_on", "sequel", "franchise", "remake_of",
          "santa_spoiler")
SKIP = {"rank", "tmdb_id", "title", "year", "searches", "notes"}


def rows(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        if line.startswith('{"rank"'):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def claims_of(ai: str, file: str, row: dict) -> list[dict]:
    base = {"ai": ai, "file": file, "rank": row.get("rank"), "tmdb_id": row.get("tmdb_id"), "title": row.get("title"),
            "year": row.get("year")}
    out = []

    def add(kind: str, n: int, item) -> None:
        if not isinstance(item, dict):
            item = {"value": item}
        value = {k: v for k, v in item.items() if k != "source"}
        out.append({**base, "id": f"{file}-{ai[0].lower()}-{row.get('rank')}-{kind}-{n}", "kind": kind, "value": value,
                    "source": item.get("source") or ""})

    for key, val in row.items():
        if key in SKIP or val in (None, "", [], {}):
            continue
        if isinstance(val, list):
            for n, item in enumerate(val, 1):
                add(key, n, item)
        else:
            add(key, 1, val)
    return out


def main(folder: Path, dest: Path) -> None:
    one = (folder / "01-chatgpt-1501-1600.txt").read_text()
    cut = one.index("# 01 · Gemini")
    sets = [("ChatGPT", "01", rows(one[:cut])), ("Gemini", "01", rows(one[cut:])),
            ("ChatGPT", "02", rows((folder / "02-chatgpt-1601-1660.txt").read_text()))]
    claims = [c for ai, file, rs in sets for r in rs for c in claims_of(ai, file, r)]
    dest.write_text(json.dumps(claims, indent=1, ensure_ascii=False))
    for ai, file, rs in sets:
        mine = [c for c in claims if c["ai"] == ai and c["file"] == file]
        print(ai, file, "movies", len(rs), "claims", len(mine), "without a source", sum(1 for c in mine if not c["source"]))
        print("   by kind", dict(Counter(c["kind"] for c in mine).most_common()))
    hosts = Counter(urlparse(c["source"]).netloc for c in claims if c["source"])
    print("hosts", len(hosts), hosts.most_common(45))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
