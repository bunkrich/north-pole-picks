# Phase 4: deep check reconciliation

Checked 2026-12-11. Pinned to public `168b0cb`, data `e7562b7`.

**What this phase did.** Every result on the deep check sub-pages in Brent HQ was split into single claims
(1,252 of them). Each claim's source page was downloaded once and saved; a checker then read the claim against the
saved page and marked it. The 24 leads from this audit's own Phase 1 sample went through the same check.

Scripts: `tools/audit/phase4_claims.py` (split), `phase4_fetch.py` (download), `phase4_reconcile.py` (hit rates and
verified extras), `corrections.py` (proposed corrections). Numbers: `phase4-hit-rates.json` (one row per claim:
id, verdict, source host; no AI text). Corrections: `proposed-corrections.json`.

## Verdicts

| Verdict | Meaning |
|---|---|
| confirmed | The page states every specific part of the claim |
| partly | The page states some parts; the rest is not on it |
| wrong | The page contradicts the claim, or is about another movie |
| unsourced | The page says nothing about the claim |
| not opened | The page could not be downloaded (404, 502, 403) |
| outside this session's network | The source's host is not one this session may open. Not checked, not applied |

## Hit rates per AI

Share = of the claims whose page was opened.

| AI and file | Claims | Page opened | Confirmed | Partly | Wrong | Unsourced | Not opened | Outside network |
|---|---|---|---|---|---|---|---|---|
| ChatGPT, file 01 (ranks 1501-1600) | 310 | 152 | 139 (91%) | 13 (9%) | 0 | 0 | 1 | 157 |
| ChatGPT, file 02 (ranks 1601-1660) | 151 | 90 | 78 (87%) | 12 (13%) | 0 | 0 | 1 | 60 |
| Gemini, file 01 (ranks 1501-1600) | 791 | 333 | 225 (68%) | 92 (28%) | 1 (0.3%) | 15 (5%) | 2 | 456 |
| Claude, Phase 1 leads | 24 | 20 | 15 (75%) | 1 (5%) | 1 (5%) | 3 (15%) | 4 | 0 |
| **All** | **1,276** | **595** | **457 (77%)** | **118 (20%)** | **2 (0.3%)** | **18 (3%)** | **8** | **673** |

## Hit rates per kind of finding

| Kind | Page opened | Confirmed | Partly | Wrong | Unsourced | Outside network |
|---|---|---|---|---|---|---|
| premiere | 87 | 79 (91%) | 7 | 1 | 0 | 79 |
| filmed_in | 22 | 19 (86%) | 2 | 0 | 1 | 61 |
| christmas (belongs in the catalog?) | 125 | 103 (82%) | 22 | 0 | 0 | 123 |
| scary_moments | 32 | 26 (81%) | 6 | 0 | 0 | 24 |
| based_on | 20 | 16 (80%) | 4 | 0 | 0 | 15 |
| sequel | 14 | 11 (79%) | 3 | 0 | 0 | 14 |
| missing_movies | 18 | 14 (78%) | 3 | 1 | 0 | 40 |
| santa_spoiler | 4 | 3 (75%) | 1 | 0 | 0 | 7 |
| certification | 35 | 26 (74%) | 0 | 0 | 9 | 27 |
| fun_facts | 85 | 62 (73%) | 23 | 0 | 0 | 128 |
| alt_titles | 19 | 13 (68%) | 6 | 0 | 0 | 20 |
| tags_add | 76 | 52 (68%) | 18 | 0 | 6 | 76 |
| set_in | 39 | 24 (62%) | 13 | 0 | 2 | 44 |
| tags_remove | 9 | 5 (56%) | 4 | 0 | 0 | 6 |
| franchise | 9 | 4 (44%) | 5 | 0 | 0 | 8 |
| remake_of | 0 | | | | | 1 |

## Files with no results yet

- **02**: holds ranks 1601 to 1660 from ChatGPT only. Ranks 1661 to 1700 are missing, and the page says the
  independent review is still in progress. No second AI has done file 02.
- **03 to 17**: no sub-page exists.

So the deep check covers 160 movies so far, 100 of them by two AIs.

**Not covered here:** the pilot's four result files in `docs/deep-check/` (ranks 1001 to 1100, 100 movies).
This phase reconciled the Brent HQ sub-pages. The same scripts can do the pilot files in a later pass.

## Findings

### F-27. More than half the deep check claims could not be checked in this session (Medium)

- **Evidence**: 673 of 1,252 claims cite 201 hosts this session's network does not allow (most cited: tubitv.com 19,
  mafilm.org 15, broadwayworld.com 12, press.upentertainment.com 12, fr.wikipedia.org 11). Counts in
  `phase4-hit-rates.json`, checked 2026-12-11.
- **Root cause**: the session's network allows a fixed list of hosts. This is a limit of this pass, not a fault in
  the AI research.
- **Affected**: 673 claims on 160 movies. None were applied and none are in the verified files.
- **Proposed correction**: a second pass with the top 25 or so hosts allowed would reach about 190 more claims.
  The long tail (about 175 hosts with 1 to 5 claims each) is not worth allowing one by one.
- **Confidence**: high (counted).
- **Stop it recurring**: ask the deep check AIs to prefer sources from a short list of hosts we can open
  (Wikipedia, network and studio pages, the press sites already used for airings). Question for Brent.

### F-28. Gemini cites pages that do not state the claim (Medium)

- **Evidence**: 15 of Gemini's 333 opened claims are unsourced (5%) and 92 are only partly on the page (28%).
  ChatGPT: 0 unsourced and 25 partly of 242 (10%). 10 of Gemini's 15 unsourced claims are a "TV-G" rating cited to
  a Hallmark+ page that shows no rating. Others: a filming location cited to a page that gives only the plot's
  setting, a `black-leads` tag cited to a page that never says so.
- **Root cause**: AI research. The nearest official page is cited for a fact the AI knew or guessed, and details
  are added beyond what the page says.
- **Affected**: 107 of 333 opened Gemini claims are not fully on their page.
- **Proposed correction**: none of these were applied. Partly confirmed claims are kept out of the verified files.
- **Confidence**: high.
- **Stop it recurring**: keep the "open the source" check as a fixed step before any deep check result is applied
  (it is now a script). Add one line to `docs/deep-check/BRIEF.md`: "the page you cite must state the fact itself".

### F-29. "The source says so" is not the same as "our value is wrong" (Medium)

- **Evidence**: of 29 premiere differences whose source was confirmed, 2 describe a later release, not the first
  one (a digital release the day after the TV premiere we already show; a streaming date later than ours), and
  6 rest on Wikipedia alone against a date or network TMDB gives. One store rating (PG-13 on a UK TV film) is not a
  US certificate.
- **Root cause**: the brief asks for "premiere" without saying it means the first US release, and it lists
  Wikipedia as a good source without a source order. Brent's order for this audit (official > licensed data >
  press > Wikipedia) is not written in the brief.
- **Affected**: 9 of 98 proposed corrections.
- **Proposed correction**: each correction now carries a `basis`. It is proposed only when it fills a blank, comes
  from the network's or distributor's own page, matches what our own data already says, or Wikidata and Wikipedia
  agree. The rest are marked `needs Brent` and are not applied.
- **Confidence**: high.
- **Stop it recurring**: write the source order and "first US release" into the brief. Question for Brent, because
  57 premiere facts already in `curation.json` cite Wikipedia.

### F-30. The audit's own Phase 1 leads had the highest wrong rate (Low)

- **Evidence**: 1 of 20 opened Phase 1 leads was wrong (a release date that already matched ours) and 3 were not
  on the page cited.
- **Root cause**: AI research; the Phase 1 checkers worked from search results without saving the page.
- **Affected**: 4 of 24 leads. None were applied.
- **Proposed correction**: Phase 1 counted the Margie Claus lead as a premiere error. With it removed, the Phase 1
  premiere error rate is 13 of 87 (14.9%), not 14 of 87 (16.1%). The 3 leads not on their page (one rating, two
  tags) stay unverified.
- **Stop it recurring**: same fixed step as F-28.

### F-31. Deep check ranks no longer match the catalog (Low)

- **Evidence**: the movie listed at rank 1501 in file 01 is at rank 1459 on the pinned data.
- **Root cause**: rank follows TMDB popularity, which changes with every refresh.
- **Proposed correction**: none needed here; everything in this phase is matched on TMDB id.
- **Stop it recurring**: name deep check files by a frozen list of TMDB ids, not by rank range.

## What was saved

**Verified extras** (`docs/deep-check/verified-*.json`, one shape: `tmdb_id`, `type`, `value`, `source`, `checked`,
`links`). Only fully confirmed claims. Nothing on the site reads these files.

| File | Items |
|---|---|
| `verified-fun-facts.json` | 62 fun facts |
| `verified-connections.json` | 15 based_on, 9 sequel, 3 franchise (8 linked to another catalog movie by TMDB id) |
| `verified-places.json` | 24 set_in, 17 filmed_in |
| `verified-alt-titles.json` | 12 |
| `verified-missing-movies-deep-check.json` | 5 movies named by a deep check that are not in the catalog |
| `verified-missing-movies.json` (Phase 3) | 557 |

Santa-spoiler and scary-moment notes are counted above but not saved as extras: the fixed list of extra types
does not include them.

**Proposed corrections** (`proposed-corrections.json`, 98 rows):

| Field | Proposed | Needs Brent | Conflict | Dropped by hand review |
|---|---|---|---|---|
| premiere (date, how, network) | 20 | 6 | 1 | 2 |
| tag | 41 | 1 | 0 | 2 |
| US rating | 17 | 3 | 0 | 1 |
| inclusion | 0 | 4 | 0 | 0 |

8 are high severity (top 300). Phase 6 blind-checks every high-severity and top-300 correction and a random 10% of
the rest before anything is applied.

## Questions for Brent

1. Six premiere corrections rest on Wikipedia against a date or network TMDB gives (Mickey's Home Alone, Home
   Alone: The Holiday Heist, Christmas Do-Over, Fallen Angel, Season of Love, Where God Left His Shoes). Your
   source order puts licensed data first. Apply them, or leave TMDB's value?
2. Three US ratings differ from TMDB's only on Rotten Tomatoes (a film-style G or PG where the page shows TV-G,
   TV-PG or TV-14). Same question, and it ties in with the open question on film ratings shown for TV movies.
3. Three movies were judged "marginal" Christmas movies by a deep check (Silent Night, Lonely Night; Thank God:
   Christmas at Keller Ranch; Tony, Shelly and the Magic Light). Keep, move to Secretly, or unpublish?
4. Add the source order and "first US release" to `docs/deep-check/BRIEF.md`?
5. Run a second pass on the 673 unchecked claims? It needs about 25 more hosts allowed.
