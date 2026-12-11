"""Phases 4, 6 and the fix PR: build, blind-check and apply the proposed corrections.

    python tools/audit/corrections.py build <work folder>     write docs/audit-2026-12-11/proposed-corrections.json
    python tools/audit/corrections.py sample                  ids the blind check must cover (high, top 300, 10% of the rest)
    python tools/audit/corrections.py verdicts <result.json>  record the blind checker's verdicts in the file
    python tools/audit/corrections.py apply                   write the agreed corrections into data/curation.json
    python tools/audit/corrections.py log-sources <PR>        add reason and source to this PR's tag rows in the change log

A correction is a confirmed claim that changes what the site shows: a premiere (date, how, where), a tag, a US
rating, a year, or whether a title belongs in the catalog. "Confirmed" means a checker read the claim against a
saved copy of its source (tools/audit/phase4_reconcile.py). The file does not repeat our current TMDB values
(licensed data); it says which parts change.

Only status "agreed" is applied: the blind checker confirmed it, or it was outside the blind sample and its source
was opened once. "dropped" (the blind check disagreed or could not confirm), "conflict" and "needs Brent" are never
applied by this script.
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from npp import catalog  # noqa: E402
from tools.audit import common  # noqa: E402
from tools.audit.phase4_reconcile import source_rank  # noqa: E402

FILE = common.OUT / "proposed-corrections.json"
CUR = common.ROOT / "data" / "curation.json"
CHECKED = "2026-12-11"
OPEN = ("proposed", "needs Brent", "conflict")
RELEASE_OF = {"theaters": "theatrical", "tv": "tv", "streaming": "streaming", "video": "video"}
HOW_OF = {"theatrical": "theaters"}
HAND_ONLY = {"black-leads", "latino-leads", "sequel", "remake", "based-on-book", "true-story"}
PREVENT = {
    "source data": "F-15, rule R6: keep TMDB's release type and prefer the wide date; pin the fact in curation.json",
    "our rules": "F-05, rule R1: premiere.how should follow the corrected first-release type",
    "tag rules": "F-18: hand-only tags need a review pass by rank; phase 5 adds a source to every override",
    "inclusion rules": "F-19, rule R9: hold back making-ofs and non-movies for review",
}


# The distributor's or network's own page or release. Brent's source order puts these above licensed data, so
# only they may overrule a value TMDB gives. A store page (Apple TV) may fill a blank but not overrule.
STRONG = {"www.hallmarkchannel.com", "www.hallmarkplus.com", "www.mylifetime.com", "www.greatamericanfamily.com",
          "www.paramountpressexpress.com", "www.prnewswire.com", "cm-press-site-2021.s3.amazonaws.com"}
NOT_A_PLACE = re.compile(r"vod|dvd|digital|home (entertainment|video)|streaming|direct|syndicat|cinema|theat|films?\b|platform", re.I)
WHERE = {"Bounce TV": "Bounce"}
# Wikidata (CC0, a licensed source here) gives the same US release date as Wikipedia for these; read by script
# on 2026-12-11 from the entity's "publication date" (P577, place of publication United States where given).
WIKIDATA = {5994: ("2000-12-22", "https://www.wikidata.org/wiki/Q428551"),
            1022964: ("2023-12-01", "https://www.wikidata.org/wiki/Q116846281"),
            9043: ("2005-12-16", "https://www.wikidata.org/wiki/Q1064838"),
            278818: ("1996-12-02", "https://www.wikidata.org/wiki/Q5366852")}
# Hand review, 2026-12-11: the checker confirmed what the source says, but that does not make it a correction.
HAND = {
    (307115, "premiere"): ("dropped", "The release announces the digital release one day after the UPtv premiere we "
                                      "already show; it does not say our premiere is wrong."),
    (422792, "premiere"): ("dropped", "A streaming date later than the digital date we show; the page does not say it "
                                      "was the first release."),
    (63597, "certification"): ("dropped", "A store rating on a UK TV film, not a US certificate; left blank."),
    (1023795, "tag", "kids"): ("dropped", "A 'Kids & Family' shelf is not the tag's definition (made for children)."),
    (757771, "tag", "-lifetime"): ("dropped", "Not needed: this movie's premiere fix removes the Lifetime tag by rule."),
    (606243, "tag", "theatrical"): ("needs Brent", "Goes with this movie's premiere correction (limited cinema run)."),
}


def severity(field: str, rank: int | None) -> str:
    top = rank is not None and rank <= 300
    if field in ("premiere", "year", "inclusion", "certification"):
        return "high" if top else "medium"
    return "medium" if top else "low"


def host(url: str) -> str:
    return urlparse(url).netloc


def clean_where(how: str | None, where: str | None) -> str | None:
    """A network or service name, or None: cinemas and discs have no "where", and a distributor is not a network."""
    if how in ("theaters", "video") or not where:
        return None
    where = WHERE.get(where, where)
    return None if NOT_A_PLACE.search(where) else catalog.clean_network(where)


def build(work: Path) -> None:
    fixes = json.loads((work / "corrections-deepcheck.json").read_text())
    cur = json.loads(CUR.read_text())
    by_movie = defaultdict(list)
    for f in fixes:
        by_movie[(f["tmdb_id"], f["field"])].append(f)
    out = []

    def entry(fs: list[dict], field: str, proposed, changes: list[str], curation: dict | None, cause: str, status: str,
              note: str = "", basis: str = "", extra: list[dict] | None = None) -> None:
        fs = sorted(fs, key=lambda f: source_rank(f["source"]))
        first = fs[0]
        hand = HAND.get((first["tmdb_id"], field, proposed) if field == "tag" else (first["tmdb_id"], field))
        if hand:
            status, note = hand
        two = len({f["found_by"].split(" ")[0] for f in fs}) > 1
        seen, evidence = set(), []
        for e in [{"source": f["source"], "checked": f["checked"], "says": f["evidence"]} for f in fs] + (extra or []):
            if e["source"] not in seen:
                seen.add(e["source"])
                evidence.append(e)
        out.append({
            "tmdb_id": first["tmdb_id"], "title": first["title"], "year": first["year"], "rank": first["rank"],
            "field": field, "proposed": proposed, "changes": changes, "basis": basis, "curation": curation,
            "evidence": evidence[:3], "found_by": sorted({f["found_by"] for f in fs}), "root_cause": cause,
            "severity": severity(field, first["rank"]),
            "confidence": "high" if two or host(first["source"]) in STRONG or extra else "medium",
            "prevent": PREVENT.get(cause.split(":")[0], ""), "status": status, "note": note})

    for (tid, field), fs in sorted(by_movie.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        ours = fs[0].get("ours")
        has_fact = cur["facts"].get(str(tid), {})
        if field == "premiere":
            ours, ours_release = ours or {}, fs[0].get("ours_release")
            parts, by, conflict = {}, {}, []
            for f in sorted(fs, key=lambda f: source_rank(f["source"])):
                how = HOW_OF.get(f["proposed"].get("how"), f["proposed"].get("how")) or ours.get("how")
                for k in f["confirmed_parts"]:
                    v = clean_where(how, f["proposed"].get(k)) if k == "where" else f["proposed"].get(k)
                    if k == "where" and v is None:
                        continue
                    if k in parts and parts[k] != v:
                        conflict.append(f"{k}: {parts[k]} or {v}")
                    if k not in parts:
                        parts[k], by[k] = v, f
            new = {k: ours.get(k) for k in ("date", "how", "where")}
            new.update(parts)
            new["where"] = clean_where(new.get("how"), new.get("where"))
            changes = [k for k in ("date", "how", "where") if new.get(k) != ours.get(k)]
            if not changes or not new.get("date") or not new.get("how"):
                continue
            why, against = [], []
            for k in changes:
                strong = k in by and host(by[k]["source"]) in STRONG
                if not ours.get(k):
                    why.append(f"{k}: fills a blank")
                elif strong:
                    why.append(f"{k}: the network's or distributor's own page")
                elif k == "where" and new[k] is None:
                    why.append("where: follows from how")
                elif k == "how" and RELEASE_OF.get(new[k]) == ours_release:
                    why.append("how: matches the release type we already show")
                elif k == "how" and ours.get("how") == "theaters" and ours_release is None:
                    why.append("how: our rules already treat this cinema date as unconfirmed")
                elif k == "date" and WIKIDATA.get(tid, ("",))[0] == new[k]:
                    why.append("date: Wikidata and Wikipedia agree")
                else:
                    against.append(k)
            fact = {"premiere": new}
            if RELEASE_OF.get(new["how"]) != ours_release:
                fact["release"] = RELEASE_OF[new["how"]]
            cause = "our rules: how contradicted the first-release type" if "how" in changes and "date" not in changes else \
                "source data: TMDB has no network for this premiere" if changes == ["where"] and not ours.get("where") else \
                "source data: TMDB's first US date or network is not the real debut"
            extra = [{"source": WIKIDATA[tid][1], "checked": CHECKED,
                      "says": f"Publication date {WIKIDATA[tid][0]} (United States where a place is given)."}] \
                if "date: Wikidata and Wikipedia agree" in why else None
            if conflict:
                status, note = "conflict", "Sources disagree: " + "; ".join(conflict)
            elif "premiere" in has_fact:
                status, note = "conflict", "A curated fact already pins this premiere; not overwritten."
            elif against:
                status = "needs Brent"
                note = (f"Source order: licensed data ranks above {'Wikipedia' if source_rank(fs[0]['source']) == 2 else 'this source'}, "
                        f"and they disagree on {', '.join(against)}. Not applied without Brent's OK.")
            else:
                status, note = "proposed", ""
            entry(fs, field, new, changes, {"section": "facts", "entry": fact}, cause, status, note, "; ".join(why), extra)
        elif field == "tag":
            for tag in sorted({f["proposed"] for f in fs}):
                mine = [f for f in fs if f["proposed"] == tag]
                opposite = tag[1:] if tag.startswith("-") else "-" + tag
                clash = opposite in (cur["vibes"].get(str(tid)) or []) or any(f["proposed"] == opposite for f in fs)
                cause = "tag rules: hand-only tag, no rule can see it" if tag.lstrip("-") in HAND_ONLY else \
                    "tag rules: a rule fired wrongly" if tag.startswith("-") else "tag rules: a rule missed it"
                # "It opened in US cinemas" is a sourced fact (release), which adds the tag by rule; other tags are overrides.
                where = {"section": "facts", "entry": {"release": "theatrical"}} if tag == "theatrical" else \
                    {"section": "vibes", "entry": tag}
                entry(mine, field, tag, [tag], where, cause,
                      "conflict" if clash else "proposed",
                      "An existing override or another AI says the opposite." if clash else mine[0].get("reason", ""),
                      "fits the tag's written definition")
        elif field == "certification":
            blank = ours in (None, "", "NR")
            strong = host(sorted(fs, key=lambda f: source_rank(f["source"]))[0]["source"]) in STRONG
            if "certification" in has_fact or len({f["proposed"] for f in fs}) > 1:
                status, note = "conflict", "Sources or an existing fact disagree."
            elif blank or strong:
                status, note = "proposed", ""
            else:
                status, note = "needs Brent", ("Source order: our rating comes from licensed data and a lower-ranked source "
                                               "disagrees. Ties in with the open question on film ratings shown for TV movies.")
            entry(fs, field, fs[0]["proposed"], ["certification"],
                  {"section": "facts", "entry": {"certification": fs[0]["proposed"]}},
                  "source data: TMDB has no US rating or a different one", status, note,
                  "fills a blank" if blank else "the network's own page" if strong else "")
        elif field == "year":
            entry(fs, field, fs[0]["proposed"], ["year"], None, "source data: TMDB's year is not the US release year",
                  "needs Brent", "A year change moves the page address and needs a redirect line.")
        elif field == "inclusion":
            entry(fs, field, fs[0]["proposed"], ["inclusion"], None, "inclusion rules: weak Christmas link",
                  "needs Brent", fs[0].get("reason", ""))
    # One hand item from the phase 1 sample that needs no outside source: the title itself says what it is.
    ms = {m["tmdb_id"]: m for m in common.movies()}
    rank_of = {m["tmdb_id"]: m["_rank"] for m in common.ranked(common.movies())}
    if 1589280 in ms and "1589280" not in cur["exclude_why"]:
        m = ms[1589280]
        out.append({"tmdb_id": 1589280, "title": m["title"], "year": m.get("year"), "rank": rank_of.get(1589280),
                    "field": "inclusion", "proposed": "exclude", "changes": ["inclusion"], "basis": "the title itself",
                    "curation": {"section": "exclude", "entry": f"{m['title']}: a making-of featurette, not a movie"},
                    "evidence": [{"source": "https://www.themoviedb.org/movie/1589280", "checked": CHECKED,
                                  "says": "The entry's own title ends in 'Making Of'."}],
                    "found_by": ["Claude (phase 1 sample)"], "root_cause": "inclusion rules: making-ofs pass the title search",
                    "severity": "low", "confidence": "high", "prevent": PREVENT["inclusion rules"], "status": "needs Brent",
                    "note": "One of 12 non-movie titles in F-19; excluding is Brent's call (rule R9)."})
    out.sort(key=lambda c: (c["rank"] if c["rank"] is not None else 99999, c["tmdb_id"], c["field"], str(c["proposed"])))
    for n, c in enumerate(out, 1):
        c["id"] = f"C-{n:03d}"
    doc = {"_about": "Proposed corrections from the Dec 11, 2026 audit. Each was read against a saved copy of its source. "
                     "'basis' says why it may change what we show: Brent's source order puts the network's or "
                     "distributor's own page above licensed data, and licensed data above press and Wikipedia. "
                     "Status: proposed -> agreed or dropped after the blind check (phase 6); conflict, needs Brent "
                     "and dropped are never applied by script. Our current values are not repeated here (licensed "
                     "data): 'changes' names the parts that differ.",
           "checked": CHECKED, "pinned": common.lock(),
           "corrections": [{k: c[k] for k in ("id", "tmdb_id", "title", "year", "rank", "field", "proposed", "changes",
                                              "basis", "curation", "evidence", "found_by", "root_cause", "severity",
                                              "confidence", "prevent", "status", "note")} for c in out]}
    FILE.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(len(out), dict(Counter((c["field"], c["status"]) for c in out)), dict(Counter(c["severity"] for c in out)))


def sample() -> list[str]:
    cs = [c for c in json.loads(FILE.read_text())["corrections"] if c["status"] in OPEN]
    must = [c["id"] for c in cs if c["severity"] == "high" or (c["rank"] is not None and c["rank"] <= 300)]
    rest = sorted(c["id"] for c in cs if c["id"] not in must)
    random.Random(20261211).shuffle(rest)
    return sorted(must + rest[:max(1, -(-len(rest) // 10))] if rest else must)


def verdicts(path: Path) -> None:
    doc = json.loads(FILE.read_text())
    got = {r["id"]: r for r in json.loads(path.read_text())}
    checked = set(sample())
    for c in doc["corrections"]:
        if c["status"] not in OPEN:
            continue
        r = got.get(c["id"])
        if c["id"] in checked:
            ok = bool(r) and r.get("verdict") == "agree"
            if c["status"] == "proposed":
                c["status"] = "agreed" if ok else "dropped"
            c["blind_check"] = {"verdict": (r or {}).get("verdict", "not returned"), "source": (r or {}).get("source", ""),
                                "says": (r or {}).get("says", "")}
        else:
            c["status"] = "agreed" if c["status"] == "proposed" else c["status"]
            c["blind_check"] = {"verdict": "not in the blind sample"}
    FILE.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    done = [c for c in doc["corrections"] if c.get("blind_check", {}).get("verdict") not in (None, "not in the blind sample")]
    agree = sum(1 for c in done if c["blind_check"]["verdict"] == "agree")
    print(f"blind check: {agree} of {len(done)} agreed")


def apply() -> None:
    doc = json.loads(FILE.read_text())
    cur = json.loads(CUR.read_text())
    n = 0
    for c in doc["corrections"]:
        if c["status"] != "agreed" or not c.get("curation"):
            continue
        tid, sec, new = str(c["tmdb_id"]), c["curation"]["section"], c["curation"]["entry"]
        ev = c["evidence"][0]
        if sec == "facts":
            fact = cur["facts"].setdefault(tid, {})
            fact.update(new)
            fact["source"] = fact.get("source") or ev["source"]
            why = f"{c['title']}: {ev['says']} (Dec 11 2026 audit, {c['id']}; found by {', '.join(c['found_by'])})"
            fact["why"] = (fact["why"] + " | " + why) if fact.get("why") and ev["source"] != fact["source"] else fact.get("why") or why
            if ev["source"] != fact["source"]:
                fact["why"] += f" Source for this part: {ev['source']}"
        elif sec == "vibes":
            tags = cur["vibes"].setdefault(tid, [])
            if new not in tags:
                tags.append(new)
        else:
            continue
        n += 1
    CUR.write_text(json.dumps(cur, indent=1, ensure_ascii=False) + "\n")
    print("applied", n)


def log_sources(pr: str) -> None:
    """Fill the reason and source on this PR's tag rows in data/curation-log.csv (tools/curation_log.py leaves them
    blank for tag overrides, which is how 837 of 978 logged tag changes came to have no source).

    Only the rows this PR just appended (the file's last lines) are rewritten; every earlier line stays byte for byte.
    """
    import csv
    import io
    log = common.ROOT / "data" / "curation-log.csv"
    by = defaultdict(list)
    for c in json.loads(FILE.read_text())["corrections"]:
        if c["status"] == "agreed" and (c.get("curation") or {}).get("section") == "vibes":
            by[str(c["tmdb_id"])].append(c)
    with log.open(newline="") as f:
        lines = f.read().splitlines(keepends=True)
    cols = next(csv.reader([lines[0]]))
    n, i = 0, len(lines)
    while i > 1:
        r = dict(zip(cols, next(csv.reader([lines[i - 1]]))))
        if len(r) != len(cols) or r["pr"] != pr:
            break
        i -= 1
        if r["section"] == "vibes" and not r["reason"] and r["tmdb_id"] in by:
            cs = by[r["tmdb_id"]]
            r["reason"] = "; ".join(f"{c['proposed']}: {c['evidence'][0]['says']} ({c['id']})" for c in cs)[:240]
            r["source"] = cs[0]["evidence"][0]["source"]
            out = io.StringIO(newline="")
            csv.DictWriter(out, fieldnames=cols).writerow(r)   # same dialect as tools/curation_log.py
            lines[i] = out.getvalue()
            n += 1
    with log.open("w", newline="") as f:
        f.write("".join(lines))
    print("sourced", n, "tag rows;", len(lines) - i, "rows belong to PR", pr)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "build":
        build(Path(sys.argv[2]))
    elif cmd == "sample":
        print("\n".join(sample()))
    elif cmd == "verdicts":
        verdicts(Path(sys.argv[2]))
    elif cmd == "apply":
        apply()
    elif cmd == "log-sources":
        log_sources(sys.argv[2])
