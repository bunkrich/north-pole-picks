# Build note: 27 audit fixes (Dec 6, 2026)

Source: the ChatGPT catalog audit logged in Notion ("North Pole Picks audit: 27 verified catalog/category errors").
All 27 were still wrong on the live site on the morning of Dec 6 and are fixed here. Exactly 27 movies change on a full
offline re-score; nothing else moves.

## What changed
- **Tags (data/curation.json "vibes")**: carol (Scrooged, Christmas Above the Clouds), magic (Hot Frosty), sequel
  (Batman Returns, A Bad Moms Christmas, The Best Man Holiday, The Christmas Blessing, The Christmas Hope,
  Twice Upon a Christmas, Three Wisest Men), fake-dating (While You Were Sleeping), musical (The Polar Express,
  Christmas Is Here Again), faith (A Charlie Brown Christmas), hallmark (7 Hallmark originals), netflix-original
  (A Very Murray Christmas).
- **New "facts" layer (data/curation.json "facts", npp/pipeline.py apply_facts)**: reviewed corrections for values
  TMDB has wrong, each with a required source link. Love Hard and Holidate get Netflix US TV-MA (so grown-ups);
  Barbie in the Nutcracker and Mickey's Twice Upon a Christmas become straight-to-video; A Very Murray Christmas
  becomes a Netflix streaming premiere; Frosty Returns moves to 1992 (CBS, Dec 1, 1992).
- **Frosty Returns URL**: now /movie/frosty-returns-1992/; the old URL 301-redirects (site/_redirects).
- **Three Wisest Men** is published (curation "feature"); its plot summary never says Christmas.

## Checks
- New tests/test_audit_fixes.py: the 27-case contract, negative controls (Batman 1989, The Best Man 1999, TNT's
  A Christmas Carol 1999 stay as they were; The Polar Express stays theatrical) and facts validation.
- All 186 tests pass. Build: 2,869 movie pages (was 2,868).
- Pages checked at 430, 1180 and 1920px in light and dark: no overflow.

## Research calls
- The Polar Express: Wikipedia's lead calls it "a 2004 American animated musical Christmas adventure film", and the
  characters sing on screen ("Hot Chocolate", "When Christmas Comes to Town"). Tagged musical.
- Frosty Returns: TMDB's 1993 date is the VHS release (Sept 15, 1993) and its 1995 premiere is a CBS rerun.

## Not in this PR (the audit's bigger redesigns, for after the season)
F5 to F7: separating work format from release channel, keeping every release event, and storing work year apart from
release dates. The facts layer covers the known cases until then.
