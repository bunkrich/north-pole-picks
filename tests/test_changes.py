import tempfile
import unittest
from datetime import date
from pathlib import Path

from npp import changes, site

NETFLIX = {"flatrate": [{"name": "Netflix"}]}
HULU = {"flatrate": [{"name": "Hulu"}]}


def rec(i, providers=None):
    return {"id": f"m{i}", "tmdb_id": i, "title": f"Movie {i}", "providers": providers or {}}


class Diff(unittest.TestCase):
    def test_arrivals_and_departures_on_big_services_only(self):
        old = [rec(1, NETFLIX), rec(2, {"flatrate": [{"name": "Hoopla"}]})]
        new = [rec(1, HULU), rec(2, {"flatrate": [{"name": "Plex"}]}), rec(3, NETFLIX)]   # 3 is new to the catalog
        events, dropped = changes.diff(old, new, "2026-12-04")
        self.assertIsNone(dropped)
        self.assertEqual(events, [
            {"date": "2026-12-04", "tmdb_id": 1, "service": "hulu", "change": "added"},
            {"date": "2026-12-04", "tmdb_id": 1, "service": "netflix", "change": "left"}])

    def test_ads_tier_and_channels_count_as_the_same_service(self):
        old = [rec(1, {"flatrate": [{"name": "Netflix"}]})]
        new = [rec(1, {"ads": [{"name": "Netflix Standard with Ads"}]})]
        self.assertEqual(changes.diff(old, new, "2026-12-04"), ([], None))

    def test_mass_change_is_treated_as_a_glitch(self):
        old = [rec(i, NETFLIX) for i in range(100)]
        new = [rec(i) for i in range(100)]   # every movie "left" at once: an empty API response
        events, dropped = changes.diff(old, new, "2026-12-04")
        self.assertEqual(events, [])
        self.assertIn("glitch", dropped)


class History(unittest.TestCase):
    def test_merge_replaces_a_rerun_day_and_drops_old_events(self):
        old = [{"date": "2026-09-01", "tmdb_id": 9, "service": "hulu", "change": "left"},
               {"date": "2026-12-04", "tmdb_id": 1, "service": "hulu", "change": "added"}]
        new = [{"date": "2026-12-04", "tmdb_id": 2, "service": "max", "change": "left"}]
        self.assertEqual(changes.merge(old, new, "2026-12-04"), new)

    def test_recent_keeps_only_the_latest_change_per_service(self):
        h = [{"date": "2026-12-01", "tmdb_id": 1, "service": "netflix", "change": "left"},
             {"date": "2026-12-03", "tmdb_id": 1, "service": "netflix", "change": "added"},
             {"date": "2026-12-02", "tmdb_id": 2, "service": "hulu", "change": "left"}]
        got = changes.recent(h, date(2026, 12, 4))
        self.assertEqual([(e["tmdb_id"], e["change"]) for e in got], [(1, "added"), (2, "left")])

    def test_save_and_load_round_trip(self):
        h = [{"date": "2026-12-04", "tmdb_id": 1, "service": "hulu", "change": "added"}]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "changes.json"
            changes.save(p, h)
            self.assertEqual(changes.load(p), h)
            changes.save(p, [])
            self.assertEqual(changes.load(p), [])

    def test_movie_page_and_new_page_show_changes(self):
        m = rec(1, HULU) | {"year": 2020, "runtime": 90, "genres": [], "vibes": [], "overview": "x", "poster": None,
                            "backdrop": None, "ratings": {}, "score": {}, "release_date": "2020-12-01"}
        ev = [{"date": "2026-12-03", "tmdb_id": 1, "service": "hulu", "change": "added"}]
        self.assertIn("Arrived on Hulu", site.movie_page(m, today=date(2026, 12, 4), moves=ev))
        page = site.new_page([m], date(2026, 12, 4), [], ev)
        self.assertIn("arrived on Hulu", page)
        self.assertIn("Just added", page)
