"""Thanksgiving and Hanukkah sections (Brent, Dec 9 2026): npp/holidays.py and their pages."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from npp import catalog, holidays, pipeline, site
from tests.helpers import fixture

PLANES = {"id": 2609, "title": "Planes, Trains and Automobiles", "original_title": "Planes, Trains and Automobiles",
          "release_date": "1987-11-25", "runtime": 93, "vote_average": 7.3, "vote_count": 2500,
          "overview": "An uptight ad exec has two days to get home for Thanksgiving dinner with his family."}


def details(d: dict) -> dict:
    return fixture("tmdb_elf.json") | {"keywords": {"keywords": []}} | d


class FakeTMDB:
    def __init__(self, tagged: dict[str, list[int]]):
        self.tagged = tagged

    def keyword_ids(self, names):
        return {n: i for i, n in enumerate(names) if n in self.tagged}

    def discover(self, ids):
        names = list(self.tagged)
        return [{"id": t} for name in names for t in self.tagged[name]]


class Fetch(unittest.TestCase):
    def test_keywords_mention_rule_hand_picks_and_excludes(self):
        catalog_by_id = {
            2609: details(PLANES),
            9089: details({"id": 9089, "title": "Home for the Holidays", "release_date": "1995-11-03", "runtime": 103,
                           "overview": "After losing her job, a single mother goes home to her family."}),
            5: details({"id": 5, "title": "Turkey Shoot", "release_date": "1982-01-01", "runtime": 90,
                        "overview": "A dystopian prison camp."}),          # keyword noise: never says Thanksgiving
            6: details({"id": 6, "title": "Thanksgiving Short", "release_date": "2010-01-01", "runtime": 8,
                        "overview": "A Thanksgiving cartoon."}),           # too short
            7: details({"id": 7, "title": "Friendsgiving", "release_date": "2020-01-01", "runtime": 95,
                        "overview": "Friends hold Friendsgiving."}),        # excluded by hand
        }
        cur = {"min_runtime": 20, "thanksgiving": {"_about": "x", "9089": "Home for the Holidays (1995)"},
               "holiday_exclude": {"thanksgiving": [7]}}
        tmdb = FakeTMDB({"thanksgiving": [2609, 5, 6, 7]})
        data, stats = holidays.fetch(tmdb, cur, [], catalog_by_id.get, 20, 2026, log=lambda *_: None)
        self.assertEqual([r["tmdb_id"] for r in data["thanksgiving"]], [2609, 9089])   # 9089: hand-picked
        self.assertEqual(data["hanukkah"], [])
        self.assertEqual(stats["thanksgiving_movies"], 2)
        planes = data["thanksgiving"][0]
        self.assertEqual((planes["id"], planes["featured"], planes["secretly"]), ("planes-trains-and-automobiles-1987", True, False))
        self.assertIsNotNone(planes["score"]["picks"])


class Section(unittest.TestCase):
    def test_christmas_movies_about_the_holiday_join_once(self):
        xmas = [{"tmdb_id": 1, "id": "a", "title": "Miracle", "overview": "A Thanksgiving parade Santa.", "vibes": []},
                {"tmdb_id": 2, "id": "b", "title": "Elf", "overview": "Buddy.", "vibes": []},
                {"tmdb_id": 3, "id": "c", "title": "Eight Crazy Nights", "overview": "Davey.", "vibes": ["hanukkah"]}]
        stored = [{"tmdb_id": 1, "id": "a", "featured": True}, {"tmdb_id": 9, "id": "z", "featured": True},
                  {"tmdb_id": 10, "id": "y", "featured": False}]
        t = holidays.section("thanksgiving", stored, xmas, {})
        self.assertEqual([(m["tmdb_id"], bool(m.get("holiday_only"))) for m in t], [(1, False), (9, True)])
        self.assertEqual([m["tmdb_id"] for m in holidays.section("hanukkah", [], xmas, {})], [3])


class Pages(unittest.TestCase):
    def test_holiday_page_catalog_and_movie_page(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        planes = catalog.build_record(details(PLANES))
        holidays.finalise([planes], {}, {"tmdb": 62.0})
        with tempfile.TemporaryDirectory() as d:
            store = Path(d) / "holidays.json"
            holidays.save({"thanksgiving": [planes]}, store)
            out = Path(d) / "dist"
            with patch.object(holidays, "PATH", store):
                site.build([elf], out, updated="Dec 9, 2026")
            page = (out / "thanksgiving" / "index.html").read_text()
            self.assertIn("Thanksgiving movies", page)
            self.assertIn('data-src="/thanksgiving/movies.json"', page)
            self.assertIn("/movie/planes-trains-and-automobiles-1987/", page)
            self.assertNotIn("/movie/elf-2003/", page)               # Christmas-only movies stay off it
            self.assertEqual([r["id"] for r in json.loads((out / "thanksgiving" / "movies.json").read_text())],
                             ["planes-trains-and-automobiles-1987"])
            mp = (out / "movie" / "planes-trains-and-automobiles-1987" / "index.html").read_text()
            self.assertIn("of 1 · <a href=\"/thanksgiving/\">Thanksgiving movies</a>", mp)
            self.assertNotIn("planes-trains", (out / "movies.json").read_text())   # not in the Christmas catalog
            self.assertIn("/thanksgiving/", (out / "sitemap.xml").read_text())
            self.assertIn('href="/thanksgiving/"', (out / "index.html").read_text())   # linked from the home page


if __name__ == "__main__":
    unittest.main()
