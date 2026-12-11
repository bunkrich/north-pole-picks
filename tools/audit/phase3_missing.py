"""Phase 3: movies that outside sources call Christmas movies and our catalog does not hold.

    python tools/audit/phase3_missing.py <work folder outside the repo>

Three sources. A movie counts as "in the catalog" on its TMDB id first, then on title + year (within one year) over
titles, original titles and curated alt titles. Never on a title alone.

1. Wikidata (CC0): every film whose genre is "Christmas film" (Q28026639) and that carries a TMDB movie id.
   Saved result of this query, run at https://query.wikidata.org/ : <work>/wd/christmas-films.json

       SELECT ?item ?itemLabel ?tmdb ?imdb (MIN(YEAR(?date)) AS ?year) (SAMPLE(?netLabel) AS ?network) WHERE {
         ?item wdt:P136 wd:Q28026639 ; wdt:P4947 ?tmdb .
         OPTIONAL { ?item wdt:P345 ?imdb }
         OPTIONAL { ?item wdt:P577 ?date }
         OPTIONAL { ?item wdt:P449 ?net . ?net rdfs:label ?netLabel FILTER(LANG(?netLabel)="en") }
         SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
       } GROUP BY ?item ?itemLabel ?tmdb ?imdb

2. Wikipedia, "List of Hallmark Channel Original Movies (2020s)": titles and premiere dates of the movies in
   Hallmark's holiday events (Countdown to Christmas, Miracles of Christmas, Christmas in July).
   Saved page: <work>/wp/h2020.html. TMDB ids for those titles come from Wikidata by exact English label
   (<work>/wd/label-lookup.json) and are kept only when the year fits.

3. The 2026 schedule diff (phase3-schedule-diff.json), after a hand review: REVIEWED below. Titles, dates and
   networks only.

Writes docs/audit-2026-12-11/phase3-coverage.json (counts) and docs/deep-check/verified-missing-movies.json (the
list, in the fixed shape of the verified-*.json files). The list says a movie is missing; whether it gets published
is still up to the pipeline's own inclusion rules.
"""
from __future__ import annotations

import datetime
import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from npp.pipeline import CHRISTMAS_WORDS  # noqa: E402
from tools.audit import common  # noqa: E402

CHECKED = "2026-12-11"
WIKIPEDIA = "https://en.wikipedia.org/wiki/List_of_Hallmark_Channel_Original_Movies_(2020s)"
SCHEDULES = {
    "TVLine": "https://www.tvline.com/2287838/2026-christmas-tv-movie-schedule-hallmark-lifetime-netflix/",
    "Den of Geek": "https://www.denofgeek.com/tv/christmas-movies-tv-specials-full-2026-schedule/",
    "Geeky Hobbies": "https://www.geekyhobbies.com/2026-christmas-tv-and-streaming-schedule/",
}
EVENTS = {"ctc": "Countdown to Christmas", "moc": "Miracles of Christmas", "cij": "Christmas in July"}
# Hand review of the 104 schedule titles the script could not match (Dec 11, 2026). Only 2026 premieres are kept
# here: the schedules give their date and network, so title + year identifies them.
REVIEWED = [
    ("A Very Merry Detour", 2026, "Lifetime", "2026-12-12", "TVLine", ""),
    ("Letters From Christmas Past", 2026, "Lifetime", "2026-12-13", "TVLine", ""),
    ("An Inseparable Christmas", 2026, "Lifetime", "2026-12-12", "Geeky Hobbies", ""),
    ("A Christmas Rescue", 2026, "Great American Family", "2026-11-28", "TVLine", ""),
    ("Another Disaster Holiday", 2026, "Netflix", "2026-12-11", "Geeky Hobbies",
     "Sources disagree on the date: Geeky Hobbies says Dec 11, Den of Geek says Dec 18."),
]


def norm(t: str) -> str:
    t = html.unescape(t or "").lower().replace("’", "'").replace("&", "and")
    t = re.sub(r"^(debbie macomber'?s|karen kingsbury'?s) ", "", t)
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return re.sub(r"^(the|a|an) ", "", t)


def catalog_index() -> tuple[dict, dict, set]:
    ms, cur = common.movies(), common.curation()
    by_id = {m["tmdb_id"]: m for m in ms}
    by_title = defaultdict(list)
    for m in ms:
        names = {m.get("title"), m.get("original_title")} | set(cur["aliases"].get(str(m["tmdb_id"]), []) or [])
        fact = cur["facts"].get(str(m["tmdb_id"]))
        if isinstance(fact, dict) and fact.get("aka"):
            names.add(fact["aka"])
        for t in names:
            if t:
                by_title[norm(t)].append(m.get("year") or 0)
    other = {norm(re.split(r" \(\d{4}\)|:", why)[0]) for k, why in cur["exclude_why"].items() if k.isdigit()}
    hol = common.DATA / "holidays.json"
    if hol.exists():
        for rows in json.loads(hol.read_text()).values():
            other |= {norm(m.get("title", "")) for m in rows if isinstance(rows, list) and isinstance(m, dict)}
    return by_id, by_title, other


def held(by_title: dict, title: str, year: int | None) -> bool:
    return any(year is None or abs(y - year) <= 1 for y in by_title.get(norm(title), []))


def wikidata(work: Path, by_id: dict, by_title: dict) -> tuple[list[dict], dict]:
    rows = json.loads((work / "wd" / "christmas-films.json").read_text())["results"]["bindings"]
    films = {}
    for b in rows:
        try:
            tid = int(b["tmdb"]["value"])
        except ValueError:
            continue
        year = int(b["year"]["value"]) if "year" in b else None
        e = films.setdefault(tid, {"tmdb_id": tid, "title": b["itemLabel"]["value"], "year": year,
                                   "qid": b["item"]["value"].rsplit("/", 1)[1]})
        if year and (e["year"] is None or year < e["year"]):
            e["year"] = year
    cur = common.curation()
    excluded = {int(k) for k in cur["exclude_why"] if k.isdigit()} | {int(x) for x in cur["exclude"]}
    missing, c = [], Counter()
    for tid, e in sorted(films.items()):
        if tid in by_id:
            c["in catalog, published" if by_id[tid].get("featured") else "in catalog, not published"] += 1
        elif tid in excluded:
            c["excluded on purpose"] += 1
        elif e["year"] and held(by_title, e["title"], e["year"]):
            c["in catalog under another TMDB id (same title and year)"] += 1
        else:
            c["missing"] += 1
            missing.append(e)
    decades = Counter("no year" if not e["year"] else "before 1980" if e["year"] < 1980 else f"{e['year'] // 10 * 10}s"
                      for e in missing)
    for e in missing:
        e["named"] = not re.fullmatch(r"Q\d+", e["title"])  # Wikidata has no English title for some
        e["title_says_christmas"] = e["named"] and bool(CHRISTMAS_WORDS.search(e["title"]))
    c["missing, title has a Christmas word (the pipeline's own word list)"] = sum(e["title_says_christmas"] for e in missing)
    c["missing, no English title on Wikidata (left off the list)"] = sum(not e["named"] for e in missing)
    return missing, {"christmas_films_with_tmdb_id": len(films), **dict(c), "missing_by_decade": dict(sorted(decades.items()))}


def hallmark(work: Path, by_title: dict, other: set) -> tuple[list[dict], dict]:
    page = (work / "wp" / "h2020.html").read_text(errors="replace")
    year, net, missing, per_year = None, None, [], defaultdict(Counter)
    for part in re.split(r'(<h[23][^>]*id="[^"]+"[^>]*>)', page):
        head = re.match(r'<h([23])[^>]*id="([^"]+)"', part)
        if head:
            hid = html.unescape(head.group(2))
            if re.fullmatch(r"20\d\d", hid):
                year, net = int(hid), None
            elif head.group(1) == "3":
                net = re.sub(r"_\d+$", "", hid).replace("_", " ")
            continue
        if not year:
            continue
        for table in re.findall(r'<table class="wikitable[^"]*"[^>]*>(.*?)</table>', part, re.S):
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S):
                cells = [html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<sup.*?</sup>", "", c, flags=re.S))).strip()
                         for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
                if len(cells) < 4 or cells[0] == "Movie":
                    continue
                title, marks = cells[0], []
                for _ in range(3):  # event markers such as "(CtC)" follow the title, sometimes two of them
                    m = re.search(r"\s*\(([A-Za-z0-9&]{1,6})\)\s*\*?$", title)
                    if not m:
                        break
                    marks.append(m.group(1).lower())
                    title = title[:m.start()].rstrip("*†‡ ").strip()
                event = next((EVENTS[k] for k in marks if k in EVENTS), None)
                if not event:
                    continue
                when = None
                for c in cells[1:]:
                    try:
                        when = datetime.datetime.strptime(c.split("[")[0].strip(), "%B %d, %Y").date().isoformat()
                        break
                    except ValueError:
                        pass
                if held(by_title, title, year):
                    per_year[year]["in catalog"] += 1
                elif norm(title) in other:
                    per_year[year]["other holiday section or excluded on purpose"] += 1
                else:
                    per_year[year]["missing"] += 1
                    missing.append({"title": title.replace("’", "'"), "year": year, "premiere": when, "network": net,
                                    "event": event})
    return missing, {str(y): dict(c) for y, c in sorted(per_year.items())}


def keyword_share() -> dict:
    """Share of catalog movies per year that carry one of the keywords discovery searches for."""
    words = {k.lower() for k in common.curation()["keywords"]}
    out = {}
    for y in range(2018, 2028):
        ms = [m for m in common.movies() if m.get("year") == y]
        with_kw = sum(1 for m in ms if words & {str(k).lower() for k in m.get("keywords") or []})
        out[str(y)] = {"movies": len(ms), "with_a_discovery_keyword": with_kw}
    return out


def main(work: Path) -> None:
    by_id, by_title, other = catalog_index()
    wd_missing, wd_counts = wikidata(work, by_id, by_title)
    hm_missing, hm_counts = hallmark(work, by_title, other)
    labels = defaultdict(list)
    lookup = work / "wd" / "label-lookup.json"
    if lookup.exists():
        for r in json.loads(lookup.read_text())["found"]:
            labels[norm(r["label"])].append(r)

    items, seen_ids, seen_titles = [], set(), set()

    def add(tmdb_id, title, year, source, note="", **more):
        key = (norm(title), year)
        if (tmdb_id and tmdb_id in seen_ids) or key in seen_titles:
            return
        seen_ids.add(tmdb_id)
        seen_titles.add(key)
        value = {"title": title, "year": year, **{k: v for k, v in more.items() if v}}
        items.append({"tmdb_id": tmdb_id, "type": "missing_movie", "value": value, "source": source, "checked": CHECKED,
                      "links": [], "note": note})

    for title, year, net, when, site, note in REVIEWED:
        if not held(by_title, title, year):
            add(None, title, year, SCHEDULES[site], note or "On the 2026 holiday schedule; TMDB id not looked up yet.",
                premiere=when, network=net)
    for r in hm_missing:
        hit = [x for x in labels.get(norm(r["title"]), []) if x["tmdb_id"] not in by_id
               and (not x["date"] or abs(int(x["date"][:4]) - r["year"]) <= 1)]
        tid = hit[0]["tmdb_id"] if len(hit) == 1 else None
        add(tid, r["title"], r["year"], WIKIPEDIA, f"Hallmark {r['event']} premiere."
            + ("" if tid else " TMDB id not looked up yet."), premiere=r["premiere"], network=r["network"])
    for e in sorted(wd_missing, key=lambda e: (not e["title_says_christmas"], e["tmdb_id"])):
        if e["named"]:
            add(e["tmdb_id"], e["title"], e["year"], f"https://www.wikidata.org/wiki/{e['qid']}",
                "Wikidata genre: Christmas film. " + ("Title has a Christmas word." if e["title_says_christmas"] else
                "Lead only: the title has no Christmas word and Wikidata's genre tag is broad (it also tags films that "
                "are only set at Christmas)."))

    coverage = {"checked": CHECKED, "wikidata": wd_counts, "hallmark_holiday_premieres_by_year": hm_counts,
                "catalog_movies_with_a_discovery_keyword_by_year": keyword_share(),
                "schedule_premieres_2026_missing": [r[0] for r in REVIEWED if not held(by_title, r[0], r[1])],
                "missing_list": {"file": "docs/deep-check/verified-missing-movies.json", "items": len(items),
                                 "with_tmdb_id": sum(1 for i in items if i["tmdb_id"])}}
    (common.OUT / "phase3-coverage.json").write_text(json.dumps(coverage, indent=1, ensure_ascii=False) + "\n")
    out = {"_shape": "One item per fact: tmdb_id (the movie the item is about; null when not looked up yet), type, value, "
                     "source (URL), checked (date), links (TMDB ids of other movies the fact points to), note.",
           "_about": "Movies that Wikidata (genre: Christmas film), Hallmark's holiday premiere lists or the 2026 TV "
                     "schedules name and that the catalog pinned in data/licensed.lock does not hold, matched on TMDB id, "
                     "then title + year. Nothing on the site reads this file. Publishing is still decided by the "
                     "pipeline's inclusion rules.",
           "checked": CHECKED, "items": items}
    dest = common.ROOT / "docs" / "deep-check" / "verified-missing-movies.json"
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(coverage, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
