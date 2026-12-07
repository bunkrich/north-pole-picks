"""The Picks Score: one 0–100 number for "how good is this to watch at Christmas?"

It's built from three parts:

1. Audience: IMDb and TMDB ratings, each mapped onto 0–100. Vote-based ratings are shrunk
   toward the catalog's average with a Bayesian prior (the same idea as IMDb's Top 250), so a
   TV movie with 40 votes at 8.9 can't outrank Home Alone:

        adjusted = (v / (v + m)) * R  +  (m / (v + m)) * C

   R = the movie's rating, v = its votes, C = the mean for that source across the catalog,
   m = how many votes it takes to be trusted half way.
2. Critics: Rotten Tomatoes and Metacritic, already out of 100.
3. Crowd: how many people have actually rated it, on a log scale (1,000 ratings = 0,
   1,000,000+ = 100). Christmas movies are rewatched every year; a movie millions of people
   keep coming back to is a better pick for tonight than one critics liked and nobody watches.

4. Buzz (a bonus, up to +10): how many of the ~two dozen published "best Christmas movies" lists
   in data/lists.json name it (npp/lists.py), on a square-root curve so the first few mentions
   count most: on every list = +10, on a quarter of them = +5, on one = +2. It only ever adds,
   so a movie no editor has ranked (most TV movies) keeps exactly the score it had.

Picks = 40% audience + 20% critics + 40% crowd, plus the Buzz bonus (capped at 100). The weights were tuned against a hand-made
benchmark (tests/test_benchmark.py): beloved crowd-pleasers like Elf and Christmas Vacation
should be near the top, the classics should stay there, and bad sequels should sink.

Missing parts drop out and the remaining weights renormalise. A movie with no critics score
at all is flagged `audience_only` so the site can say so. A vote-based rating with no votes behind
it isn't a rating (TMDB shows 10.0 for a movie nobody has rated): it's ignored, so the movie stays
unscored ("Too new to score") instead of getting the catalog average.

Every number shown on the site comes out of this file, and tests/test_score.py pins the
behaviour down.
"""
from __future__ import annotations

import math
from statistics import mean

# source → (group, weight within group, scale-to-100, prior votes m or None if not vote-based)
SOURCES = {
    "imdb":       ("audience", 0.65, 10, 2500),
    "tmdb":       ("audience", 0.35, 10, 150),
    "rt":         ("critics",  0.55, 1, None),
    "metacritic": ("critics",  0.45, 1, None),
}
PART_WEIGHTS = {"audience": 0.40, "critics": 0.20, "crowd": 0.40}
CROWD_RANGE = (3.0, 6.0)   # log10(votes): 1,000 ratings → 0, 1,000,000 → 100
TMDB_VOTE_FACTOR = 8       # TMDB has ~1/8 of IMDb's voters; used when IMDb is missing
DEFAULT_MEAN = 62.0        # used for C when a source has no data at all yet
BUZZ_MAX = 10              # Picks points for a movie on every best-of list


def catalog_means(records: list[dict]) -> dict[str, float]:
    """C for each source: the average 0–100 rating for that source across the catalog."""
    out = {}
    for src, (_, _, scale, _) in SOURCES.items():
        vals = [r["ratings"][src]["value"] * scale for r in records if usable(src, (r.get("ratings") or {}).get(src))]
        out[src] = mean(vals) if vals else DEFAULT_MEAN
    return out


def usable(src: str, rating: dict | None) -> bool:
    """A rating that means something: it has a value, and a vote-based one has at least one vote."""
    if not rating or rating.get("value") is None or src not in SOURCES:
        return False
    return SOURCES[src][3] is None or (rating.get("votes") or 0) > 0


def normalise(src: str, rating: dict, means: dict[str, float]) -> float:
    _, _, scale, m = SOURCES[src]
    r = rating["value"] * scale
    if m is None:
        return r
    v = rating.get("votes") or 0
    return (v / (v + m)) * r + (m / (v + m)) * means[src]


def audience_votes(ratings: dict) -> int:
    imdb = (ratings.get("imdb") or {}).get("votes") or 0 if usable("imdb", ratings.get("imdb")) else 0
    tmdb = (ratings.get("tmdb") or {}).get("votes") or 0 if usable("tmdb", ratings.get("tmdb")) else 0
    return max(imdb, tmdb * TMDB_VOTE_FACTOR)


def crowd(ratings: dict) -> float | None:
    """0–100 from how many people rated it, on a log scale. None if nobody has."""
    v = audience_votes(ratings)
    if v <= 0:
        return None
    lo, hi = CROWD_RANGE
    return max(0.0, min(100.0, (math.log10(v) - lo) / (hi - lo) * 100))


def _blend(parts: dict[str, float], weights: dict[str, float]) -> float | None:
    total = sum(weights[k] for k in parts)
    return sum(parts[k] * weights[k] for k in parts) / total if total else None


def confidence(ratings: dict) -> str:
    """How much to trust the score: by number of independent sources and audience votes."""
    # TMDB votes count ×8 here too, as everywhere else: TMDB has about an eighth of IMDb's voters
    votes = audience_votes(ratings) if ratings else 0
    n = sum(1 for s in SOURCES if usable(s, (ratings or {}).get(s)))
    if n >= 3 and votes >= 5000:
        return "high"
    if n >= 2 and votes >= 300:
        return "medium"
    return "low"


def buzz(on_lists: int, total_lists: int) -> float:
    """The best-of-lists bonus in Picks points: BUZZ_MAX × √(share of lists naming the movie)."""
    if total_lists <= 0 or on_lists <= 0:
        return 0.0
    return BUZZ_MAX * math.sqrt(min(on_lists, total_lists) / total_lists)


def score(ratings: dict, means: dict[str, float], on_lists: int = 0, total_lists: int = 0) -> dict:
    groups: dict[str, dict[str, float]] = {"audience": {}, "critics": {}}
    for src, rating in ratings.items():
        if usable(src, rating):
            groups[SOURCES[src][0]][src] = normalise(src, rating, means)
    sub = {g: _blend(parts, {s: SOURCES[s][1] for s in parts}) for g, parts in groups.items()}
    parts = {"audience": sub["audience"], "critics": sub["critics"]}
    # crowd only means something next to an actual rating
    if sub["audience"] is not None:
        parts["crowd"] = crowd(ratings)
    present = {k: v for k, v in parts.items() if v is not None}
    picks = _blend(present, PART_WEIGHTS)
    bonus = buzz(on_lists, total_lists)
    if picks is not None:   # no ratings, no score: list mentions alone don't make a number
        picks = min(100.0, picks + bonus)
    rnd = lambda x: None if x is None else round(x)
    out = {"picks": rnd(picks), "audience": rnd(sub["audience"]), "critics": rnd(sub["critics"]),
           "crowd": rnd(parts.get("crowd")), "confidence": confidence(ratings),
           "audience_only": sub["critics"] is None and sub["audience"] is not None}
    if on_lists and total_lists:
        out["buzz"] = {"lists": min(on_lists, total_lists), "of": total_lists, "bonus": round(bonus, 1)}
    return out


def score_all(records: list[dict], total_lists: int = 0) -> None:
    """Score every record. total_lists = how many best-of lists count toward Buzz (0 = no bonus)."""
    means = catalog_means(records)
    for r in records:
        r["score"] = score(r.get("ratings", {}), means, len(r.get("lists", [])), total_lists)
