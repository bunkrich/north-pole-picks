"""API clients for the two data sources.

TMDB  — the catalog: which movies are Christmas movies, plus details, posters and
        where-to-watch (US streaming data from JustWatch, served through TMDB).
OMDb  — ratings TMDB doesn't carry: IMDb (with vote counts), Rotten Tomatoes critics
        and Metacritic, looked up by IMDb id.
"""
from __future__ import annotations

from collections.abc import Iterator

from .http import Http, HttpError

TMDB_API = "https://api.themoviedb.org/3"
OMDB_API = "https://www.omdbapi.com/"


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
