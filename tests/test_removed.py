"""The hidden /removed/ page and the rule that every removal says why (Brent, Dec 7 2026)."""
import json
import unittest
from pathlib import Path

from npp import site

ROOT = Path(__file__).resolve().parent.parent
CUR = json.loads((ROOT / "data" / "curation.json").read_text())


class Removed(unittest.TestCase):
    def test_every_exclude_has_a_reason(self):
        why = CUR["exclude_why"]
        for tid in CUR["exclude"]:
            with self.subTest(tid=tid):
                self.assertTrue(why.get(str(tid), "").strip(), f"exclude {tid} needs an exclude_why entry")

    def test_page_lists_every_removal_and_stays_hidden(self):
        html = site.removed_page()
        self.assertIn('<meta name="robots" content="noindex">', html)
        for tid in CUR["exclude"]:
            self.assertIn(f"themoviedb.org/movie/{tid}", html)
        self.assertIn("Santa Claus: Serial Rapist", html)

    def test_removed_movies_are_not_published(self):
        movies = {m["tmdb_id"]: m for m in json.loads((ROOT / "data" / "movies.json").read_text())}
        for tid in CUR["exclude"]:
            if tid in movies:   # dropped from the dataset on the next refresh; until then, unpublished
                self.assertFalse(movies[tid]["featured"], movies[tid]["title"])


if __name__ == "__main__":
    unittest.main()
