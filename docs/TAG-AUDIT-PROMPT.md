# Tag audit prompt for outside AIs (ChatGPT, Gemini)

Paste everything below the line into the AI with the CSV attached. Make the CSV fresh each time with
`python tools/tag_audit_export.py --count 500 --first-rank <N> --out <file>.csv`. After a round, add the batch's
ids to `docs/tag-audit-done-ids.txt` so the next export skips them.

Written Dec 10 2026 after two rounds where most proposals failed because the AIs saw tag ids without their
meaning, or audited an old export (docs/TAG-AUDIT-2026-12-10-round2.md).

---

You're auditing the category tags on North Pole Picks (northpolepicks.com), a US site listing Christmas movies.
The attached CSV has 500 movies: `rank, tmdb_id, title, year, first_us_release, our_tags`. Tags are separated by
`;`. `tmdb_id` is the movie's id on themoviedb.org, so `https://www.themoviedb.org/movie/<tmdb_id>` tells you
exactly which movie it is when titles repeat.

**Your job:** find tags that are **wrong** (the movie doesn't fit the definition below) and tags that are
**missing** (the movie clearly fits but doesn't have the tag). Only propose a change you can back with a source
or with facts about the movie that are well established. A wrong tag costs us more trust than a missing one, so
**when in doubt, leave it out.**

## Read this first: these mistakes made most past proposals useless

1. **Use the definitions below, not what the tag id sounds like.** `dogs` means "Dogs & pets" (a cat counts).
   `time-loop` means "Time loops & time travel" (one-way time travel counts). `western` means "Westerns & ranches"
   (a ranch rom-com counts). `magic` is shown as "Fantasy" and follows TMDB's Fantasy genre.
2. **Don't propose these, they're settled by the site owner:**
   - `santa` stays broad: any movie where a Santa figure drives the story counts, including mall Santas,
     con men in Santa suits (Bad Santa), killers in Santa suits and the Grinch's Santa disguise. Only propose
     removing `santa` if Santa barely appears (one scene) or there's no Santa at all.
   - `magic` (Fantasy) follows TMDB's genre list. Don't add it for ghosts, angels or a real Santa unless TMDB lists
     Fantasy, and don't remove it when TMDB lists Fantasy.
3. **"Theatrical" means the movie's first US release was in cinemas** (limited runs count). A release in the UK,
   France or at a festival doesn't. A US theatrical date that hasn't happened yet doesn't need flagging.
4. **"Non-English" (`international`) is about the original language**, not where it was made. An English-language
   UK, Canadian or European co-production is not international.
5. **Origin tags are about where the movie first premiered in the US:** `hallmark`, `lifetime`, `gaf` (Great
   American Family), `netflix-original`. A movie that played elsewhere first and later moved to Netflix or Hallmark
   doesn't get the tag. A foreign film whose first US release was on Netflix does.

## Tag definitions

**Kind**

| id | Shown as | Means |
|---|---|---|
| comedy | Comedy | A comedy or rom-com |
| romance | Romance | A romance is central to the story, not a side plot |
| drama | Drama | A drama (dramedies count) |
| animated | Animated | Animated. Live action with CG animals is not |
| stop-motion | Stop-motion | Stop-motion or puppet animation (Rankin/Bass, claymation) |
| musical | Musicals | Characters sing songs as part of the story. A movie that just has a soundtrack, a concert or a single title song is not |
| concert | Concerts & specials | Filmed concerts, ballets (Nutcrackers) and variety specials. Never also `musical` |
| magic | Fantasy | TMDB lists the Fantasy genre (see rule 2) |
| adventure | Adventure | TMDB Adventure genre |
| action | Action | TMDB Action genre |
| scifi | Sci-fi | Science fiction |
| thriller | Thrillers | Thriller (not also horror) |
| mystery | Mysteries | Mystery or whodunit (not also horror) |
| crime | Crime & heists | Crime or heist story (not also horror) |
| horror | Horror | Horror |
| history | War & history | War or historical period story |
| western | Westerns & ranches | A Western, or set on a ranch or with cowboys/rodeo |
| documentary | Documentaries | Documentary |
| international | Non-English | Original language is not English |
| classic | Pre-1975 classics | Released before 1975. Automatic, don't audit |

**Where it first premiered in the US**

| id | Shown as | Means |
|---|---|---|
| hallmark | Hallmark | Premiered on Hallmark Channel / Hallmark Movies & Mysteries / Hallmark+, or is a Hallmark Hall of Fame presentation (those count even when they aired on CBS, ABC or NBC) |
| lifetime | Lifetime | Premiered on Lifetime or Lifetime Movie Network (LMN) (Brent, Dec 10) |
| gaf | Great American Family | Premiered on Great American Family / Great American Media |
| netflix-original | Netflix originals | Premiered on Netflix in the US |
| theatrical | Theatrical releases | First US release was in cinemas (see rule 3) |

The `first_us_release` column is our record of this: `theatrical`, `tv`, `streaming`, `video` (straight to DVD)
or `unknown`. Flag it in `reason` if it's wrong.

**Mood and who's watching**

| id | Shown as | Means |
|---|---|---|
| cozy | Cozy | Warm, gentle, comforting. Never on horror, thrillers, action, war, or grown-ups-only movies |
| tearjerker | Tearjerkers | Built to make you cry (grief, death, illness, sacrifice at its center) |
| spooky | Spooky | Scary or eerie: horror, or ghosts played for frights |
| kids | For kids | Made for children: animated, family adventure, kids' fantasy. A clean TV romance is not "kids". Never on PG-13/TV-14 or scarier |
| family | Family | Suitable for and aimed at families (TMDB Family genre). Not on R/TV-MA |
| date-night | Date night | Big-screen or streaming rom-coms and romances. Made-for-TV romances (Hallmark, Lifetime, GAF, UPtv...) are deliberately left off |
| grown-ups | Grown-ups only | Rated R, NC-17 or TV-MA, or clearly adult content (sex, drugs, gore). PG-13 alone is not enough |
| short | Under 40 minutes | Runtime under 40 minutes. Automatic, don't audit |

**What happens**

| id | Shown as | Means |
|---|---|---|
| santa | Santa | A Santa figure drives the story (see rule 2) |
| carol | A Christmas Carol | An adaptation or retelling of A Christmas Carol |
| small-town | Small town | Set in a small town that matters to the story |
| royal | Royal romance | A romance with a royal (prince, princess, king, queen). Must be a romance. Titled nobility counts too: dukes, duchesses, earls, lords (Brent, Dec 10). Someone only mistaken for a noble doesn't |
| fake-dating | Fake dating | Characters pretend to be a couple or married |
| swap | Swaps & switches | Life swaps, body swaps, switched identities, look-alikes trading places |
| time-loop | Time loops & time travel | Repeating a day, or travelling through time in either direction |
| snowed-in | Snowed in & stranded | Stranded by snow, a storm, a cancelled flight or a broken-down car, and it shapes the story |
| wedding | Weddings | A wedding is a main event of the story |
| dogs | Dogs & pets | A dog, cat or other pet is an important character |
| true-story | True stories | Based on real events or real people |
| sequel | Sequels | A sequel or follow-up to an earlier movie (TV-movie sequels with a subtitle count) |
| faith | Faith & Nativity | The Nativity, or a story centered on Christian faith |
| hanukkah | Hanukkah & interfaith | Hanukkah or an interfaith Christmas/Hanukkah family is part of the story |
| lgbtq | LGBTQ+ | A lead character is LGBTQ+, or a same-sex romance is central. A side character doesn't count |
| black-leads | Black leads | The lead is Black; in a two-hander romance one Black lead is enough, even with a white co-lead (Brent, Dec 10) |
| latino-leads | Latino leads | The lead is Latino/Latina; in a two-hander romance one Latino lead is enough, even with a non-Latino co-lead (Brent, Dec 10) |

## What to look for (where real errors tend to hide)

- Musicals the rules missed: animated TV specials and new releases with original songs.
- Stop-motion specials tagged only `animated`.
- Missing `black-leads` / `latino-leads` (our rules can't see who stars; these are hand-picked).
- Missing `sequel` on TV-movie follow-ups with a subtitle instead of a number.
- Missing or wrong origin tags on TV movies (Hallmark vs Lifetime vs GAF vs UPtv/ION/Freeform).
- Keyword false alarms: a tag triggered by a word in the title or plot that means something else (a reindeer
  named Blizzard tagged "Snowed in", "Hallmark" in a plot about a greeting card).
- `kids` on movies that aren't made for children, or `cozy` on dark movies.

## Output

Return **one CSV** with exactly these columns, one row per movie you'd change (skip movies that are fine):

```
rank,tmdb_id,title,year,add_tags,remove_tags,confidence,reason,source_url
```

- `add_tags` / `remove_tags`: tag ids from the tables above, separated by `;`. No other ids.
- `confidence`: `high` (you'd bet on it) or `medium`. Leave out anything lower.
- `reason`: one sentence on why, naming the definition it meets or breaks.
- `source_url`: a page that supports it (Wikipedia, the network's or studio's page, a review). Leave it empty
  rather than guessing a URL. Never invent a source.

Then a short summary: how many movies you checked, how many rows you proposed, and any tag definition you think
is unclear (as a question, not a change).
