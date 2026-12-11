"""Phase 1 baseline: fill rate and provenance coverage per field and rank band, plus the stratified random sample
that the error-rate check reads. Offline, deterministic (fixed seed), whole catalog.

    python tools/audit/phase1_baseline.py

Writes docs/audit-2026-12-11/phase1-fill-rates.json, phase1-provenance.json and phase1-sample.csv.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from tools.audit import common  # noqa: E402

SEED = 20261211
PER_BAND = {"1-100": 20, "101-300": 20, "301-1000": 20, "1001-1500": 20, "1501-2500": 20, "2501+": 20}
GROUPS = [b[0] for b in common.BANDS] + ["secretly", "unpublished"]


def any_provider(m: dict) -> bool:
    p = m.get("providers") or {}
    return any(p.get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))


def research() -> dict:
    out = {}
    for name in ("web", "wikidata", "pageviews"):
        try:
            out[name] = json.loads((common.DATA / "research" / f"{name}.json").read_text())["movies"]
        except (OSError, KeyError, ValueError):
            out[name] = {}
    return out


def fields(m: dict, res: dict) -> dict[str, bool]:
    """field -> filled?"""
    p = m.get("premiere") or {}
    r = m.get("ratings") or {}
    web = res["web"].get(str(m["tmdb_id"])) or {}
    wd = res["wikidata"].get(str(m["tmdb_id"])) or {}
    tv_like = (m.get("release") == "tv") or "TV Movie" in (m.get("genres") or [])
    out = {
        "premiere": bool(p),
        "premiere.date": bool(p.get("date")),
        "premiere.where (tv/streaming premieres only)": bool(p.get("where")) if p.get("how") in ("tv", "streaming") else None,
        "broadcaster (TV movies only)": bool(m.get("broadcaster")) if tv_like else None,
        "network known (premiere.where or broadcaster; TV movies only)":
            bool(m.get("broadcaster") or (p.get("where") if p.get("how") in ("tv", "streaming") else None)) if tv_like else None,
        "release (first US release type)": bool(m.get("release")),
        "certification": bool(m.get("certification")) and m.get("certification") != "NR",
        "runtime": bool(m.get("runtime")),
        "cast": bool(m.get("cast")),
        "director": bool(m.get("director")),
        "poster": bool(m.get("poster")),
        "availability (any US option)": any_provider(m),
        "availability (subscription/free/ads)": any(((m.get("providers") or {}).get(k)) for k in ("flatrate", "free", "ads")),
        "year": bool(m.get("year")),
        "overview": bool(m.get("overview")),
        "imdb_id": bool(m.get("imdb_id")),
        "extra: backdrop": bool(m.get("backdrop")),
        "extra: trailer": bool(m.get("trailer")),
        "extra: tagline": bool(m.get("tagline")),
        "extra: keywords": bool(m.get("keywords")),
        "extra: studios": bool(m.get("studios")),
        "extra: advisories": bool(m.get("advisories")),
        "extra: rating tmdb (any votes)": "tmdb" in r,
        "extra: rating tmdb (25+ votes, shown on cards)": (r.get("tmdb") or {}).get("votes", 0) >= 25,
        "extra: critics rt": "rt" in r,
        "extra: critics metacritic": "metacritic" in r,
        "extra: picks score": bool((m.get("score") or {}).get("picks")),
        "extra: on a best-of list": bool(m.get("lists")),
        "extra: research set_in": bool(web.get("set_in") or wd.get("set_in")),
        "extra: research filmed_in": bool(web.get("filmed_in") or wd.get("filmed_in")),
        "extra: research facts": bool(web.get("facts")),
        "extra: research connections/links": bool(web.get("connections") or wd.get("links")),
        "extra: research awards": bool(wd.get("awards")),
        "extra: research box office": bool(wd.get("box_office")),
        "extra: wikipedia pageviews": str(m["tmdb_id"]) in res["pageviews"],
        "extra: home_premiere (non-US TV movies)": bool(m.get("home_premiere")) if (m.get("lang") not in (None, "en") and not p) else None,
    }
    return out


def fill_rates(ms: list[dict], res: dict) -> dict:
    counts: dict[str, dict[str, list[int]]] = defaultdict(lambda: {g: [0, 0] for g in GROUPS})
    sizes = Counter()
    for m in ms:
        g = common.group(m)
        sizes[g] += 1
        for f, ok in fields(m, res).items():
            if ok is None:
                continue
            counts[f][g][1] += 1
            counts[f][g][0] += bool(ok)
    table = {}
    for f, by in counts.items():
        row = {}
        for g in GROUPS:
            n, d = by[g]
            row[g] = {"filled": n, "of": d, "pct": round(100 * n / d, 1) if d else None}
        pub = [by[g] for g in GROUPS if g != "unpublished"]
        n, d = sum(x[0] for x in pub), sum(x[1] for x in pub)
        row["published"] = {"filled": n, "of": d, "pct": round(100 * n / d, 1) if d else None}
        table[f] = row
    return {"group_sizes": {g: sizes[g] for g in GROUPS}, "fields": table}


def provenance(ms: list[dict], res: dict) -> dict:
    """Per field: how many published values carry (a) a recorded source, (b) a recorded date checked, per value.
    "implicit" = the field has one pipeline source for every movie (TMDB or Wikidata) but nothing on the value says so."""
    cur, log = common.curation(), common.curation_log()
    facts = {k: v for k, v in cur.get("facts", {}).items() if not k.startswith("_")}
    fact_dates = {(r["tmdb_id"]): r["date"] for r in log if r["section"] == "facts" and r["tmdb_id"]}
    vibe_log: dict[str, list[dict]] = defaultdict(list)
    for r in log:
        if r["section"] == "vibes" and r["tmdb_id"]:
            vibe_log[r["tmdb_id"]].append(r)
    pub = [m for m in ms if m.get("featured")]
    rows: dict[str, dict] = {}

    def row(name: str, values: int, source: int, date: int, implicit: str | None, note: str = "") -> None:
        rows[name] = {"values": values, "with_source": source, "with_date_checked": date,
                      "source_pct": round(100 * source / values, 1) if values else None,
                      "date_pct": round(100 * date / values, 1) if values else None,
                      "implicit_source": implicit, "note": note}

    for field in ("premiere", "certification", "release", "year", "title"):
        vals = [m for m in pub if m.get(field)]
        src = [m for m in vals if field in facts.get(str(m["tmdb_id"]), {}) or
               (field == "year" and "release_date" in facts.get(str(m["tmdb_id"]), {}))]
        dated = [m for m in src if fact_dates.get(str(m["tmdb_id"]))]
        row(field, len(vals), len(src), len(dated), "TMDB (derived for release)",
            "source/date exist only where a curation 'facts' entry pins the value; date is the curation-log row date")
    vals = [m for m in pub if m.get("broadcaster")]
    row("broadcaster", len(vals), 0, 0, "Wikidata P449", "no per-value source, no check date")
    for field in ("runtime", "cast", "director", "poster", "overview"):
        vals = [m for m in pub if m.get(field)]
        row(field, len(vals), 0, 0, "TMDB", "no per-value source, no check date")
    vals = [m for m in pub if any((m.get("providers") or {}).get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))]
    row("availability (where to watch)", len(vals), len([m for m in vals if (m.get("providers") or {}).get("link")]), 0,
        "JustWatch via TMDB", "source = the TMDB watch link; no per-movie check date (only the run time in runs.jsonl)")
    n = s = 0
    for m in pub:
        for name, v in (m.get("ratings") or {}).items():
            n += 1
            s += bool(v.get("via")) or name == "tmdb"
    row("ratings", n, s, 0, None, "'via' names the source (TMDB has no tag); no check date")

    # tags: rule-made vs hand-made, and which hand-made ones have a logged source
    curated = cur.get("vibes", {})
    rule_tags = hand_tags = hand_src = hand_dated = removals = removals_src = 0
    for m in pub:
        extra = curated.get(str(m["tmdb_id"])) or []
        adds = {t for t in extra if not t.startswith("-")}
        final = set(m.get("vibes") or [])
        logged = vibe_log.get(str(m["tmdb_id"]), [])
        sourced = {t for r in logged if r["source"].strip() for t in r["detail"].split()}
        dated = {t for r in logged if r["date"].strip() for t in r["detail"].split()}
        for t in final:
            if t in adds:
                hand_tags += 1
                hand_src += t in sourced
                hand_dated += t in dated
            else:
                rule_tags += 1
        for t in extra:
            if t.startswith("-"):
                removals += 1
                removals_src += t in sourced
    row("tags: rule-made", rule_tags, 0, 0, "npp/tags.py from TMDB genres, keywords, summary, network",
        "nothing records which rule (genre, keyword or summary pattern) produced a tag")
    row("tags: hand-added", hand_tags, hand_src, hand_dated, None,
        "source and date come from data/curation-log.csv rows; curation.json itself holds neither")
    row("tags: hand-removed", removals, removals_src, removals, None, "same; a removal is a '-tag' entry")

    web = res["web"]
    pub_ids = {str(m["tmdb_id"]) for m in pub}
    for kind in ("facts", "set_in", "filmed_in", "connections"):
        n = s = 0
        for tid, w in web.items():
            if tid not in pub_ids:
                continue
            for item in w.get(kind) or []:
                n += 1
                s += bool(item.get("source"))
        row(f"research {kind}", n, s, 0, None,
            "per-item source URL; one file-level researched_at (2026-12-06), no per-item check date")
    return rows


def sample(pool: list[dict]) -> list[dict]:
    rng = random.Random(SEED)
    out = []
    for name, lo, hi in common.BANDS:
        band = [m for m in pool if lo <= m["_rank"] <= hi]
        out += sorted(rng.sample(band, min(PER_BAND[name], len(band))), key=lambda m: m["_rank"])
    return out


def main() -> None:
    ms = common.movies()
    pool = common.ranked(ms)
    res = research()
    common.OUT.mkdir(parents=True, exist_ok=True)
    pin = {"data_commit": common.lock()["commit"], "movies": len(ms), "published_main": len(pool)}
    (common.OUT / "phase1-fill-rates.json").write_text(json.dumps({"pin": pin, **fill_rates(ms, res)}, indent=1) + "\n")
    (common.OUT / "phase1-provenance.json").write_text(json.dumps({"pin": pin, "fields": provenance(ms, res)}, indent=1) + "\n")
    rows = sample(pool)
    with (common.OUT / "phase1-sample.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["band", "rank", "tmdb_id", "title", "year", "first_us_release", "our_tags"])
        for m in rows:
            w.writerow([common.band_of(m["_rank"]), m["_rank"], m["tmdb_id"], m["title"], m.get("year") or "",
                        m.get("release") or "unknown", ";".join(m.get("vibes") or [])])
    print(f"{len(ms)} movies, {len(pool)} published main-list; sample of {len(rows)} written")


if __name__ == "__main__":
    main()
