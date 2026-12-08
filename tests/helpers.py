import json
from pathlib import Path
from unittest.mock import patch

from npp import catalog

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> dict:
    return json.loads((FIX / name).read_text())


def imdb_on():
    """Turn IMDb ratings on for a test, as if IMDb had granted permission (see catalog.IMDB_LICENSED)."""
    return patch.dict(catalog.LICENSED_RATINGS, catalog.IMDB_LICENSED)
