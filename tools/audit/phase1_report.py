"""Phase 1, part 3: write docs/audit-2026-12-11/phase1-baseline.md from the three Phase 1 JSON files.

    python tools/audit/phase1_report.py

The tables come straight from the JSON, so the report can't drift from the numbers.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.audit.common import OUT  # noqa: E402

PUBLIC_COMMIT = "168b0cb5d8142f9d28f10be58bdc8d74a6b35126"   # the audit's pin (git rev-parse origin/main, Dec 11)
BANDS = ["1-100", "101-300", "301-1000", "1001-1500", "1501-2500", "2501+"]
INTRO = """# Phase 1: baseline (Dec 11, 2026)

Part of the accuracy, coverage and reliability audit. This is the "before" picture: how often each field is
wrong, how often it is filled, and how much of it can be traced to a source and a check date.

- **Pinned to:** public repo `{public}`, data repo `{data}` ({movies} movies, {published} published in the main catalog).
- **Rank** means: published, not a "Secretly Christmas" pick, sorted by TMDB popularity (the same order
  `tools/tag_audit_export.py` uses).
- **Sample:** 20 movies per rank band, picked at random with a fixed seed (`tools/audit/phase1_baseline.py`), 120 in all.
  The list is in `phase1-sample.csv`.
- **Scripts:** `tools/audit/phase1_baseline.py` (fill rates, provenance, sample), `phase1_errors.py` (error rates),
  `phase1_report.py` (this page).

## What it shows

1. **Premiere dates are the weak field.** About 1 in 6 that could be checked is wrong (14 of 87). Inclusion,
   identity, year, cast and director are almost never wrong (2 errors in 460 checks).
2. **The tail is thin, not wrong.** Past rank 1500 the problem is empty fields: 27% to 46% have no premiere,
   38% to 63% have no where-to-watch, and 77% to 89% have no certification.
3. **Almost nothing records where it came from.** Only values pinned in `curation.json` facts carry a source and a
   date. That is 6.8% of premieres and 3.4% of certifications. Rule-made tags (12,170 of them) record no rule.
4. **Advisories are empty for every movie.** The field exists and the site can show it, but 0 of 3,214 published
   movies have one. Phase 2 traces why.

## Error rates by field and rank band

Each cell is wrong / checkable. "Checkable" leaves out movies where the checker found no usable source.
The last column gives the rate and a 90% interval, because 20 movies per band is a small sample.

{errors}

How to read it:

- **Premiere** covers the date, how it debuted (cinema, TV, streaming) and where. The 14 errors fall into four groups,
  each traced to a cause in Phase 3:
  - a TMDB date that is not the real US debut: a limited or premiere screening instead of the wide release, a later
    re-airing, or a typo (6 movies);
  - "how" contradicts our own first-release type, for example a Fox TV special marked "theaters" (3);
  - a TV premiere recorded as the next-day streaming date, or the reverse for Great American Pure Flix (3);
  - a date one day off (2).
- **Network** errors are sister-channel mix-ups: ABC for ABC Family (2) and Disney+ for Disney Jr. (1).
- **Certification** could be checked for only 20 of 120 movies, because we may not use IMDb and TV ratings are
  rarely printed elsewhere. Several checkers noted that Hallmark and Great American Family TV movies carry a plain
  "G" that looks like a TMDB default. Treat this cell as "not measured", not as "5% wrong".
- **Tags:** 557 tags checked. 1 looked wrong (a `santa` tag) and 7 looked missing on 6 movies (`black-leads` twice,
  `sequel`, `theatrical`, `hallmark`, `snowed-in`, `santa`). Missing tags cluster past rank 1500.
- **Availability (where to watch) is not measured yet.** It needs JustWatch and TMDB pages, which this session's
  network blocks. Phase 3 covers it.

**Limits of this check.** The checkers could run web searches but could not open pages, so every verdict rests on
search-result summaries. Four of the six ran one search per movie instead of two to five. "Wrong" verdicts are leads,
not corrections: each one is re-checked against its source before anything is changed (Phases 4 and 6).
The 33 findings are in `phase1-sample-findings.json` with `source_opened: false`.

## Fill rates by field and rank band

Percent of movies with a value. "All" is every published movie (main catalog plus Secretly Christmas).

{fills}

Fields that are full in the top 300 but thin in the tail are the research gaps. The ones a script can still
fill from a permitted source are listed in Phase 2.

## Provenance: can a value be traced?

"Source" means the record says where the value came from. "Date checked" means it says when someone last looked.
"Implicit" is the source we know only from reading the code.

{prov}

What this means:

- Values from TMDB and Wikidata carry no per-value source or date. We know the source from the code, and the date
  only as "some refresh".
- Where-to-watch has a link to its TMDB page on every movie but no check date per movie. A refresh that re-used
  cached data looks the same as a fresh one.
- Hand-made tag changes carry a date (from `data/curation-log.csv`) but rarely a source: 15.0% of added tags and
  11.5% of removed tags.
- Research facts each carry a source URL, but the check date is one date for the whole file.

Phase 5 proposes the smallest change that closes these gaps.
"""


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] + ["---:"] * (len(header) - 1)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> None:
    fills = json.loads((OUT / "phase1-fill-rates.json").read_text())
    prov = json.loads((OUT / "phase1-provenance.json").read_text())
    errs = json.loads((OUT / "phase1-error-rates.json").read_text())

    rows = []
    for f, total in errs["all"]["fields"].items():
        cells = [f"{errs['bands'][b]['fields'][f]['wrong']}/{errs['bands'][b]['fields'][f]['verifiable']}" for b in BANDS]
        lo_hi = total["error_rate_90pct_interval"]
        rate = f"{total['error_rate_pct']}% ({lo_hi[0]} to {lo_hi[1]})" if lo_hi else "n/a"
        rows.append([f, *cells, f"{total['wrong']}/{total['verifiable']}", rate])
    err_table = table(["Field", *BANDS, "All", "Rate (90% interval)"], rows)

    rows = [[name, *[per[b]["pct"] for b in BANDS], per["secretly"]["pct"], per["published"]["pct"], per["unpublished"]["pct"]]
            for name, per in fills["fields"].items()]
    fill_table = table(["Field", *BANDS, "Secretly", "All", "Unpublished"], rows)

    rows = [[name, p["values"], f"{p['source_pct']}%", f"{p['date_pct']}%", p.get("implicit_source") or ""]
            for name, p in prov["fields"].items()]
    prov_table = ("| Field | Values | With a source | With a date checked | Implicit source |\n|---|---:|---:|---:|---|\n"
                  + "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows))

    text = INTRO.format(public=PUBLIC_COMMIT,
                        data=fills["pin"]["data_commit"], movies=fills["pin"]["movies"],
                        published=fills["pin"]["published_main"], errors=err_table, fills=fill_table, prov=prov_table)
    (OUT / "phase1-baseline.md").write_text(text)
    print("wrote", OUT / "phase1-baseline.md", len(text.splitlines()), "lines")


if __name__ == "__main__":
    main()
