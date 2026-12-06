# The Matchmaker quiz (/match/)

A branching quiz that narrows every movie on the site to about five, then shows them with a reason each. No AI runs:
a fixed question bank plus one scoring rule decide everything, so it is free, instant, the same for everyone and
explainable line by line. The full design thinking, with the screens and the decisions log, is in the Claude Doc
"North Pole Picks Matchmaker: how the quiz thinks". This file is the build note.

## Files

| File | What it does |
|---|---|
| `npp/quiz.py` | Question bank, per-movie tokens, `dist/quiz.json`, the `/match/` page, and a Python copy of the engine |
| `site/match.js` | The quiz in the browser. Mirrors the Python engine line for line |
| `site/match.css` | "Midnight Premiere" look, loaded on `/match/` only (dark only, Fraunces for questions) |
| `site/fonts/fraunces.woff2` | Fraunces variable font, Latin, self-hosted (SIL Open Font License, `OFL.txt`) |
| `tools/quiz_sim.py` | Plays the quiz 300 times with pretend viewers and prints how it does |
| `tools/quiz_parity.py` | Plays 200 random paths through both engines and fails on any difference |

Change `npp/quiz.py` and `site/match.js` together, then run `python3 -m npp build && python3 tools/quiz_parity.py`.

## How a session runs

1. **Who's watching?** Little kids and teens are hard filters: a movie needs a kids or family tag, nothing scary or
   adult and no PG-13 or stronger rating to count as kid-safe. Missing evidence means "not kid-safe".
2. **Where are you watching?** Multi-select, saved on the device (`npp:svc`, the same key as the home page). Returning
   visitors skip the screen and see an editable pill instead.
3. **Rentals:** if fewer than 15 movies are left on their services, we ask before adding rentals. Never silently.
4. **Questions:** each turn asks the unasked question with the highest expected narrowing, worked out on the movies
   still in play. Date night always gets the mood question first, worded for a date.
5. **Results:** up to five exact fits, best Picks Score first, one per series. A "close call" (misses exactly one soft
   answer, scores 65+) appears on its own line only when fewer than five movies fit.

The live count is always visible; tapping it opens **Peek** (the ranked list still in play) with "Show my matches".

## The scoring rule

Answers overlap (a funny romance fits two moods), so each movie casts one vote, split equally across the answers it
fits, or goes to "Something else" if it fits none. With N movies left, P(a) = votes(a)/N and S_a the movies fitting a:

    gain = log2 N − Σ P(a) · log2 |S_a|,   times (1 − skip rate), times appeal

Stop when 5 or fewer are left, no question gains more than 0.05 bits, 10 questions were asked, or the viewer taps
"Show my matches". Ties go to the question id that sorts first, so the same answers always give the same quiz.

Unknown stays unknown: a movie with no tag for a question counts as "Something else", never as a match, and an
unscored movie is shown as "Not yet scored" after the scored ones, never treated as a 0 or a 45.

## Test results (Dec 6, 2026, 2,868 movies)

`python3 tools/quiz_sim.py`, 300 pretend viewers per seed, all services plus rentals:

| Seed | Questions (median / p90) | Left at stop (median / p90) | Their movie in the picks | Avg Picks Score of picks |
|---|---|---|---|---|
| 7 | 7 / 9 | 7 / 46 | 58.3% | 52.9 |
| 11 | 7 / 9 | 12 / 76 | 56.0% | 52.5 |
| 23 | 7 / 9 | 9 / 71 | 56.3% | 56.1 |

Honest notes:

- About two in three sessions stop because no question splits the pile any more, not because five are left. Those
  viewers see "Top 5 of the N that fit", ranked by Picks Score. That is the right answer when their answers can't
  separate the movies, but it is why "left at stop" is above five.
- The earlier prototype scored about 75%. The difference is mostly an extra audience question it had (date night or
  grown-ups), which repeats "Who's watching?", so the build leaves it out. One-per-series and showing up to 10 answer
  options also cost or gained a point or two each.
- The sim is a regression check, not the goal. Pretend viewers answer every question perfectly truthfully and have one
  movie in mind; real people don't. After launch, the measure is Watch taps (below).

`python3 tools/quiz_parity.py`: 200/200 paths match between the browser and Python engines (778 answers compared).

## After launch: what counts

Umami events (cookie-free, through `track.js`):

- `match-start` (who): someone answered "Who's watching?"
- `match-done` (left, questions): someone reached results
- `match-watch` (movie, mine = yes/no): tapped Watch on a pick; **mine = yes** means it streams on a service they
  picked. **Success = match-watch with mine = yes, per match-start.**
- `match-peek`, `match-share`, `match-close`, `match-cta` (home page link)

## Size and speed

`quiz.json` is about 630 KB raw and 190 KB gzipped, about the same as `movies.json` on the home page. It is only
fetched on `/match/`, cached by URL hash, and the page works without it (the noscript fallback links the lists).
