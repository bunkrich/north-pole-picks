"""Dec 11 2026, after Brent's answers to the audit's questions: the curation changes he agreed to.

Run once (it refuses to run twice): python tools/audit/followup.py

What Brent said, and what this does with it:
1. "Add the missing 2026 premieres and Snow Globe Town's network": yes.
   - No TMDB id could be looked up from the audit session (TMDB's site blocks scripts and the API key lives only in
     GitHub Actions), so the three premieres go in curation "include_titles" and the refresh finds them by title.
   - Two of the five "missing" titles were not missing: see NOT_MISSING.
2. "May Wikipedia override a TMDB premiere date or network?": "yes, if that makes sense".
   Applied where the Wikipedia article states the first US airing or release directly and nothing opened in the audit
   contradicts it (AGREED). Left alone where it would also put a movie on the Theaters filter on Wikipedia's word
   alone (Season of Love), and the Bratz conflict stays open.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "docs" / "audit-2026-12-11" / "proposed-corrections.json"
CUR = ROOT / "data" / "curation.json"
TODAY = "2026-12-11"
SAID = "Brent, Dec 11 2026: Wikipedia may override TMDB for a premiere date or network where it makes sense."

# Held corrections that rest on Wikipedia against TMDB, and why each one makes sense.
AGREED = {
    "C-003": "TMDB has the Disney+ date; Wikipedia gives the TV premiere a day earlier and the Disney+ date after it.",
    "C-005": "Wikidata's original broadcaster for this movie is Freeform, ABC Family's later name; TMDB says ABC.",
    "C-011": "The article names the ABC Family programming block it premiered in; TMDB says ABC.",
    "C-012": "A CBS Christmas TV movie: TMDB's March 23 is the same day in the wrong month.",
    "C-087": "TMDB's date is the 2007 festival screening; the article names the distributor and the US release date.",
}
STILL_HELD = {
    "C-080": "Left as is: a one-week limited run, on Wikipedia's word alone, would also put it on the Theaters filter.",
    "C-081": "Left as is: goes with C-080.",
}

# Late leads read against the network's own page on Dec 11 (phase7-remediation.md), now agreed by Brent.
NEW_ROWS = [
    {
        "id": "C-099", "tmdb_id": 1773035, "title": "Snow Globe Town", "year": 2026, "rank": None, "field": "premiere",
        "proposed": {"date": "2026-12-12", "how": "tv", "where": "Hallmark Channel"}, "changes": ["where"],
        "basis": "where: fills a blank; the network's own page",
        "curation": {"section": "facts",
                     "entry": {"premiere": {"date": "2026-12-12", "how": "tv", "where": "Hallmark Channel"}}},
        "evidence": [{"source": "https://www.hallmarkchannel.com/snow-globe-town", "checked": TODAY,
                      "says": "premieres Saturday December 12 8/7c, a Hallmark Channel original; on Hallmark+ the next day"}],
        "found_by": ["QA note on the audit task in Brent HQ (Dec 11)"],
        "root_cause": "source data: TMDB has no network for this premiere", "severity": "high", "confidence": "high",
        "prevent": "F-06, rule R4: fill a missing network from a second source; pin the fact in curation.json",
        "status": "agreed", "note": "Agreed by Brent on Dec 11 2026 (question 1).",
        "blind_check": {"verdict": "not in the blind sample"},
    },
]

# Phase 3 listed five 2026 premieres as missing (F-23). Two were not.
NOT_MISSING = {
    "A Christmas Rescue": "In the catalog as A Rescue Dog for Christmas (TMDB 1774011): same stars (Trevor Donovan, "
                          "Stephanie Bennett), same network and date. Great American Family's own 2026 page still "
                          "uses the first title, so it is added as a search alias.",
    "An Inseparable Christmas": "Listed by one schedule only, for the slot where Lifetime's own schedule has A Very "
                                "Merry Detour. Lifetime's schedule has no movie by this title.",
}
INCLUDE_TITLES = [
    {"title": "A Very Merry Detour", "year": 2026,
     "source": "https://www.mylifetime.com/articles/lifetime-holiday-movie-schedule-2026",
     "why": "Lifetime premiere, Saturday December 12 2026 (Lifetime's own schedule, read Dec 11 2026). Not in the "
            "catalog; no TMDB id could be looked up. Dec 11 2026 audit, F-23; agreed by Brent Dec 11."},
    {"title": "Letters From Christmas Past", "aka": ["Letters From My Christmas Past"], "year": 2026,
     "source": "https://www.mylifetime.com/articles/lifetime-holiday-movie-schedule-2026",
     "why": "Lifetime premiere, Sunday December 13 2026 (Lifetime's own schedule, read Dec 11 2026); Rotten Tomatoes "
            "lists it as Letters From My Christmas Past. Dec 11 2026 audit, F-23; agreed by Brent Dec 11."},
    {"title": "Another Disaster Holiday", "year": 2026,
     "source": "https://www.denofgeek.com/tv/christmas-movies-tv-specials-full-2026-schedule/",
     "why": "Netflix, December 2026 (on two 2026 Christmas schedules, which give Dec 11 and Dec 18; JustWatch has a "
            "US page for it). Dec 11 2026 audit, F-23; agreed by Brent Dec 11."},
]
ALIASES = {"1774011": ["A Christmas Rescue"]}


def apply_fact(cur: dict, c: dict) -> None:
    """Same shape as corrections.py apply(): the entry, its source, and a why that names the correction."""
    ev = c["evidence"][0]
    fact = cur["facts"].setdefault(str(c["tmdb_id"]), {})
    fact.update(c["curation"]["entry"])
    why = f"{c['title']}: {ev['says']} (Dec 11 2026 audit, {c['id']}; found by {', '.join(c['found_by'])})"
    if fact.get("source") and fact["source"] != ev["source"]:
        why += f" Source for this part: {ev['source']}"
    fact["source"] = fact.get("source") or ev["source"]
    fact["why"] = f"{fact['why']} | {why}" if fact.get("why") else why


def main() -> None:
    doc = json.loads(FILE.read_text())
    cur = json.loads(CUR.read_text())
    rows = {c["id"]: c for c in doc["corrections"]}
    if "C-099" in rows or cur.get("include_titles"):
        raise SystemExit("already applied")
    for cid, reason in AGREED.items():
        c = rows[cid]
        assert c["status"] == "needs Brent", (cid, c["status"])
        c["status"], c["basis"] = "agreed", "Wikipedia against TMDB, agreed by Brent"
        c["note"] = f"{SAID} Why this one does: {reason}"
        apply_fact(cur, c)
    for cid, reason in STILL_HELD.items():
        rows[cid]["note"] = f"{SAID} {reason}"
    for c in NEW_ROWS:
        doc["corrections"].append(c)
        apply_fact(cur, c)
    doc["not_missing"] = NOT_MISSING

    # New keys go in before "facts" so the file keeps its order: rules first, long per-movie sections last.
    out = {}
    for k, v in cur.items():
        if k == "facts":
            out["include_titles"] = INCLUDE_TITLES
        out[k] = v
    for tid, names in ALIASES.items():
        have = out["aliases"].setdefault(tid, [])
        have.extend(n for n in names if n not in have)
    FILE.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    CUR.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print("agreed", len(AGREED), "new rows", len(NEW_ROWS), "include_titles", len(INCLUDE_TITLES))


if __name__ == "__main__":
    main()
