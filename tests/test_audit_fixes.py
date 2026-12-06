"""The Dec 6 2026 catalog audit: 27 verified errors, fixed in data/curation.json ("vibes", "facts", "feature").

Each case checks the committed dataset, so a refresh or re-score that loses a fix fails CI.
Negative controls make sure the fixes stayed narrow (first films aren't sequels, a TNT film isn't Hallmark).
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from npp import pipeline

ROOT = Path(__file__).resolve().parent.parent
MOVIES = {r["tmdb_id"]: r for r in json.loads((ROOT / "data" / "movies.json").read_text())}

# tmdb_id: (title, tags that must be present)
TAGS = {
    1537081: ("Christmas Above the Clouds", {"carol"}),
    1290287: ("Hot Frosty", {"magic"}),
    734265: ("Love Hard", {"grown-ups"}),
    615665: ("Holidate", {"grown-ups"}),
    9647: ("Scrooged", {"carol"}),
    364: ("Batman Returns", {"sequel"}),
    2064: ("While You Were Sleeping", {"fake-dating"}),
    5255: ("The Polar Express", {"musical"}),
    13187: ("A Charlie Brown Christmas", {"faith"}),
    79113: ("A Princess for Christmas", {"hallmark"}),
    364067: ("A Very Murray Christmas", {"netflix-original"}),
    431530: ("A Bad Moms Christmas", {"sequel"}),
    146304: ("The Best Man Holiday", {"sequel"}),
    57854: ("The Christmas Blessing", {"sequel"}),
    51505: ("The Christmas Hope", {"sequel"}),
    96114: ("Twice Upon a Christmas", {"sequel"}),
    25758: ("Christmas Is Here Again", {"musical"}),
    240906: ("Let It Snow (2013)", {"hallmark"}),
    348634: ("A Christmas Detour", {"hallmark"}),
    874166: ("Christmas at Castle Hart", {"hallmark"}),
    299579: ("Northpole", {"hallmark"}),
    339543: ("Northpole: Open for Christmas", {"hallmark"}),
    483548: ("Christmas in Angel Falls", {"hallmark"}),
    1537084: ("Three Wisest Men", {"sequel"}),
}


class AuditFixes(unittest.TestCase):
    def test_tags(self):
        for tid, (title, want) in TAGS.items():
            with self.subTest(title):
                self.assertLessEqual(want, set(MOVIES[tid]["vibes"]))

    def test_ratings(self):
        for tid in (734265, 615665):   # Love Hard, Holidate: Netflix US TV-MA
            self.assertEqual(MOVIES[tid]["certification"], "TV-MA")

    def test_release(self):
        self.assertEqual(MOVIES[364067]["release"], "streaming")      # A Very Murray Christmas
        for tid in (15167, 13378):                                     # direct-to-video
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual(MOVIES[tid]["release"], "video")
                self.assertNotIn("theatrical", MOVIES[tid]["vibes"])

    def test_frosty_returns_year_and_url(self):
        m = MOVIES[28042]
        self.assertEqual((m["year"], m["id"]), (1992, "frosty-returns-1992"))
        redirects = (ROOT / "site" / "_redirects").read_text()
        self.assertIn("/movie/frosty-returns-1993/  /movie/frosty-returns-1992/  301", redirects)

    def test_three_wisest_men_published(self):
        self.assertTrue(MOVIES[1537084]["featured"])

    def test_negative_controls(self):
        by_title = {(r["title"], r["year"]): r for r in MOVIES.values()}
        for key in (("Batman", 1989), ("The Best Man", 1999), ("Bad Moms", 2016)):
            if key in by_title:   # first films stay first films
                self.assertNotIn("sequel", by_title[key]["vibes"], key)
        carol_1999 = by_title.get(("A Christmas Carol", 1999))   # TNT, not Hallmark
        if carol_1999:
            self.assertNotIn("hallmark", carol_1999["vibes"])
        self.assertIn("theatrical", MOVIES[5255]["vibes"])   # The Polar Express really opened in theaters


class Facts(unittest.TestCase):
    def test_every_fact_has_a_source_and_known_fields(self):
        facts = pipeline.load_curation().get("facts", {})
        for tid, fact in facts.items():
            if tid.startswith("_"):
                continue
            with self.subTest(tid):
                self.assertTrue(fact.get("source"))
                self.assertLessEqual(set(fact) - {"source", "why"}, pipeline.FACT_FIELDS)

    def test_apply_facts_moves_url_and_rejects_unsourced(self):
        r = {"tmdb_id": 1, "title": "Frosty Returns", "year": 1993, "id": "frosty-returns-1993"}
        pipeline.apply_facts(r, {"year": 1992, "source": "x"})
        self.assertEqual(r["id"], "frosty-returns-1992")
        with self.assertRaises(ValueError):
            pipeline.apply_facts(dict(r), {"certification": "R"})
        with self.assertRaises(ValueError):
            pipeline.apply_facts(dict(r), {"rating": "R", "source": "x"})


if __name__ == "__main__":
    unittest.main()
