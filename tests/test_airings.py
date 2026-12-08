"""TV airings: title matching, source ranking, conflicts and the /on-tv/ page (no network)."""
import unittest
from datetime import date

from npp import airings, ontv

TODAY = date(2026, 12, 6)


def movie(id_, title, year, **kw):
    return {"id": id_, "tmdb_id": abs(hash(id_)) % 10**6, "title": title, "original_title": title, "year": year,
            "popularity": kw.pop("popularity", 1), "featured": True, "providers": {}, "score": {"picks": 70},
            "poster": None, "vibes": [], **kw}


MOVIES = [
    movie("rudolph-1964", "Rudolph the Red-Nosed Reindeer", 1964),
    movie("grinch-2000", "How the Grinch Stole Christmas", 2000, popularity=50),
    movie("grinch-1966", "How the Grinch Stole Christmas!", 1966, popularity=20),
    movie("carol-2009", "A Christmas Carol", 2009, popularity=30),
    movie("carol-1984", "A Christmas Carol", 1984, popularity=40),
    movie("ccv-1989", "National Lampoon's Christmas Vacation", 1989),
    movie("list-2026", "Love on the Christmas List", 2026, premiere={"date": "2026-12-19", "how": "tv", "where": "Lifetime"}),
]


def others(payload):
    """Airings other than the TMDB premiere that MOVIES always carries in the window."""
    return [a for a in payload["airings"] if a["movie"] != "list-2026"]


def tvm(name, show, stamp, runtime, typ="regular", net="CBS", show_type="Scripted", premiered=None):
    return {"name": name, "type": typ, "airstamp": stamp, "runtime": runtime,
            "show": {"name": show, "type": show_type, "premiered": premiered, "network": {"name": net}}}


class TitleTests(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(airings.norm("Dr. Seuss' How the Grinch Stole Christmas!"), "dr seuss how the grinch stole christmas")
        self.assertEqual(airings.norm("A Christmas Carol (2009)"), "christmas carol")

    def test_prefix_and_year_pick_the_right_remake(self):
        idx = airings.title_index(MOVIES)
        m, amb = airings.match(["Disney's A Christmas Carol"], idx, year=2009)
        self.assertEqual((m["id"], amb), ("carol-2009", False))
        m, _ = airings.match(["Dr. Seuss' How the Grinch Stole Christmas"], idx, year=2000)
        self.assertEqual(m["id"], "grinch-2000")

    def test_without_a_year_a_remake_pick_is_flagged(self):
        m, amb = airings.match(["A Christmas Carol"], airings.title_index(MOVIES))
        self.assertTrue(amb)


class TvmazeTests(unittest.TestCase):
    def test_special_matches_but_a_sitcom_episode_does_not(self):
        rows, unmatched, _ = airings.from_tvmaze([
            tvm("Rudolph the Red-Nosed Reindeer", "Rudolph the Red-Nosed Reindeer", "2026-12-07T01:00:00+00:00", 60,
                typ="significant_special", show_type="Animation", premiered="1964-12-06"),
            tvm("Christmas Vacation", "Some Sitcom", "2026-12-07T01:30:00+00:00", 30, net="NBC"),
        ], airings.title_index(MOVIES))
        self.assertEqual([r["movie"] for r in rows], ["rudolph-1964"])
        self.assertEqual(rows[0]["et"], "2026-12-06T20:00")

    def test_new_movie_in_a_movie_block_is_kept_unlinked(self):
        rows, unmatched, _ = airings.from_tvmaze([
            tvm("Snow Globe Town", "Hallmark Channel's Countdown to Christmas", "2026-12-13T01:00:00+00:00", 120,
                net="Hallmark Channel")], airings.title_index(MOVIES))
        self.assertEqual((rows[0]["movie"], rows[0]["title"]), (None, "Snow Globe Town"))
        self.assertTrue(unmatched)


class MergeTests(unittest.TestCase):
    def test_tmdb_premiere_takes_a_better_sources_time(self):
        manual = [{"title": "Love on the Christmas List", "network": "Lifetime", "date": "2026-12-19", "time_et": "20:00",
                   "source": "https://example.com/press"}]
        payload, stats = airings.build_airings(MOVIES, TODAY, [], manual)
        a = [x for x in payload["airings"] if x["movie"] == "list-2026"]
        self.assertEqual(len(a), 1)
        self.assertFalse(a[0]["tbc"])
        self.assertTrue(a[0]["premiere"])
        self.assertEqual(a[0]["sources"], ["manual", "tmdb"])

    def test_sources_that_disagree_become_time_tbc(self):
        manual = [{"title": "Rudolph the Red-Nosed Reindeer", "network": "CBS", "date": "2026-12-06", "time_et": "20:00", "source": "x"}]
        tv = [tvm("Rudolph the Red-Nosed Reindeer", "Rudolph the Red-Nosed Reindeer", "2026-12-07T01:30:00+00:00", 60,
                  typ="significant_special", premiered="1964-12-06")]
        payload, stats = airings.build_airings(MOVIES, TODAY, tv, manual)
        self.assertEqual(stats["conflicts"], 1)
        self.assertTrue(payload["airings"][0]["tbc"])

    def test_two_showings_the_same_night_stay_separate(self):
        manual = [{"title": "Rudolph the Red-Nosed Reindeer", "network": "Freeform", "date": "2026-12-06", "time_et": t, "source": "x"}
                  for t in ("08:00", "20:00")]
        payload, _ = airings.build_airings(MOVIES, TODAY, [], manual)
        self.assertEqual(len(others(payload)), 2)

    def test_non_christmas_movies_in_a_holiday_block_are_left_out(self):
        manual = [{"title": "Frozen", "network": "Freeform", "date": "2026-12-10", "time_et": "18:00", "source": "x"}]
        payload, stats = airings.build_airings(MOVIES, TODAY, [], manual)
        self.assertEqual(others(payload), [])
        self.assertTrue(stats["unmatched_titles"])

    def test_outside_the_window_is_dropped(self):
        manual = [{"title": "Rudolph the Red-Nosed Reindeer", "network": "CBS", "date": "2027-01-30", "time_et": "20:00", "source": "x"}]
        payload, _ = airings.build_airings(MOVIES, TODAY, [], manual)
        self.assertEqual(others(payload), [])


class PageTests(unittest.TestCase):
    def test_page_lists_airings_and_credits_tvmaze(self):
        manual = [{"title": "Rudolph the Red-Nosed Reindeer", "network": "Freeform", "date": "2026-12-06", "time_et": "17:45", "source": "x"}]
        payload, _ = airings.build_airings(MOVIES, TODAY, [], manual)
        html = ontv.ontv_page(MOVIES, payload, TODAY)
        self.assertIn('href="/movie/rudolph-1964/"', html)
        self.assertIn("5:45 PM", html)
        self.assertIn("Today · Sunday, Dec 6", html)
        self.assertIn("tvmaze.com", html)
        self.assertIn('data-tbc', ontv.ontv_page(MOVIES, airings.build_airings(MOVIES, TODAY, [], [])[0], TODAY))

    def test_empty_schedule_says_so(self):
        html = ontv.ontv_page(MOVIES, {"generated": None, "airings": []}, TODAY)
        self.assertIn("No Christmas movie airings are listed", html)


if __name__ == "__main__":
    unittest.main()
