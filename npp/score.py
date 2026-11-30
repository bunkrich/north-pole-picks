"""The Picks Score: one 0–100 number from every rating we can find.

Why not just average the ratings? Three problems:

1. Different scales. IMDb is out of 10, Rotten Tomatoes is a % of positive reviews,
   Metacritic is a weighted 0–100. We map each onto 0–100 first.
2. Small samples lie. A TV movie with 40 IMDb votes at 8.9 isn't better than Home Alone.
   Vote-based sources are shrunk toward the catalog's average with a Bayesian prior
   (the same idea as IMDb's own Top 250 formula):

        adjusted = (v / (v + m)) * R  +  (m / (v + m)) * C

   R = the movie's rating, v = its votes, C = the mean for that source across the whole
   catalog, m = how many votes it takes to be trusted half way.
3. Critics and audiences disagree, and both matter. We compute a Critics score and an
   Audience score separately, then blend them. Missing sources simply drop out and the
   remaining weights are renormalised.

Every number shown on the site comes out of this file, and tests/test_score.py pins the
behaviour down.
"""
from __future__ import annotations

from statistics import mean

# source → (group, weight within group, scale-to-100, prior votes m or None if not vote-based)
SOURCES = {
    "imdb":       ("audience", 0.65, 10, 2500),
    "tmdb":       ("audience", 0.35, 10, 150),
    "rt":         ("critics",  0.55, 1, None),
    "metacritic": ("critics",  0.45, 1, None),
}
GROUP_WEIGHTS = {"audience": 0.55, "critics": 0.45}
DEFAULT_MEAN = 62.0   # used for C when a source has no data at all yet


def catalog_means(records: list[dict]) -> dict[str, float]:
    """C for each source: the average 0–100 rating for that source across the catalog."""
    out = {}
    for src, (_, _, scale, _) in SOURCES.items():
        vals = [r["ratings"][src]["value"] * scale for r in records if src in r.get("ratings", {})]
        out[src] = mean(vals) if vals else DEFAULT_MEAN
    return out


def normalise(src: str, rating: dict, means: dict[str, float]) -> float:
    _, _, scale, m = SOURCES[src]
    r = rating["value"] * scale
    if m is None:
        return r
    v = rating.get("votes") or 0
    return (v / (v + m)) * r + (m / (v + m)) * means[src]


def _blend(parts: dict[str, float], weights: dict[str, float]) -> float | None:
    total = sum(weights[k] for k in parts)
    return sum(parts[k] * weights[k] for k in parts) / total if total else None


def confidence(ratings: dict) -> str:
    """How much to trust the score: by number of independent sources and audience votes."""
    votes = max((ratings.get(s, {}).get("votes") or 0) for s in ("imdb", "tmdb")) if ratings else 0
    n = sum(1 for s in SOURCES if s in ratings)
    if n >= 3 and votes >= 5000:
        return "high"
    if n >= 2 and votes >= 300:
        return "medium"
    return "low"


def score(ratings: dict, means: dict[str, float]) -> dict:
    groups: dict[str, dict[str, float]] = {"audience": {}, "critics": {}}
    for src, rating in ratings.items():
        if src in SOURCES and rating.get("value") is not None:
            groups[SOURCES[src][0]][src] = normalise(src, rating, means)
    sub = {g: _blend(parts, {s: SOURCES[s][1] for s in parts}) for g, parts in groups.items()}
    present = {g: v for g, v in sub.items() if v is not None}
    picks = _blend(present, GROUP_WEIGHTS)
    rnd = lambda x: None if x is None else round(x)
    return {"picks": rnd(picks), "audience": rnd(sub["audience"]), "critics": rnd(sub["critics"]),
            "confidence": confidence(ratings)}


def score_all(records: list[dict]) -> None:
    means = catalog_means(records)
    for r in records:
        r["score"] = score(r.get("ratings", {}), means)
