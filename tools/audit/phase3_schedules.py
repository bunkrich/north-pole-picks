"""Phase 3: which movies on the 2026 holiday TV schedules are missing from our catalog?

    python tools/audit/phase3_schedules.py <folder with the saved schedule pages>

Reads saved copies of the 2026 schedules from TVLine, Den of Geek, TV Insider and Geeky Hobbies (the pages stay
outside the repo). Takes only titles, dates and networks from them: no text, no list order. A title counts as
"in the catalog" when it equals a title, original title, alias or "aka" of any movie we hold (published or not),
a title we excluded on purpose, or a Thanksgiving/Hanukkah title. What is left goes, alphabetically, to
docs/audit-2026-12-11/phase3-schedule-diff.json for a person to judge: many are series episodes or non-Christmas films.
"""
from __future__ import annotations

import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.audit import common  # noqa: E402

SOURCES = {
    "TVLine": "https://www.tvline.com/2287838/2026-christmas-tv-movie-schedule-hallmark-lifetime-netflix/",
    "Den of Geek": "https://www.denofgeek.com/tv/christmas-movies-tv-specials-full-2026-schedule/",
    "TV Insider": "https://www.tvinsider.com/shows/calendar/holiday-movie-schedule/",
    "Geeky Hobbies": "https://www.geekyhobbies.com/2026-christmas-tv-and-streaming-schedule/",
}
PREFIX = re.compile(r"^(dr\.? seuss'?s?|disney'?s|tim burton'?s|national lampoon'?s|rankin/bass'?|the wonderful world of disney:?"
                    r"|debbie macomber'?s|karen kingsbury'?s|snoopy presents:?|hallmark hall of fame:?|tyler perry'?s) ", re.I)


def clean(h: str) -> str:
    return re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", h, flags=re.S)


def strip(x: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def norm(t: str) -> str:
    t = html.unescape(t or "").lower().replace("’", "'").replace("&", "and")
    t = re.sub(r"\(\d{4}\)", " ", t)
    t = PREFIX.sub("", t.strip())
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return re.sub(r"^(the|a|an) ", "", t)


def tvline(h: str):
    for li in re.findall(r"<li[^>]*>(.*?)</li>", h, re.S):
        m = re.match(r"\w+, (\w+ \d+) — [\"“](.+?)[\"”] — ([^,]+)", strip(li))
        if m:
            yield m.group(2), m.group(1), m.group(3).strip()


def geeky(h: str):
    for li in re.findall(r"<li[^>]*>(.*?)</li>", h, re.S):
        m = re.match(r"(\w+ \d+) \([^)]*\): (.+) \(([^,()]+), (Movie|Special|Series|[^)]+)\)$", strip(li))
        if m and m.group(4) in ("Movie", "Special"):
            yield m.group(2), m.group(1), m.group(3).strip() + (" (special)" if m.group(4) == "Special" else "")


def denofgeek(h: str):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        cells = [strip(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) >= 3 and re.match(r"\d+/\d+/\d{4}", cells[0]):
            yield cells[-1], cells[0], cells[1]


def tvinsider(h: str):
    for h3 in re.findall(r"<h3[^>]*>(.*?)</h3>", h, re.S):
        t = strip(h3)
        if 3 < len(t) < 90:
            yield t, None, None


def main(folder: Path) -> None:
    ms = common.movies()
    cur = common.curation()
    known: dict[str, str] = {}
    for m in ms:
        state = "published" if m.get("featured") else "held back" if m.get("held") else "in the data, not published"
        for t in (m.get("title"), m.get("original_title")):
            if t:
                known.setdefault(norm(t), state)
    for section in ("aliases",):
        for k, v in cur[section].items():
            for t in v if isinstance(v, list) else []:
                known.setdefault(norm(t), "published")
    for k, f in cur["facts"].items():
        if isinstance(f, dict) and f.get("aka"):
            known.setdefault(norm(f["aka"]), "published")
    for k, why in cur["exclude_why"].items():
        if k.isdigit():
            known.setdefault(norm(re.split(r" \(\d{4}\)|:", why)[0]), "excluded on purpose")
    for sec in ("thanksgiving", "hanukkah"):
        for k, v in cur[sec].items():
            if k.isdigit():
                known.setdefault(norm(re.split(r" \(\d{4}\)", v)[0]), f"{sec} section")
    hol = common.DATA / "holidays.json"
    if hol.exists():
        for rows in json.loads(hol.read_text()).values():
            for m in rows if isinstance(rows, list) else []:
                known.setdefault(norm(m.get("title", "")), "holiday section")

    pages = {"TVLine": ("p1.html", tvline), "Den of Geek": ("dog.html", denofgeek), "TV Insider": ("tvi-cal.html", tvinsider),
             "Geeky Hobbies": ("gh.html", geeky)}
    seen: dict[str, dict] = {}
    per_site = {}
    for site, (name, parse) in pages.items():
        rows = list(parse(clean((folder / name).read_text(errors="replace"))))
        titles = {norm(t) for t, _, _ in rows}
        per_site[site] = {"url": SOURCES[site], "titles": len(titles), "in_catalog": sum(1 for t in titles if t in known)}
        for title, when, where in rows:
            e = seen.setdefault(norm(title), {"title": title, "sites": set(), "dates": set(), "networks": set()})
            e["sites"].add(site)
            if when:
                e["dates"].add(when)
            if where:
                e["networks"].add(where)
    states = defaultdict(int)
    missing = []
    for key, e in seen.items():
        if key in known:
            states[known[key]] += 1
        else:
            missing.append({"title": e["title"], "sites": sorted(e["sites"]), "dates": sorted(e["dates"])[:3],
                            "networks": sorted(e["networks"])[:3]})
    missing.sort(key=lambda r: norm(r["title"]))
    out = {"checked": "2026-12-11", "sources": per_site, "distinct_titles": len(seen), "matched": dict(states),
           "not_matched": len(missing), "note": "not_matched is a list to judge by hand: it holds series episodes, "
           "variety specials and non-Christmas films as well as real gaps. Titles and dates only.", "titles": missing}
    (common.OUT / "phase3-schedule-diff.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "titles"}, indent=1))
    for r in missing:
        print(f"  {r['title']} | {', '.join(r['sites'])} | {', '.join(r['dates'])} | {', '.join(r['networks'])}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
