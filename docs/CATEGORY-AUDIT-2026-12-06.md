# Category audit and retag (Dec 6, 2026)

**Ask (Brent):** "test out the categories, try to find errors... Maybe we need to go through each movie and get way
better categories?" Then: yes to mood, audience and story tags, from legal sources only (TMDB API, Wikidata, our
own rules).

## What the audit found (2,800 movies on the main list)

| Problem | Count | Examples |
|---|---|---|
| "Musical" with no musical evidence: TMDB's *Music* genre was read as *musical* | 117 of 178 | It Happened on Fifth Avenue, The Gospel of Christmas |
| "Action" that was really a thriller or slasher: TMDB's *Thriller* was mapped to Action | 44 of 90 | Silent Night, Deadly Night (1984), Better Watch Out |
| Hallmark tag on a film that premiered elsewhere (Hallmark Entertainment made films for TNT) | 1 confirmed | A Christmas Carol (1999, TNT) |
| Lifetime tag that the network evidence contradicts | 2 | 3 Holiday Tails (ION), Christmas on the Menu (tagged Hallmark *and* Lifetime) |
| Family movies filed under Horror by keyword alone | 2 | The Nightmare Before Christmas, The Monster's Christmas |
| Movies with no category at all | 110 | mostly documentaries and specials (now 29) |
| TV romances with no network tag (likely Hallmark/Lifetime/GAF, TMDB has no network) | 241 | A Princess for Christmas (2011), Postcards for Christmas |
| Published movies with no year (missing from the decade lists) | 19 | not fixed here; needs TMDB data |
| Missing categories people browse for | — | documentaries, mysteries, thrillers, Great American Family, kids, date night, sad movies, Santa, Christmas Carol versions, royal, small town... |

No errors in Pre-1975 classics, decade lists or Netflix originals. The two "duplicate" titles (Red Christmas,
Home for the Holidays) are different films.

One audit claim turned out wrong on checking: Mariah Carey's Merriest Christmas (2015) looked theatrical in TMDB,
but its own fan archive says it premiered on Hallmark Channel on Dec 19, 2015. It keeps the Hallmark tag (curation).

## New scheme: 36 categories in 5 groups

- **Kind** (from TMDB genres): comedy, romance, drama, animated, musical, concert, fantasy, action, *thriller*,
  *mystery*, horror, *documentary*, pre-1975 classic.
- **Origin**: Hallmark, Lifetime, Netflix original, *Great American Family*, *theatrical release*. US premiere
  network and Wikidata's original broadcaster beat the production company. Origins combine with "or" in the
  filters (Hallmark + Theatrical shows either).
- **Mood** (new): cozy, tearjerker, spooky.
- **Who's watching** (new): for kids, family, date night, grown-ups only (R / TV-MA or adult keywords), under 40
  minutes.
- **Story** (new): Santa, A Christmas Carol, small town, royal romance, fake dating, swaps and switches, time loops
  and time travel, snowed in and stranded, faith and Nativity, LGBTQ+.

Every category gets a ranked list page (`/best/<tag>/`) once it has 6+ movies: 21 new pages. The home page shows
three filter rows ("What kind?", "Mood and who's watching", "What happens").

## Method

Rules over hand-tagging: `npp/tags.py` derives every category from fields already in the record, so all 3,219
movies are re-tagged identically on every refresh and new movies get the same treatment. A hand-tagged pass over
2,800 movies would drift the first week. Hand fixes for what rules can't judge live in `data/curation.json`
(`"musical"` adds, `"-kids"` removes; 19 movies). Wording rule: a wrong tag costs more trust than a missing one,
so the story tags only fire on strong evidence.

New fields the next refresh fills (TMDB API and Wikidata, both already used, no new sources or terms):
`studios` (production companies), `advisories` (why it got its rating, shown on the movie page as "Rated PG-13 for
language and some violence"), `broadcaster` (original network). Those should tag most of the 241 untagged TV
romances.

## Run log

- Retag run offline (`python -m npp score`) from the committed Dec 5 data. 2,354 of 2,800 movies changed
  categories; no other field changed. A second run changes nothing.
- Counts before → after: comedy 1344→1351, romance 1050→1059, family 982→982, hallmark 430→431, lifetime
  187→185, horror 141→140, musical 178→87, action 90→46, animated 363→365, classic, concert, netflix and fantasy
  unchanged. New: date night 906, cozy 787, kids 633, Santa 586, short 289, small town 208, spooky 148,
  documentary 102, Christmas Carol 99, grown-ups 89, snowed in 61, faith 56, LGBTQ+ 52, mystery 51, Great
  American Family 50, royal 49, time loop 45, tearjerker 39, swap 31, thriller 16, fake dating 13.
- Spot checks (top 14 by popularity per new tag, plus why each matched) caught and fixed: widowed romcom leads as
  tearjerkers, every Christmas Carol as "time loop" and "spooky", a Secret Santa gift swap and a "Santa lookalike"
  as swaps, elves "stranded" at the North Pole as snowed in, "Mr. King" as royal, Die Hard 2 and In Bruges as
  faith ("church" keyword), G-rated TV romances as kids, documentaries about musicals as musicals, a Hallmark
  parody as Hallmark, and real Lifetime TV movies TMDB lists as theatrical losing their tag.
- Hand fixes: 15 musicals TMDB never calls musicals (Rudolph 1964, Frosty 1969, The Little Drummer Boy, Emmet
  Otter, both Babes in Toyland 1954/55, A Very Murray Christmas, Dolly Parton's Christmas on the Square, A Carol
  for Two...), Narnia and a Simpsons special out of faith, It's a Wonderful Life out of kids, Mariah Carey's
  Merriest Christmas kept as Hallmark.
- Tests: 141 pass (24 new, built from real audit cases). Production build OK: 2,868 movie pages, 21 new list
  pages, sitemap updated.
- Not checked here: pages in a real browser at 430/1180/1920 (no browser in this environment); checked on the
  Netlify deploy preview instead.

## Theatrical or not (added after Brent asked, Dec 6)

Every record now has `release`: `theatrical`, `tv`, `streaming`, `video` or unknown, plus a "Theatrical releases"
shelf and filter. Source: the earliest dated US release in TMDB's release_dates (types 2/3 theatrical, 4 digital,
6 TV, 5 disc), which the site already stored as `premiere.how` for /new/.

TMDB's theatrical dates turned out to be noisy outside real studio films, so a theatrical date needs support:
- A "TV Movie" genre or a Hallmark / Lifetime / GAF origin means TV, whatever TMDB says.
- Under 40 minutes and made since 1960 means a TV or DVD special, not theatrical (Merry Madagascar on NBC, Prep &
  Landing on ABC, An Elf's Story on CBS, Dragons: Gift of the Night Fury on DVD all carried theatrical dates).
- Made 1980 to 2024 with under 30 TMDB votes is too thin to trust (Hercules Saves Christmas premiered on Animal
  Planet; Little Spirit and A Christmas Too Many went to DVD). This season's movies are exempt: no votes yet.
- Curation: A Christmas Story 2 and Prancer Returns (both direct-to-video) off; Mickey's Christmas Carol, The Small
  One and Olaf's Frozen Adventure (theatrical shorts) on.

Result on the 2,653 movies with pages: 316 theatrical, 1,413 TV, 304 streaming or digital, 620 unknown (mostly
foreign films with no US release and older direct-to-video titles). The theatrical list page ranks 256 of them
(scored). Accuracy: well-known films are right; in a 25-title sample of low-vote theatrical survivors about 3 were
wrong (direct-to-video). The rule also drops some real limited releases (The Fitzgerald Family Christmas, Christmas
in the Clouds) into unknown, the safer mistake. Disc-only releases get `video` from the next refresh (the stored
data never kept type 5), which should shrink the unknowns.

## Data worth adding later (not built)

| Field | Source | Legal? |
|---|---|---|
| Original network for every TV movie | Wikidata P449 (now fetched) | Yes, CC0 |
| Cast (top 5) and "more with this actor" | TMDB credits | Yes, TMDB API terms with attribution |
| Filming location ("filmed in Utah") | Wikidata P915 | Yes, CC0 |
| Based on a book (Debbie Macomber etc.) | Wikidata P144 | Yes, CC0 |
| Collections / sequels in order | TMDB `belongs_to_collection` | Yes |
| Parental detail beyond the rating | IMDb parents guide, Common Sense Media | No: their terms forbid scraping |
| Where to watch beyond TMDB's feed | JustWatch site | No: use the TMDB feed we already credit |
| Subtitles to measure swearing or mood | OpenSubtitles API | Only under its licence; ask first |

Analysing the movie files themselves: not with downloaded copies (copyright). Owned discs are a legal grey area and
add little that the rating descriptors and subtitles API don't already give.
