# Phase 1: baseline (Dec 11, 2026)

Part of the accuracy, coverage and reliability audit. This is the "before" picture: how often each field is
wrong, how often it is filled, and how much of it can be traced to a source and a check date.

- **Pinned to:** public repo `168b0cb5d8142f9d28f10be58bdc8d74a6b35126`, data repo `e7562b792ac4a86333fd34eaf0445526b7419e1f` (3529 movies, 3138 published in the main catalog).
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

| Field | 1-100 | 101-300 | 301-1000 | 1001-1500 | 1501-2500 | 2501+ | All | Rate (90% interval) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| inclusion | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 | 1/17 | 1/117 | 0.9% (0.2 to 3.7) |
| identity | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 | 0/16 | 0/116 | 0.0% (0.0 to 2.3) |
| year | 0/20 | 1/20 | 0/19 | 0/20 | 0/18 | 0/15 | 1/112 | 0.9% (0.2 to 3.9) |
| premiere | 5/19 | 0/17 | 7/19 | 2/17 | 0/11 | 0/4 | 14/87 | 16.1% (10.7 to 23.6) |
| network | 2/5 | 0/16 | 0/17 | 1/16 | 0/7 | 0/2 | 3/63 | 4.8% (1.9 to 11.3) |
| certification | 0/15 | 1/5 | 0/0 | 0/0 | 0/0 | 0/0 | 1/20 | 5.0% (1.1 to 19.6) |
| credits | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 | 0/15 | 0/115 | 0.0% (0.0 to 2.3) |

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

| Field | 1-100 | 101-300 | 301-1000 | 1001-1500 | 1501-2500 | 2501+ | Secretly | All | Unpublished |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| premiere | 100.0 | 96.5 | 93.6 | 89.2 | 73.0 | 53.8 | 94.7 | 79.0 | 46.7 |
| premiere.date | 100.0 | 96.5 | 93.6 | 89.2 | 73.0 | 53.8 | 94.7 | 79.0 | 46.7 |
| release (first US release type) | 100.0 | 97.0 | 93.7 | 87.6 | 70.6 | 48.3 | 94.7 | 77.0 | 48.9 |
| certification | 89.0 | 74.0 | 40.1 | 33.8 | 23.2 | 11.1 | 77.6 | 32.6 | 16.2 |
| runtime | 100.0 | 99.5 | 98.9 | 99.0 | 97.4 | 96.7 | 100.0 | 98.1 | 98.7 |
| cast | 100.0 | 100.0 | 100.0 | 99.8 | 99.1 | 85.6 | 100.0 | 96.8 | 92.1 |
| director | 100.0 | 100.0 | 99.7 | 98.8 | 96.8 | 87.6 | 100.0 | 96.3 | 94.9 |
| poster | 100.0 | 100.0 | 99.7 | 99.6 | 99.1 | 91.2 | 100.0 | 97.9 | 92.1 |
| availability (any US option) | 96.0 | 95.5 | 92.7 | 84.2 | 61.8 | 37.1 | 92.1 | 71.0 | 41.6 |
| availability (subscription/free/ads) | 95.0 | 86.0 | 88.3 | 79.4 | 58.4 | 33.1 | 73.7 | 66.4 | 35.6 |
| year | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 93.3 |
| overview | 100.0 | 100.0 | 100.0 | 100.0 | 99.2 | 98.4 | 100.0 | 99.4 | 94.3 |
| imdb_id | 100.0 | 100.0 | 100.0 | 99.8 | 94.3 | 70.4 | 100.0 | 92.3 | 85.1 |
| extra: backdrop | 100.0 | 100.0 | 99.1 | 96.0 | 84.2 | 57.2 | 100.0 | 85.8 | 74.9 |
| extra: trailer | 97.0 | 91.0 | 80.0 | 68.6 | 47.8 | 27.3 | 96.1 | 59.3 | 44.8 |
| extra: tagline | 86.0 | 66.0 | 30.4 | 29.8 | 27.6 | 26.6 | 93.4 | 34.1 | 41.9 |
| extra: keywords | 99.0 | 97.0 | 97.0 | 95.4 | 92.7 | 84.8 | 100.0 | 93.1 | 99.4 |
| extra: studios | 100.0 | 98.5 | 93.9 | 89.6 | 83.9 | 71.8 | 100.0 | 86.3 | 88.6 |
| extra: advisories | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| extra: rating tmdb (any votes) | 99.0 | 99.5 | 98.0 | 96.4 | 87.3 | 51.7 | 100.0 | 85.4 | 75.2 |
| extra: rating tmdb (25+ votes, shown on cards) | 90.0 | 86.0 | 71.9 | 44.4 | 14.8 | 1.7 | 94.7 | 37.9 | 33.3 |
| extra: critics rt | 68.0 | 44.5 | 7.3 | 1.8 | 1.0 | 0.2 | 90.8 | 9.2 | 14.6 |
| extra: critics metacritic | 59.0 | 18.0 | 1.6 | 0.2 | 0.1 | 0.0 | 67.1 | 4.9 | 4.4 |
| extra: picks score | 99.0 | 99.5 | 98.0 | 96.4 | 87.3 | 51.7 | 100.0 | 85.4 | 74.9 |
| extra: on a best-of list | 57.0 | 31.5 | 2.6 | 1.4 | 0.5 | 0.2 | 59.2 | 6.1 | 0.0 |
| extra: research set_in | 76.0 | 67.5 | 35.3 | 25.6 | 20.7 | 8.6 | 86.8 | 28.4 | 0.0 |
| extra: research filmed_in | 66.0 | 48.5 | 27.9 | 21.6 | 15.2 | 7.8 | 76.3 | 22.6 | 0.0 |
| extra: research facts | 93.0 | 82.5 | 54.3 | 49.2 | 51.2 | 28.4 | 90.8 | 51.2 | 0.6 |
| extra: research connections/links | 67.0 | 54.0 | 28.7 | 20.6 | 16.5 | 5.2 | 57.9 | 22.4 | 0.3 |
| extra: research awards | 21.0 | 7.5 | 1.1 | 1.4 | 1.0 | 0.5 | 46.1 | 3.1 | 0.0 |
| extra: research box office | 26.0 | 2.5 | 0.3 | 0.2 | 0.0 | 0.0 | 36.8 | 1.9 | 0.0 |
| extra: wikipedia pageviews | 87.0 | 78.5 | 37.4 | 24.2 | 17.8 | 5.6 | 89.5 | 28.3 | 0.0 |
| extra: home_premiere (non-US TV movies) | None | 0.0 | 0.0 | 0.0 | 4.4 | 0.6 | 0.0 | 2.1 | 0.0 |
| broadcaster (TV movies only) | 69.2 | 41.7 | 30.0 | 18.2 | 9.6 | 3.9 | 100.0 | 19.4 | 17.3 |
| network known (premiere.where or broadcaster; TV movies only) | 84.6 | 85.0 | 89.3 | 85.2 | 70.6 | 35.9 | 100.0 | 78.0 | 34.6 |
| premiere.where (tv/streaming premieres only) | 87.5 | 82.6 | 87.1 | 86.4 | 66.4 | 31.0 | 66.7 | 74.0 | 44.7 |

Fields that are full in the top 300 but thin in the tail are the research gaps. The ones a script can still
fill from a permitted source are listed in Phase 2.

## Provenance: can a value be traced?

"Source" means the record says where the value came from. "Date checked" means it says when someone last looked.
"Implicit" is the source we know only from reading the code.

| Field | Values | With a source | With a date checked | Implicit source |
|---|---:|---:|---:|---|
| premiere | 2539 | 6.8% | 6.8% | TMDB (derived for release) |
| certification | 1276 | 3.4% | 3.4% | TMDB (derived for release) |
| release | 2474 | 2.0% | 2.0% | TMDB (derived for release) |
| year | 3214 | 0.6% | 0.6% | TMDB (derived for release) |
| title | 3214 | 0.1% | 0.1% | TMDB (derived for release) |
| broadcaster | 333 | 0.0% | 0.0% | Wikidata P449 |
| runtime | 3153 | 0.0% | 0.0% | TMDB |
| cast | 3112 | 0.0% | 0.0% | TMDB |
| director | 3095 | 0.0% | 0.0% | TMDB |
| poster | 3145 | 0.0% | 0.0% | TMDB |
| overview | 3196 | 0.0% | 0.0% | TMDB |
| availability (where to watch) | 2282 | 100.0% | 0.0% | JustWatch via TMDB |
| ratings | 3201 | 100.0% | 0.0% |  |
| tags: rule-made | 12170 | 0.0% | 0.0% | npp/tags.py from TMDB genres, keywords, summary, network |
| tags: hand-added | 748 | 15.0% | 99.9% |  |
| tags: hand-removed | 321 | 11.5% | 100.0% |  |
| research facts | 2726 | 100.0% | 0.0% |  |
| research set_in | 976 | 100.0% | 0.0% |  |
| research filmed_in | 1107 | 100.0% | 0.0% |  |
| research connections | 942 | 100.0% | 0.0% |  |

What this means:

- Values from TMDB and Wikidata carry no per-value source or date. We know the source from the code, and the date
  only as "some refresh".
- Where-to-watch has a link to its TMDB page on every movie but no check date per movie. A refresh that re-used
  cached data looks the same as a fresh one.
- Hand-made tag changes carry a date (from `data/curation-log.csv`) but rarely a source: 15.0% of added tags and
  11.5% of removed tags.
- Research facts each carry a source URL, but the check date is one date for the whole file.

Phase 5 proposes the smallest change that closes these gaps.
