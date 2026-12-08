"""/hallmark/: the Hallmark channels' schedule from research TV facts + airings.json (no network)."""
import unittest
from datetime import date

from datetime import datetime

from npp import airings, hallmark, ontv

TODAY = date(2026, 12, 8)


def movie(id_, title, year, tmdb_id, **kw):
    return {"id": id_, "tmdb_id": tmdb_id, "title": title, "original_title": title, "year": year, "popularity": 1,
            "featured": True, "providers": {}, "score": {"picks": 70}, "poster": None, "vibes": [], "runtime": 84, **kw}


MOVIES = [
    movie("christmas-delivered-2026", "Christmas Delivered", 2026, 1, premiere={"how": "tv", "where": "Hallmark Channel"}),
    movie("road-to-christmas-2006", "The Road to Christmas", 2006, 2, premiere={"how": "tv", "where": "Lifetime"}),
    movie("snow-globe-town-2026", "Snow Globe Town", 2026, 3, premiere={"how": "tv", "where": "Hallmark Channel"},
          providers={"flatrate": [{"name": "Peacock Premium"}, {"name": "Hallmark+"}]}),
    movie("cocoa-christmas-2025", "A Hot Cocoa Christmas", 2025, 4, premiere={"how": "tv", "where": "Great American Family"}),
    movie("snowbound-2020", "Snowbound", 2020, 5, premiere={"how": "tv", "where": "Hallmark Channel"}),
    movie("rudolph-1964", "Rudolph the Red-Nosed Reindeer", 1964, 6),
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
    r("A Hot Cocoa Christmas", "Great American Family", "2026-12-08", "10:00"),  # GAF: title fallback onto a GAF movie
    r("Snowbound", "Great American Family", "2026-12-08", "12:00"),         # a Hallmark movie's title: stays unlinked on GAF
    r("Tails of Christmas", "Great American Family", "2026-12-09", "04:00"),  # in no catalog: unlinked
]}


def tv_row(m, network, d, hh, source, **kw):
    return airings.airing(m, network, datetime(2026, 12, d, hh, 0, tzinfo=airings.ET), 85, source, **kw)


class HallmarkTests(unittest.TestCase):
    def test_channel_key(self):
        self.assertEqual(hallmark.channel_key("Hallmark Movies & Mysteries"), "hm")
        self.assertEqual(hallmark.channel_key("Hallmark Family"), "hf")
        self.assertEqual(hallmark.channel_key("Hallmark Channel"), "hc")
        self.assertIsNone(hallmark.channel_key("Freeform"))

    def test_network_key_adds_gaf(self):
        self.assertEqual(hallmark.network_key("Great American Family"), "gaf")
        self.assertEqual(hallmark.network_key("GAC Family"), "gaf")
        self.assertEqual(hallmark.network_key("Hallmark Mystery"), "hm")
        self.assertIsNone(hallmark.channel_key("Great American Family"))   # not on the Hallmark page
        self.assertIsNone(hallmark.network_key("Freeform"))

    def test_hallmark_page_leaves_gaf_out(self):
        html = hallmark.hallmark_page(MOVIES, {"airings": []}, RESEARCH, TODAY)
        self.assertNotIn("Great American Family", html)
        self.assertNotIn("Hot Cocoa", html)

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


class OnTvTests(unittest.TestCase):
    """/on-tv/ shows airings.json plus the research rows for the Hallmark channels and Great American Family."""

    TV = {"generated": None, "airings": [
        tv_row(MOVIES[5], "Freeform", 8, 19, "manual", url="https://example.com/ff"),
        tv_row(MOVIES[0], "Hallmark Channel", 8, 20, "tvmaze", url="https://www.tvmaze.com/x", premiere=True),
        tv_row(MOVIES[3], "Great American Family", 8, 10, "tmdb", tbc=True),
    ]}

    def test_schedule_merges_research_and_airings(self):
        rows = ontv.schedule(MOVIES, self.TV, RESEARCH, TODAY)
        got = [(a["et"], a["network"], a["movie"], a["title"]) for a in rows]
        self.assertEqual(got, [
            ("2026-12-08T10:00", "Great American Family", "cocoa-christmas-2025", "A Hot Cocoa Christmas"),
            ("2026-12-08T12:00", "Great American Family", None, "Snowbound"),
            ("2026-12-08T19:00", "Freeform", "rudolph-1964", "Rudolph the Red-Nosed Reindeer"),
            ("2026-12-08T20:00", "Hallmark Channel", "christmas-delivered-2026", "Christmas Delivered"),
            ("2026-12-08T22:00", "Hallmark Channel", "snow-globe-town-2026", "Snow Globe Town"),
            ("2026-12-09T04:00", "Great American Family", None, "Tails of Christmas"),
            ("2026-12-09T16:00", "Hallmark Mystery", None, "Road to Christmas")])
        by = {(a["network"], a["title"]): a for a in rows}
        delivered = by[("Hallmark Channel", "Christmas Delivered")]
        self.assertEqual(delivered["sources"], ["research", "tvmaze"])   # one row, both sources kept
        self.assertEqual(delivered["urls"], ["https://example.com/s", "https://www.tvmaze.com/x"])
        self.assertTrue(delivered["premiere"])
        cocoa = by[("Great American Family", "A Hot Cocoa Christmas")]
        self.assertEqual(cocoa["sources"], ["research", "tmdb"])
        self.assertFalse(cocoa["tbc"])                                    # the research time replaces "Time TBC"
        self.assertEqual(by[("Freeform", "Rudolph the Red-Nosed Reindeer")]["sources"], ["manual"])

    def test_page(self):
        html = ontv.ontv_page(MOVIES, self.TV, TODAY, RESEARCH)
        self.assertEqual(html.count('<li class="air"'), 7)
        self.assertIn("7 airings of 7 movies (3 of them not in our guide yet)", html)
        self.assertIn('href="/movie/cocoa-christmas-2025/"', html)
        self.assertNotIn('href="/movie/snowbound-2020/"', html)          # GAF's "Snowbound" isn't Hallmark's
        self.assertNotIn('href="/movie/road-to-christmas-2006/"', html)
        self.assertEqual(html.count("Not in our guide yet</span>"), 3)
        self.assertIn("Great American Family 2 days (through Dec 9)", html)
        self.assertIn("No Hallmark Family schedule found yet", html)

    def test_page_without_research_is_airings_only(self):
        html = ontv.ontv_page(MOVIES, self.TV, TODAY)
        self.assertEqual(html.count('<li class="air"'), 3)
        self.assertIn("Time TBC", html)


if __name__ == "__main__":
    unittest.main()
