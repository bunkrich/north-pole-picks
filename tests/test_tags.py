"""Category rules (npp/tags.py). Each case is a real mislabel from the Dec 6 2026 audit, cut down to the fields
that decide it, plus checks against the committed dataset."""
import unittest

from npp import catalog, pipeline, tags
from npp.sources import Wikidata


def movie(**kw):
    base = {"title": "A Christmas Movie", "year": 2020, "runtime": 90, "genres": [], "keywords": [], "overview": "",
            "tagline": None, "certification": None, "premiere": None, "vibes": []}
    return base | kw


class KindRules(unittest.TestCase):
    def test_thriller_is_not_action(self):
        # Silent Night, Deadly Night (1984) was on the Action shelf because TMDB calls it a Thriller
        v = tags.derive(movie(genres=["Horror", "Thriller"], certification="R"))
        self.assertNotIn("action", v)
        self.assertIn("horror", v)
        self.assertIn("grown-ups", v)
        self.assertNotIn("thriller", v)          # horror wins; thriller is for the non-horror ones
        self.assertIn("thriller", tags.derive(movie(genres=["Thriller", "Drama"])))
        self.assertIn("action", tags.derive(movie(genres=["Action", "Thriller"])))

    def test_unrated_horror_is_grown_ups(self):
        # Dec 7 2026: 83 unrated slashers (Christmas Bloody Christmas, Santa's Village of Madness) were missing
        # from Grown-ups only because indie horror never gets an MPA rating
        for cert in (None, "NR"):
            self.assertIn("grown-ups", tags.derive(movie(genres=["Horror"], certification=cert)))
        self.assertNotIn("grown-ups", tags.derive(movie(genres=["Horror"], certification="PG-13")))   # Krampus
        self.assertNotIn("grown-ups", tags.derive(movie(genres=["Horror", "Family"])))     # The Munsters
        self.assertNotIn("grown-ups", tags.derive(movie(genres=["Horror", "Animation"])))  # Billy and Mandy
        self.assertNotIn("grown-ups", tags.derive(movie(genres=["Horror"], keywords=["scrooge"])))  # a Carol

    def test_music_genre_is_not_a_musical(self):
        # It Happened on Fifth Avenue (1947): TMDB "Music", no songs-as-story
        self.assertNotIn("musical", tags.derive(movie(genres=["Music", "Comedy"])))
        self.assertIn("musical", tags.derive(movie(keywords=["musical"])))
        self.assertIn("musical", tags.derive(movie(overview="A musical retelling of the Dickens classic.")))

    def test_documentary_about_a_musical_is_not_a_musical(self):
        v = tags.derive(movie(genres=["Documentary"], overview="A musical celebration of the 50th anniversary."))
        self.assertEqual(("documentary" in v, "musical" in v), (True, False))

    def test_kid_movies_are_not_horror_by_keyword(self):
        # The Nightmare Before Christmas only had a "christmas horror" keyword
        v = tags.derive(movie(genres=["Animation", "Family", "Fantasy"], keywords=["christmas horror", "santa claus"],
                              certification="PG"))
        self.assertNotIn("horror", v)
        self.assertIn("spooky", v)
        self.assertIn("kids", v)

    def test_hallmark_mystery_gets_mystery(self):
        self.assertIn("mystery", tags.derive(movie(genres=["Mystery", "TV Movie"])))


class Origins(unittest.TestCase):
    def test_network_beats_studio(self):
        # A Christmas Carol (1999): Hallmark Entertainment made it for TNT
        r = movie(premiere={"how": "tv", "where": "TNT", "date": "1999-12-05"}, vibes=["hallmark"])
        self.assertNotIn("hallmark", tags.derive(r))

    def test_theatrical_premiere_drops_old_studio_tag(self):
        r = movie(premiere={"how": "theaters", "where": None, "date": "2010-11-01"}, vibes=["hallmark"])
        self.assertNotIn("hallmark", tags.derive(r))

    def test_hall_of_fame_on_cbs_stays_hallmark(self):
        r = movie(premiere={"how": "tv", "where": "CBS", "date": "2001-12-01"}, vibes=["hallmark"])
        self.assertIn("hallmark", tags.derive(r))

    def test_studios_when_known(self):
        self.assertIn("hallmark", tags.derive(movie(studios=["Crown Media Productions"])))
        self.assertNotIn("hallmark", tags.derive(movie(studios=["Hallmark Entertainment"])))
        r = movie(studios=["Crown Media Productions"], broadcaster=["Lifetime"])
        self.assertEqual(set(tags.derive(r)) & tags.ORIGIN_SET, {"lifetime"})

    def test_broadcaster_finds_hallmark_tmdb_missed(self):
        # A Princess for Christmas (2011): TMDB has no US TV release note
        self.assertIn("hallmark", tags.derive(movie(broadcaster=["Hallmark Channel"])))
        self.assertIn("gaf", tags.derive(movie(premiere={"how": "tv", "where": "Great American Family"})))

    def test_never_both_hallmark_and_lifetime(self):
        r = movie(vibes=["hallmark", "lifetime"])
        self.assertEqual(set(tags.derive(r)) & tags.ORIGIN_SET, {"hallmark"})


class MoodAudienceStory(unittest.TestCase):
    def test_widowed_romcom_lead_is_not_a_tearjerker(self):
        # Something from Tiffany's / Christmas Is Canceled
        r = movie(genres=["Romance", "Comedy"], keywords=["widower", "death of wife"])
        self.assertNotIn("tearjerker", tags.derive(r))
        r = movie(genres=["Drama"], overview="A terminally ill mother plans one last Christmas with her kids.")
        self.assertIn("tearjerker", tags.derive(r))

    def test_tv_romance_is_family_not_kids(self):
        r = movie(genres=["Family", "Romance", "TV Movie"], certification="G")
        v = tags.derive(r)
        self.assertIn("family", v)
        self.assertNotIn("kids", v)
        self.assertNotIn("date-night", v)       # TMDB calls it Family, so it's not pitched as a date

    def test_gift_swap_and_santa_lookalike_are_not_swaps(self):
        self.assertNotIn("swap", tags.derive(movie(overview="Poppy plans the first Secret Holiday Gift Swap.")))
        self.assertNotIn("swap", tags.derive(movie(overview="Disguised as a St. Nick lookalike, Taylor gets the job.")))
        self.assertIn("swap", tags.derive(movie(overview="Two women swap homes at Christmastime.")))

    def test_ghosts_of_christmas_are_carol_not_time_loop_or_spooky(self):
        r = movie(genres=["Drama", "Fantasy"], keywords=["ghost", "what if", "scrooge"],
                  overview="Miser Ebenezer Scrooge is visited by spirits.")
        v = tags.derive(r)
        self.assertIn("carol", v)
        self.assertNotIn("time-loop", v)
        self.assertNotIn("spooky", v)
        self.assertIn("time-loop", tags.derive(movie(overview="Caught in a Christmas time loop, Mae relives it.")))

    def test_stranded_needs_weather_or_travel(self):
        self.assertNotIn("snowed-in", tags.derive(movie(overview="An elf gets stranded at the North Pole.")))
        self.assertIn("snowed-in", tags.derive(movie(overview="When a storm hits, the airport leaves them stranded.")))

    def test_king_in_a_summary_is_not_royal(self):
        r = movie(genres=["Romance"], overview="Hillary brings Mr. King home to meet the family.")
        self.assertNotIn("royal", tags.derive(r))
        self.assertIn("royal", tags.derive(movie(genres=["Romance"], overview="A baker falls for a prince.")))

    def test_short_and_curation(self):
        self.assertIn("short", tags.derive(movie(runtime=25)))
        v = tags.derive(movie(genres=["Animation"], runtime=52), ["musical", "-animated"])
        self.assertIn("musical", v)
        self.assertNotIn("animated", v)

    def test_every_tag_has_a_group(self):
        self.assertEqual(len(tags.ALL), len(set(tags.ALL)))


class Release(unittest.TestCase):
    def test_theatrical_premiere(self):
        r = movie(year=1946, premiere={"date": "1946-12-20", "how": "theaters", "where": None})
        self.assertEqual(tags.release_type(r), "theatrical")
        self.assertIn("theatrical", tags.derive(r))

    def test_theatrical_date_needs_support(self):
        th = {"date": "2011-11-20", "how": "theaters", "where": None}
        votes = lambda n: {"tmdb": {"value": 6, "votes": n}}
        # An Elf's Story: a 26-minute CBS special with a theatrical date on TMDB
        self.assertIsNone(tags.release_type(movie(year=2011, runtime=26, premiere=th, ratings=votes(80))))
        # a small indie nobody rated: unknown, not theatrical
        self.assertIsNone(tags.release_type(movie(year=2011, premiere=th, ratings=votes(4))))
        self.assertEqual(tags.release_type(movie(year=2011, premiere=th, ratings=votes(400))), "theatrical")
        # this season's releases have no votes yet, and old theatrical cartoons were shorts
        self.assertEqual(tags.release_type(movie(year=2026, premiere=th)), "theatrical")
        self.assertEqual(tags.release_type(movie(year=1945, runtime=22, premiere=th)), "theatrical")

    def test_tv_movie_or_tv_network_beats_a_theatrical_date(self):
        r = movie(genres=["TV Movie"], premiere={"date": "2015-12-01", "how": "theaters", "where": None})
        self.assertEqual(tags.release_type(r), "tv")
        self.assertNotIn("theatrical", tags.derive(r))
        # Mariah Carey's Merriest Christmas: TMDB says theaters, the curation file says Hallmark Channel
        r = movie(premiere={"date": "2015-12-19", "how": "theaters", "where": None})
        self.assertNotIn("theatrical", tags.derive(r, ["hallmark"]))

    def test_unknown_stays_unknown(self):
        self.assertIsNone(tags.release_type(movie()))
        self.assertEqual(tags.release_type(movie(), {"netflix-original"}), "streaming")

    def test_disc_only_release_is_straight_to_video(self):
        details = {"id": 1, "title": "X", "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [
            {"type": 5, "release_date": "1997-11-11T00:00:00.000Z"}, {"type": 1, "release_date": "1997-10-01T00:00:00.000Z"}]}]}}
        self.assertEqual(catalog.build_record(details)["premiere"], {"date": "1997-11-11", "how": "video", "where": None})


class NewFields(unittest.TestCase):
    def test_studios_and_advisories(self):
        details = {"id": 1, "title": "X", "production_companies": [{"name": "Crown Media"}, {"name": ""}],
                   "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [
                       {"type": 3, "certification": "PG-13", "descriptors": ["Language", "Some Violence"]},
                       {"type": 4, "certification": "PG-13", "descriptors": ["Language"]}]}]}}
        r = catalog.build_record(details)
        self.assertEqual(r["studios"], ["Crown Media"])
        self.assertEqual(r["advisories"], ["Language", "Some Violence"])

    def test_parse_broadcasters(self):
        res = {"results": {"bindings": [
            {"imdb": {"value": "tt1"}, "label": {"value": "Hallmark Channel"}},
            {"imdb": {"value": "tt1"}, "label": {"value": "Hallmark Channel"}},
            {"imdb": {"value": "tt2"}, "label": {"value": "TNT"}}]}}
        self.assertEqual(Wikidata.parse_broadcasters(res), {"tt1": ["Hallmark Channel"], "tt2": ["TNT"]})
        self.assertIn('"tt1"', Wikidata(None).broadcaster_query(["tt1", "bad id"]))
        self.assertNotIn("bad id", Wikidata(None).broadcaster_query(["tt1", "bad id"]))


class InData(unittest.TestCase):
    """Audit cases checked against the committed dataset."""

    @classmethod
    def setUpClass(cls):
        cls.m = {m["tmdb_id"]: m for m in catalog.load(pipeline.CATALOG)}

    def check(self, tid, tag, present=True):
        if tid not in self.m:
            return
        (self.assertIn if present else self.assertNotIn)(tag, self.m[tid]["vibes"], self.m[tid]["title"])

    def test_cases(self):
        if not self.m:
            self.skipTest("no dataset")
        self.check(27414, "action", False)          # Silent Night, Deadly Night (1984)
        self.check(16716, "hallmark", False)        # A Christmas Carol (1999), TNT
        self.check(13382, "musical")                # Rudolph (1964), via curation
        self.check(9479, "horror", False)           # The Nightmare Before Christmas
        self.check(9479, "stop-motion")             # The Nightmare Before Christmas
        self.check(11661, "history")                # Joyeux Noel
        self.check(562, "crime")                    # Die Hard
        self.check(627471, "sequel", False)         # Christmas 9 to 5 (not a part 5)
        self.check(772, "sequel")                   # Home Alone 2
        self.check(13376, "hanukkah")               # Eight Crazy Nights
        self.check(28904, "dogs")                   # The Dog Who Saved Christmas
        self.check(927, "dogs", False)              # Gremlins (a mogwai isn't a pet dog)
        self.check(883936, "lgbtq")                 # Under the Christmas Tree (TMDB has no LGBT keyword)
        self.check(15250, "black-leads")            # This Christmas (hand-picked)
        self.check(744939, "latino-leads")          # Feliz NaviDAD (hand-picked)
        self.check(1581, "swap")                    # The Holiday
        self.check(1588626, "time-loop")            # In a Holidaze
        self.check(1585, "time-loop", False)        # It's a Wonderful Life
        self.check(1573, "faith", False)            # Die Hard 2 ("church" keyword)
        self.check(840430, "tearjerker")            # The Holdovers
        self.check(916053, "tearjerker", False)     # Something from Tiffany's


class SiteLabels(unittest.TestCase):
    def test_every_tag_has_a_label_title_and_row(self):
        from npp import site
        rows = [v for _, tags_ in site.VIBE_ROWS for v in tags_]
        self.assertEqual(sorted(rows), sorted(tags.ALL))
        self.assertEqual(set(site.VIBE_LABELS), set(tags.ALL))
        self.assertEqual(set(site.VIBE_TITLES), set(tags.ALL))

    def test_advisory_line(self):
        from npp import site
        self.assertEqual(site.advisory_line({"certification": "PG-13", "advisories": ["Language", "Some Violence"]}),
                         "Rated PG-13 for language and some violence.")
        self.assertEqual(site.advisory_line({"advisories": ["Language"]}), "Content: language.")

    def test_release_line_on_movie_page(self):
        from npp import site
        self.assertEqual(set(tags.RELEASE_LABELS), {"theatrical", "tv", "streaming", "video"})
        from tests.test_site import fixture
        elf = catalog.build_record(fixture("tmdb_elf.json"))
        elf["release"] = "theatrical"
        self.assertIn("Released in theaters", site.movie_page(elf))
