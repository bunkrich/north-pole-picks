import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from npp import leaving, site

NETFLIX = {"flatrate": [{"name": "Netflix"}]}
TODAY = date(2026, 12, 6)


def ts(iso):
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp())


def rec(i, providers=None):
    return {"id": f"m{i}", "tmdb_id": i, "title": f"Movie {i}", "providers": providers or {}}


def change(show_id, service, when, kind="expiring"):
    return {"changeType": kind, "itemType": "show", "showId": str(show_id), "showType": "movie",
            "service": {"id": service}, "streamingOptionType": "subscription", "timestamp": when}


class FakeHttp:
    def __init__(self, pages, fail=False):
        self.pages, self.fail, self.calls, self.live_requests = pages, fail, [], 0

    def get_json(self, url, params=None, headers=None, cache_if=None):
        if self.fail:
            raise RuntimeError("boom")
        self.calls.append((params, headers))
        self.live_requests += 1
        return self.pages[len(self.calls) - 1]


class Parse(unittest.TestCase):
    def test_maps_services_tmdb_ids_and_dates(self):
        page = {"shows": {"1": {"tmdbId": "movie/10"}, "2": {"tmdbId": "tv/20"}, "3": {"tmdbId": "movie/30"}},
                "changes": [change(1, "netflix", ts("2026-12-31")), change(2, "netflix", ts("2026-12-31")),
                            change(3, "hbo", ts("2026-12-15")), change(3, "tubi", ts("2026-12-15")),
                            change(1, "hulu", None), change(1, "netflix", ts("2026-12-20"), kind="new")]}
        self.assertEqual(leaving.parse(page), [
            {"tmdb_id": 10, "service": "netflix", "date": "2026-12-31"},
            {"tmdb_id": 30, "service": "max", "date": "2026-12-15"}])   # series, unknown dates, other services dropped

    def test_request_asks_for_subscription_catalogs_of_our_services(self):
        p = leaving.params()
        self.assertEqual((p["country"], p["change_type"], p["show_type"]), ("us", "expiring", "movie"))
        self.assertIn("hbo.subscription", p["catalogs"])
        # every big service the API covers; Hallmark+, Philo and fubo (added Dec 9 2026) aren't API catalogs
        self.assertEqual(len(p["catalogs"].split(",")), len(leaving.API_SERVICES))
        self.assertLessEqual(set(leaving.API_SERVICES.values()), {k for k, _, _ in site.SERVICES})


class Fetch(unittest.TestCase):
    def test_pages_until_done_and_sends_the_key_as_a_header(self):
        pages = [{"changes": [], "shows": {}, "hasMore": True, "nextCursor": "a?b&c"},
                 {"changes": [], "shows": {}, "hasMore": False}]
        http = FakeHttp(pages)
        _, st = leaving.fetch(http, "KEY")
        self.assertEqual(st, {"pages": 2, "truncated": False})
        self.assertEqual(http.calls[1][0]["cursor"], "a?b&c")
        self.assertEqual(http.calls[0][1]["X-RapidAPI-Key"], "KEY")
        self.assertNotIn("KEY", repr(http.calls[0][0]))   # never in the URL, so never in the cache key

    def test_stops_at_the_page_budget(self):
        pages = [{"changes": [], "shows": {}, "hasMore": True, "nextCursor": "x"}] * 5
        http = FakeHttp(pages)
        _, st = leaving.fetch(http, "KEY", max_pages=3)
        self.assertEqual(st, {"pages": 3, "truncated": True})
        self.assertEqual(len(http.calls), 3)

    def test_monthly_budget_fits_the_free_plan(self):
        self.assertLessEqual(leaving.MAX_PAGES * 31, 1000 // 2)   # daily December runs use under half of 1,000/month


class Keep(unittest.TestCase):
    def test_only_our_movies_still_on_that_service_and_not_in_the_past(self):
        catalog = [rec(1, NETFLIX), rec(2, {"flatrate": [{"name": "Hulu"}]})]
        items = [{"tmdb_id": 1, "service": "netflix", "date": "2026-12-31"},
                 {"tmdb_id": 1, "service": "netflix", "date": "2026-12-20"},   # earliest wins
                 {"tmdb_id": 2, "service": "netflix", "date": "2026-12-31"},   # not on Netflix in our data
                 {"tmdb_id": 9, "service": "netflix", "date": "2026-12-31"},   # not in our catalog
                 {"tmdb_id": 2, "service": "hulu", "date": "2026-12-01"}]      # already past
        self.assertEqual(leaving.keep(items, catalog, TODAY), [{"tmdb_id": 1, "service": "netflix", "date": "2026-12-20"}])


class Run(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "leaving.json"
        leaving.save(self.path, {"checked": "2026-12-05", "items": [{"tmdb_id": 1, "service": "netflix", "date": "2026-12-25"}]})

    def tearDown(self):
        self.dir.cleanup()

    def test_no_key_or_failure_keeps_the_old_file_and_logs_why(self):
        before = self.path.read_text()
        self.assertEqual(leaving.run(FakeHttp([]), "", [], self.path, TODAY), {"leaving": "skipped: no SA_RAPIDAPI_KEY"})
        self.assertTrue(leaving.run(FakeHttp([], fail=True), "K", [], self.path, TODAY)["leaving"].startswith("failed"))
        self.assertEqual(self.path.read_text(), before)

    def test_ok_run_writes_only_matches_and_logs_counts(self):
        page = {"shows": {"1": {"tmdbId": "movie/1"}, "2": {"tmdbId": "movie/2"}},
                "changes": [change(1, "netflix", ts("2026-12-31")), change(2, "netflix", ts("2026-12-31"))],
                "hasMore": True, "nextCursor": "n"}
        stats = leaving.run(FakeHttp([page] * leaving.MAX_PAGES), "K", [rec(1, NETFLIX)], self.path, TODAY)
        self.assertEqual((stats["leaving"], stats["leaving_matched"], stats["leaving_requests"]), ("ok", 1, leaving.MAX_PAGES))
        self.assertIn("leaving_truncated", stats)
        data = leaving.load(self.path)
        self.assertEqual(data, {"checked": "2026-12-06", "items": [{"tmdb_id": 1, "service": "netflix", "date": "2026-12-31"}]})

    def test_upcoming_hides_past_dates(self):
        data = {"checked": "2026-12-06", "items": [{"tmdb_id": 1, "service": "netflix", "date": "2026-12-05"},
                                                  {"tmdb_id": 2, "service": "hulu", "date": "2026-12-06"}]}
        self.assertEqual(leaving.upcoming(data, TODAY), [{"tmdb_id": 2, "service": "hulu", "date": "2026-12-06", "checked": "2026-12-06"}])


class Pages(unittest.TestCase):
    def test_movie_note_and_new_page_section_carry_the_credit(self):
        x = {"tmdb_id": 1, "service": "netflix", "date": "2026-12-31", "checked": "2026-12-06", "change": "leaving"}
        self.assertIn("Scheduled to leave Netflix Dec 31", site.change_notes([x]))
        self.assertIn("checked Dec 6", site.change_notes([x]))
        html = site.leaving_section([x], {1: rec(1, NETFLIX)})
        self.assertIn("Movie 1</a> leaves Netflix", html)
        self.assertIn(leaving.CREDIT_URL, html)
        self.assertEqual(site.leaving_section([], {}), "")

    def test_about_page_credits_the_api(self):
        self.assertIn(leaving.CREDIT_NAME, site.score_page())


if __name__ == "__main__":
    unittest.main()
