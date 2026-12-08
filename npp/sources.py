"""Data sources. Each one is used only on terms that allow it (see README, "Data and licenses").

TMDB      — the catalog: which movies are Christmas movies, plus details, directors, posters and
            where-to-watch (US streaming data from JustWatch, served through TMDB).
IMDb      — IMDb rating + vote count, only from IMDb's own downloadable dataset (title.ratings.tsv.gz),
            never from a third-party API or the IMDb website.
Wikidata  — Rotten Tomatoes Tomatometer and Metascore (CC0 review-score statements), plus original broadcaster.
"""
from __future__ import annotations

import gzip
import re
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

from .http import USER_AGENT, Http

TMDB_API = "https://api.themoviedb.org/3"
IMDB_RATINGS_URL = "https://datasets.imdbws.com/title.ratings.tsv.gz"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
# Trailer languages to ask TMDB for: English, no language, then the catalog's most common original languages
VIDEO_LANGUAGES = "en,null,fr,de,es,it,sv,no,ja,fi,nl,pl,ru,da,pt,ko,cs,tl,el,uk,zh,hi"


class TMDB:
    def __init__(self, token: str, http: Http):
        if not token:
            raise SystemExit("TMDB_TOKEN is not set (use the API Read Access Token from themoviedb.org/settings/api)")
        self.http = http
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str, **params) -> dict:
        return self.http.get_json(f"{TMDB_API}{path}", params or None, self.headers)

    def keyword_ids(self, terms: list[str]) -> dict[str, int]:
        """Resolve keyword names to TMDB ids at run time (exact, case-insensitive matches only)."""
        found: dict[str, int] = {}
        for term in terms:
            for k in self.get("/search/keyword", query=term).get("results", []):
                if k["name"].casefold() == term.casefold():
                    found[term] = k["id"]
                    break
        return found

    def discover(self, keyword_ids: list[int], max_pages: int = 500) -> Iterator[dict]:
        """Every movie tagged with any of the keywords, most popular first."""
        page, total = 1, 1
        while page <= min(total, max_pages):
            res = self.get("/discover/movie", with_keywords="|".join(map(str, keyword_ids)),
                           sort_by="popularity.desc", include_adult="false", language="en-US", page=page)
            total = res.get("total_pages", 1)
            yield from res.get("results", [])
            page += 1

    def search(self, title: str, year: int | None = None) -> list[dict]:
        """TMDB's movie search results for a title, kept to that year ±1 (release years differ by
        country). Used for best-of list titles TMDB's Christmas keywords never surfaced; the caller
        checks the title really matches (a search for "The Dead" also returns Evil Dead II)."""
        res = self.get("/search/movie", query=title, include_adult="false", language="en-US").get("results", [])
        if year:
            res = [m for m in res if (m.get("release_date") or "")[:4].isdigit()
                   and abs(int(m["release_date"][:4]) - year) <= 1]
        return res

    def search_year(self, query: str, year: int, max_pages: int = 25) -> Iterator[dict]:
        """Every TMDB title match for `query` among movies first released in `year`. Brand-new TV movies
        often have no TMDB keywords yet, so discover() can't see them; their titles usually say Christmas."""
        page, total = 1, 1
        while page <= min(total, max_pages):
            res = self.get("/search/movie", query=query, primary_release_year=year,
                           include_adult="false", language="en-US", page=page)
            total = res.get("total_pages", 1)
            yield from res.get("results", [])
            page += 1

    def find_imdb(self, imdb_id: str) -> list[dict]:
        """TMDB movies for an IMDb id (for list titles TMDB search hides, e.g. adult-flagged cult films)."""
        return self.get(f"/find/{imdb_id}", external_source="imdb_id").get("movie_results", [])

    def details(self, tmdb_id: int) -> dict:
        # include_video_language: TMDB otherwise returns only English videos for language=en-US, so a
        # French or Japanese film's only trailer was invisible (Dec 7 2026: 691 recent movies had none)
        return self.get(f"/movie/{tmdb_id}", language="en-US", include_video_language=VIDEO_LANGUAGES,
                        append_to_response="external_ids,keywords,release_dates,watch/providers,videos,credits")


class IMDbRatings:
    """IMDb rating and vote count from IMDb's official non-commercial dataset, title.ratings.tsv.gz
    (columns: tconst, averageRating, numVotes; IMDb refreshes it daily). The file is downloaded once
    per run (cached for 20 hours) and only the rows for our movies are kept."""
    VIA = "imdb-dataset"

    def __init__(self, cache_dir: Path, url: str = IMDB_RATINGS_URL, ttl_seconds: float = 20 * 3600):
        self.path, self.url, self.ttl = cache_dir / "title.ratings.tsv.gz", url, ttl_seconds
        self.failed: str | None = None
        self.downloaded = False

    def _download(self) -> None:
        if self.path.exists() and time.time() - self.path.stat().st_mtime < self.ttl:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".part")
        req = urllib.request.Request(self.url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.replace(self.path)
        self.downloaded = True

    @classmethod
    def parse(cls, lines, wanted: set[str]) -> dict[str, dict]:
        """TSV lines → {imdb_id: {"value": 7.8, "votes": 223594, "via": "imdb-dataset"}} for the wanted ids."""
        out: dict[str, dict] = {}
        for line in lines:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 3 or parts[0] not in wanted:
                continue
            try:
                value, votes = float(parts[1]), int(parts[2])
            except ValueError:
                continue
            if 0 < value <= 10 and votes >= 0:
                out[parts[0]] = {"value": value, "votes": votes, "via": cls.VIA}
        return out

    def ratings(self, imdb_ids: list[str]) -> dict[str, dict]:
        """Never raises: if the download fails, the run keeps the IMDb values it saved last time."""
        wanted = {i for i in imdb_ids if i and re.fullmatch(r"tt\d+", i)}
        try:
            self._download()
            with gzip.open(self.path, "rt", encoding="utf-8") as f:
                next(f, None)   # header row
                return self.parse(f, wanted)
        except Exception as e:  # network, HTTP or a damaged file: keep saved values
            self.failed = f"{type(e).__name__}: {str(e)[:120]}"
            return {}


class Wikidata:
    """Rotten Tomatoes Tomatometer + Metascore from Wikidata's review-score statements (P444), and each movie's
    original broadcaster (P449), which tells a Hallmark Channel premiere from a TNT one when TMDB doesn't say."""
    ROTTEN_TOMATOES, METACRITIC, TOMATOMETER = "Q105584", "Q150248", "Q108403393"
    BATCH = 100

    def __init__(self, http: Http):
        self.http = http
        self.failed: str | None = None              # critics query
        self.broadcaster_failed: str | None = None  # broadcaster query, tracked apart so one timeout can't skip both

    def query(self, imdb_ids: list[str]) -> str:
        values = " ".join(f'"{i}"' for i in imdb_ids if re.fullmatch(r"tt\d+", i or ""))
        return f"""SELECT ?imdb ?by ?score ?method ?date WHERE {{
  VALUES ?imdb {{ {values} }}
  ?item wdt:P345 ?imdb ; p:P444 ?st .
  ?st ps:P444 ?score ; pq:P447 ?by .
  FILTER(?by IN (wd:{self.ROTTEN_TOMATOES}, wd:{self.METACRITIC}))
  OPTIONAL {{ ?st pq:P459 ?method }}
  OPTIONAL {{ ?st pq:P585 ?date }}
}}"""

    @classmethod
    def parse(cls, res: dict) -> dict[str, dict]:
        """SPARQL JSON → {imdb_id: {"rt": 94, "metacritic": 65}}, newest statement wins."""
        best: dict[tuple[str, str], tuple[str, int]] = {}
        for b in res.get("results", {}).get("bindings", []):
            imdb, by = b["imdb"]["value"], b["by"]["value"].rsplit("/", 1)[-1]
            raw, method = b["score"]["value"].strip(), b.get("method", {}).get("value", "").rsplit("/", 1)[-1]
            date = b.get("date", {}).get("value", "")
            if by == cls.ROTTEN_TOMATOES and (m := re.fullmatch(r"(\d{1,3})\s*%", raw)) and method in ("", cls.TOMATOMETER):
                key, val = (imdb, "rt"), int(m.group(1))
            elif by == cls.METACRITIC and (m := re.fullmatch(r"(\d{1,3})\s*/\s*100", raw)):
                key, val = (imdb, "metacritic"), int(m.group(1))
            else:
                continue
            if 0 <= val <= 100 and (key not in best or date > best[key][0]):
                best[key] = (date, val)
        out: dict[str, dict] = {}
        for (imdb, src), (_, val) in best.items():
            out.setdefault(imdb, {})[src] = val
        return out

    def broadcaster_query(self, imdb_ids: list[str]) -> str:
        values = " ".join(f'"{i}"' for i in imdb_ids if re.fullmatch(r"tt\d+", i or ""))
        return f"""SELECT ?imdb ?label WHERE {{
  VALUES ?imdb {{ {values} }}
  ?item wdt:P345 ?imdb ; wdt:P449 ?net .
  ?net rdfs:label ?label . FILTER(lang(?label) = "en")
}}"""

    @staticmethod
    def parse_broadcasters(res: dict) -> dict[str, list[str]]:
        """SPARQL JSON → {imdb_id: ["Hallmark Channel"]}: Wikidata's original broadcaster (P449)."""
        out: dict[str, list[str]] = {}
        for b in res.get("results", {}).get("bindings", []):
            imdb, label = b["imdb"]["value"], b["label"]["value"].strip()
            if label and label not in out.setdefault(imdb, []):
                out[imdb].append(label)
        return {k: sorted(v) for k, v in out.items()}

    def _batches(self, imdb_ids: list[str], build, parse) -> tuple[dict, str | None]:
        """Run a SPARQL query per batch of 100 ids. Each batch gets one retry (Wikidata's public endpoint times
        out now and then); a batch that fails twice is skipped and the rest still run. Never raises."""
        ids = sorted({i for i in imdb_ids if i})
        out: dict = {}
        failed: str | None = None
        for n in range(0, len(ids), self.BATCH):
            params = {"query": build(ids[n:n + self.BATCH]), "format": "json"}
            for attempt in (1, 2):
                try:
                    res = self.http.get_json(WIKIDATA_SPARQL, params, {"Accept": "application/sparql-results+json"})
                except Exception as e:  # network, HTTP or JSON error
                    if attempt == 2:
                        failed = f"{type(e).__name__}: {str(e)[:120]}"
                    continue
                out.update(parse(res))
                break
        return out, failed

    def broadcasters(self, imdb_ids: list[str]) -> dict[str, list[str]]:
        """Which network first aired each movie. Never raises; the pipeline keeps saved networks for any gaps."""
        out, self.broadcaster_failed = self._batches(imdb_ids, self.broadcaster_query, self.parse_broadcasters)
        return out

    def critics(self, imdb_ids: list[str]) -> dict[str, dict]:
        """Never raises: a Wikidata outage just means fewer extra critics scores this run (saved ones are kept)."""
        out, self.failed = self._batches(imdb_ids, self.query, self.parse)
        return out
