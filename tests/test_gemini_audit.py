"""The Dec 6 2026 review of Gemini's homepage audit (docs/BUILD-NOTE-2026-12-06-gemini-audit.md)."""
from __future__ import annotations

import json
import re
import unittest
from datetime import date
from pathlib import Path

from npp import pipeline, site

ROOT = Path(__file__).resolve().parent.parent
MOVIES = {r["tmdb_id"]: r for r in json.loads((ROOT / "data" / "movies.json").read_text())}


def movie(i: int, d: str, poster: str | None = "/p.jpg", **kw) -> dict:
    return {"id": f"m{i}", "tmdb_id": i, "title": f"Movie {i}", "year": 2026, "poster": poster, "runtime": 90,
            "premiere": {"date": d, "how": "streaming", "where": "Netflix"}, "release_date": d, "lang": "en",
            "vibes": [], "providers": {}, "score": None, "popularity": 1.0, "featured": True, **kw}


class Decisions(unittest.TestCase):
    def test_excluded_movies_are_off_the_site(self):
        excluded = set(pipeline.load_curation()["exclude"])
        why = pipeline.load_curation()["exclude_why"]
        for tid in (1859724, 9089, 2609, 539181, 396940, 11326):
            with self.subTest(tid):
                self.assertIn(tid, excluded)
                self.assertIn(str(tid), why)   # every new exclusion says why
                if tid in MOVIES:
                    self.assertFalse(MOVIES[tid]["featured"])

    def test_moved_to_secretly_christmas(self):
        for tid in (453191, 32764):   # The Big Bad Fox and Other Tales, 71 Fragments
            self.assertTrue(MOVIES[tid]["secretly"])

    def test_kept_in_the_main_list(self):
        for tid in (716612,):   # Spencer: the whole story is Christmas Eve to Boxing Day
            self.assertFalse(MOVIES[tid]["secretly"])

    def test_facts(self):
        self.assertEqual(MOVIES[671]["title"], "Harry Potter and the Sorcerer's Stone")
        self.assertEqual(MOVIES[671]["id"], "harry-potter-and-the-philosophers-stone-2001")   # URL unchanged
        self.assertEqual((MOVIES[32764]["year"], MOVIES[32764]["id"]), (1994, "71-fragments-of-a-chronology-of-chance-1994"))
        self.assertIn("/movie/71-fragments-of-a-chronology-of-chance-1995/", (ROOT / "site" / "_redirects").read_text())
        self.assertEqual(MOVIES[23908]["certification"], "R")
        self.assertEqual(MOVIES[1015887]["premiere"]["where"], "Shudder")
        self.assertEqual(MOVIES[1786205]["premiere"]["where"], "UPtv")
        self.assertIn("lifetime", MOVIES[1761233]["vibes"])


class NewStrip(unittest.TestCase):
    def titles(self, html: str) -> list[str]:
        return re.findall(r"<h3>(.*?)</h3>", html)

    def test_watchable_now_leads_then_coming_soon(self):
        today = date(2026, 12, 6)
        out = [movie(i, f"2026-12-0{i}") for i in range(1, 6)]            # Dec 1-5: out now
        soon = [movie(10 + i, f"2026-12-{10 + i}") for i in range(1, 7)]   # Dec 11-16: coming
        got = self.titles(site.new_strip(out + soon, today, n=8))
        self.assertEqual(got[:4], ["Movie 5", "Movie 4", "Movie 3", "Movie 2"])   # newest released first
        self.assertEqual(got[4:], ["Movie 11", "Movie 12", "Movie 13", "Movie 14"])   # then soonest upcoming

    def test_real_posters_before_placeholders(self):
        today = date(2026, 12, 6)
        out = [movie(1, "2026-12-05", poster=None), movie(2, "2026-12-04")]
        got = self.titles(site.new_strip(out, today, n=8))
        self.assertEqual(got, ["Movie 2", "Movie 1"])


class RentOrBuy(unittest.TestCase):
    def test_blank_slot_says_rent_or_buy(self):
        m = movie(1, "2020-12-01", providers={"rent": [{"name": "Apple TV"}]})
        self.assertIn('class="on buy">Rent or buy<', site.card(m))
        self.assertEqual(json.loads(site.client_json([m]))[0].get("b"), 1)   # app.js cards say it too

    def test_streaming_wins_and_nothing_stays_blank(self):
        self.assertNotIn("Rent or buy", site.card(movie(1, "2020-12-01", providers={
            "flatrate": [{"name": "Netflix"}], "rent": [{"name": "Apple TV"}]})))
        self.assertNotIn('class="on', site.card(movie(1, "2020-12-01")))


if __name__ == "__main__":
    unittest.main()
