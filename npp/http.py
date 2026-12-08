"""Small HTTP client: JSON GETs with an on-disk cache, retries and polite rate limiting.

Standard library only, so the pipeline runs anywhere Python 3.11+ does (GitHub Actions,
Netlify, a laptop) with nothing to install.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

USER_AGENT = "NorthPolePicks/1.0 (+https://northpolepicks.com)"


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} for {url}: {body[:200]}")
        self.status = status


def _retry_after(header: str | None, default: float) -> float:
    """Seconds to wait from a Retry-After header: a number, or (rarely) an HTTP date we don't parse."""
    try:
        return min(60.0, max(0.0, float(header))) if header else default
    except ValueError:
        return default


@dataclass
class Http:
    cache_dir: Path | None = None
    ttl_seconds: float = 6 * 24 * 3600   # a little under a week, so weekly refreshes re-fetch
    min_interval: float = 0.0            # seconds between live requests (per client)
    retries: int = 3
    secret_params: tuple[str, ...] = ("apikey", "api_key")
    _last: float = field(default=0.0, init=False, repr=False)
    live_requests: int = field(default=0, init=False)

    def get_json(self, url: str, params: dict | None = None, headers: dict | None = None,
                 cache_if=lambda data: True, ttl_for=None) -> dict:
        """ttl_for(data) -> seconds: how long this cached answer stays good (default ttl_seconds), so an
        answer that is likely to change soon can be re-asked after a day or two instead of a month."""
        full = f"{url}?{urllib.parse.urlencode(params)}" if params else url
        cached = self._read_cache(full, ttl_for)
        if cached is not None:
            return cached
        data = self._fetch(full, headers or {})
        if cache_if(data):
            self._write_cache(full, data)
        return data

    # -- internals ---------------------------------------------------------------------------
    def _cache_key(self, url: str) -> str:
        # API keys never reach the cache key (or the cache on disk), so the cache is safe to share.
        parts = urllib.parse.urlsplit(url)
        q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k not in self.secret_params]
        clean = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(sorted(q))))
        return hashlib.sha256(clean.encode()).hexdigest()

    def _read_cache(self, url: str, ttl_for=None) -> dict | None:
        if not self.cache_dir:
            return None
        p = self.cache_dir / f"{self._cache_key(url)}.json"
        if not p.exists():
            return None
        age = time.time() - p.stat().st_mtime
        if age >= self.ttl_seconds:
            return None
        data = json.loads(p.read_text())
        if ttl_for is not None and age >= ttl_for(data):
            return None
        return data

    def _write_cache(self, url: str, data: dict) -> None:
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            (self.cache_dir / f"{self._cache_key(url)}.json").write_text(json.dumps(data))

    def _fetch(self, url: str, headers: dict) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", **headers})
        for attempt in range(self.retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    self.live_requests += 1
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                retryable = e.code == 429 or e.code >= 500
                if not retryable or attempt == self.retries:
                    raise HttpError(e.code, url.split("?")[0], e.read().decode(errors="replace")) from None
                time.sleep(_retry_after(e.headers.get("Retry-After"), 2 ** attempt))
            # URLError covers failures while connecting; a timeout or dropped connection while reading the
            # body raises TimeoutError / ConnectionError instead, which skipped every retry until Dec 7.
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == self.retries:
                    raise
                time.sleep(2 ** attempt)
        raise AssertionError("unreachable")
