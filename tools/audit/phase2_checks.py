"""Phase 2: bulk checks a script can do with no network. Writes docs/audit-2026-12-11/phase2-checks.json.

    python tools/audit/phase2_checks.py [--data-repo ../north-pole-picks-data] [--dist dist]

Sections: identity (duplicates), schema (ranges and fields that contradict each other), curation (is every
hand-made rule still reflected in the data, are any left pointing at nothing), snapshots (values lost or
flipping between refreshes, needs --data-repo), runlog (stale or silently failed steps), build (does the built
site hold the same movies as the data, needs --dist), fills (empty fields a script can fill from data we
already hold). Output is counts, TMDB ids and titles only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from npp import catalog, changes, tags  # noqa: E402
from tools.audit import common  # noqa: E402

TODAY = date(2026, 12, 11)
CERTS = {"G", "PG", "PG-13", "R", "NC-17", "NR", "TV-Y", "TV-Y7", "TV-Y7-FV", "TV-G", "TV-PG", "TV-14", "TV-MA"}
ORIGINS = {"hallmark", "lifetime", "gaf", "netflix-original"}
# Sister names that mean the same network, so "ABC" vs "American Broadcasting Company" is not a mismatch.
SAME_NETWORK = [("abc family", "freeform", "fox family"), ("abc", "american broadcasting company"),
                ("fox", "fox broadcasting company"), ("hallmark movies & mysteries", "hallmark mystery"),
                ("lifetime", "lifetime movie network", "lmn"), ("gac family", "great american family"),
                ("up", "uptv", "up tv"), ("ion", "ion television"), ("hbo max", "max"), ("the cw", "cw")]


def ref(m: dict, extra=None) -> dict:
    out = {"tmdb_id": m["tmdb_id"], "title": m["title"], "year": m.get("year"), "rank": m.get("_rank")}
    if extra is not None:
        out["detail"] = extra
    return out


def day(s: str | None) -> date | None:
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def has(v) -> bool:
    return v not in (None, "", [], {})


def same_network(a: str, b: str) -> bool:
    a, b = a.lower().strip(), b.lower().strip()
    if a == b or a in b or b in a:
        return True
    return any(a in group and b in group for group in SAME_NETWORK)


class Report:
    def __init__(self) -> None:
        self.checks: dict[str, dict] = {}

    def add(self, section: str, name: str, m: dict | None = None, extra=None, item=None) -> None:
        c = self.checks.setdefault(f"{section}: {name}", {"section": section, "count": 0, "items": []})
        c["count"] += 1
        c["items"].append(item if item is not None else ref(m, extra))

    def zero(self, section: str, name: str) -> None:
        self.checks.setdefault(f"{section}: {name}", {"section": section, "count": 0, "items": []})


def identity(rep: Report, ms: list[dict], pub: list[dict]) -> None:
    for key in ("tmdb_id", "imdb_id", "id"):
        rep.zero("identity", f"duplicate {key}")
        seen: dict = defaultdict(list)
        for m in ms:
            if m.get(key):
                seen[m[key]].append(m)
        for group in seen.values():
            if len(group) > 1:
                rep.add("identity", f"duplicate {key}", item=[ref(m) for m in group])
    twins: dict = defaultdict(list)
    for m in pub:
        twins[(re.sub(r"[^a-z0-9]+", " ", m["title"].lower()).strip(), m.get("year"))].append(m)
    for group in twins.values():
        if len(group) > 1:
            rep.add("identity", "same title and year, different TMDB id (possible duplicate)",
                    item=[ref(m, {"director": m.get("director"), "imdb_id": bool(m.get("imdb_id")), "runtime": m.get("runtime")})
                          for m in group])
    for m in pub:
        if m["id"] != catalog.slugify(m["title"], m["year"]) and not m["id"].endswith(str(m["tmdb_id"])):
            rep.add("identity", "page address does not match the title (title pinned by a fact; address kept on purpose)", m, m["id"])


def schema(rep: Report, pub: list[dict]) -> None:
    for name in ("runtime outside 20-300 minutes", "year outside 1895-2027", "certification is not a US rating",
                 "premiere.how not one of tv/streaming/theaters/video", "premiere.date not a date",
                 "tag not in the tag list", "concert and musical together", "kids tag on PG-13/TV-14 or stronger",
                 "family tag on R/TV-MA", "classic tag does not match the year", "short tag does not match the runtime",
                 "two origin tags", "theatrical tag does not match first-release type",
                 "TV-network origin tag but first release is not tv", "international tag on an English-language movie",
                 "grown-ups together with kids or family", "Picks Score outside 0-100",
                 "where-to-watch entries without a link", "where-to-watch link is for another movie",
                 "imdb_id not in tt1234567 form", "poster path malformed"):
        rep.zero("schema", name)
    for m in pub:
        y, p, v = m.get("year"), m.get("premiere") or {}, set(m.get("vibes") or [])
        if m.get("runtime") is not None and not 20 <= m["runtime"] <= 300:
            rep.add("schema", "runtime outside 20-300 minutes", m, m["runtime"])
        if y is not None and not 1895 <= y <= 2027:
            rep.add("schema", "year outside 1895-2027", m, y)
        if m.get("certification") and m["certification"] not in CERTS:
            rep.add("schema", "certification is not a US rating", m, m["certification"])
        if p:
            pd = day(p.get("date"))
            if p.get("how") not in ("tv", "streaming", "theaters", "video"):
                rep.add("schema", "premiere.how not one of tv/streaming/theaters/video", m, p.get("how"))
            if not pd:
                rep.add("schema", "premiere.date not a date", m, p.get("date"))
            elif y and pd.year < y:
                rep.add("schema", "US premiere is before the movie's year", m, {"premiere": p["date"], "year": y})
            elif y and pd.year - y >= 2:
                rep.add("schema", "US premiere 2+ years after the movie's year (re-release or late US debut)", m,
                        {"premiere": p["date"], "year": y})
            if pd and pd > TODAY:
                rep.add("schema", "premiere is in the future (upcoming movie)", m, p["date"])
            if p.get("how") == "theaters" and m.get("release") != "theatrical":
                rep.add("schema", "premiere says theaters but first-release type is not theatrical", m, m.get("release"))
            if p.get("how") == "streaming" and m.get("release") == "tv":
                rep.add("schema", "premiere says streaming but first-release type is tv", m,
                        {"where": p.get("where"), "broadcaster": m.get("broadcaster")})
            if p.get("how") in ("tv", "video") and m.get("release") == "theatrical":
                rep.add("schema", "premiere says tv/video but first-release type is theatrical", m, p.get("how"))
            if p.get("how") in ("tv", "streaming") and not p.get("where") and not m.get("broadcaster"):
                rep.add("schema", "TV or streaming premiere with no network or service named", m,
                        sorted(v & ORIGINS) or p.get("how"))
            if p.get("how") in ("tv", "streaming") and p.get("where") and m.get("broadcaster") and not any(
                    same_network(p["where"], b) for b in m["broadcaster"]):
                rep.add("schema", "premiere network differs from the Wikidata broadcaster", m,
                        {"where": p["where"], "broadcaster": m["broadcaster"]})
        if m.get("release_date") and y and day(m["release_date"]) and day(m["release_date"]).year != y:
            rep.add("schema", "year differs from the release date's year (year pinned by a fact)", m,
                    {"release_date": m["release_date"], "year": y})
        if v - set(tags.ALL):
            rep.add("schema", "tag not in the tag list", m, sorted(v - set(tags.ALL)))
        if {"concert", "musical"} <= v:
            rep.add("schema", "concert and musical together", m)
        if "kids" in v and m.get("certification") in {"PG-13", "R", "NC-17", "TV-14", "TV-MA"}:
            rep.add("schema", "kids tag on PG-13/TV-14 or stronger", m, m.get("certification"))
        if "family" in v and m.get("certification") in {"R", "NC-17", "TV-MA"}:
            rep.add("schema", "family tag on R/TV-MA", m)
        if ("classic" in v) != bool(y and y < 1975):
            rep.add("schema", "classic tag does not match the year", m, y)
        if ("short" in v) != bool(m.get("runtime") and m["runtime"] < 40):
            rep.add("schema", "short tag does not match the runtime", m, m.get("runtime"))
        if len(v & ORIGINS) > 1:
            rep.add("schema", "two origin tags", m, sorted(v & ORIGINS))
        if ("theatrical" in v) != (m.get("release") == "theatrical"):
            rep.add("schema", "theatrical tag does not match first-release type", m, m.get("release"))
        if v & {"hallmark", "lifetime", "gaf"} and m.get("release") != "tv":
            rep.add("schema", "TV-network origin tag but first release is not tv", m, m.get("release"))
        if "international" in v and m.get("lang") == "en":
            rep.add("schema", "international tag on an English-language movie", m)
        if "grown-ups" in v and v & {"kids", "family"}:
            rep.add("schema", "grown-ups together with kids or family", m)
        if "date-night" in v and m.get("release") == "tv":
            rep.add("schema", "date-night tag on a TV movie", m)
        if "royal" in v and "romance" not in v:
            rep.add("schema", "royal tag without romance", m)
        if "horror" in v and v & {"thriller", "mystery", "crime"}:
            rep.add("schema", "horror together with thriller, mystery or crime", m)
        if not v:
            rep.add("schema", "no tags at all", m)
        elif not v & set(tags.KIND):
            rep.add("schema", "no kind tag (comedy, drama, romance...)", m)
        picks = (m.get("score") or {}).get("picks")
        if picks is not None and not 0 <= picks <= 100:
            rep.add("schema", "Picks Score outside 0-100", m, picks)
        pr = m.get("providers") or {}
        listed = any(pr.get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))
        if listed and not pr.get("link"):
            rep.add("schema", "where-to-watch entries without a link", m)
        if pr.get("link") and f"/movie/{m['tmdb_id']}" not in pr["link"]:
            rep.add("schema", "where-to-watch link is for another movie", m, pr["link"])
        if m.get("imdb_id") and not re.fullmatch(r"tt\d{7,9}", m["imdb_id"]):
            rep.add("schema", "imdb_id not in tt1234567 form", m, m["imdb_id"])
        if m.get("poster") and not re.fullmatch(r"/\w+\.(jpg|png)", m["poster"]):
            rep.add("schema", "poster path malformed", m)
        for field in ("overview", "poster"):
            if not m.get(field):
                rep.add("schema", f"no {field}", m)
        if m.get("advisories"):
            rep.add("schema", "has a content advisory (the field is empty everywhere else)", m)
    rep.zero("schema", "has a content advisory (the field is empty everywhere else)")


def curation_checks(rep: Report, ms: list[dict], cur: dict) -> None:
    by = {m["tmdb_id"]: m for m in ms}
    excluded = set(cur["exclude"])

    def entries(section: str) -> dict:
        return {int(k): v for k, v in cur[section].items() if k.isdigit()}

    for name in ("fact not reflected in the data", "tag override not reflected in the data",
                 "Secretly Christmas pick not flagged", "hand-featured movie not published",
                 "excluded movie still in the data"):
        rep.zero("curation", name)
    for section in ("approved", "feature", "secretly_christmas", "vibes", "facts", "aliases"):
        for k, v in entries(section).items():
            if k not in by:
                rep.add("curation", "entry points at a movie that is not in the data (all are also excluded: dead entries)"
                        if k in excluded else "entry points at a movie that is not in the data and is not excluded",
                        item={"section": section, "tmdb_id": k, "entry": v if isinstance(v, (str, list)) else "fact"})
    for k, fact in entries("facts").items():
        m = by.get(k)
        for field, want in fact.items() if m else ():
            if field in ("source", "why", "aka"):
                continue
            got = m.get(field)
            if field == "premiere" and isinstance(want, dict):
                bad = {kk: vv for kk, vv in want.items() if (got or {}).get(kk) != vv}
            else:
                bad = {} if got == want else {field: want}
            if bad:
                rep.add("curation", "fact not reflected in the data", m, bad)
    for k, overrides in entries("vibes").items():
        m = by.get(k)
        v = set((m or {}).get("vibes") or [])
        for t in overrides if m else ():
            if (t.startswith("-") and t[1:] in v) or (not t.startswith("-") and t not in v):
                rep.add("curation", "tag override not reflected in the data", m, t)
    for k in entries("secretly_christmas"):
        if k in by and not by[k].get("secretly"):
            rep.add("curation", "Secretly Christmas pick not flagged", by[k])
    for section in ("feature", "approved"):
        for k in entries(section):
            if k in by and not by[k].get("featured"):
                rep.add("curation", "hand-featured movie not published", by[k], section)
    for k in excluded & set(by):
        rep.add("curation", "excluded movie still in the data", by[k])
    log = common.curation_log()
    tag_rows = [r for r in log if r["section"] == "vibes"]
    rep.checks["curation: logged tag changes without a source"] = {
        "section": "curation", "count": sum(1 for r in tag_rows if not r["source"].strip()),
        "of": len(tag_rows), "by_ai": dict(Counter(r["ai"] for r in tag_rows if not r["source"].strip())), "items": []}


def git_json(repo: Path, commit: str, path: str) -> list[dict]:
    return json.loads(subprocess.check_output(["git", "-C", str(repo), "show", f"{commit}:{path}"]))


def snapshots(rep: Report, data_repo: Path) -> None:
    """Every published version of movies.json in the private data repo, oldest first: what was lost or flipped."""
    commits = subprocess.check_output(["git", "-C", str(data_repo), "log", "--reverse", "--format=%h %cI", "--", "movies.json"],
                                      text=True).split("\n")
    commits = [c.split() for c in commits if c.strip()]
    fields = ["premiere", "certification", "broadcaster", "release", "runtime", "director", "poster", "imdb_id", "year",
              "title", "trailer", "home_premiere"]
    prev = None
    out = []
    for sha, when in commits:
        cur = {m["tmdb_id"]: m for m in git_json(data_repo, sha, "movies.json")}
        if prev is not None:
            lost, changed = Counter(), Counter()
            reordered = 0
            for i in set(prev[1]) & set(cur):
                a, b = prev[1][i], cur[i]
                for f in fields:
                    if has(a.get(f)) and not has(b.get(f)):
                        lost[f] += 1
                    elif has(a.get(f)) and a.get(f) != b.get(f):
                        changed[f] += 1
                for src in ("rt", "metacritic"):
                    if (a.get("ratings") or {}).get(src) and not (b.get("ratings") or {}).get(src):
                        lost["ratings." + src] += 1
                da, db = (a.get("director") or "").split(", "), (b.get("director") or "").split(", ")
                reordered += da != db and sorted(da) == sorted(db)
            events, dropped = changes.diff(list(prev[1].values()), list(cur.values()), when[:10])
            live_tv = sum(1 for e in events if e["service"] in ("fubo", "philo"))
            out.append({"from": prev[0], "to": sha, "published": when, "removed": len(set(prev[1]) - set(cur)),
                        "added": len(set(cur) - set(prev[1])), "values_lost": dict(lost), "values_changed": dict(changed),
                        "director_same_names_new_order": reordered, "streaming_events": len(events),
                        "streaming_events_fubo_philo": live_tv, "streaming_batch_dropped": dropped})
        prev = (sha, cur)
    rep.checks["snapshots: refresh-to-refresh changes (private data repo)"] = {"section": "snapshots", "count": len(out), "items": out}


def runlog(rep: Report) -> None:
    rows = [json.loads(line) for line in (common.DATA / "runs.jsonl").read_text().splitlines() if line.strip()]
    live = [r for r in rows if r.get("tmdb_requests")]
    ok_live = [r for r in live if r.get("status") != "failed"]
    since = [r for r in rows if r["at"] > ok_live[-1]["at"]]
    longest, run = 0, 0
    for r in rows:
        run = run + 1 if r.get("status") == "failed" else 0
        longest = max(longest, run)
    rep.checks["runlog: summary"] = {"section": "runlog", "count": len(rows), "items": [{
        "runs": len(rows), "first": rows[0]["at"], "last": rows[-1]["at"],
        "status": dict(Counter(r.get("status") for r in rows)),
        "failed_validation": sum(1 for r in rows if "validation failed" in str(r.get("error"))),
        "longest_run_of_failures": longest,
        "wikidata_failed": sum(1 for r in rows if str(r.get("wikidata", "")).startswith("failed")),
        "runs_with_live_tmdb_fetch": len(live), "runs_from_cache_only": len(rows) - len(live),
        "last_published_live_fetch": ok_live[-1]["at"],
        "published_runs_after_it_from_cache_only": [r["at"] for r in since if r.get("status") != "failed"],
        "runs_with_leaving_truncated": sum(1 for r in rows if r.get("leaving_truncated")),
        "last_run_leaving_truncated": rows[-1].get("leaving_truncated"),
        "last_run": {k: rows[-1].get(k) for k in ("movies", "blank_where", "with_broadcaster", "with_critics",
                                                 "certifications_retained", "ratings_retained", "warnings")},
    }]}
    tagrows = (common.DATA / "tag-review-runs.csv").read_text().strip().splitlines()
    rep.checks["runlog: daily tag check"] = {"section": "runlog", "count": len(tagrows) - 1,
                                             "items": [{"last_row_date": tagrows[-1].split(",")[0]}]}


def build_check(rep: Report, dist: Path, pub: list[dict]) -> None:
    built = json.loads((dist / "movies.json").read_text())
    pages = {p.parent.name for p in (dist / "movie").glob("*/index.html")}
    ids = {m["id"] for m in pub}
    rep.checks["build: built site vs data"] = {"section": "build", "count": 0, "items": [{
        "published_in_data": len(pub), "rows_in_built_movies_json": len(built), "movie_pages": len(pages),
        "published_without_a_page": sorted(ids - pages)[:20], "pages_without_a_published_movie": sorted(pages - ids)[:20],
        "search_rows_without_a_published_movie": sorted({r["id"] for r in built} - ids)[:20]}]}


def fills(rep: Report, pub: list[dict]) -> None:
    for m in pub:
        p = m.get("premiere") or {}
        if p.get("how") == "tv" and not p.get("where") and m.get("broadcaster"):
            rep.add("fills", "TV premiere with no network named, but Wikidata gives the original broadcaster", m, m["broadcaster"])
    gaps: dict = defaultdict(Counter)
    for m in pub:
        g = common.group(m)
        p = m.get("premiere") or {}
        gaps["premiere"][g] += not p
        gaps["network (TV/streaming premieres)"][g] += bool(p.get("how") in ("tv", "streaming") and not p.get("where")
                                                           and not m.get("broadcaster"))
        gaps["certification"][g] += not m.get("certification")
        gaps["where to watch"][g] += not any((m.get("providers") or {}).get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))
        gaps["imdb_id (blocks Wikidata matching)"][g] += not m.get("imdb_id")
        gaps["poster"][g] += not m.get("poster")
    rep.checks["fills: research gaps left after script fills, by rank band"] = {
        "section": "fills", "count": 0, "items": [{"field": f, **dict(c), "all": sum(c.values())} for f, c in gaps.items()]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-repo", type=Path)
    ap.add_argument("--dist", type=Path)
    args = ap.parse_args()
    ms = common.movies()
    common.ranked(ms)
    pub = [m for m in ms if m.get("featured")]
    rep = Report()
    identity(rep, ms, pub)
    schema(rep, pub)
    curation_checks(rep, ms, common.curation())
    if args.data_repo:
        snapshots(rep, args.data_repo)
    runlog(rep)
    if args.dist:
        build_check(rep, args.dist, pub)
    fills(rep, pub)
    out = {"checked": TODAY.isoformat(), "data_commit": common.lock().get("commit"), "movies": len(ms), "published": len(pub),
           "checks": rep.checks}
    common.OUT.mkdir(parents=True, exist_ok=True)
    (common.OUT / "phase2-checks.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for name, c in rep.checks.items():
        print(f"{c['count']:5}  {name}")


if __name__ == "__main__":
    main()
