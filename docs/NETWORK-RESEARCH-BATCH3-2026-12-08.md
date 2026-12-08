# Network research, batch 3 (Dec 8, 2026)

The last of the 68 published TV romances that had no network on Dec 7 (no network data and no Hallmark/Lifetime/GAF/Netflix shelf).
Same pipeline as PR #44: web search, an exact quote from a page actually fetched behind every value, no inference, the banned-source list in `tools/research_merge.py`, then a separate second check of every item against its own page.

## What happened to the 68

| Outcome | Movies |
|---|---|
| Already given a network on main by the Gemini filter audit (#68) before this batch ran | 36 |
| Hidden as yearless stubs by #70 (not researched) | 6 |
| Added here (sourced, second-checked) | 3 |
| Sourced, but home-country broadcaster only (kept out of the data, see below) | 6 |
| Still no reliable source | 17 |

## Added

| Movie | Premiere | Source | Quote |
|---|---|---|---|
| The Family Holiday | Lifetime, 2007-12-22 | https://www.nexttv.com/news/lifetime-unwraps-holiday-movie-stunt-369958 | Highlighted by five U.S. TV premieres on Saturdays and Sundays at 9 p.m. (ET/PT) [...] Three days before the big event, Dave Coulier (Full House) stars in a romantic family comedy, |
| Meeting Mr. Christmas | Crackle, 2022-11-01 | https://tvline.com/lists/christmas-tv-movies-netflix-hallmark-lifetime-2022-schedule/gac-family-christmas-movies-2022/ | CRACKLE/CHICKEN SOUP FOR THE SOUL MEETING MR. CHRISTMAS Streaming Tuesday, Nov. 1 A popular travel blogger's negative impressions about Christmas are challenged |
| Good King Wenceslas | The Family Channel, date from TMDB | https://en.wikipedia.org/wiki/16th_Youth_in_Film_Awards | Jonathan Brandis - Good King Wenceslas (Family Channel) as Prince Wenceslas |

Good King Wenceslas: the source names the network, not the day, so the date stays TMDB's. The Family Holiday: Next TV's 2007 Lifetime lineup says it airs "three days before" Christmas (Dec 22); Dave Coulier's Wikipedia filmography calls it direct-to-DVD, which the trade press contradicts.

## Home-country premieres kept out of the data

`premiere` means the first US release. Giving these German, Austrian, Swiss and French TV movies one makes `seasons.us_relevant` put them on the US-only /new/ page, so they're recorded here instead (a test guards it):

| Movie | First premiere | Source |
|---|---|---|
| O Palmenbaum | ORF eins and Das Erste, 2000-12-27 | https://de.wikipedia.org/wiki/O_Palmenbaum |
| Superpapa | TF1, 2023-11-13 | https://fr.wikipedia.org/wiki/Superpapa_(t%C3%A9l%C3%A9film) |
| Zwei an Weihnachten | ZDFmediathek, 2026-11-13 | https://de.wikipedia.org/wiki/Zwei_an_Weihnachten |
| Der Weihnachtshund | ORF, 2004-12-08 | https://de.wikipedia.org/wiki/Der_Weihnachtshund |
| Noël… et plus si affinités | RTS 1, 2023-11-14 | https://fr.wikipedia.org/wiki/No%C3%ABl%E2%80%A6_et_plus_si_affinit%C3%A9s |
| Weihnachtsüberraschungen | ARD Mediathek, 2025-12-10 | https://de.wikipedia.org/wiki/Weihnachts%C3%BCberraschungen |

## Dropped by the second check

- Merry & Gay: 'available to rent or buy' on a new service reads as availability, not a premiere
- Christmas, Love and Fudge: title/year match rests on an outside link
- A Cinderella Christmas: ION Dec 4 2016 airing vs an earlier Nov 18 streaming listing: first US release unclear
- The Christmas Checklist: 'Exclusive Canadian Premiere' on CBC Gem doesn't show it was first anywhere
- Christmas in Maple Hills: Fox Nation 'made available' isn't called a premiere; GAF airing wasn't first
- A Very English Christmas: Channel 5 'just before Christmas 2023' has no day, and TMDB's Oct 17 date conflicts

## Dates that disagree with what's already on main (not changed here)

Independent sources from this batch give a different date or service than the facts #68 added. Worth a look before trusting the /new/ dates; nothing was changed.

| Movie | On main | This batch found | Our source |
|---|---|---|---|
| Holiday Road Trip | ION Television 2013-12-08 | ION Television 2013-12-01 | https://www.nexttv.com/news/ion-slates-five-movie-premieres-over-holidays-357588 |
| A Royal Christmas Ball | ION Television 2017-12-17 | ION Television 2017-12-10 | https://www.nexttv.com/news/tara-reid-stars-ion-christmas-movie-169188 |
| The Picture of Christmas | UPtv 2021-11-14 | UPtv 2022-11-13 | https://en.wikipedia.org/wiki/List_of_programs_broadcast_by_Up_TV |
| Merry & Gay | Tello Films 2022-12-16 | DIVABoxOffice.tv 2022-12-01 | https://taggmagazine.com/merry-and-gay/ |
| A Cinderella Christmas | ION Television 2016-12-17 | ION Television 2016-12-04 | https://www.nexttv.com/news/chevy-chase-stars-ion-s-vermont-christmas-vacation-159727 |
| A Christmas Cruise | ION Television 2017-12-10 | ION Television 2017-12-16 | https://popculture.com/movies/news/new-christmas-movies-air-times/ |
| Christmas by Candlelight | Great American Family 2024-12-21 | Great American Family 2024-11-24 | https://en.wikipedia.org/wiki/List_of_programs_and_films_broadcast_by_Great_American_Family |
| 12 Dares of Christmas | UPtv 2024-11-17 | UPtv 2024-12-08 | https://en.wikipedia.org/wiki/List_of_programs_broadcast_by_Up_TV |
| Christmas Belle | ION Television 2013-11-30 | ION Television 2013-12-08 | https://www.nexttv.com/news/ion-slates-five-movie-premieres-over-holidays-357588 |
| Christmas Plus One | Lifetime 2022-11-20 | Lifetime 2023-11-18 | https://variety.com/lists/lifetime-christmas-movie-schedule-2023-holiday-slate/ |

## Still no network

From the 68: An Unexpected Christmas Plan, A Very British Christmas, Meet Me at the Christmas Train Parade, A Merry Royal Christmas, Just Like a Christmas Movie, Unforgettable Christmas, Royally Yours, This Christmas, Christmas, Love and Fudge, Merry Christmas, Ms. Christmas, Christmas Casanova, The Christmas Checklist, Me and Mr. Christmas, A Mermaid for Christmas, Steal Your Way to Christmas, Fergismajniht: Forget Me Not, A Perfect Christmas Carol, Gingersnap Christmas. Mostly 2023-24 Reel One / Champlain titles: the only listings found were current availability (Tubi, Prime Video, Peacock), which isn't a premiere.

New since Dec 7: 37 more published TV romances have no network (mostly 2026 titles that joined the catalog with the Dec 7 refresh and #67/#70). That's batch 4.

## Access

Pages were fetched with curl from a cloud environment with an allow-list of press hosts (WebFetch couldn't resolve hosts). BroadwayWorld, AOL and TV Insider served Cloudflare challenges and were not worked around; The Futon Critic timed out.

## Follow-up (Dec 8, later): Brent said yes to both open questions

**Dates re-checked.** For the 10 disagreements I fetched both sources again. Wikipedia's ION list gives only the year, so the dated Next TV press releases win for the 5 ION films; Wikipedia's UPtv table ("Original airdate") and Variety's dated 2023 Lifetime schedule win where the old source gave no readable date. 8 fixed:

| Movie | Was | Now | Why |
|---|---|---|---|
| Holiday Road Trip | 2013-12-08 | 2013-12-01 | Next TV: "Holiday Road Trip, on Sunday, Dec. 1" |
| Christmas Belle | 2013-11-30 | 2013-12-08 | Next TV: "Christmas Belle, on Sunday, Dec. 8" |
| A Cinderella Christmas | 2016-12-17 | 2016-12-04 | Next TV: "A Cinderella Christmas airs Dec. 4" |
| A Royal Christmas Ball | 2017-12-17 | 2017-12-10 | Next TV: "A Royal Christmas Ball airs December 10" |
| A Christmas Cruise | 2017-12-10 | 2017-12-16 | Next TV: "airs December 16"; PopCulture's schedule agrees |
| The Picture of Christmas | 2021-11-14 | 2022-11-13 | Wikipedia UPtv table, Original airdate |
| 12 Dares of Christmas | 2024-11-17 | 2024-12-08 | Wikipedia UPtv table; Movieguide's UPtv preview agrees |
| Christmas Plus One | 2022-11-20 | 2023-11-18 | Variety 2023 Lifetime schedule; the Lifetime page cited before gives no date |

Kept: Christmas by Candlelight (TV Insider's dated 2024 GAF schedule says Dec 21, over Wikipedia's Nov 24) and Merry & Gay (neither source is readable from here).

**Home premieres.** New curation fact `home_premiere` ({date, how, where, country}) for foreign TV movies with no US release. The movie page shows "First aired Dec 27, 2000 on ORF eins and Das Erste (Austria and Germany)." It is never used as `premiere`, so these movies stay off /new/ (a test checks it), and the 🆕 premiere line is hidden on those pages. The 6 above now carry it.
