"""'More like this': similar movies for each movie page, computed at build time.

No API calls and no network, so it works the same on Netlify as locally. Two movies are similar when
they share the things that make a Christmas movie feel the way it does:

  keywords   TMDB plot keywords, weighted by rarity (IDF). Sharing "nutcracker" says a lot; sharing
             "christmas" says nothing, because every movie here has it.
  vibes      the browse filters (comedy, hallmark, animated...)
  genres     TMDB genres
  director   same director
  franchise  same series ("Home Alone" and "Home Alone 2: Lost in New York")

Keyword overlap is cosine-normalised, so a movie with 40 keywords doesn't match everything. The match
is then multiplied by quality (0.5x for a Picks Score of 0, 1.5x for 100), so among movies that match
about as well, the better-rated one wins and the list is worth clicking.
A family movie never recommends a horror movie, and the other way round.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

COUNT = 6
W_KEYWORDS, W_VIBE, W_GENRE, W_DIRECTOR, W_FRANCHISE = 10.0, 1.2, 0.5, 2.0, 4.0
UNSCORED = 30            # movies too new to score are treated as a Picks Score of 30
COMMON_KEYWORD = 0.25    # keywords on more than this share of movies carry no signal
NUMERAL = re.compile(r"\s+(\d+|ii|iii|iv|v|vi|part \w+)$")


def franchise(title: str) -> str:
    """'Home Alone 2: Lost in New York' -> 'home alone'. Short stems are ignored to avoid false matches."""
    t = re.split(r"[:(]| - ", title.lower())[0].strip()
    t = NUMERAL.sub("", t).strip()
    return t if len(t) >= 5 else ""


def _clash(a: dict, b: dict) -> bool:
    kid = lambda m: bool({"family", "animated"} & set(m["vibes"]))
    scary = lambda m: "horror" in m["vibes"]
    return (kid(a) and scary(b)) or (scary(a) and kid(b))


def similar(movies: list[dict], count: int = COUNT) -> dict[str, list[str]]:
    """{movie id: [ids of the `count` most similar movies]}. Main-list movies only recommend main-list
    movies; "Secretly Christmas" ones can recommend either."""
    n = len(movies)
    if n < 2:
        return {m["id"]: [] for m in movies}
    by_kw: dict[str, list[int]] = defaultdict(list)
    by_dir: dict[str, list[int]] = defaultdict(list)
    by_fr: dict[str, list[int]] = defaultdict(list)
    for i, m in enumerate(movies):
        for k in set(m.get("keywords") or []):
            by_kw[k].append(i)
        if m.get("director"):
            by_dir[m["director"]].append(i)
        if f := franchise(m["title"]):
            by_fr[f].append(i)
    idf = {k: math.log(n / len(ix)) for k, ix in by_kw.items() if 1 < len(ix) <= COMMON_KEYWORD * n}
    vibes = [set(m["vibes"]) for m in movies]
    genres = [set(m.get("genres") or []) for m in movies]
    quality = [0.5 + ((m.get("score") or {}).get("picks") or UNSCORED) / 100 for m in movies]
    norm = [math.sqrt(sum(idf.get(k, 0) ** 2 for k in set(m.get("keywords") or []))) or 1 for m in movies]
    # Fallback pool for movies with no keyword overlap: the best-rated movies sharing a vibe.
    ranked = sorted(range(n), key=lambda i: quality[i], reverse=True)

    out = {}
    for i, m in enumerate(movies):
        match: dict[int, float] = defaultdict(float)
        for k in set(m.get("keywords") or []):
            if k in idf:
                for j in by_kw[k]:
                    match[j] += idf[k] ** 2
        for j in match:
            match[j] = W_KEYWORDS * match[j] / (norm[i] * norm[j])
        for j in by_dir.get(m.get("director") or "", []):
            match[j] += W_DIRECTOR
        for j in by_fr.get(franchise(m["title"]), []):
            match[j] += W_FRANCHISE
        if len(match) < count * 3:
            for j in ranked:
                if vibes[i] & vibes[j] or not vibes[i]:
                    match[j] += 0
                    if len(match) >= count * 3:
                        break
        scored = []
        for j, s in match.items():
            o = movies[j]
            if j == i or (o.get("secretly") and not m.get("secretly")) or _clash(m, o):
                continue
            s = (s + W_VIBE * len(vibes[i] & vibes[j]) + W_GENRE * len(genres[i] & genres[j])) * quality[j]
            scored.append((s, o.get("popularity") or 0, o["id"]))
        scored.sort(reverse=True)
        out[m["id"]] = [mid for _, _, mid in scored[:count]]
    return out
