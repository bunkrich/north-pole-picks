import tempfile
import json
import unittest
from datetime import date
from pathlib import Path

from npp import catalog, pipeline, seasons, site
from tests.helpers import fixture


def movie(i, day, *, where=None, how="tv", picks=None, conf="low", lang="en", **extra):
    return {"id": f"m{i}", "tmdb_id": i, "title": f"Movie {i}", "release_date": day, "lang": lang,
            "premiere": {"date": day, "how": how, "where": where} if day else None,
            "score": {"picks": picks, "confidence": conf}, "popularity": i, "providers": {}, **extra}


class Premiere(unittest.TestCase):
    def details(self, *rels):
        return fixture("tmdb_elf.json") | {"release_dates": {"results": [
            {"iso_3166_1": c, "release_dates": [{"type": t, "release_date": d + "T00:00:00.000Z", "note": n}
                                                for t, d, n in rs]} for c, rs in rels]}}

    def test_earliest_us_debut_wins_and_ignores_festivals_and_other_countries(self):
        d = self.details(("GB", [(3, "2026-10-01", "")]),
                         ("US", [(1, "2026-09-05", "TIFF"), (4, "2026-12-01", "Netflix"), (6, "2026-11-14", "Hallmark Channel")]))
        self.assertEqual(catalog.build_record(d)["premiere"], {"date": "2026-11-14", "how": "tv", "where": "Hallmark Channel"})

    def test_theatrical_movie_remembers_its_digital_release(self):
        d = self.details(("US", [(3, "2026-11-25", ""), (4, "2027-01-09", "")]))
        self.assertEqual(catalog.build_record(d)["premiere"],
                         {"date": "2026-11-25", "how": "theaters", "where": None, "digital": "2027-01-09"})

    def test_theatrical_note_is_dropped_and_missing_us_release_is_none(self):
        d = self.details(("US", [(3, "2026-11-25", "Wide")]))
        self.assertEqual(catalog.build_record(d)["premiere"], {"date": "2026-11-25", "how": "theaters", "where": None})
        self.assertIsNone(catalog.build_record(self.details(("GB", [(3, "2026-11-25", "")])))["premiere"])

    def test_falls_back_to_release_date_for_old_records(self):
        self.assertEqual(seasons.premiere_date({"release_date": "2025-12-05"}), date(2025, 12, 5))
        self.assertIsNone(seasons.premiere_date({"release_date": None}))


class Season(unittest.TestCase):
    def test_season_flips_in_july_so_february_still_shows_last_christmas(self):
        self.assertEqual(seasons.current_season(date(2027, 2, 1)), 2026)
        self.assertEqual(seasons.current_season(date(2027, 7, 1)), 2027)
        self.assertEqual(seasons.current_season(date(2026, 12, 2)), 2026)

    def test_split_upcoming_soonest_first_out_newest_first_today_is_upcoming(self):
        today = date(2026, 12, 2)
        ms = [movie(1, "2026-11-14"), movie(2, "2026-12-02"), movie(3, "2026-12-10"), movie(4, "2026-11-30"),
              movie(5, "2025-12-01"), movie(6, "2027-09-10")]
        up, out = seasons.split_season(ms, 2026, today)
        self.assertEqual([m["tmdb_id"] for m in up], [2, 3])
        self.assertEqual([m["tmdb_id"] for m in out], [4, 1])

    def test_us_relevance(self):
        self.assertTrue(seasons.us_relevant(movie(1, "2026-11-01")))
        foreign = movie(2, "2026-11-01", lang="de") | {"premiere": None}
        self.assertFalse(seasons.us_relevant(foreign))
        self.assertTrue(seasons.us_relevant(foreign | {"providers": {"flatrate": [{"name": "Netflix"}]}}))
        self.assertTrue(seasons.us_relevant({"release_date": "2026-11-01"}))   # pre-premiere record

    def test_labels(self):
        today = date(2026, 12, 2)
        # always a real date: the page is static, so "Today" would be wrong the next morning before the rebuild
        self.assertEqual(seasons.premiere_label(movie(1, "2026-12-02", where="Lifetime"), today), "Dec 2 · Lifetime")
        self.assertEqual(seasons.premiere_label(movie(1, "2026-12-03"), today), "Dec 3")
        self.assertEqual(seasons.premiere_label(movie(1, "2026-12-25", how="theaters"), today), "Dec 25 · In theaters")
        self.assertEqual(seasons.premiere_label(movie(1, "2026-12-10", where="Netflix"), today), "Dec 10 · Netflix")
        self.assertEqual(seasons.premiere_label(movie(1, "2027-01-02"), today), "Jan 2, 2027")
        self.assertEqual(seasons.premiere_sentence(movie(1, "2026-11-14", where="Hallmark Channel"), today),
                         "Premiered Nov 14, 2026 on Hallmark Channel.")
        self.assertEqual(seasons.premiere_sentence(movie(1, "2026-12-10", how="theaters"), today),
                         "Premieres Dec 10, 2026 in theaters.")
        self.assertEqual(seasons.premiere_sentence(movie(1, "2003-10-09"), today), "")

    def test_best_of_puts_trusted_scores_above_three_vote_ones(self):
        ms = [movie(1, "2025-11-01", picks=70, conf="medium"), movie(2, "2025-11-01", picks=90, conf="low"),
              movie(3, "2025-11-01", picks=80, conf="high")]
        self.assertEqual([m["tmdb_id"] for m in seasons.best_of(ms, 2025)], [3, 1, 2])

    def test_archive_is_a_rolling_window_of_full_seasons(self):
        ms = [movie(y * 100 + i, f"{y}-12-01") for y in range(2015, 2027) for i in range(seasons.MIN_ARCHIVE)]
        ms += [movie(1, "2014-12-01")]
        self.assertEqual(seasons.archive_seasons(ms, date(2026, 12, 2)), [2025, 2024, 2023, 2022, 2021])
        self.assertEqual(seasons.archive_seasons(ms, date(2027, 8, 1))[0], 2026)   # rolls forward on its own

    def test_new_means_this_season_only(self):
        today = date(2026, 12, 8)
        self.assertTrue(seasons.is_new(movie(1, "2026-12-01"), today))
        self.assertTrue(seasons.is_new(movie(1, "2026-12-01", picks=70, conf="medium"), today))   # scored, still new
        self.assertFalse(seasons.is_new(movie(1, "2021-12-01"), today))   # unscored 2021 movie: not New (Brent, Dec 8)
        self.assertTrue(seasons.is_new(movie(1, "2026-12-01"), date(2027, 3, 1)))   # season runs to July

    def test_unscored(self):
        self.assertTrue(seasons.unscored(movie(1, "2021-12-01")))
        self.assertFalse(seasons.unscored(movie(1, "2021-12-01", picks=30, conf="low")))


class Pages(unittest.TestCase):
    def test_build_renders_new_page_archive_and_sitemap(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        new = []
        for i, day in enumerate(["2026-11-14", "2026-12-10"] + ["2025-12-01"] * seasons.MIN_ARCHIVE):
            r = catalog.build_record(fixture("tmdb_elf.json") | {"id": 900 + i, "title": f"Snow <Day> {i}", "release_date": day})
            r["premiere"] = {"date": day, "how": "tv", "where": "Hallmark Channel"}
            new.append(r)
        # An older movie nobody has rated yet: "Not scored yet", never "New" (Brent, Dec 8)
        old = catalog.build_record(fixture("tmdb_elf.json") | {"id": 990, "title": "Quiet Snow", "release_date": "2025-12-05",
                                                                 "vote_count": 0, "vote_average": 0})
        old["ratings"], old["premiere"] = {}, {"date": "2025-12-05", "how": "tv", "where": "Hallmark Channel"}
        records = [elf, *new, old]
        pipeline.finalise(records, {"launch_limit": None})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 2, 2026", games={}, today=date(2026, 12, 2))
            page = (out / "new" / "index.html").read_text()
            self.assertEqual(page.count('class="score new"'), 2)   # both 2026 premieres, nothing else
            archive = (out / "new" / "2025" / "index.html").read_text()
            self.assertNotIn('class="score new"', archive)
            self.assertEqual(archive.count("Not scored yet</p>"), 1)
            client = json.loads((out / "movies.json").read_text())
            self.assertEqual(sorted(r["id"] for r in client if r.get("nw")), ["snow-day-0-2026", "snow-day-1-2026"])
            self.assertIn("Not enough ratings from our sources yet", (out / "movie" / "quiet-snow-2025" / "index.html").read_text())
            self.assertIn("New Christmas movies 2026", page)
            self.assertLess(page.index("Coming up"), page.index("Out now"))
            self.assertIn("Dec 10 · Hallmark Channel", page)
            self.assertNotIn("<Day>", page)
            # Elf (2003) isn't new, so it stays out of the new-movie grids. The page's "Leaving soon" and
            # "Streaming moves" sections read the real data/leaving.json and changes.json, and can rightly list it.
            grids = page.split('<ul class="moves')[0]
            self.assertNotIn("/movie/elf-2003/", grids)
            self.assertIn('"@type": "ItemList"', page)
            self.assertTrue((out / "new" / "2025" / "index.html").exists())
            sitemap = (out / "sitemap.xml").read_text()
            self.assertIn("/new/</loc>", sitemap)
            self.assertIn("/new/2025/</loc>", sitemap)
            self.assertIn('href="/new/"', (out / "index.html").read_text())
            mv = (out / "movie" / "snow-day-0-2026" / "index.html").read_text()
            self.assertIn("Premiered Nov 14, 2026 on Hallmark Channel.", mv)

    def test_empty_season_still_builds(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build([], out, updated="Jul 2, 2027", games={}, today=date(2027, 7, 2))
            self.assertIn("No 2027 Christmas movies announced yet", (out / "new" / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()


class Theaters(unittest.TestCase):
    today = date(2026, 12, 4)

    def test_states(self):
        th = lambda day, **kw: movie(1, day, how="theaters", **kw)
        self.assertEqual(seasons.in_theaters(th("2026-12-25"), self.today), "soon")
        self.assertEqual(seasons.in_theaters(th("2026-12-04"), self.today), "now")
        self.assertIsNone(seasons.in_theaters(th("2026-08-01"), self.today))              # run is over
        self.assertIsNone(seasons.in_theaters(movie(1, "2026-12-04"), self.today))         # a TV movie
        rent = {"rent": [{"name": "Apple TV Store"}]}
        self.assertIsNone(seasons.in_theaters(th("2026-11-20") | {"providers": rent}, self.today))   # gone digital
        gone = th("2026-11-20")
        gone["premiere"]["digital"] = "2026-12-01"
        self.assertIsNone(seasons.in_theaters(gone, self.today))

    def test_release_card_marks_theaters_and_how(self):
        html = site.release_card(movie(1, "2026-12-04", how="theaters", poster=None), self.today)
        self.assertIn('data-how="theaters"', html)
        self.assertIn("In theaters now", html)
        self.assertNotIn("data-how", site.card(movie(2, "2026-12-04", poster=None, year=2026, runtime=90)))   # browse grid cards stay as they were
