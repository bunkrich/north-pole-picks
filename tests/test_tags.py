"""Category rules (npp/tags.py). Each case is a real mislabel from the Dec 6 2026 audit, cut down to the fields
that decide it, plus checks against the committed dataset."""
import unittest

from npp import catalog, pipeline, site, tags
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
        rows = [v for _, tags_ in site.VIBE_ROWS for v in tags_]
        self.assertEqual(sorted(rows), sorted(tags.ALL))
        self.assertEqual(set(site.VIBE_LABELS), set(tags.ALL))
        self.assertEqual(set(site.VIBE_TITLES), set(tags.ALL))

    def test_advisory_line(self):
        self.assertEqual(site.advisory_line({"certification": "PG-13", "advisories": ["Language", "Some Violence"]}),
                         "Rated PG-13 for language and some violence.")
        self.assertEqual(site.advisory_line({"advisories": ["Language"]}), "Content: language.")

    def test_release_line_on_movie_page(self):
        self.assertEqual(set(tags.RELEASE_LABELS), {"theatrical", "tv", "streaming", "video"})
        from tests.test_site import fixture
        elf = catalog.build_record(fixture("tmdb_elf.json"))
        elf["release"] = "theatrical"
        self.assertIn("Released in theaters", site.movie_page(elf))


class FilterAudit20261207Rules(unittest.TestCase):
    """Positive and negative regression tests for every rule change from the Dec 7 2026 full filter audit."""

    def test_romance_kw_drops_generic_romance(self):
        # A horror/drama with stray TMDB keyword "romance" is not a romance; holiday romance keywords still match
        self.assertNotIn("romance", tags.derive(movie(genres=["Horror"], keywords=["romance"])))
        self.assertIn("romance", tags.derive(movie(genres=["Drama"], keywords=["christmas romance"])))

    def test_is_concert_excludes_animation_and_pure_music_docs(self):
        # Animated special with Music genre is NOT a concert; pure music documentary is documentary, not concert
        anim = movie(title="Mickey's Christmas Sing-Along", genres=["Animation", "Music", "Family"])
        self.assertFalse(catalog.is_concert(anim))
        self.assertNotIn("concert", tags.derive(anim))
        doc = movie(title="Dreaming of a Jewish Christmas", genres=["Documentary", "Music"])
        self.assertFalse(catalog.is_concert(doc))
        v_doc = tags.derive(doc)
        self.assertIn("documentary", v_doc)
        self.assertNotIn("concert", v_doc)
        # Real concert / variety specials still match concert and exclude musical/documentary
        live = movie(title="Pentatonix: A Not So Silent Night", genres=["Music", "Documentary"],
                     keywords=["concert", "tv special"])
        self.assertTrue(catalog.is_concert(live))
        v_live = tags.derive(live)
        self.assertIn("concert", v_live)
        self.assertNotIn("documentary", v_live)
        self.assertNotIn("musical", v_live)

    def test_concert_rule_finds_ballets_and_specials_but_not_films(self):
        # Dec 8 2026: filmed ballets, TV music specials and choirs, calibrated on the hand-added "concert" tags
        yes = [movie(title="The Nutcracker", genres=["Music", "Fantasy"], keywords=["ballet", "nutcracker"]),
               movie(title="The Hard Nut", genres=["Drama", "Music"], keywords=["ballet", "nutcracker"]),
               movie(title="Kenny & Dolly: A Christmas to Remember", genres=["Music", "TV Movie"]),
               movie(title="The Carpenters at Christmas", genres=["Music"]),
               movie(title="Royal Ballet & Opera 2026/27: The Nutcracker"),
               movie(title="Christmas in Rockefeller Center 2026", genres=["Family"]),
               movie(title="Christmas with Snoop", genres=["TV Movie"], keywords=["tv special"]),
               movie(title="A Nonsense Christmas", genres=["Comedy"], keywords=["variety special"])]
        for m in yes:
            self.assertIn("concert", tags.derive(m), m["title"])
        no = [movie(title="The Nutcracker and the Four Realms", genres=["Family", "Fantasy", "Adventure"]),
              movie(title="A Nutcracker Christmas", genres=["Drama", "Family", "TV Movie", "Romance"], keywords=["ballet"]),
              movie(title="Barbie in the Nutcracker", genres=["Animation", "Family"], keywords=["ballet"]),
              movie(title="Dancing the Nutcracker: Inside the Royal Ballet", genres=["Documentary"], keywords=["ballet"]),
              movie(title="Christmas Wafer", genres=["Family", "TV Movie", "Music"]),
              movie(title="A Smoky Mountain Christmas", genres=["Music", "Fantasy", "TV Movie"]),
              movie(title="Doctor Who: The Next Doctor", genres=["Science Fiction", "TV Movie"], keywords=["christmas special"])]
        for m in no:
            self.assertNotIn("concert", tags.derive(m), m["title"])
        # A hand-picked musical or documentary stays one: the rule never puts "concert" next to it
        wiggles = movie(title="The Wiggles: Go Santa Go", genres=["Family", "Music"], certification="G")
        self.assertEqual(set(tags.derive(wiggles, ["musical"])) & {"concert", "musical"}, {"musical"})
        self.assertNotIn("concert", tags.derive(movie(genres=[], keywords=["christmas special"]), ["documentary"]))

    def test_musical_text_rejects_school_musical_and_musical_celebration(self):
        self.assertNotIn("musical", tags.derive(movie(overview="Kids stage a school musical before Christmas.")))
        self.assertNotIn("musical", tags.derive(movie(overview="Join hosts for a musical christmas celebration.")))
        self.assertNotIn("musical", tags.derive(movie(overview="A magical musical journey through classic songs.")))
        self.assertIn("musical", tags.derive(movie(overview="An animated musical about a young reindeer.")))
        self.assertIn("musical", tags.derive(movie(overview="A spirited musical adaptation of Dickens.")))

    def test_tearjerker_guards_nonhuman_dying_and_carol_funerals(self):
        # Non-human dying and Christmas Carol funeral scenes are not tearjerkers
        self.assertNotIn("tearjerker", tags.derive(movie(genres=["Drama"], overview="The town evergreens are dying.")))
        self.assertNotIn("tearjerker", tags.derive(movie(genres=["Drama"], overview="He tries to save a dying parish.")))
        carol_funeral = movie(genres=["Drama"], title="A Christmas Carol",
                              overview="Scrooge witnesses his own lonely funeral and mourns his past.")
        self.assertNotIn("tearjerker", tags.derive(carol_funeral))
        # Genuine illness/grief still triggers tearjerker (including Alzheimer's / terminal diagnosis)
        self.assertIn("tearjerker", tags.derive(movie(genres=["Drama"], keywords=["alzheimer's disease"])))
        self.assertIn("tearjerker", tags.derive(movie(genres=["Drama"], overview="After a terminal diagnosis, she returns home.")))

    def test_spooky_ghost_story_guard_on_carol(self):
        carol = movie(genres=["Drama", "Family"], title="A Christmas Carol", keywords=["ghost story", "scrooge"])
        self.assertNotIn("spooky", tags.derive(carol))
        non_carol = movie(genres=["Drama"], title="Winter Manor", keywords=["ghost story"])
        self.assertIn("spooky", tags.derive(non_carol))

    def test_kids_rule_excludes_adult_shows_and_live_action_tv_networks(self):
        # Concerts, documentaries, adult animation, curated romance, and live-action Hallmark/Lifetime/GAF stay out of kids
        self.assertNotIn("kids", tags.derive(movie(genres=["Family", "Music"], keywords=["concert"], certification="G")))
        self.assertNotIn("kids", tags.derive(movie(genres=["Family", "Documentary"], certification="G")))
        self.assertNotIn("kids", tags.derive(movie(genres=["Animation", "Comedy"], keywords=["adult animation"])))
        self.assertNotIn("kids", tags.derive(movie(genres=["Family", "TV Movie"], certification="G",
                                                   premiere={"how": "tv", "where": "Hallmark Channel"})))
        self.assertNotIn("kids", tags.derive(movie(genres=["Family"], certification="G"), ["romance"]))
        # Animated Hallmark special and puppet kids' specials still qualify for kids
        self.assertIn("kids", tags.derive(movie(genres=["Animation", "Family"],
                                                premiere={"how": "tv", "where": "Hallmark Channel"})))
        self.assertIn("kids", tags.derive(movie(genres=["Family", "Comedy"], keywords=["muppets"])))
        # Removing family via curation prevents unrated horror from skipping grown-ups
        slasher = movie(genres=["Horror", "Family"], certification=None)
        self.assertIn("grown-ups", tags.derive(slasher, ["-family"]))
        self.assertNotIn("kids", tags.derive(slasher, ["-family"]))

    def test_date_night_and_cozy_exclusions(self):
        # date-night excludes history, action, documentary, concert, short, animated, scary, family, kids
        self.assertNotIn("date-night", tags.derive(movie(genres=["Romance", "History"])))
        self.assertNotIn("date-night", tags.derive(movie(genres=["Romance", "Action"])))
        self.assertNotIn("date-night", tags.derive(movie(genres=["Romance", "Documentary"])))
        self.assertNotIn("date-night", tags.derive(movie(genres=["Romance"], runtime=20)))
        self.assertIn("date-night", tags.derive(movie(genres=["Romance", "Comedy"], runtime=95)))

    def test_made_for_tv_romances_are_not_date_night_unless_hand_picked(self):
        """Brent, Dec 8 2026: TV romances were 72% of Date night and buried The Holiday and Love Actually."""
        hallmark = movie(genres=["Romance", "Comedy"], premiere={"how": "tv", "where": "Hallmark Channel"})
        tv_movie = movie(genres=["Romance", "TV Movie"])
        netflix = movie(genres=["Romance", "Comedy", "TV Movie"], premiere={"how": "streaming", "where": "Netflix"})
        for m in (hallmark, tv_movie):
            v = tags.derive(m)
            self.assertNotIn("date-night", v)
            self.assertIn("romance", v)                      # still on Romance
        self.assertIn("cozy", tags.derive(hallmark))         # and on Cozy
        self.assertIn("date-night", tags.derive(netflix))    # a streaming original stays
        self.assertIn("date-night", tags.derive(hallmark, ["date-night"]))   # curation puts one back
        # cozy excludes history (e.g., WWII dramas on Hallmark)
        self.assertNotIn("cozy", tags.derive(movie(genres=["Drama", "War"],
                                                   premiere={"how": "tv", "where": "Hallmark Channel"})))
        self.assertIn("cozy", tags.derive(movie(genres=["Romance", "Comedy"],
                                                premiere={"how": "tv", "where": "Hallmark Channel"})))

    def test_santa_excludes_secret_santa_and_place_names(self):
        self.assertNotIn("santa", tags.derive(movie(overview="Coworkers run an office Secret Santa exchange.")))
        self.assertNotIn("santa", tags.derive(movie(keywords=["secret santa"])))
        self.assertNotIn("santa", tags.derive(movie(overview="She travels to Santa Fe and Santa Barbara for Christmas.")))
        self.assertIn("santa", tags.derive(movie(overview="Saint Nick arrives on Christmas Eve.")))
        self.assertIn("santa", tags.derive(movie(overview="Les enfants écrivent au Père Noël.")))

    def test_carol_separates_adaptations_from_metaphors_and_carol_songs(self):
        self.assertNotIn("carol", tags.derive(movie(genres=["Documentary"], title="The Story of A Christmas Carol")))
        self.assertNotIn("carol", tags.derive(movie(overview="The story behind the beloved Christmas carol Silent Night.")))
        self.assertNotIn("carol", tags.derive(movie(overview="A modern-day Scrooge learns to love Christmas.")))
        self.assertNotIn("carol", tags.derive(movie(overview="She is a Scrooge-like boss who hates parties.")))
        self.assertIn("carol", tags.derive(movie(title="A Sesame Street Christmas Carol")))
        self.assertIn("carol", tags.derive(movie(title="We're Scrooged")))
        self.assertIn("carol", tags.derive(movie(overview="Visited by the Ghosts of Christmas Past and Future.")))

    def test_royal_excludes_idioms_and_place_names(self):
        self.assertNotIn("royal", tags.derive(movie(genres=["Romance"], overview="She searches for her Prince Charming.")))
        self.assertNotIn("royal", tags.derive(movie(genres=["Romance"], overview="A visit to Prince Edward Island.")))
        self.assertNotIn("royal", tags.derive(movie(genres=["Romance"], overview="Two pop royalty stars reunite.")))
        self.assertIn("royal", tags.derive(movie(genres=["Romance"], overview="She falls for a crown prince at the palace.")))

    def test_story_regex_expansions(self):
        # fake-dating
        self.assertIn("fake-dating", tags.derive(movie(overview="She agrees to pose as the girlfriend for Christmas.")))
        self.assertIn("fake-dating", tags.derive(movie(overview="He hires an actress to play his fiancée for the holidays.")))
        self.assertIn("fake-dating", tags.derive(movie(overview="They pretend that they are still happily married.")))
        # swap
        self.assertIn("swap", tags.derive(movie(keywords=["house swapping"])))
        self.assertIn("swap", tags.derive(movie(overview="Two sisters trade their lives for a week.")))
        # time-loop
        self.assertIn("time-loop", tags.derive(movie(keywords=["time jump"])))
        self.assertIn("time-loop", tags.derive(movie(overview="A clock sends her 70 years into the past.")))
        self.assertIn("time-loop", tags.derive(movie(overview="She travels from 1947 to 2023.")))
        # snowed-in
        self.assertIn("snowed-in", tags.derive(movie(overview="An ice storm knocks out power across the lodge.")))
        self.assertIn("snowed-in", tags.derive(movie(overview="A huge storm suddenly traps them in the cabin.")))
        # dogs & pets
        self.assertIn("dogs", tags.derive(movie(overview="A retired K-9 officer saves Christmas.")))
        self.assertIn("dogs", tags.derive(movie(overview="She opens a cozy cat café before Christmas.")))
        self.assertNotIn("dogs", tags.derive(movie(overview="He runs a Christmas hot dog stand.")))
        # true-story
        self.assertIn("true-story", tags.derive(movie(genres=["Drama"], overview="Inspired by real-life events in 1944.")))
        self.assertNotIn("true-story", tags.derive(movie(genres=["Documentary"], overview="Based on a true story.")))
        # sequel (title, original_title, dash, overview)
        self.assertIn("sequel", tags.derive(movie(title="All I Want for Christmas 2 - The Magic Time Machine")))
        self.assertIn("sequel", tags.derive(movie(title="The Christmas Family", original_title="Familien Jul 2")))
        self.assertIn("sequel", tags.derive(movie(overview="In this sequel to the beloved holiday hit...")))
        self.assertNotIn("sequel", tags.derive(movie(title="Christmas 9 to 5")))
        # stop-motion, faith, lgbtq
        self.assertIn("stop-motion", tags.derive(movie(overview="A charming stop-motion holiday adventure.")))
        self.assertIn("faith", tags.derive(movie(keywords=["faith-based movie"])))
        self.assertIn("lgbtq", tags.derive(movie(keywords=["drag queen"])))

    def test_origins_and_release_type_fixes(self):
        # Direct-to-video movie with stray "hallmark" keyword does NOT get hallmark
        dtv = movie(keywords=["hallmark"], premiere={"date": "2018-11-06", "how": "video", "where": None})
        self.assertNotIn("hallmark", tags.derive(dtv))
        # Hallmark Productions counts as a Hallmark studio
        self.assertIn("hallmark", tags.derive(movie(studios=["Hallmark Productions"])))
        # Streaming platform original tagged "TV Movie" by TMDB still resolves to "streaming"
        hulu_tv = movie(genres=["TV Movie", "Comedy"], year=2023,
                        premiere={"date": "2023-11-17", "how": "streaming", "where": "Hulu"})
        self.assertEqual(tags.release_type(hulu_tv), "streaming")
        # Direct-to-video keyword resolves to "video" instead of theatrical
        dtv_kw = movie(year=2010, keywords=["direct to video"],
                       premiere={"date": "2010-11-23", "how": "theaters", "where": None},
                       ratings={"tmdb": {"value": 6.0, "votes": 200}})
        self.assertEqual(tags.release_type(dtv_kw), "video")
        # Yearless movie with a noisy theatrical premiere needs votes to count as theatrical
        yearless = movie(year=None, premiere={"date": "2020-12-01", "how": "theaters", "where": None},
                         ratings={"tmdb": {"value": 5.0, "votes": 3}})
        self.assertIsNone(tags.release_type(yearless))
        # Broadcaster fallback yields "tv" when premiere is absent
        self.assertEqual(tags.release_type(movie(broadcaster=["BBC One"])), "tv")



class TopFiveHundredAuditRules(unittest.TestCase):
    """Dec 10 2026 top-500 tag audit (docs/TAG-AUDIT-2026-12-10.md): three patterns the rules missed."""

    def test_nativity_stories_are_faith(self):
        self.assertIn("faith", tags.derive(movie(title="Nativity!", overview="A teacher directs the school play.")))
        self.assertIn("faith", tags.derive(movie(overview="Back home, she plans to revive the town's live nativity.")))
        self.assertIn("faith", tags.derive(movie(overview="A donkey carries Mary to Bethlehem for the birth of Jesus.")))
        # Bethlehem, Pennsylvania is a town; a nativity figurine is a plot device, not a Nativity story
        self.assertNotIn("faith", tags.derive(movie(overview="Snowed in near Bethlehem, PA, a new mom finds love.")))
        self.assertNotIn("faith", tags.derive(movie(
            overview="The children break a Nativity scene figurine from their father's collection.")))
        # concerts and documentaries that mention the Nativity aren't Nativity stories
        self.assertNotIn("faith", tags.derive(movie(genres=["Documentary"], overview="The history of the nativity story.")))

    def test_rankin_bass_specials_are_musicals(self):
        rb = ["Rankin/Bass Productions"]
        self.assertIn("musical", tags.derive(movie(genres=["Animation", "Family", "TV Movie"], studios=rb)))
        # Festival of Family Classics cartoons (A Christmas Tree, 1972) aren't TV-movie specials
        self.assertNotIn("musical", tags.derive(movie(genres=["Animation", "Family", "Fantasy"], studios=rb)))
        self.assertNotIn("musical", tags.derive(movie(genres=["Animation", "TV Movie"], studios=["Hanna-Barbera"])))

    def test_franchise_sequels_need_the_same_network(self):
        def rec(i, title, year, where):
            return movie(tmdb_id=i, title=title, year=year, premiere={"date": f"{year}-12-01", "how": "tv", "where": where})
        records = [rec(1, "A Godwink Christmas", 2018, "Hallmark Movies & Mysteries"),
                   rec(2, "A Godwink Christmas: Meant For Love", 2019, "Hallmark Movies & Mysteries"),
                   rec(3, "Elf", 2003, None), rec(4, "Elf: The Musical", 2017, None),          # no network: no guess
                   rec(5, "Scrooge", 1951, "Theaters"), rec(6, "Scrooge", 1970, "Theaters"),
                   rec(7, "Scrooge: A Christmas Carol", 2022, "Theaters"),                    # two "Scrooge"s
                   rec(8, "A Godwink Christmas: Miracle of Love", 2021, "Hallmark Movies & Mysteries")]
        self.assertEqual(tags.franchise_sequels(records, {"8": ["-sequel"]}), 1)
        self.assertEqual([r["tmdb_id"] for r in records if "sequel" in r["vibes"]], [2])
