"""Phase 4, step 3: turn the checkers' verdicts into hit rates, verified extras and proposed corrections.

    python tools/audit/phase4_reconcile.py <work folder outside the repo>

Reads <work>/claims.json and claims-p1.json (the flat claim lists), <work>/results/*.json (one verdict per claim,
from the checkers that read each claim against a saved copy of its source) and <work>/sources.json.

Writes to the repo:
  docs/audit-2026-12-11/phase4-hit-rates.json    counts per AI and per kind; one row per claim (id, verdict, host)
  docs/deep-check/verified-*.json                confirmed extras in the fixed shape (nothing on the site reads them)
and to the work folder:
  corrections-deepcheck.json                     confirmed claims that would change what the site shows
The corrections stay outside the repo until phase4/6 has assembled and blind-checked them (tools/audit/corrections.py).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.audit import common  # noqa: E402
from tools.audit.phase4_fetch import reachable  # noqa: E402

CHECKED = "2026-12-11"
VERDICTS = ("confirmed", "partly", "wrong", "unsourced", "not_opened")
OFFICIAL = {"www.hallmarkchannel.com", "www.hallmarkplus.com", "www.mylifetime.com", "www.greatamericanfamily.com",
            "www.paramountpressexpress.com", "www.prnewswire.com", "tv.apple.com", "cm-press-site-2021.s3.amazonaws.com"}
PRESS = {"www.rottentomatoes.com", "dove.org", "www.tvinsider.com"}
HOW = {"theatrical": "theaters", "theaters": "theaters", "tv": "tv", "streaming": "streaming", "video": "video"}
EXTRAS = {  # claim kind -> (verified file, type)
    "fun_facts": ("fun-facts", "fun_fact"), "based_on": ("connections", "based_on"), "sequel": ("connections", "sequel"),
    "remake_of": ("connections", "remake_of"), "franchise": ("connections", "franchise"),
    "alt_titles": ("alt-titles", "alt_title"), "filmed_in": ("places", "filmed_in"), "set_in": ("places", "set_in"),
    "missing_movies": ("missing-movies-deep-check", "missing_movie"),
}


def source_rank(url: str) -> int:
    """Lower is better: official distributor or network, then press, then Wikipedia, then the rest."""
    host = urlparse(url).netloc
    return 0 if host in OFFICIAL else 1 if host in PRESS else 2 if host.endswith("wikipedia.org") else 3


def norm(t: str) -> str:
    t = re.sub(r"[^a-z0-9]+", " ", (t or "").lower().replace("’", "'").replace("&", "and")).strip()
    return re.sub(r"^(the|a|an) ", "", t)


def title_year(text: str) -> tuple[str, int | None]:
    m = re.match(r"^(.*?)\s*\((\d{4})\)\s*$", text or "")
    return (m.group(1), int(m.group(2))) if m else (text or "", None)


def main(work: Path) -> None:
    claims = json.loads((work / "claims.json").read_text()) + json.loads((work / "claims-p1.json").read_text())
    by_id = {c["id"]: c for c in claims}
    verdicts: dict[str, dict] = {}
    for path in sorted((work / "results").glob("batch-*.json")):
        for r in json.loads(path.read_text()):
            if r.get("id") in by_id and r.get("verdict") in VERDICTS:
                verdicts[r["id"]] = r
    movies = common.movies()
    ms = {m["tmdb_id"]: m for m in movies}
    rank_of = {m["tmdb_id"]: m["_rank"] for m in common.ranked(movies)}
    titles = defaultdict(list)
    for m in movies:
        for t in {m.get("title"), m.get("original_title")}:
            if t:
                titles[norm(t)].append(m)

    def link(text: str) -> int | None:
        """TMDB id of a catalog movie named as "Title (Year)". Title + year only, never a title alone."""
        t, y = title_year(text)
        hit = [m for m in titles.get(norm(t), []) if y and abs((m.get("year") or 0) - y) <= 1]
        return hit[0]["tmdb_id"] if len(hit) == 1 else None

    # ---- hit rates -------------------------------------------------------------------------------------------
    rows, per_ai, per_kind = [], defaultdict(Counter), defaultdict(Counter)
    hosts_closed = Counter()
    for c in claims:
        host = urlparse(c["source"]).netloc
        v = verdicts.get(c["id"], {}).get("verdict")
        if v is None:
            v = "source outside this session's network" if not reachable(c["source"]) else "not checked"
            if not reachable(c["source"]):
                hosts_closed[host] += 1
        who = f"{c['ai']} · file {c['file']}"
        per_ai[who][v] += 1
        per_kind[c["kind"]][v] += 1
        rows.append({"id": c["id"], "ai": c["ai"], "file": c["file"], "rank": c["rank"], "tmdb_id": c["tmdb_id"],
                     "kind": c["kind"], "verdict": v, "source_host": host})

    def rate(c: Counter) -> dict:
        opened = sum(c[v] for v in ("confirmed", "partly", "wrong", "unsourced"))
        return {**{k: c[k] for k in sorted(c)}, "opened": opened,
                "confirmed_share_of_opened": round(c["confirmed"] / opened, 3) if opened else None,
                "wrong_share_of_opened": round(c["wrong"] / opened, 3) if opened else None}

    files_seen = sorted({c["file"] for c in claims if c["file"] != "P1"})
    out = {"checked": CHECKED,
           "method": "Each claim was read against a saved copy of the page it cites. Verdicts: confirmed (the page states "
                     "every specific part), partly (some parts), wrong (the page contradicts it or is about another "
                     "movie), unsourced (the page is silent), not_opened (the page could not be downloaded).",
           "claims": len(claims), "checked_against_source": len(verdicts),
           "per_ai": {k: rate(v) for k, v in sorted(per_ai.items())},
           "per_kind": {k: rate(v) for k, v in sorted(per_kind.items())},
           "hosts_outside_network": {"hosts": len(hosts_closed), "claims": sum(hosts_closed.values()),
                                     "top": hosts_closed.most_common(40)},
           "files_with_results": files_seen,
           "files_without_results": "02 (ranks 1661-1700) and 03 to 17: no sub-page with results yet",
           "rows": rows}
    (common.OUT / "phase4-hit-rates.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")

    # ---- verified extras -------------------------------------------------------------------------------------
    files: dict[str, dict] = defaultdict(dict)
    for c in claims:
        r = verdicts.get(c["id"])
        if not r or r["verdict"] != "confirmed" or c["kind"] not in EXTRAS or r.get("same_movie") is False:
            continue
        name, kind = EXTRAS[c["kind"]]
        v, links, note = c["value"], [], ""
        if kind == "fun_fact":
            value = v.get("fact")
        elif kind == "based_on":
            value = {"type": v.get("type"), "what": v.get("what")}
        elif kind == "sequel":
            named = ([v["follows"]] if v.get("follows") else []) + list(v.get("followed_by") or [])
            links = [x for x in (link(t) for t in named) if x]
            value = {k: v[k] for k in ("follows", "followed_by") if v.get(k)}
            note = "" if len(links) == len(named) else "Some named movies are not in the catalog (or not by title and year)."
        elif kind == "remake_of":
            value = {"title": v.get("title"), "year": v.get("year")}
            hit = link(f"{v.get('title')} ({v.get('year')})")
            links = [hit] if hit else []
        elif kind == "franchise":
            value = {k: v[k] for k in ("name", "number", "of") if v.get(k) is not None}
        elif kind == "alt_title":
            value = {"title": v.get("title"), "where": v.get("where")}
        elif kind in ("filmed_in", "set_in"):
            value = {k: v[k] for k in ("place", "real_or_fictional") if v.get(k)}
        else:  # missing_movie: only when the catalog really lacks it, by title + year
            t, y = v.get("title"), int(v["year"]) if str(v.get("year") or "").isdigit() else None
            if not t or not y or any(abs((m.get("year") or 0) - y) <= 1 for m in titles.get(norm(t), [])):
                continue
            value, links = {"title": t, "year": y}, [c["tmdb_id"]]
            note = "Named by a deep check as related to the linked movie. TMDB id not looked up yet."
        if not value:
            continue
        tmdb_id = None if kind == "missing_movie" else c["tmdb_id"]
        key = (tmdb_id, kind, json.dumps(value, sort_keys=True, ensure_ascii=False).lower())
        item = {"tmdb_id": tmdb_id, "type": kind, "value": value, "source": c["source"], "checked": CHECKED,
                "links": links, "note": (note + f" Found by {c['ai']}.").strip()}
        old = files[name].get(key)
        if old is None or source_rank(item["source"]) < source_rank(old["source"]):
            files[name][key] = item
    shape = ("One item per fact: tmdb_id (the movie the item is about; null for a movie not in the catalog), type, value, "
             "source (URL), checked (date), links (TMDB ids of other movies the fact points to), note.")
    counts = {}
    for name, items in sorted(files.items()):
        doc = {"_shape": shape,
               "_about": "Deep-check findings whose cited source was opened and states the fact (Dec 11, 2026 audit, "
                         "phase 4). Research by other AIs, sentences as they wrote them. Nothing on the site reads this file.",
               "checked": CHECKED, "items": sorted(items.values(), key=lambda i: (i["tmdb_id"] or 0, i["type"]))}
        (common.ROOT / "docs" / "deep-check" / f"verified-{name}.json").write_text(
            json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
        counts[name] = len(items)

    # ---- corrections: confirmed claims that change what the site shows ------------------------------------------
    fixes = []
    for c in claims:
        r = verdicts.get(c["id"])
        if not r or r.get("same_movie") is False:
            continue
        m, v = ms.get(c["tmdb_id"], {}), c["value"]
        base = {"claim": c["id"], "tmdb_id": c["tmdb_id"], "title": c["title"], "year": m.get("year"),
                "rank": rank_of.get(c["tmdb_id"]), "found_by": f"{c['ai']} ({'phase 1 sample' if c['file'] == 'P1' else 'deep check ' + c['file']})",
                "source": c["source"], "checked": CHECKED, "evidence": r.get("evidence", "")}
        if c["kind"] == "premiere" and r["verdict"] in ("confirmed", "partly") and r.get("differs_from_ours"):
            done = set(r.get("confirmed_parts") or []) if r["verdict"] == "partly" else {"date", "how", "where"}
            new = {k: (HOW.get(v[k], v[k]) if k == "how" else v[k]) for k in ("date", "how", "where") if v.get(k)}
            fixes.append({**base, "field": "premiere", "proposed": new, "verdict": r["verdict"],
                          "confirmed_parts": sorted(p for p in done if p in new) if r["verdict"] == "partly" else sorted(new),
                          "ours": m.get("premiere"), "ours_release": m.get("release")})
        elif c["kind"] in ("tags_add", "tags_remove") and r["verdict"] == "confirmed" \
                and r.get("fits_definition") == "yes" and r.get("already_has") is False:
            fixes.append({**base, "field": "tag", "proposed": ("" if c["kind"] == "tags_add" else "-") + v["tag"],
                          "reason": v.get("reason") or v.get("note", ""), "ours": m.get("vibes")})
        elif c["kind"] == "certification" and r["verdict"] == "confirmed" and (v.get("rating") or v.get("value")):
            new = v.get("rating") or v.get("value")
            if new != m.get("certification"):
                fixes.append({**base, "field": "certification", "proposed": new, "ours": m.get("certification")})
        elif c["kind"] == "year" and r["verdict"] == "confirmed":
            fixes.append({**base, "field": "year", "proposed": v.get("value"), "ours": m.get("year")})
        elif c["kind"] == "christmas" and r["verdict"] == "confirmed" and v.get("verdict") in ("no", "marginal"):
            fixes.append({**base, "field": "inclusion", "proposed": v.get("verdict"), "reason": v.get("note", ""),
                          "ours": "published" if m.get("featured") else "not published"})
    (work / "corrections-deepcheck.json").write_text(json.dumps(fixes, indent=1, ensure_ascii=False))
    print(json.dumps({"claims": len(claims), "checked": len(verdicts), "per_ai": out["per_ai"],
                      "verified_files": counts, "possible_corrections": dict(Counter(f["field"] for f in fixes))}, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
