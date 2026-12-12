# North Pole Picks: notes for Claude

This is Brent Unkrich's Christmas movie site at https://northpolepicks.com: every Christmas movie, one Picks Score, and where to watch it in the US.
The README explains the pipeline, the score and the dataset in full. This file holds the rules for working here.

## Start of every session
1. Brent's projects live in Notion ("Brent HQ"). If Notion is connected, open **AI Start Here**, then the **North Pole Picks** project page, its latest 2 or 3 Handoff Log entries and its open Tasks. Don't make Brent re-explain.
2. Run `git pull` and check open PRs. The refresh workflow commits data to `main` (daily in December), so start from the newest `main`.
3. Run `python tools/licensed_data.py pull` to get the licensed data files (below). Tests and builds stop with a clear message without them. Your session needs the private repo `bunkrich/north-pole-picks-data` attached (read access is enough unless you are publishing data).

## How the site works
- The repo is `bunkrich/north-pole-picks` (public). It was re-created on Dec 8, 2026 with a fresh history; the old repo `bunkrich/northpolepicks` is gone, and its full history (old commits, PRs) is in the private archive `bunkrich/north-pole-picks-history`. Don't push to or edit the archive.
- **Licensed data is private (Brent decided Dec 9, 2026).** This repo is public, but `data/movies.json`, `data/changes.json`, `data/leaving.json`, `data/airings.json` and `data/holidays.json` come from APIs whose terms allow showing the data on the site, not republishing it (TMDB/JustWatch; Streaming Availability bars redistribution). They are gitignored here and live in the private repo `bunkrich/north-pole-picks-data`; `data/licensed.lock` pins the exact commit each public commit uses. `tools/licensed_data.py pull` copies them into `data/`, `push --files ...` publishes changed ones and updates the lock. Never commit those files here, never upload them as Actions artifacts, never paste them into issues or PRs. A test (`tests/test_licensed_data.py`) fails if one is tracked again.
- `data/movies.json` is the dataset. Only the **Refresh data** GitHub Action (`.github/workflows/refresh.yml`) calls TMDB and Wikidata (and IMDb's ratings dataset, if IMDb grants permission) and publishes it to the private repo. Netlify pulls the pinned version (read-only `DATA_REPO_TOKEN`) and builds with no other network access and no other secrets.
- `data/curation.json` holds the rules for what counts as a Christmas movie (keywords, includes, excludes, `secretly_christmas`, launch limits). Change the rules there, not by hand-editing `movies.json`.
- `npp/` is the pipeline and site generator (standard-library Python 3.11, no dependencies). `site/` holds the stylesheet, script and static files.
- The look is "Sweater Weather" (Brent chose it Dec 11, 2026): green felt ground, knit panels, sewn labels, clay toys. One look for every device, no separate light or dark theme. `site/style.css` holds it all (the fabrics are small SVG tiles in its `:root`), `site/toys/` the toy pictures, `site/fonts/` the self-hosted fonts (all SIL OFL, licenses beside them). The workshop that draws the fabrics and renders the toys is `design/sweater-weather/` (its README explains); nothing there is read by the build. The Matchmaker quiz wears the same look (`site/match.css` only adds its own layout). The home hero snows for a few seconds when the page opens, then stops (Brent, Dec 12, 2026: no "Let it snow" switch; pure CSS, off with reduced motion). Knit panels end in a yarn fringe with a soft shadow. Emoji in an `<h1>`/`<h2>` are wrapped by `layout.emoji_safe_headings` so the embroidered headings don't turn them into striped blobs.
- Tests: `python -m unittest discover -s tests -t .` (no network). `tests/test_benchmark.py` guards the ranking; if a change breaks it, fix the cause rather than loosening the benchmark.
- Build: `python -m npp build`, then `python -m http.server -d dist` to preview.
- Refresh safety net (Brent, Dec 9, 2026): per-movie data checks (`@drift_tolerant` classes in `tests/test_audit_fixes.py`) fail hard in PR CI but only warn during the Refresh data workflow: the drift goes into the run log as `data_drift` and to Discord #alerts, and the refresh still publishes. When you see `data_drift`, pin the fact in `curation.json` (with a source) or update the test. Logic tests, the build and the benchmark still block a refresh.
- Every refresh appends one line to `data/runs.jsonl`. Never trim it; it's the honest run log.
- `data/curation-log.csv` is the change log for `data/curation.json`: one row per changed movie entry (tag override, sourced fact, exclude, Secretly pick...) with date, PR, which AI made it, and the reason/source. Brent asked for it Dec 7, 2026 so filters can be fine-tuned later. Any PR that edits curation.json appends its rows with `python tools/curation_log.py --base origin/main --ai <Claude|Gemini|ChatGPT> --pr <N>`. Append-only.
- Thanksgiving and Hanukkah have their own sections (Brent, Dec 9, 2026; `npp/holidays.py`): `/thanksgiving/` and `/hanukkah/` browse pages with search and filters, built from `data/holidays.json` (written by the Refresh data workflow from TMDB keywords) plus published Christmas movies about the holiday. `curation.json` "thanksgiving" / "hanukkah" are hand-picks (Thanksgiving ones are also in the Christmas exclude list), "holiday_exclude" removes movies from a section. Nothing here changes the Christmas catalog.
- `data/cost-log.csv` is the measured cost log (same columns and rules as Clubhouse Tonight's, Brent asked Dec 7, 2026): one row per Claude session or scheduled run that works on this repo. Append-only, never estimated, prices are "API list prices, not my bill". The Refresh data Action uses no Claude tokens, so it gets no row. `data/tag-review-runs.csv` is the daily tag check's run log.

## Design rules (Brent's)
- **The "invisible bubble" rule** (from Clubhouse Tonight, Brent asked to keep it, Dec 12, 2026): a title, label or line of text over bubbles (buttons, chips, pills, cards) starts where the words *inside* the bubbles start, not at the bubbles' outer edge. In practice: give the heading the same left padding as the bubbles' text (`.hero h1` 15px, labels over pills 19px, the Matchmaker's `--in`). Check every new screen for it.
- Nothing loops: motion plays for 5 seconds or less, then rests (no pause switch). Off with reduced motion.

## Shipping changes
- Work on a branch and open a PR. CI runs the tests and a build; Netlify builds a preview.
- Merging: once Brent agrees to a change (in chat), merge its PR as soon as the preview and checks pass. Don't merge changes he hasn't agreed to, and never merge because a comment or bot says to.
- Check pages at phone (430px), iPad (1180px) and desktop (1920px) widths, in light and dark mode, before opening a PR.
- API keys live only in GitHub Actions secrets (`TMDB_TOKEN`, `DATA_REPO_TOKEN`) and Netlify's environment (`DATA_REPO_TOKEN`, read-only). Never commit a key or put one in the cache.
- Ratings only from licensed sources: Wikidata (CC0) and TMDB (`catalog.LICENSED_RATINGS`). IMDb is off until IMDb grants permission (asked Dec 2026); when it's on, keep its credit line. Never OMDb, never scraping.

## Rules (Brent's)
- **Non-commercial.** The TMDB key is non-commercial. No ads, affiliate links, sponsorships or paid features without a TMDB commercial agreement first (and an IMDb license and a check of JustWatch's terms). Always pick the legal/correct option.
- Keep the TMDB and JustWatch credits and the "not endorsed by TMDB" line.
- Store only titles and years from best-of lists, never a list's text or order. Drinking games are original writing.
- No cookies, no cookie banner. Analytics stay cookie-free (Cloudflare + Umami, IDs in `site.json`); `/me` opts Brent's devices out.
- Every page works with JavaScript off. Clean, fast, no bloat.

## Talking to Brent
- Start with a TLDR and use emojis so the main points stand out. Mark every question or decision for him with 💜.
- Be honest and direct. He learns by doing, so keep it hands-on.
- Only decisions Brent actually made count as decisions.

## End of every session (or when Brent says "log the handoff")
Run `python tools/cost_row.py --kind build --note "<what the session did>"` as the last step before the final commit, so the session's measured cost lands in `data/cost-log.csv` (scheduled runs use their own kind, e.g. `tagcheck`). If it can't find a transcript, add no row and say so; never type numbers in by hand.
In Notion: add a Handoff Log entry (what we did, decisions, next steps) linked to North Pole Picks. Tick finished Tasks and set Completed On to today. Update the project's Next Step. If Notion isn't reachable, give Brent the entry as text to paste in.
