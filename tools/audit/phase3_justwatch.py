"""Phase 3: compare our where-to-watch (TMDB's copy of JustWatch) with JustWatch's own US pages.

    python tools/audit/phase3_justwatch.py <work folder outside the repo> [--top 100] [--only-blank N]

For each movie: search JustWatch by title, open candidates of the right year, and accept a page only when its
IMDb id equals ours (never a title match alone). Then compare service ids by kind (subscription, free, ads, rent,
buy). TMDB's provider ids are JustWatch's package ids, so ids compare directly.

Pages and the per-movie service lists stay in the work folder (JustWatch data is licensed for display, not for
republishing). The repo gets docs/audit-2026-12-11/phase3-justwatch.json: counts, and per movie only how many
services differ. One request every 1.5 seconds.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.audit import common  # noqa: E402

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KINDS = {"FLATRATE": "flatrate", "FREE": "free", "ADS": "ads", "RENT": "rent", "BUY": "buy"}
DISCS = {"DVD", "BLURAY", "BLURAY_4K"}
DISNEY, LIVE_TV, OLD_STORES = 337, {257, 2383}, {3, 192}  # Disney Plus; fuboTV, Philo; Google Play Movies, YouTube


def cause(kind: str, pid: int, side: str, bundles: set) -> str:
    """Why one service differs. Only 'other' is a difference we cannot explain by how the two sources list things."""
    if pid in OLD_STORES and kind in ("rent", "buy") and side == "ours":
        return "store JustWatch's pages no longer list (YouTube, Google Play Movies)"
    if pid == DISNEY and side == "ours" and any("Disney" in b for b in bundles):
        return "Disney+ shown by JustWatch only as a Disney+/Hulu bundle"
    if pid in LIVE_TV:
        return "live TV service (fuboTV, Philo): follows the TV schedule"
    return "other"


def fetch(url: str, path: Path) -> str:
    if not path.exists():
        time.sleep(1.5)
        subprocess.run(["curl", "-s", "-m", "40", "-A", UA, "-o", str(path), url], check=False)
    return path.read_text(errors="replace") if path.exists() else ""


def nuxt(html: str) -> list | None:
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    try:
        return json.loads(m.group(1)) if m else None
    except ValueError:
        return None


def val(arr: list, i):
    return arr[i] if isinstance(i, int) and 0 <= i < len(arr) else i


def search_hits(arr: list) -> list[dict]:
    out = []
    for v in arr:
        if isinstance(v, dict) and "fullPath" in v and "title" in v:
            path = val(arr, v["fullPath"])
            if isinstance(path, str) and path.startswith("/us/movie/"):
                out.append({"path": path, "title": val(arr, v["title"]), "year": val(arr, v.get("originalReleaseYear"))})
    return out


def page_facts(arr: list) -> dict:
    """IMDb id and US offers {kind: set(package ids)} from a title page's embedded data."""
    imdb, offers, bundles = None, {k: set() for k in KINDS.values()}, set()
    for v in arr:
        if not isinstance(v, dict):
            continue
        if v.get("bundleId") is not None and "clearName" in v:
            bundles.add(str(val(arr, v["clearName"])))
        if "imdbId" in v and imdb is None:
            imdb = val(arr, v["imdbId"])
        if "monetizationType" in v and "package" in v:
            kind = KINDS.get(val(arr, v["monetizationType"]))
            if not kind or val(arr, v.get("country")) != "US" or val(arr, v.get("presentationType")) in DISCS:
                continue
            ref = val(arr, v["package"])
            ref = val(arr, ref.get("__ref")) if isinstance(ref, dict) else None
            if isinstance(ref, str) and ref.startswith("Package:"):
                try:
                    offers[kind].add(int(base64.b64decode(ref.split(":", 1)[1]).decode().split("|")[1]))
                except (ValueError, IndexError):
                    pass
    return {"imdb": imdb, "offers": offers, "bundles": bundles}


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def find(m: dict, work: Path) -> tuple[str | None, dict | None]:
    q = urllib.parse.quote(m["title"])
    arr = nuxt(fetch(f"https://www.justwatch.com/us/search?q={q}", work / f"search-{m['tmdb_id']}.html"))
    if arr is None:
        return None, None
    hits = search_hits(arr)
    close = [h for h in hits if isinstance(h["year"], int) and m.get("year") and abs(h["year"] - m["year"]) <= 1]
    close.sort(key=lambda h: (norm(h["title"]) != norm(m["title"]), h["year"] != m["year"]))
    for h in close[:3]:
        page = nuxt(fetch("https://www.justwatch.com" + h["path"], work / f"page-{m['tmdb_id']}-{h['path'].split('/')[-1]}.html"))
        if page is None:
            continue
        facts = page_facts(page)
        if facts["imdb"] and facts["imdb"] == m.get("imdb_id"):
            return h["path"], facts
    return None, None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--only-blank", type=int, default=0, help="also check this many blank movies past the top, spread by rank")
    args = ap.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    ranked = common.ranked(common.movies())
    todo = [(m, "top") for m in ranked[:args.top]]
    if args.only_blank:
        blanks = [m for m in ranked[args.top:] if m.get("imdb_id") and not any(
            (m.get("providers") or {}).get(k) for k in KINDS.values())]
        step = max(1, len(blanks) // args.only_blank)
        todo += [(m, "blank") for m in blanks[::step][:args.only_blank]]
    rows, detail = [], []
    for m, group in todo:
        path, facts = find(m, args.work) if m.get("imdb_id") else (None, None)
        ours = {k: {p["id"] for p in (m.get("providers") or {}).get(k) or []} for k in KINDS.values()}
        row = {"tmdb_id": m["tmdb_id"], "title": m["title"], "year": m.get("year"), "rank": m["_rank"], "group": group,
               "found_on_justwatch": bool(facts), "ours_any": any(ours.values())}
        if facts:
            theirs = facts["offers"]
            row["justwatch_any"] = any(theirs.values())
            for k in KINDS.values():
                row[k] = {"same": len(ours[k] & theirs[k]), "only_ours": len(ours[k] - theirs[k]),
                          "only_justwatch": len(theirs[k] - ours[k])}
            stream_o, stream_t = ours["flatrate"] | ours["free"] | ours["ads"], theirs["flatrate"] | theirs["free"] | theirs["ads"]
            row["streaming_exact_match"] = stream_o == stream_t
            why = Counter()
            for k in KINDS.values():
                for pid in ours[k] - theirs[k]:
                    why[cause(k, pid, "ours", facts["bundles"])] += 1
                for pid in theirs[k] - ours[k]:
                    why[cause(k, pid, "justwatch", facts["bundles"])] += 1
            row["differences_by_cause"] = dict(why)
            row["unexplained_streaming_difference"] = any(
                cause(k, pid, side, facts["bundles"]) == "other"
                for k in ("flatrate", "free", "ads")
                for side, ids in (("ours", ours[k] - theirs[k]), ("justwatch", theirs[k] - ours[k])) for pid in ids)
            row["all_exact_match"] = all(ours[k] == theirs[k] for k in KINDS.values())
            detail.append({"tmdb_id": m["tmdb_id"], "title": m["title"], "path": path,
                           "only_ours": {k: sorted(ours[k] - theirs[k]) for k in KINDS.values()},
                           "only_justwatch": {k: sorted(theirs[k] - ours[k]) for k in KINDS.values()}})
        rows.append(row)
        print(row["rank"], row["title"], "found" if facts else "NOT FOUND", row.get("all_exact_match"), flush=True)
    (args.work / "detail.json").write_text(json.dumps(detail, indent=1))

    def summary(group: str) -> dict:
        rs = [r for r in rows if r["group"] == group]
        found = [r for r in rs if r["found_on_justwatch"]]
        c = Counter()
        for r in found:
            c["all kinds match exactly"] += r["all_exact_match"]
            c["streaming (subscription, free, ads) matches exactly"] += r["streaming_exact_match"]
            c["we show none, JustWatch has an option"] += (not r["ours_any"]) and r["justwatch_any"]
            c["we show an option, JustWatch has none"] += r["ours_any"] and not r["justwatch_any"]
            c["both show none"] += (not r["ours_any"]) and not r["justwatch_any"]
            c["streaming differs for a reason we cannot explain"] += r["unexplained_streaming_difference"]
            for why, n in r["differences_by_cause"].items():
                c["differences: " + why] += n
            for k in ("flatrate", "free", "ads", "rent", "buy"):
                c[f"{k}: services only on JustWatch"] += r[k]["only_justwatch"]
                c[f"{k}: services only in ours"] += r[k]["only_ours"]
                c[f"{k}: services in both"] += r[k]["same"]
        return {"movies": len(rs), "found_on_justwatch": len(found), **dict(c)}

    out = {"checked": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "our_data_fetched": "2026-12-10T14:50Z",
           "method": "JustWatch US title pages, matched by IMDb id; service ids compared by kind",
           "top": summary("top"), "blank_sample": summary("blank") if args.only_blank else None, "movies": rows}
    (common.OUT / "phase3-justwatch.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out["top"], indent=1), json.dumps(out["blank_sample"], indent=1))


if __name__ == "__main__":
    main()
