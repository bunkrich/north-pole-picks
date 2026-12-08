"""/hallmark/: the Hallmark channels' schedule from research TV facts + airings.json (no network)."""
import unittest
from datetime import date

from npp import airings, hallmark

TODAY = date(2026, 12, 8)


def movie(id_, title, year, tmdb_id, **kw):
    return {"id": id_, "tmdb_id": tmdb_id, "title": title, "original_title": title, "year": year, "popularity": 1,
            "featured": True, "providers": {}, "score": {"picks": 70}, "poster": None, "vibes": [], **kw}


MOVIES = [
    movie("christmas-delivered-2026", "Christmas Delivered", 2026, 1, premiere={"how": "tv", "where": "Hallmark Channel"}),
    movie("road-to-christmas-2006", "The Road to Christmas", 2006, 2, premiere={"how": "tv", "where": "Lifetime"}),
    movie("snow-globe-town-2026", "Snow Globe Town", 2026, 3, premiere={"how": "tv", "where": "Hallmark Channel"},
          providers={"flatrate": [{"name": "Peacock Premium"}, {"name": "Hallmark+"}]}),
]


def r(title, channel, d, t, tmdb_id=None, **kw):
    return {"title": title, "channel": channel, "date": d, "time_et": t, "source": "https://example.com/s",
            "tmdb_id": tmdb_id, **kw}


RESEARCH = {"airings": [
    r("Christmas Delivered", "Hallmark Channel", "2026-12-08", "20:00", 1),
    r("Snow Globe Town", "Hallmark Channel", "2026-12-08", "22:00"),        # no TMDB id: title fallback (Hallmark movie)
    r("Road to Christmas", "Hallmark Mystery", "2026-12-09", "16:00"),      # title is someone else's movie: stays unlinked
    r("Christmas Delivered", "Freeform", "2026-12-08", "20:00", 1),         # not a Hallmark channel
    r("Christmas Delivered", "Hallmark Channel", "2026-12-30", "20:00", 1),  # outside the 14-day window
]}


class HallmarkTests(unittest.TestCase):
    def test_channel_key(self):
        self.assertEqual(hallmark.channel_key("Hallmark Movies & Mysteries"), "hm")
        self.assertEqual(hallmark.channel_key("Hallmark Family"), "hf")
        self.assertEqual(hallmark.channel_key("Hallmark Channel"), "hc")
        self.assertIsNone(hallmark.channel_key("Freeform"))

    def test_schedule_matches_by_tmdb_id_then_hallmark_titles(self):
        rows = hallmark.schedule(MOVIES, {"airings": []}, RESEARCH, TODAY)
        self.assertEqual([(a["movie"], a["title"], a["network"]) for a in rows], [
            ("christmas-delivered-2026", "Christmas Delivered", "Hallmark Channel"),
            ("snow-globe-town-2026", "Snow Globe Town", "Hallmark Channel"),
            (None, "Road to Christmas", "Hallmark Mystery")])
        self.assertEqual(rows[0]["end"], rows[1]["start"])   # back-to-back slots
        self.assertEqual(rows[0]["et"], "2026-12-08T20:00")
        self.assertEqual(rows[0]["start"], "2026-12-09T01:00:00Z")

    def test_airings_json_rows_merge_without_duplicates(self):
        tv = {"airings": [airings.airing(MOVIES[0], "Hallmark Channel", __import__("datetime").datetime(
            2026, 12, 8, 20, 0, tzinfo=airings.ET), 85, "tvmaze", url="https://www.tvmaze.com/x", premiere=True)]}
        rows = hallmark.schedule(MOVIES, tv, RESEARCH, TODAY)
        delivered = [a for a in rows if a["movie"] == "christmas-delivered-2026"]
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0]["sources"], ["research", "tvmaze"])
        self.assertTrue(delivered[0]["premiere"])

    def test_page(self):
        html = hallmark.hallmark_page(MOVIES, {"airings": []}, RESEARCH, TODAY)
        self.assertIn("Hallmark Christmas movies tonight &amp; this week", html)
        self.assertIn('href="/movie/christmas-delivered-2026/"', html)
        self.assertNotIn('href="/movie/road-to-christmas-2006/"', html)
        self.assertIn("Today · Tuesday, Dec 8", html)
        self.assertIn('data-ch="hm"', html)
        self.assertIn('id="ch-hm"', html)                       # channel filter (CSS-only)
        self.assertIn("Tonight (Tue, Dec 8, Eastern)", html)
        self.assertIn("Stream it: Peacock, Hallmark+", html)
        self.assertIn("No Hallmark Family schedule found yet", html)
        self.assertIn('<link rel="canonical" href="https://northpolepicks.com/hallmark/">', html)

    def test_empty(self):
        html = hallmark.hallmark_page(MOVIES, {"airings": []}, {}, TODAY)
        self.assertIn("No Hallmark Christmas movie airings are listed", html)


if __name__ == "__main__":
    unittest.main()
