"""Dec 7 logic audit (Claude + Gemini): one test per confirmed bug (no network)."""
import json
import tempfile
import unittest
from pathlib import Path

from npp import lists, pipeline, quiz, seasons, site, tags

P = lambda name: {"id": 1, "name": name, "logo": None}


def rec(**kw):
    base = {"id": "m-2010", "tmdb_id": 1, "title": "M", "year": 2010, "runtime": 95, "poster": None, "popularity": 1.0,
            "vibes": [], "genres": [], "keywords": [], "overview": "", "certification": "PG", "score": {"picks": 70},
            "providers": {"flatrate": [], "free": [], "ads": [], "rent": [], "buy": []}}
    return base | kw


class StreamingLabels(unittest.TestCase):
    def test_paid_services_filed_under_ads_are_not_free(self):
        # Miracle on 34th Street (1947): Philo is a paid live-TV bundle, the Lifetime app needs a TV login
        for name in ("Philo", "Lifetime"):
            self.assertNotIn("free", site.services(rec(providers={"ads": [P(name)]})))
        self.assertIn("free", site.services(rec(providers={"ads": [P("Tubi TV")]})))
        self.assertIn("free", site.services(rec(providers={"free": [P("Hoopla")]})))

    def test_a_subscription_outside_the_big_nine_is_named_not_rent_or_buy(self):
        # Kiss Kiss Bang Bang streams on the Criterion Channel; its card and button said "Rent or buy"
        m = rec(providers={"flatrate": [P("Criterion Channel")], "rent": [P("Apple TV Store")]})
        self.assertIn("Criterion Channel", site.card(m))
        self.assertNotIn("Rent or buy", site.card(m))
        self.assertEqual(site.watch_cta(m, seasons.today_us()), "📺 Stream on Criterion Channel")
        self.assertEqual(json.loads(site.client_json([m]))[0]["o"], "Criterion Channel")

    def test_live_tv_bundles_are_named_last(self):
        m = rec(providers={"flatrate": [P("fuboTV"), P("MGM+ Amazon Channel"), P("Philo")]})
        self.assertEqual(site.other_service(m), "MGM+")

    def test_rent_or_buy_still_shows_when_nothing_streams(self):
        self.assertIn("Rent or buy", site.card(rec(providers={"rent": [P("Apple TV Store")]})))


class Ranks(unittest.TestCase):
    def test_no_overall_rank_only_list_ranks(self):
        # Dec 7: discovery first. No "#37 of 2,500 Christmas movies"; each list page still ranks its own movies.
        die_hard = rec(id="die-hard-1988", secretly=True, score={"picks": 90})
        wonderful = rec(id="its-a-wonderful-life-1946", score={"picks": 89})
        ranks = site.movie_ranks([die_hard, wonderful], [("/best/classic/", "Classic Christmas Movies", [wonderful])])
        self.assertEqual(ranks, {"its-a-wonderful-life-1946": [("/best/classic/", "Classic Christmas Movies", 1, 1)]})


class DiscoveryFirst(unittest.TestCase):
    def test_home_opens_on_most_popular(self):
        old = rec(id="old-1950", title="Old Gem", popularity=0.5, score={"picks": 90},
                  ratings={"tmdb": {"value": 8.0, "votes": 40}})
        hit = rec(id="hit-2026", title="New Hit", popularity=90.0, score={"picks": 50},
                  ratings={"tmdb": {"value": 6.0, "votes": 4000}})
        site.mark_tiers([old, hit])
        html = site.index_page([old, hit], "Dec 7, 2026")
        grid = html.split('id="grid"')[1]
        self.assertLess(grid.index("New Hit"), grid.index("Old Gem"))
        self.assertIn('<option value="popular">Most popular</option><option value="picks">Picks Score</option>', html)

    def test_top_pick_tag_goes_to_the_best_scored_share(self):
        ms = [rec(id=f"m{i}", score={"picks": i}) for i in range(100)]
        site.mark_tiers(ms)
        self.assertEqual(sorted(m["id"] for m in ms if m["top_pick"]), ["m98", "m99"])
        # The flag still marks the movie page; cards no longer wear the gold tree patch (Brent, Dec 12, 2026)
        self.assertNotIn('score pick', site.card(ms[99]))

    def test_cards_show_only_ratings_cleared_for_display(self):
        m = rec(ratings={"tmdb": {"value": 6.7, "votes": 4831}, "rt": {"value": 86, "via": "wikidata"}})
        self.assertIn("TMDB ★ 6.7", site.card(m))
        self.assertNotIn("86%", site.card(m))
        self.assertNotIn("86%", site.movie_page(m))
        few = rec(ratings={"tmdb": {"value": 9.0, "votes": 3}})
        self.assertNotIn("★", site.card(few))        # three votes say nothing


class Years(unittest.TestCase):
    def test_a_re_release_is_not_a_new_movie(self):
        # White Christmas (1954): TMDB's first US date is a Dec 2024 anniversary screening
        m = rec(year=1954, release_date="1954-10-14", premiere={"date": "2024-12-19", "how": "theaters", "where": None})
        self.assertEqual(seasons.season_of(m), 1954)
        late_stream = rec(year=1998, release_date="1998-12-01", genres=["Drama"],
                          premiere={"date": "2025-12-21", "how": "streaming", "where": "YouTube"})
        self.assertIsNone(tags.release_type(late_stream))
        on_time = rec(year=2025, release_date="2025-01-10", premiere={"date": "2025-12-01", "how": "tv", "where": None})
        self.assertEqual(seasons.season_of(on_time), 2025)

    def test_unknown_year_never_prints_none(self):
        m = rec(id="nutcracker-on-ice", title="Nutcracker on Ice", year=None)
        self.assertEqual(site.movie_title(m).split(":")[0], "Nutcracker on Ice")
        self.assertNotIn("None", site.az_row(m))
        self.assertNotIn("()", site.az_row(m))

    def test_az_letters_skip_leading_punctuation(self):
        self.assertEqual(site.az_key("'Twas the Night Before Christmas"), "t")
        self.assertEqual(site.az_key("#Xmas"), "x")
        self.assertEqual(site.az_key("12 Dates of Christmas"), "other")


class Curation(unittest.TestCase):
    def test_hand_tagged_hallmark_movie_is_cozy(self):
        # A Princess for Christmas: curated "hallmark", but the cozy rule ran before curation
        r = rec(genres=["Romance", "TV Movie"], studios=[], keywords=[], overview="A princess at Christmas.")
        self.assertIn("cozy", tags.derive(r, ["hallmark"]))
        self.assertNotIn("cozy", tags.derive(r, ["hallmark", "-cozy"]))   # moods can still be removed

    def test_a_theatrical_fact_sticks(self):
        r = rec(tmdb_id=7, genres=["Comedy"], studios=[], premiere=None)
        pipeline.finalise([r], {"facts": {"7": {"release": "theatrical", "source": "https://example.org"}}}, {"lists": []})
        self.assertEqual(r["release"], "theatrical")
        self.assertIn("theatrical", r["vibes"])

    def test_a_video_fact_beats_a_theatrical_tmdb_date(self):
        # Dec 8 2026 refresh: Krampus: The Christmas Devil had a reviewed "release": "video" fact, but once its
        # premiere fact was trimmed, TMDB's theatrical date (plus 30+ votes) put "theatrical" back in its vibes.
        r = rec(tmdb_id=8, genres=["Horror"], studios=[], year=2013, runtime=85,
                premiere={"date": "2013-11-01", "how": "theaters", "where": None},
                ratings={"tmdb": {"value": 4.1, "votes": 120}})
        self.assertEqual(tags.release_type(r, set()), "theatrical")   # what TMDB alone says
        pipeline.finalise([r], {"facts": {"8": {"release": "video", "source": "https://example.org"}}}, {"lists": []})
        self.assertEqual(r["release"], "video")
        self.assertNotIn("theatrical", r["vibes"])

    def test_list_entry_prefers_the_exact_year(self):
        horror = rec(tmdb_id=27318, title="Jack Frost", year=1997, popularity=2.3)
        family = rec(tmdb_id=9745, title="Jack Frost", year=1998, popularity=6.5)
        idx = lists._index([horror, family])
        by = {r["tmdb_id"]: r for r in (horror, family)}
        self.assertEqual(lists.match({"title": "Jack Frost", "year": 1997}, by, idx)["tmdb_id"], 27318)
        self.assertEqual(lists.match({"title": "Jack Frost", "year": 1998}, by, idx)["tmdb_id"], 9745)
        found = [{"id": 9745, "title": "Jack Frost", "release_date": "1998-12-11", "vote_count": 900},
                 {"id": 27318, "title": "Jack Frost", "release_date": "1997-11-18", "vote_count": 200}]
        self.assertEqual(lists.pick(found, "Jack Frost", 1997), 27318)

    def test_broken_hand_edited_json_fails_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "games.json"
            bad.write_text('{"games": {"elf-2003": [],}}')
            with self.assertRaises(ValueError):
                site.load_games(bad)
            self.assertEqual(site.load_games(Path(d) / "missing.json"), {})


class Matchmaker(unittest.TestCase):
    def test_tv_ratings_count_for_kids_and_teens(self):
        self.assertNotIn("kid", quiz.tokens({"vibes": ["family"], "certification": "TV-14", "runtime": 90}))
        self.assertNotIn("teen", quiz.tokens({"vibes": ["family"], "certification": "TV-MA", "runtime": 90}))

    def test_unknown_year_fits_no_era(self):
        pool = [{"y": y, "pop": 1} for y in (1950, 1960, 1990, 2000, 2015, 2020)] + [{"y": None, "pop": 1}]
        opts = quiz.options(quiz.Q_BY_ID["era"], pool)
        self.assertTrue(opts)
        self.assertFalse(any(o[2]({"y": None}) for o in opts))

    def test_close_call_is_never_a_sequel_of_a_pick(self):
        rows = [{"id": "a", "t": "Home Alone", "y": 1990, "s": 90, "pop": 9, "w": ["disney"], "r": 0, "f": "home alone",
                 "k": ["animated"]},
                {"id": "b", "t": "Home Alone 2", "y": 1992, "s": 85, "pop": 8, "w": ["disney"], "r": 0, "f": "home alone",
                 "k": []}]
        eng = quiz.Engine(rows, "me", {"disney"})
        q = quiz.Q_BY_ID["anim"]
        opts = quiz.options(q, eng.pool)
        eng.answer(q, opts, "anim")
        self.assertIsNone(eng.close_call())


if __name__ == "__main__":
    unittest.main()
