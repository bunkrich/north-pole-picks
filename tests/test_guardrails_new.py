"""Guardrails for the New for 2026 data (Gemini round 2 QA, Dec 6, 2026)."""
import re
import unittest
from datetime import date
from unittest import mock

from npp import pipeline, seasons, site


def movie(i, d, **kw):
    base = {"id": f"m{i}", "tmdb_id": i, "title": f"Movie {i}", "year": 2026, "poster": "/p.jpg", "runtime": 90,
            "premiere": {"date": d, "how": "streaming", "where": "Netflix"}, "release_date": d, "lang": "en",
            "imdb_id": f"tt{i:07d}", "broadcaster": [], "vibes": [], "providers": {}, "score": None,
            "popularity": 1.0, "featured": True}
    base.update(kw)
    return base


class ComingSoonGate(unittest.TestCase):
    def test_home_strip_skips_upcoming_titles_with_no_imdb_id_and_no_network(self):
        today = date(2026, 12, 6)
        ghost = movie(1, "2026-12-10", imdb_id=None, premiere={"date": "2026-12-10", "how": "tv", "where": None})
        real = movie(2, "2026-12-11")
        got = re.findall(r"<h3>(.*?)</h3>", site.new_strip([ghost, real], today))
        self.assertEqual(got, ["Movie 2"])

    def test_a_named_network_or_imdb_id_is_enough(self):
        self.assertTrue(seasons.placed(movie(1, "2026-12-10", premiere={"date": "2026-12-10", "how": "tv", "where": None})))
        self.assertTrue(seasons.placed(movie(1, "2026-12-10", imdb_id=None)))
        self.assertTrue(seasons.placed(movie(1, "2026-12-10", imdb_id=None, broadcaster=["Hallmark Channel"],
                                             premiere={"date": "2026-12-10", "how": "tv", "where": None})))


class RunLogWarnings(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(pipeline, "season_now", return_value=2026)
        p.start()
        self.addCleanup(p.stop)

    def test_blank_slot_jump_over_ten_percent_warns(self):
        old = [movie(i, "2020-12-01", providers={"flatrate": [{"name": "Netflix"}]}) for i in range(20)]
        old[0]["providers"] = old[1]["providers"] = {}
        new = [dict(r) for r in old]
        for r in new[2:5]:
            r["providers"] = {}
        e = pipeline.run_entry(old, new, {})
        self.assertEqual(e["blank_where"], 5)
        self.assertTrue(any("jumped from 2 to 5" in w for w in e["warnings"]))

    def test_small_change_stays_quiet(self):
        old = [movie(i, "2020-12-01") for i in range(20)]   # all blank
        new = [dict(r) for r in old] + [movie(99, "2020-12-01")]
        e = pipeline.run_entry(old, new, {})
        self.assertNotIn("warnings", e)

    def test_newly_added_blank_movies_do_not_trip_the_jump_warning(self):
        old = [movie(i, "2020-12-01", providers={"flatrate": [{"name": "Netflix"}]}) for i in range(20)]
        old[0]["providers"] = old[1]["providers"] = {}
        new = [dict(r) for r in old] + [movie(100 + i, "2020-12-01") for i in range(10)]   # 10 new, all blank
        e = pipeline.run_entry(old, new, {})
        self.assertEqual(e["blank_where"], 12)
        self.assertEqual(e["blank_where_added"], 10)
        self.assertNotIn("warnings", e)

    def test_unplaced_streaming_premiere_is_named(self):
        r = movie(1, "2026-12-01", premiere={"date": "2026-12-01", "how": "streaming", "where": None})
        e = pipeline.run_entry([r], [r], {})
        self.assertTrue(any("no platform and no US provider: Movie 1" in w for w in e["warnings"]))
        r["providers"] = {"rent": [{"name": "Apple TV"}]}
        self.assertNotIn("warnings", pipeline.run_entry([r], [r], {}))


if __name__ == "__main__":
    unittest.main()
