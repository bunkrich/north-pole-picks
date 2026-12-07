"""API clients for the two data sources.

TMDB  — the catalog: which movies are Christmas movies, plus details, posters and
        where-to-watch (US streaming data from JustWatch, served through TMDB).
OMDb  — ratings TMDB doesn't carry: IMDb (with vote counts), Rotten Tomatoes critics
        and Metacritic, looked up by IMDb id.
"""
from __future__ import annotations

from collections.abc import Iterator

from .http import Http, HttpError

import re

TMDB_API = "https://api.themoviedb.org/3"
OMDB_API = "https://www.omdbapi.com/"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"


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

    def find_imdb(self, imdb_id: str) -> list[dict]:
        """TMDB movies for an IMDb id (for list titles TMDB search hides, e.g. adult-flagged cult films)."""
        return self.get(f"/find/{imdb_id}", external_source="imdb_id").get("movie_results", [])

    def details(self, tmdb_id: int) -> dict:
        return self.get(f"/movie/{tmdb_id}", language="en-US",
                        append_to_response="external_ids,keywords,release_dates,watch/providers,videos")


class OMDb:
    def __init__(self, api_key: str, http: Http):
        self.api_key = api_key
        self.http = http
        self.stopped: str | None = None   # why OMDb was switched off mid-run, for the log

    def _stop(self, reason: str) -> None:
        self.api_key, self.stopped = "", reason

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def by_imdb_id(self, imdb_id: str) -> dict | None:
        if not (self.enabled and imdb_id):
            return None
        try:
            res = self.http.get_json(OMDB_API, {"i": imdb_id, "apikey": self.api_key},
                                     cache_if=lambda d: "limit" not in d.get("Error", "").lower())
        except HttpError as e:
            if e.status == 401:   # bad/unactivated key or daily limit: finish the run without OMDb
                self._stop(str(e))
                return None
            raise
        if res.get("Response") == "False" and "limit" in res.get("Error", "").lower():
            self._stop(res["Error"])
            return None
        return res if res.get("Response") == "True" else None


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

    def broadcasters(self, imdb_ids: list[str]) -> dict[str, list[str]]:
        """Which network first aired each movie. Never raises, like critics().

        Each batch gets one retry: Wikidata's public endpoint times out now and then, and a single slow batch
        used to cost every movie its network for the run."""
        ids = sorted({i for i in imdb_ids if i})
        out: dict[str, list[str]] = {}
        for n in range(0, len(ids), self.BATCH):
            params = {"query": self.broadcaster_query(ids[n:n + self.BATCH]), "format": "json"}
            for attempt in (1, 2):
                try:
                    res = self.http.get_json(WIKIDATA_SPARQL, params, {"Accept": "application/sparql-results+json"})
                    break
                except Exception as e:  # network, HTTP or JSON error
                    if attempt == 2:
                        self.broadcaster_failed = f"{type(e).__name__}: {str(e)[:120]}"
                        return out   # keep what we have; the pipeline keeps saved networks for the rest
            out.update(self.parse_broadcasters(res))
        return out

    def critics(self, imdb_ids: list[str]) -> dict[str, dict]:
        """Never raises: a Wikidata outage just means no extra critics scores this run."""
        ids = sorted({i for i in imdb_ids if i})
        out: dict[str, dict] = {}
        for n in range(0, len(ids), self.BATCH):
            try:
                res = self.http.get_json(WIKIDATA_SPARQL, {"query": self.query(ids[n:n + self.BATCH]), "format": "json"},
                                         {"Accept": "application/sparql-results+json"})
            except Exception as e:  # network, HTTP or JSON error: keep what we have
                self.failed = f"{type(e).__name__}: {str(e)[:120]}"
                break
            out.update(self.parse(res))
        return out
