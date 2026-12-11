# Build note: accuracy, coverage and reliability audit (Dec 11, 2026)

One Claude session, seven phases. The full report is in `docs/audit-2026-12-11/` (start with its `README.md`).
Pinned to public `168b0cb` and data `e7562b7`.

## What changed in the repo

| Change | Files | Effect on the site |
|---|---|---|
| 78 corrections on 63 movies: 20 premieres, 17 US ratings, 3 "opened in cinemas", 38 other tags | `data/curation.json`, rows in `data/curation-log.csv` | None until the next **Refresh data** run; then those 63 movie pages and their filters change |
| Audit report, numbers and proposed corrections | `docs/audit-2026-12-11/` | None |
| Verified extras in one fixed shape (fun facts, based-on, sequels, franchise, alt titles, filmed-in, set-in, missing movies) | `docs/deep-check/verified-*.json` | None: nothing reads them yet |
| Audit scripts (re-runnable) | `tools/audit/` | None |
| Tests: no licensed file in an Actions artifact; verified extras keep their shape and sources; agreed corrections are in `curation.json` with a source | `tests/test_audit_dec11.py` (8 tests) | None |

No pipeline, template, stylesheet or script file changed. With the pinned data the built site is byte-identical
before and after this change, so no page was re-checked at the three widths.

## How the corrections were made

1. A claim (from a deep check, or from this audit's sample) is read against a saved copy of the page it cites.
2. Hand review gives each one a basis: it fills a blank, it comes from the network's or distributor's own page,
   it matches what our own data already says, or Wikidata and Wikipedia agree. Anything that rests on Wikipedia or
   a store page against a value TMDB gives is marked `needs Brent` and not applied.
3. A fresh checker that saw none of the audit re-checks every high-severity and top-300 correction and a random
   10% of the rest: 17 of 18 agreed, 0 disagreed.
4. `python tools/audit/corrections.py apply` writes the agreed ones. Facts carry their source in `curation.json`;
   tag overrides carry theirs in the change-log row.

## Checks run

- `ruff check npp tools tests`: clean.
- `python -m unittest discover -s tests -t .`: 369 pass, on the pinned data and on the data re-derived locally
  with the new facts (`python -m npp score`). The local data was restored to the pinned version afterwards.
- `python -m npp build`: 3,214 movie pages.
- Re-deriving changed exactly the 63 corrected movies and only the corrected fields.

## Not done, on purpose

- Nothing merged or deployed. No rule (R1 to R13) built: each needs Brent's OK first.
- The 6 `fetched-data` artifacts and the licensed files in git history (F-01) are untouched: deleting and
  rewriting are Brent's call.
- 14 corrections wait for Brent, 1 is an open conflict, 5 were dropped in hand review.
- 673 deep check claims cite hosts this session could not open; the pilot files (ranks 1001 to 1100) were not
  reconciled; deep check files 03 to 17 have no results yet.

## After merging

Run **Refresh data** once by hand (the scheduled run has not fired on the new repo, F-02). If the run log shows
`data_drift`, check the named movie against `docs/audit-2026-12-11/proposed-corrections.json`.
