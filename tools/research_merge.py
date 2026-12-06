"""Merge the per-movie web research (written in our own words, a source per fact) into data/research/.

Inputs (made by research sessions, outside the repo):
  <dir>/batch-*.json            one list of movie records per batch (see docs/RESEARCH-2026-12-06.md)
  <dir>/tv-airings-2026.json    December TV schedule facts (title, channel, date, time ET, source)

Outputs:
  data/research/web.json        {tmdb_id: cleaned record}
  data/research/tv-2026.json    {"checked_at", "sources", "gaps", "airings": [... with tmdb_id when matched]}

Usage:  python tools/research_merge.py /path/to/research/out
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "research"

# Copies of Wikipedia articles: cite the original article instead of the mirror we happened to read.
MIRRORS = re.compile(r"^https?://(?:www\.wikiwand\.com/en(?:/articles)?|[^/]+/ipns/en\.wikipedia-on-ipfs\.org/wiki|"
                     r"wiki\.krisyotam\.com/wiki|en\.m\.wikipedia\.org/wiki)/(.+)$")


def canon_source(url: str | None) -> str | None:
    if not url or not url.startswith("http"):
        return None
    m = MIRRORS.match(url)
    if m:
        url = "https://en.wikipedia.org/wiki/" + m.group(1)
    url = url.replace("://en.Wikipedia.com/", "://en.wikipedia.org/")
    if "hallmarkchannel.com/schedule" in url:   # day=N links point at a different day every day
        url = "https://www.hallmarkchannel.com/schedule"
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.netloc.lower(), p.path, p.query, ""))


def clean_list(items, keys) -> list[dict]:
    out = []
    for x in items or []:
        if not isinstance(x, dict):
            continue
        y = {k: x.get(k) for k in keys if x.get(k) not in (None, "")}
        y["source"] = canon_source(x.get("source"))
        if y.get("source") and len(y) > 1:
            out.append(y)
    return out


def clean(r: dict) -> dict:
    lvl = r.get("christmas_level") or {}
    box = r.get("box_office") or {}
    rec = {
        "id": r["id"], "title": r["title"], "year": r.get("year"),
        "set_in": clean_list(r.get("set_in"), ("place", "region", "country", "fictional")),
        "filmed_in": clean_list(r.get("filmed_in"), ("place", "region", "country")),
        "facts": [f for f in clean_list(r.get("facts"), ("text",)) if len(f.get("text", "")) <= 220],
        "connections": clean_list(r.get("connections"), ("type", "title", "year")),
        "christmas_level": {"value": int(lvl["value"]), "why": lvl.get("why") or ""}
        if isinstance(lvl.get("value"), (int, float)) and 1 <= lvl["value"] <= 5 else None,
        "box_office": ({k: box.get(k) for k in ("worldwide_usd", "budget_usd")} | {"source": canon_source(box.get("source"))})
        if (box.get("worldwide_usd") or box.get("budget_usd")) and canon_source(box.get("source")) else None,
        "awards": clean_list(r.get("awards"), ("text", "year")),
        "confidence": r.get("confidence") or "low",
        "notes": (r.get("notes") or "")[:400],
    }
    rec["researched"] = bool(rec["facts"] or rec["set_in"] or rec["filmed_in"])
    return rec


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = t.replace("&", "and")
    t = re.sub(r"^(disney's|dr\. seuss'|tim burton's|the)\s+", "", t)
    t = re.sub(r"^the\s+", "", t)
    return re.sub(r"[^a-z0-9]+", "", t)


# Schedule titles that name a version without a year.
YEAR_HINTS = {"Disney's A Christmas Carol": 2009}


def apply_fixes(web: dict, path: Path) -> int:
    """Corrections from accuracy checks (data/research/corrections.json): drop or rewrite one item each."""
    if not path.exists():
        return 0
    n = 0
    for f in json.loads(path.read_text())["fixes"]:
        r = web.get(str(f["tmdb_id"]))
        if not r:
            continue
        val = r.get(f["field"])
        if isinstance(val, dict):
            val.update(f.get("set", {}))
            n += 1
            continue
        keep = []
        for item in val or []:
            if f.get("match", "") in json.dumps(item, ensure_ascii=False):
                n += 1
                if f.get("drop"):
                    continue
                item = item | f.get("set", {})
            keep.append(item)
        r[f["field"]] = keep
    return n


def apply_checks(web: dict, path: Path) -> dict:
    """Second-pass fact check (data/research/checks.json): every item of a checked movie was re-read against its
    own source. Non-ok items are fixed or dropped here; checked movies are flagged so the site doesn't fill
    their gaps from unchecked data."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    for tid in data["movies"]:
        if str(tid) in web:
            web[str(tid)]["checked"] = True
    by: dict[tuple, list[dict]] = {}
    for c in data["changes"]:
        by.setdefault((str(c["tmdb_id"]), c["field"]), []).append(c)
    n = {"fix": 0, "drop": 0}
    for (tid, field), cs in by.items():
        r = web.get(tid)
        if not r:
            continue
        if field == "box_office":
            c = cs[0]
            bo = None
            if c["verdict"] == "fix":
                bo = {k: c["fixed"].get(k) for k in ("worldwide_usd", "budget_usd")}
                bo["source"] = canon_source(c["fixed"].get("source")) or (r.get("box_office") or {}).get("source")
                if bo["worldwide_usd"] is None and bo["budget_usd"] is None:
                    bo = None
            r["box_office"] = bo
            n[c["verdict"]] += 1
            continue
        items = list(r.get(field) or [])
        for c in cs:
            if c["verdict"] == "fix" and 0 <= c["index"] < len(items):
                old = items[c["index"]]
                new = {k: v for k, v in c["fixed"].items() if k not in ("evidence",)}
                new["source"] = canon_source(new.get("source")) or old.get("source")
                items[c["index"]] = {k: v for k, v in new.items() if v not in (None, "") or k == "year"}
                n["fix"] += 1
        for c in sorted((c for c in cs if c["verdict"] == "drop"), key=lambda c: -c["index"]):
            if 0 <= c["index"] < len(items):
                items.pop(c["index"])
                n["drop"] += 1
        r[field] = items
    return n


def main(src: Path) -> None:
    movies = [m for m in json.loads((ROOT / "data" / "movies.json").read_text()) if m.get("featured", True)]
    web = {}
    for f in sorted(src.glob("batch-*.json")):
        for r in json.loads(f.read_text()):
            web[str(r["tmdb_id"])] = clean(r)
    fixed = apply_fixes(web, OUT / "corrections.json")
    checked = apply_checks(web, OUT / "checks.json")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "web.json").write_text(json.dumps(
        {"meta": {"researched_at": "2026-12-06", "movies": len(web),
                  "how": "Web research per movie; every fact rewritten in our own words, with the page it came from."},
         "movies": dict(sorted(web.items(), key=lambda kv: int(kv[0])))}, indent=1, ensure_ascii=False) + "\n")

    tv = json.loads((src / "tv-airings-2026.json").read_text())
    by_title: dict[str, list[dict]] = {}
    for m in movies:
        by_title.setdefault(norm_title(m["title"]), []).append(m)
    matched = ambiguous = 0
    airings = []
    for a in tv["airings"]:
        a = {k: a.get(k) for k in ("title", "year", "channel", "date", "time_et", "premiere")} | {"source": canon_source(a.get("source"))}
        hits = by_title.get(norm_title(a["title"] or ""), [])
        year = a.get("year") or YEAR_HINTS.get(a["title"])
        if year:
            hits = [m for m in hits if abs(m["year"] - year) <= 1] or hits
        if len(hits) > 1:   # same title, different movies: prefer the TV-movie-era one only if exactly one is a TV movie
            tvs = [m for m in hits if (m.get("premiere") or {}).get("how") == "tv"]
            hits = tvs if len(tvs) == 1 else hits
        if len(hits) == 1:
            a["tmdb_id"] = hits[0]["tmdb_id"]
            matched += 1
        elif hits:
            ambiguous += 1
        airings.append(a)
    (OUT / "tv-2026.json").write_text(json.dumps(
        {"checked_at": tv.get("checked_at"), "sources": [s | {"url": canon_source(s.get("url"))} for s in tv.get("sources", [])],
         "gaps": tv.get("gaps", []), "airings": airings}, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"fixed": fixed, "checked": checked, "web": len(web), "researched": sum(r["researched"] for r in web.values()),
                      "airings": len(airings), "matched": matched, "ambiguous": ambiguous,
                      "movies_on_tv": len({a["tmdb_id"] for a in airings if a.get("tmdb_id")})}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
