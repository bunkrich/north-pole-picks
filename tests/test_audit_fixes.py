"""The Dec 6 2026 catalog audit: 31 verified errors, fixed in data/curation.json ("vibes", "facts", "feature").

The first 27 shipped in PR #35 (A Midnight Clear's R in PR #39); the last three ratings in the follow-up.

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
        want = {734265: "TV-MA", 615665: "TV-MA",   # Love Hard, Holidate (Netflix US)
                611207: "TV-14", 810873: "TV-PG",   # The Knight Before Christmas, Single All the Way (Netflix US)
                23908: "R", 844: "R"}               # A Midnight Clear, 2046
        for tid, cert in want.items():
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual(MOVIES[tid]["certification"], cert)
        for tid in (734265, 615665, 23908, 844):    # TV-MA and R → the grown-ups shelf
            self.assertIn("grown-ups", MOVIES[tid]["vibes"])
        for tid in (611207, 810873):                # TV-14 / TV-PG don't make a movie grown-ups only
            self.assertNotIn("grown-ups", MOVIES[tid]["vibes"])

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


class GeminiRound2(unittest.TestCase):
    """Dec 6 evening Gemini QA, checked against sources before fixing (see PR #43)."""

    def test_female_trouble_year_rating_and_old_url(self):
        m = MOVIES[14267]
        self.assertEqual((m["year"], m["id"], m["certification"]), (1974, "female-trouble-1974", "NC-17"))
        self.assertIn("grown-ups", m["vibes"])
        self.assertTrue(m["secretly"])   # Brent (Dec 7): "do what you think" → Secretly Christmas, only the opening is at Christmas
        self.assertIn("/movie/female-trouble-1976/  /movie/female-trouble-1974/  301",
                      (ROOT / "site" / "_redirects").read_text())

    def test_fraggle_rock_premiere_date(self):
        self.assertEqual(MOVIES[1801852]["premiere"]["date"], "2026-12-04")   # Apple TV, Fri Dec 4

    def test_unverifiable_listing_stays_off_the_site(self):
        # A GRCmas Carol is excluded in curation.json, so a fresh refresh drops it from movies.json entirely.
        # Check the rule itself, and that it's never featured if an older movies.json still has it
        # (until Dec 7 this test needed the row to exist, which failed every refresh after the exclude).
        self.assertIn(1761463, pipeline.load_curation()["exclude"])
        self.assertFalse(MOVIES.get(1761463, {}).get("featured", False))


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




class NetworkResearchBatch1(unittest.TestCase):
    """Dec 7 2026: original networks for TV romances that had none, from published premiere schedules."""

    def test_networks_reach_the_shelves(self):
        for tid in (551701, 554282, 555183, 626310, 630913, 630922, 630898, 631417, 1383642, 1383656):
            self.assertIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (554294, 627468, 627469, 627485):
            self.assertIn("lifetime", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        self.assertEqual(MOVIES[890757]["premiere"]["where"], "CBS")   # A Christmas Proposal: not a Hallmark movie
        self.assertNotIn("hallmark", MOVIES[890757]["vibes"])


class NetworkResearchBatch2(unittest.TestCase):
    """Dec 7 2026, batch 2: 2022-2026 TV romances, from TVLine, AOL and TV Insider premiere schedules."""

    def test_networks_reach_the_shelves(self):
        for tid in (1772765, 1773322, 1773330, 1773334, 1773357, 1773363, 1773374, 1773380, 1545997, 1547921, 1547929):
            self.assertIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (1776532, 1142767, 1087092):
            self.assertIn("gaf", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        self.assertIn("lifetime", MOVIES[1567245]["vibes"])
        self.assertEqual(MOVIES[1178605]["release"], "streaming")   # Roku Channel original
        self.assertEqual(MOVIES[971511]["premiere"]["where"], "CBS")


if __name__ == "__main__":
    unittest.main()
