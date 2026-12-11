# Phase 6: blind verification

Checked 2026-12-11.

**What this phase did.** A fresh checker that had seen none of this audit got two things: the corrections to check
(id, movie, field, proposed value, the parts that change, the cited source links) and the source rules (the tag
definitions, the deep check brief, "What counts as a Christmas movie", and Brent's source order). It did not get
the status, the basis, the evidence text, who found each one, or our current values. It opened the pages itself.

**Sample** (`python tools/audit/corrections.py sample`, fixed seed): every high-severity correction, every
correction in the top 300, and a random 10% of the rest. 18 of the 93 open corrections.

## Result

| | Checked | Agree | Disagree | Cannot confirm |
|---|---|---|---|---|
| All | 18 | 17 | 0 | 1 |
| High severity | 8 | 8 | 0 | 0 |
| Top 300 (not high) | 1 | 1 | 0 | 0 |
| Random 10% of the rest | 9 | 8 | 0 | 1 |

**Agreement rate: 17 of 18 (94%).** With 18 checked, the 90% interval is 76% to 99.7%.

- The one "cannot confirm" is C-028 (Thank God: Christmas at Keller Ranch, judged a "marginal" Christmas movie by a
  deep check). The page does not say how large Christmas is in the story. It was already marked `needs Brent` and
  is not applied.
- All 14 sampled corrections that were up for applying were agreed.
- The checker also agreed with 3 corrections that wait for Brent because they rest on Wikipedia against TMDB
  (C-003 Mickey's Home Alone, C-005 Home Alone: The Holiday Heist, C-011 Christmas Do-Over). They stay
  `needs Brent`: the blind check confirms what Wikipedia says, not which source wins.

## Limits, stated plainly

- **Blind to the reasoning, not to the source.** The checker opened the same pages the corrections cite and no
  independent second page. So the 94% says "the cited page states this and the tag fits its written definition",
  not "two independent sources agree".
- 75 corrections were outside the sample. They were each read once against a saved copy of their source in
  Phase 4, and hand-reviewed for basis in the same phase.
- C-003: the cited address now redirects to the franchise article, which states the same date and network.
- C-007: the network's page shows the first showtime and the channel; the correction only fills the missing
  network name, which the page does confirm.

## What was applied

`python tools/audit/corrections.py apply` wrote the 78 agreed corrections on 63 movies into `data/curation.json`:

| Field | Applied | Where |
|---|---|---|
| premiere (date, how, network) | 20 | `facts`, each with its source |
| US rating | 17 | `facts`, each with its source |
| "opened in cinemas" | 3 | `facts` (`release`), each with its source |
| other tags | 38 | `vibes`; the source is in `proposed-corrections.json` and in the change-log row |

Not applied: 14 `needs Brent`, 1 `conflict`, 5 dropped by hand review. They stay in the file with the reason.

**Checked before the PR**: re-deriving the pinned data locally with the new facts (`python -m npp score`) changed
exactly those 63 movies and only the fields named (premiere 20, tags 38, release type 10, rating 17). All 369
tests and the build pass on both the pinned data and the re-derived data. The local data was then restored to the
pinned version. The built site is byte-identical until the next refresh, because the site is built from the
pinned data and `curation.json` is applied at refresh time.
