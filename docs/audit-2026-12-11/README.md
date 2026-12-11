# North Pole Picks: accuracy, coverage and reliability audit (Dec 11, 2026)

Pinned to public repo `168b0cb5d8142f9d28f10be58bdc8d74a6b35126` and data repo
`e7562b792ac4a86333fd34eaf0445526b7419e1f`: 3,529 movies, 3,214 published (3,138 on the main list, 76 Secretly
Christmas). "Rank" is the main list ordered by TMDB popularity on that pin.

Licensed data is not in these files. They hold counts, TMDB ids, titles, years, our own findings and source links.

## Start here

| File | What it is |
|---|---|
| `phase7-remediation.md` | The plan: what to fix first, the holes that remain, what this pass cost |
| `proposed-corrections.json` | Every proposed correction, machine-readable, with its source, basis and status |
| `phase1-baseline.md` | Error, fill and provenance rates from a sample of 120 movies, by rank band |
| `phase2-findings.md` | Script checks on the whole catalog (F-01 to F-14) |
| `phase3-systemic.md` | Rules review: inclusion, tags, score, where-to-watch (F-15 to F-21, rules R1 to R10) |
| `phase3-external.md` | Missing movies and JustWatch comparison (F-22 to F-26, rules R11 to R13) |
| `phase4-deep-check.md` | Deep check results read against their sources (F-27 to F-31) |
| `phase5-data-model.md` | Proposal: source, date and method on every value; locks against refresh overwrites |
| `phase6-blind-check.md` | A fresh checker's verdict on the corrections, and the agreement rate |
| `phase8-follow-up.md` | Brent's answers on Dec 11 and what was built from them: rules R1, R6, R8, three premieres added by title, the backup refresh trigger, both dates for movies that stream first, the plan for the git history |

Numbers behind the reports: `phase1-*.json`, `phase1-sample.csv`, `phase2-checks.json`, `phase3-coverage.json`,
`phase3-justwatch.json`, `phase3-schedule-diff.json`, `phase4-hit-rates.json`.
Verified extras (not shown on the site): `docs/deep-check/verified-*.json`.
Scripts: `tools/audit/`. Tests added: `tests/test_audit_dec11.py`, `tests/test_audit_dec11_rules.py`.

## Findings

Status: **fixed here** (in this audit's PR; "built" means a rule from `phase8-follow-up.md`), **proposed** (a correction or rule is written up, waiting for Brent),
**open** (needs a decision or more work), **info** (measured, nothing to fix).

| # | Finding | Severity | Root cause | Status |
|---|---|---|---|---|
| F-01 | Licensed data is still public: 8 commits in this repo's history and 6 `fetched-data` Actions artifacts | High | pipeline (artifact upload, history) | fixed in part: the 6 artifacts were deleted on Dec 11 with Brent's OK, and a test blocks new artifact uploads. The history: Brent decided on Dec 11 to remove it; not done yet (the files are also in 39 old branches and the pull request records, see `phase8-follow-up.md`) |
| F-02 | The scheduled daily refresh has never fired on the new repo | High | pipeline (GitHub schedule) | fixed here in part: the TV airings run now starts a refresh when none has started in 20 hours. A backup inside GitHub, not an independent trigger |
| F-22 | About half of 2024's TV premieres are missing, and 573 Wikidata Christmas films are not in the catalog | High | discovery: title search covers only 3 years | proposed (R11, R12) |
| F-23 | Three of this season's premieres are not in the catalog (first counted as five; two were not missing) | High | discovery: TMDB entry missing or untagged | fixed here: added by title (`include_titles`). After the Dec 11 refresh 2 of the 3 are published; Letters From Christmas Past waits for a TMDB entry |
| F-03 | A cache-only run is published as a new refresh | Medium | pipeline | proposed |
| F-04 | The streaming-changes list is mostly live-TV churn (fubo, Philo) | Medium | source data | proposed (R2) |
| F-05 | How a movie premiered contradicts its first-release type (298 movies) | Medium | our rules | fixed here (R1 built): 273 aligned, 23 left on purpose |
| F-06 | Junk or non-standard network names (about 115) | Medium | source data, title cleaning | proposed (R3) |
| F-14 | Monitoring gaps: no alert when a scheduled run does not start | Medium | pipeline | proposed (the F-02 backup lowers the risk; the alert is not built) |
| F-15 | The premiere is "the earliest US date of any kind": 13 of 87 sampled premieres wrong | Medium | our rules on source data | fixed here (R6 built; its count comes from the next live refresh); 20 single fixes in this PR |
| F-16 | Most ratings on TV movies are film-style codes | Medium | source data | open: Brent's call |
| F-17 | The Picks Score says "30" for most of the catalog | Medium | score method on thin votes | fixed here (R8 built): 1,519 movies say "Not enough ratings yet" |
| F-18 | Hand-only tags thin out with rank | Medium | tag rules, AI research coverage | open |
| F-21 | Where-to-watch blanks are mostly the tail | Medium | source data | info, see F-24 |
| F-24 | Where-to-watch matches JustWatch; the 29% blanks are real. Disney+ shown on Hulu-only titles (39) | Medium / Low | source data flattens bundles | open: R13 was checked and not built, it would hide Disney+ on movies that are on it |
| F-27 | 673 of 1,252 deep check claims could not be checked in this session | Medium | this session's network | open |
| F-28 | Gemini cites pages that do not state the claim (5% unsourced, 28% partly) | Medium | AI research | proposed: one line in the brief |
| F-29 | "The source says so" is not "our value is wrong" (9 of 98 corrections) | Medium | brief has no source order | proposed: `basis` on every correction |
| F-07 | Content advisories are empty for every movie | Low | source data | info |
| F-08 | Co-directors change order on every live fetch | Low | our rules | proposed (R5) |
| F-09 | Year and premiere disagree | Low | source data | open |
| F-10 | Possible duplicate entries | Low | source data | open |
| F-11 | Movies with no tags or no kind tag (5 with none, 80 with no kind) | Low | source data: no TMDB genres | open: research gap |
| F-12 | Leaving-soon dates are cut off | Low | source limit: the free API plan allows 1,000 requests a month | info |
| F-19 | Inclusion is sound; 12 non-movie titles and a few marginal ones need a decision | Low | inclusion rules | open: Brent's call (R9) |
| F-26 | The live site matches the repo; "Today" labels go stale without a daily build | Low | pipeline (see F-02) | open |
| F-30 | This audit's own Phase 1 leads: 1 of 20 wrong, 3 not on the page cited | Low | AI research | fixed here (lead dropped, rate restated) |
| F-31 | Deep check ranks no longer match the catalog | Low | rank moves with popularity | proposed: files by TMDB id |
| F-13 | Dead curation entries | Info | manual edits | info |
| F-20 | What past AI audits teach | Info | AI research | info |
| F-25 | Watch links cannot be checked by script (bot check) | Info | outside our control | info |

No correction was lost to a refresh (0 found in Phase 2): the refresh re-applies `curation.json` every time.
The risk is the reverse: a pinned fact that TMDB later fixes or changes stays pinned (see `phase5-data-model.md`).

## Root causes, counted over the 31 findings

| Root cause | Findings |
|---|---|
| Source data (TMDB gaps, mislabelled release types, free-text notes, API limits) | F-04, F-06, F-07, F-09, F-10, F-11, F-12, F-15, F-16, F-21, F-24 |
| Our rules (premiere, score, tags, inclusion, discovery) | F-05, F-08, F-17, F-18, F-19, F-22, F-23 |
| Pipeline and monitoring | F-01, F-02, F-03, F-14, F-26 |
| AI research | F-20, F-28, F-29, F-30 |
| Manual edits | F-13 |
| The refresh overwriting corrections | none found |
| Limits of this pass | F-25, F-27, F-31 |
