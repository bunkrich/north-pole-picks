# Build note: Gemini homepage audit, reviewed and fixed (Dec 6, 2026)

Gemini audited the live homepage and listed 30 "mistakes" with 6 root causes. Each claim was checked against the
dataset and the built pages. About half held up. Brent asked Claude to research the judgment calls and decide
("we can always come back"), so every decision below lists its reason and source so it can be revisited or undone.
Stacked on PR #35 (it uses that PR's curation "facts" layer).

## Fixed
| What | Change | Why / source |
|---|---|---|
| New for 2026 strip led with movies not out yet | Watchable-now first (newest first), then up to 4 coming soon; real posters ahead of placeholders | Gemini #1/#7; `npp/site.py new_strip` |
| Blank "where to watch" slots | Catalog cards say **Rent or buy** when that's the only option (18 on the home page) | Gemini #18; release-list cards skip it (their date line already says where it premiered) |
| A Hever Castle Christmas | Excluded | UK ITV Studios one-hour factual special, no US release ([C21](https://www.c21media.net/marketplace/itvstudios/a-hever-castle-christmas/24681)) |
| Home for the Holidays (1995) | Excluded | A Thanksgiving movie |
| Planes, Trains and Automobiles | Excluded, and marked skip on its 2 best-of lists | Thanksgiving; Brent's Dec 4 rule that non-Christmas list entries stay out |
| Harry Potter and the Philosopher's Stone | Shows the US title, Sorcerer's Stone (URL unchanged, UK title still searchable) | US site |
| 71 Fragments of a Chronology of Chance | Year 1995 → 1994 (old URL redirects); moved to Secretly Christmas | Premiered Cannes May 18, 1994; set Oct–Dec 1993, Christmas is backdrop ([Wikipedia](https://en.wikipedia.org/wiki/71_Fragments_of_a_Chronology_of_Chance)) |
| A Midnight Clear | Rated R (adds Grown-ups) | [MPA certificate #31405](https://www.filmratings.com/search-results/?cn=31405) |
| Red Snow (2026) | Premiere on Shudder, Dec 11 | [AmericanTV / Shudder](https://www.americantv.com/how-to-watch-red-snow-on-shudder.php) |
| The Christmas Treehouse | Premiere on UPtv, Dec 17 | [TVLine UPtv lineup](https://www.tvline.com/2285156/2026-up-tv-christmas-movies-schedule-full-cast-list/) |
| A Toymaker's Christmas Romance | Lifetime, Dec 5; title "The Toymaker's Christmas Romance" | [TVLine Lifetime lineup](https://www.tvline.com/2287622/2026-lifetime-christmas-movies-schedule-full-cast-photos-list/) |

## Judgment calls (Claude's, on Brent's say-so)
| Movie | Decision | Reason |
|---|---|---|
| Spencer | **Keep in main** | The whole story is Christmas Eve to Boxing Day at Sandringham; Christmas is the structure |
| Merry Christmas (2024) | **Keep in main** | Starts Christmas Eve; the Christmas night drives the mystery and ending ([Wikipedia](https://en.wikipedia.org/wiki/Merry_Christmas_(2024_film))) |
| The Silent Partner | **Keep in main** | The robbery is by a mall Santa in the Christmas rush; on a best-of list |
| The Big Bad Fox and Other Tales | **Secretly Christmas** | Only 1 of 3 stories is about Christmas ([Wikipedia](https://en.wikipedia.org/wiki/The_Big_Bad_Fox_and_Other_Tales)) |
| FX's A Christmas Carol | **Keep** | Really a 3-part miniseries, but TMDB lists a feature version and it's a major Carol adaptation |
| Relic | **Excluded** | No Christmas in the story ([Wikipedia](https://en.wikipedia.org/wiki/Relic_(2020_film))); in only via one "christmas tree" keyword |
| Super Dark Times | **Excluded** | Set in 1996 upstate New York, no Christmas ([Wikipedia](https://en.wikipedia.org/wiki/Super_Dark_Times)); same keyword |
| Tommy | **Excluded** | One "Christmas" song scene in a rock opera; not set at Christmas |

## Gemini claims that were wrong (no change)
- Wimpy Kid "missing its Disney+ pill": the pill is there.
- "MPAA-only certification parsing drops TV-MA": the code takes any US rating. TMDB's US movie ratings are MPA
  codes only, so TV ratings need another source (the facts layer, case by case).
- Violent Night, Terrifier 3, Silent Night (2021) "should be Secretly Christmas": Santa and a Christmas dinner are the
  story. Silent Night (2023) is a revenge thriller set at Christmas, correctly in Secretly Christmas.
- When Harry Met Sally, The Dead, Holidate, Holidays: already in Secretly Christmas, which fits.
- The Apartment "missing a rating": 1960, before the MPA rating system.
- Kids vs. family, horror vs. spooky "overlap": deliberate, documented in `npp/tags.py`.

## Still open
- TV ratings for Netflix originals (The Knight Before Christmas, Single All the Way, A Very Murray Christmas): no
  reliable source found yet; add to `facts` when sourced.
- 2046 rating (R per reports) not yet sourced from the MPA database.
- "On TV" label for broadcast classics like Rudolph (could reuse /on-tv/ data).

## Checks
- New `tests/test_gemini_audit.py`: decisions, facts, strip order, poster ordering, Rent-or-buy in both server and
  app.js cards. All 194 tests pass. Build: 2,871 movie pages.
- Offline re-score changes exactly 13 movies. Pages checked at 430/1180/1920px, light and dark: no overflow, no JS errors.
