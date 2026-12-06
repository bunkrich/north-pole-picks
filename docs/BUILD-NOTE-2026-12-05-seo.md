# Build note: SEO push (Dec 5, 2026)

**Why:** Search Console on Dec 4 showed 25 pages indexed and 73 "Crawled, currently not indexed". The Dec 4 pass
already covers sitemap, robots, canonicals, Open Graph, Movie/ItemList/Breadcrumb schema and noindex on empty pages.
The gap this pass fixes is internal linking: the home page renders only the top 120 cards (the rest load with
JavaScript), so **351 indexable movie pages had no plain link anywhere on the site** and 744 had one or none.

**What changed**
- `/movies/` A–Z hub plus 27 letter pages (`/movies/a/` … `/movies/other/`): every indexable movie gets a plain
  text link with year, Picks Score and top services. "The"/"A"/"An" are skipped (The Santa Clause is under S).
  Linked from the footer on every page and from the lists block. Orphan movie pages: 351 → 0.
- Decade list pages `/best/1940s/` … `/best/2020s/` (only decades with 6+ movies), ranked like the other lists,
  with ItemList schema. Movie pages pick up a "#N of M on 1990s Christmas Movies" rank line, which adds more links.
- Movie titles lead with the search people make: "Elf (2003): Where to Watch & Stream · North Pole Picks", shortened
  so Google shows it whole (brand drops first, the movie name is never cut). Was "Rating & Where to Watch".
- Home: "North Pole Picks: Best Christmas Movies + Where to Stream". List and New titles drop the brand when over 60.
- Sitemap now lists the A–Z and decade pages.

**Checks:** 117 tests pass (2 new) on Python 3.11 (Netlify's version) and 3.13; production build OK; audit script:
0 duplicate titles, 0 duplicate descriptions, 0 orphan movie pages.
