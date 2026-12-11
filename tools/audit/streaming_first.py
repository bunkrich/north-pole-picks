"""Streaming first, then TV: both dates as sourced facts (Brent, Dec 11 2026: "show both dates", the first one as
the premiere and the TV date on a second line).

Great American Media's own 2026 lineup page gives two dates for every movie: the world premiere on Great American
Pure Flix (streaming) and, two or three days later, the TV premiere on Great American Family. TMDB keeps one. This
script reads a saved copy of that page, matches each title to the catalog and writes one curation fact per movie:

    "premiere": {"date": <Pure Flix day>, "how": "streaming", "where": "Great American Pure Flix",
                 "then": {"date": <TV day>, "how": "tv", "where": "Great American Family"}}

Only titles and dates are stored, with the page as the source. The saved page itself is never committed.

    python tools/audit/streaming_first.py <saved lineup page.html>          # show what would change
    python tools/audit/streaming_first.py <saved lineup page.html> --write  # write data/curation.json
"""
import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from npp import lists  # noqa: E402

SOURCE = "https://www.greatamericanfamily.com/2026/"
YEAR = 2026
MONTHS = {m: i for i, m in enumerate(("January February March April May June July August September October "
                                      "November December").split(), 1)}
# "<Title> | , starring ..., World Premiere[, streaming] Thursday, October 8, Great American Pure Flix, premiering
#  Great American Family and GFAM+, Saturday, October 10 (8p)."  The title's comma sits inside or outside its tag.
ENTRY = re.compile(r"\| ([^|]{3,90}?),? \| ,? ?starring [^|]*?World Premiere,?(?: streaming)? \w+day, (\w+) (\d{1,2}), "
                   r"Great American Pure Flix, premiering Great American Family and GFAM\+, \w+day, (\w+) (\d{1,2}) \(")


def page_text(raw: str) -> str:
    """The page as one line of text, tags turned into " | " so a title stays apart from what follows it."""
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    parts = (p.strip() for p in html.unescape(re.sub(r"<[^>]+>", "\n", raw)).split("\n"))
    return " | ".join(p for p in parts if p)


def slate(raw: str, year: int = YEAR) -> dict[str, tuple[str, str]]:
    """{title: (streaming day, TV day)} for every lineup entry that states both. The TV day is never earlier."""
    out = {}
    for title, m1, d1, m2, d2 in ENTRY.findall(page_text(raw)):
        if m1 not in MONTHS or m2 not in MONTHS:
            continue
        first, then = date(year, MONTHS[m1], int(d1)), date(year, MONTHS[m2], int(d2))
        if first < then:
            out.setdefault(title.strip(), (first.isoformat(), then.isoformat()))
    return out


def match(titles, movies: list[dict], aliases: dict, year: int = YEAR) -> dict[str, dict]:
    """{title on the page: movie} by exact title (or a curation alias) among that year's movies."""
    by_title = {}
    for m in movies:
        if m.get("year") != year:
            continue
        for t in (m.get("title"), *aliases.get(str(m["tmdb_id"]), [])):
            by_title.setdefault(lists.norm(t or ""), m)
    return {t: by_title[lists.norm(t)] for t in titles if lists.norm(t) in by_title}


def fact(first: str, then: str, title: str) -> dict:
    d1, d2 = date.fromisoformat(first), date.fromisoformat(then)
    return {"premiere": {"date": first, "how": "streaming", "where": "Great American Pure Flix",
                         "then": {"date": then, "how": "tv", "where": "Great American Family"}},
            "source": SOURCE,
            "why": (f"{title}: Great American Media's own 2026 lineup (read Dec 11 2026) gives the world premiere as "
                    f"{d1:%b} {d1.day} on Great American Pure Flix and the TV premiere as {d2:%b} {d2.day} (8p) on Great "
                    f"American Family. Brent, Dec 11 2026: show both dates, the first one as the premiere.")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("page", type=Path, help="a saved copy of the lineup page (not committed)")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    cur_path = ROOT / "data" / "curation.json"
    cur = json.loads(cur_path.read_text())
    movies = json.loads((ROOT / "data" / "movies.json").read_text())
    found = slate(a.page.read_text(encoding="utf-8", errors="replace"))
    hits = match(found, movies, cur.get("aliases", {}))
    print(f"{len(found)} lineup entries with both dates, {len(hits)} in the catalog")
    for title in sorted(set(found) - set(hits)):
        print(f"  not in the catalog: {title} {found[title]}")
    changed = 0
    for title, m in sorted(hits.items(), key=lambda kv: found[kv[0]]):
        first, then = found[title]
        key, new = str(m["tmdb_id"]), fact(first, then, m["title"])
        old = cur["facts"].get(key) or {}
        if old.get("source") and old["source"] != SOURCE and set(old) - {"premiere", "source", "why"}:
            new["source"] = f"{old['source']} ; {SOURCE}"      # the entry also holds another sourced fact
            new["why"] = f"{old.get('why', '')} | {new['why']}"
        merged = {**{k: v for k, v in old.items() if k not in ("premiere", "source", "why")}, **new}
        p = m.get("premiere") or {}
        print(f"  {m['tmdb_id']} {m['title']}: now {p.get('date')} {p.get('how')} {p.get('where')} -> {first} streaming, "
              f"then {then} tv{'' if merged != old else ' (already set)'}")
        if merged != old:
            cur["facts"][key] = merged
            changed += 1
    if a.write and changed:
        cur_path.write_text(json.dumps(cur, indent=1, ensure_ascii=False) + "\n")
    print(f"{changed} fact(s) {'written' if a.write and changed else 'would change'}")


if __name__ == "__main__":
    main()
