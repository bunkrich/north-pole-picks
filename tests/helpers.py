import functools
import json
import os
from pathlib import Path
from unittest.mock import patch

from npp import catalog

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> dict:
    return json.loads((FIX / name).read_text())


def imdb_on():
    """Turn IMDb ratings on for a test, as if IMDb had granted permission (see catalog.IMDB_LICENSED)."""
    return patch.dict(catalog.LICENSED_RATINGS, catalog.IMDB_LICENSED)


# Refresh safety net (Brent, Dec 9 2026). Some tests check one movie's live TMDB-derived values ("Crown for
# Christmas is Hallmark"). In PR CI they fail hard, as always. During the Refresh data workflow, which sets
# NPP_DATA_DRIFT_LOG, a failing check is written to that file and skipped instead, so one TMDB edit (often a
# correction) can't freeze the whole catalog: the workflow copies the drift into the run log and Discord #alerts,
# and the next PR's CI still fails until someone pins the fact in curation.json or updates the test.
DRIFT_LOG_ENV = "NPP_DATA_DRIFT_LOG"


def data_expectation(test):
    @functools.wraps(test)
    def wrapper(self, *args, **kwargs):
        try:
            return test(self, *args, **kwargs)
        except AssertionError as e:
            path = os.environ.get(DRIFT_LOG_ENV)
            if not path:
                raise
            first = (str(e).splitlines() or ["(no message)"])[0][:300]
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{type(self).__name__}.{test.__name__}: {first}\n")
            self.skipTest(f"data drift logged: {first}")
    return wrapper


def drift_tolerant(cls):
    """Class decorator: every test_* method becomes a data_expectation."""
    for name, fn in list(vars(cls).items()):
        if name.startswith("test_") and callable(fn):
            setattr(cls, name, data_expectation(fn))
    return cls

