"""Rules built after the Dec 11, 2026 audit, once Brent agreed to them (docs/audit-2026-12-11/phase8-follow-up.md).

- Hand-picked titles (curation "include_titles"): a premiere nobody could look up a TMDB id for is found by title.
- R1: how a movie premiered follows its corrected release type (finding F-05).
- R6: a wide cinema date wins over an earlier limited run or event (finding F-15).
- R8: "Not enough ratings yet" in place of a Picks Score that rests on a handful of votes (finding F-17).
- The backup trigger for the data refresh (finding F-02): tools/refresh_nudge.py, run by the TV airings workflow.
- Two debuts: a movie that streams first and reaches TV days later (or the reverse) shows both dates (premiere "then").
"""
import copy
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from npp import airings, catalog, info_pages, new_pages, pipeline, quiz, score, seasons, site, tags
from tests.helpers import drift_tolerant, fixture
from tools import refresh_nudge
from tools.audit import streaming_first

ROOT = Path(__file__).resolve().parents[1]


def us(*rels):
    """TMDB details with these US releases: (type, day) or (type, day, note)."""
    return {"release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [
        {"type": r[0], "release_date": r[1] + "T00:00:00.000Z", "note": r[2] if len(r) > 2 else ""} for r in rels]}]}}


class HandPickedTitles(unittest.TestCase):
    ITEMS = [{"title": "A Very Merry Detour", "year": 2026, "source": "https://example.org"},
             {"title": "Letters From Christmas Past", "aka": ["Letters From My Christmas Past"], "year": 2026,
              "source": "https://example.org"}]

    def test_an_exact_title_match_in_its_year_is_picked(self):
        found = {"A Very Merry Detour": [{"id": 5, "title": "A Very Merry Detour", "release_date": "2026-12-12"},
                                         {"id": 6, "title": "A Very Merry Detour 2", "release_date": "2026-12-12"}],
                 "Letters From My Christmas Past": [{"id": 9, "title": "Letters from My Christmas Past",
                                                     "release_date": "2026-12-13"}]}
        asked = []

        def search(title, year):
            asked.append((title, year))
            return found.get(title, [])
        self.assertEqual(pipeline.pick_titles(self.ITEMS, search, exclude=set()),
                         {5: "A Very Merry Detour", 9: "Letters From Christmas Past"})
        self.assertIn(("Letters From Christmas Past", 2026), asked)   # the main title is tried first

    def test_a_title_tmdb_does_not_have_yet_is_skipped_and_an_excluded_one_is_never_picked(self):
        search = lambda title, year: [{"id": 5, "title": "A Very Merry Detour", "release_date": "2026-12-12"}] \
            if title == "A Very Merry Detour" else []
        self.assertEqual(pipeline.pick_titles(self.ITEMS, search, exclude={5}), {})

    def test_a_picked_title_is_published_without_a_christmas_word(self):
        def rec(tid, title):
            return {"tmdb_id": tid, "title": title, "original_title": "", "year": 2026, "overview": "", "popularity": 1.0,
                    "keywords": [], "vibes": [], "ratings": {}, "held": True}
        recs = [rec(1, "A Very Merry Detour"), rec(2, "A Very Merry Summer"), rec(3, "Letters from My Christmas Past")]
        pipeline.finalise(recs, {"require_christmas_mention": True, "include_titles": self.ITEMS}, {"lists": []})
        self.assertEqual([r["featured"] for r in recs], [True, False, True])

    def test_every_curation_entry_names_a_year_and_a_source(self):
        for item in pipeline.load_curation().get("include_titles", []):
            with self.subTest(item.get("title")):
                self.assertTrue(item["title"] and isinstance(item["year"], int))
                self.assertTrue(item["source"].startswith("https://") and item["why"])
                self.assertNotRegex(item["source"], r"imdb\.com|omdbapi\.com|fandom\.com")


class PremiereFollowsRelease(unittest.TestCase):
    """R1. Before it, 298 published movies said "made for TV" and "premiered in theaters" at once."""

    def aligned(self, how, release, where=None, pinned=False, **extra):
        r = {"premiere": {"date": "2026-11-26", "how": how, "where": where, **extra}, "release": release}
        tags.align_premiere(r, pinned=pinned)
        return r["premiere"]

    def test_a_cinema_date_on_a_tv_or_video_movie_takes_that_type(self):
        self.assertEqual(self.aligned("theaters", "tv")["how"], "tv")
        self.assertEqual(self.aligned("theaters", "video")["how"], "video")
        self.assertEqual(self.aligned("theaters", "tv")["tmdb_how"], "theaters")

    def test_an_unconfirmed_cinema_date_has_no_type(self):
        p = self.aligned("theaters", None, digital="2027-01-05")
        self.assertIsNone(p["how"])
        self.assertNotIn("digital", p)
        r = {"premiere": p, "providers": {}, "year": 2026}
        self.assertIsNone(seasons.in_theaters(r, date(2026, 12, 1)))   # nothing says "In theaters now"
        self.assertEqual(seasons.premiere_label(r, date(2026, 12, 1)), "Nov 26")

    def test_a_real_cinema_release_is_left_alone(self):
        self.assertEqual(self.aligned("theaters", "theatrical"), {"date": "2026-11-26", "how": "theaters", "where": None})

    def test_a_digital_date_on_a_tv_movie_is_a_tv_premiere_unless_it_names_a_streaming_service(self):
        self.assertEqual(self.aligned("streaming", "tv", "Lifetime")["how"], "tv")
        self.assertEqual(self.aligned("streaming", "tv")["how"], "tv")
        for service in ("Hallmark+", "Hallmark Movies Now", "Great American Pure Flix", "Netflix", "Streaming"):
            self.assertEqual(self.aligned("streaming", "tv", service)["how"], "streaming", service)

    def test_a_disc_date_and_a_pinned_premiere_are_left_alone(self):
        self.assertEqual(self.aligned("video", "tv")["how"], "video")
        self.assertEqual(self.aligned("theaters", "tv", pinned=True)["how"], "theaters")

    def test_running_it_twice_changes_nothing_and_the_release_type_still_reads_tmdbs_own_type(self):
        r = {"premiere": {"date": "2011-11-24", "how": "theaters", "where": None}, "genres": ["TV Movie"], "vibes": [],
             "year": 2011, "runtime": 26, "ratings": {}}
        r["release"] = tags.release_type(r)
        tags.align_premiere(r)
        once = copy.deepcopy(r)
        r["release"] = tags.release_type(r)
        tags.align_premiere(r)
        self.assertEqual(r, once)
        self.assertEqual((r["release"], r["premiere"]["how"]), ("tv", "tv"))
        # a low-vote 1990s "cinema" date stays unknown on every pass, and becomes theatrical once it has the votes
        old = {"premiere": {"date": "1999-12-10", "how": "theaters", "where": None}, "genres": [], "vibes": [],
               "year": 1999, "runtime": 90, "ratings": {"tmdb": {"value": 6.0, "votes": 9}}}
        for _ in range(2):
            old["release"] = tags.release_type(old)
            tags.align_premiere(old)
            self.assertEqual((old["release"], old["premiere"]["how"]), (None, None))
        old["ratings"]["tmdb"]["votes"] = 400
        old["release"] = tags.release_type(old)
        tags.align_premiere(old)
        self.assertEqual((old["release"], old["premiere"]), ("theatrical", {"date": "1999-12-10", "how": "theaters", "where": None}))


@drift_tolerant
class PremiereFollowsReleaseInTheCatalog(unittest.TestCase):
    """The rule on the real catalog. A per-movie data check: it fails in PR CI, and only warns during a refresh
    (one odd new TMDB entry must not stop the day's data). Each test makes one assertion so the warning works."""

    @classmethod
    def setUpClass(cls):
        path = ROOT / "data" / "movies.json"
        if not path.exists():
            raise unittest.SkipTest("licensed data missing: python tools/licensed_data.py pull")
        cls.cur = pipeline.load_curation()
        cls.records = copy.deepcopy(json.loads(path.read_text()))
        pipeline.finalise(cls.records, cls.cur)

    def test_no_published_movie_says_two_things_about_how_it_premiered(self):
        pinned = {k for k, v in self.cur["facts"].items() if isinstance(v, dict) and "premiere" in v}
        odd = []
        for r in self.records:
            p = r.get("premiere") or {}
            if not r.get("featured") or not p.get("how") or str(r["tmdb_id"]) in pinned:
                continue
            want = {"theatrical": "theaters"}.get(r["release"], r["release"])
            # the only disagreements left are the ones the rule leaves alone on purpose
            if not (p["how"] == want
                    or p["how"] == "video"                                   # a disc date
                    or (p["how"] == "streaming" and (r["release"] is None    # a late digital re-release
                                                     or p.get("where")))):   # or a named streaming service
                odd.append(f"{r['title']} ({r.get('year')}): premiered {p['how']}, release {r['release']}")
        self.assertEqual(odd, [])

    def test_no_tv_special_is_in_theaters(self):
        odd = [r["title"] for r in self.records
               if r.get("featured") and seasons.in_theaters(r, date(2026, 12, 11)) and r["release"] != "theatrical"]
        self.assertEqual(odd, [])


class PremiereSentence(unittest.TestCase):
    def test_a_network_name_that_ends_in_a_period_gets_one_period(self):
        # after the Dec 11 refresh Mickey's Home Alone read "Premiered Nov 26, 2026 on Disney Jr.."
        m = {"premiere": {"date": "2026-11-26", "how": "tv", "where": "Disney Jr."}, "year": 2026}
        self.assertEqual(seasons.premiere_sentence(m, date(2026, 12, 11)), "Premiered Nov 26, 2026 on Disney Jr.")
        m["premiere"]["where"] = "Hallmark Channel"
        self.assertEqual(seasons.premiere_sentence(m, date(2026, 12, 11)), "Premiered Nov 26, 2026 on Hallmark Channel.")
        home = {"home_premiere": {"date": "2023-11-14", "how": "tv", "where": "Nick Jr.", "country": None}}
        self.assertEqual(site.home_premiere_sentence(home), "First aired Nov 14, 2023 on Nick Jr.")


class WideOverLimited(unittest.TestCase):
    """R6. TMDB types: 2 limited cinema, 3 cinema, 4 digital, 5 disc, 6 TV."""

    def test_the_wide_date_wins_over_a_premiere_night_or_a_limited_run(self):
        p = catalog._premiere(us((3, "2000-12-12", "premiere"), (3, "2000-12-22"), (4, "2001-06-01")))
        self.assertEqual(p, {"date": "2000-12-22", "how": "theaters", "where": None, "limited": "2000-12-12",
                             "digital": "2001-06-01"})
        p = catalog._premiere(us((2, "2019-11-01"), (3, "2019-11-22")))
        self.assertEqual((p["date"], p["limited"]), ("2019-11-22", "2019-11-01"))
        p = catalog._premiere(us((2, "1946-12-20"), (3, "1947-01-07")))   # opened wide early the next year
        self.assertEqual(p["date"], "1947-01-07")

    def test_a_limited_run_is_the_premiere_when_it_is_all_there_is(self):
        self.assertEqual(catalog._premiere(us((2, "2019-11-01"))), {"date": "2019-11-01", "how": "theaters", "where": None})
        self.assertEqual(catalog._premiere(us((3, "2019-11-01", "limited")))["date"], "2019-11-01")

    def test_the_date_stays_when_it_reached_tv_or_digital_before_the_wide_date(self):
        p = catalog._premiere(us((2, "2019-11-01"), (4, "2019-11-15", "Netflix"), (3, "2019-11-22")))
        self.assertEqual((p["date"], p["how"]), ("2019-11-01", "theaters"))
        self.assertNotIn("limited", p)

    def test_a_wide_date_years_later_is_a_re_release(self):
        p = catalog._premiere(us((2, "1954-10-14"), (3, "2024-12-01")))
        self.assertEqual(p["date"], "1954-10-14")
        p = catalog._premiere(us((3, "2019-11-22"), (3, "2024-12-01", "re-release")))
        self.assertEqual(p, {"date": "2019-11-22", "how": "theaters", "where": None})

    def test_a_wide_date_more_than_six_months_later_is_a_re_release_even_the_next_year(self):
        # The Dec 11 refresh moved an unpublished 1966 film 417 days; Brent approved the cap Dec 11.
        p = catalog._premiere(us((2, "1966-11-01"), (3, "1967-12-22")))
        self.assertEqual(p["date"], "1966-11-01")
        self.assertNotIn("limited", p)
        p = catalog._premiere(us((2, "2019-11-01"), (3, "2020-04-30")))   # 181 days: still the opening
        self.assertEqual((p["date"], p["limited"]), ("2020-04-30", "2019-11-01"))

    def test_tv_and_disc_premieres_are_untouched(self):
        p = catalog._premiere(us((6, "2019-11-01", "Hallmark Channel"), (3, "2019-11-22")))
        self.assertEqual(p, {"date": "2019-11-01", "how": "tv", "where": "Hallmark Channel"})
        self.assertEqual(catalog._premiere(us((5, "2019-11-01")))["how"], "video")


class NotEnoughRatings(unittest.TestCase):
    """R8. The score is still worked out and still orders the lists; only the printed number goes."""

    def movie(self, votes, **ratings):
        m = catalog.build_record(fixture("tmdb_elf.json") | {"vote_count": votes, "vote_average": 6.4})
        m["ratings"] = {"tmdb": {"value": 6.4, "votes": votes}, **ratings}
        pipeline.finalise([m], {"launch_limit": None})
        return m

    def test_the_floor(self):
        floor = score.SHOW_MIN_VOTES
        self.assertFalse(score.enough_ratings({"tmdb": {"value": 6.4, "votes": floor - 1}}))
        self.assertTrue(score.enough_ratings({"tmdb": {"value": 6.4, "votes": floor}}))
        self.assertTrue(score.enough_ratings({"tmdb": {"value": 6.4, "votes": 3}, "rt": {"value": 80}}))   # critics count
        self.assertFalse(score.enough_ratings({}))
        self.assertFalse(score.enough_ratings(None))

    def test_the_movie_page_says_so_in_place_of_the_number(self):
        few = self.movie(7)
        self.assertIsNotNone(few["score"]["picks"])   # still scored, still ranked
        self.assertTrue(seasons.few_ratings(few))
        html = site.movie_page(few, "Dec 1, 2026")
        self.assertIn("Not enough ratings yet", html)
        self.assertIn("Only 7 people have rated it on TMDB so far", html)
        self.assertNotIn('class="pnum"', html)
        self.assertNotIn("Low confidence", html)
        self.assertNotIn("Audience-only", html)        # no number shown, so no note about what it is based on

        known = self.movie(400)
        self.assertFalse(seasons.few_ratings(known))
        html = site.movie_page(known, "Dec 1, 2026")
        self.assertIn('class="pnum"', html)
        self.assertNotIn("Not enough ratings yet", html)

    def test_a_movie_with_no_score_keeps_its_own_label(self):
        none = self.movie(0)
        self.assertIsNone(none["score"]["picks"])
        self.assertFalse(seasons.few_ratings(none))
        self.assertIn("Not scored yet", site.movie_page(none, "Dec 1, 2026"))

    def test_the_matcher_gets_a_flag_and_uses_the_same_words(self):
        rows = quiz.rows([self.movie(7), self.movie(400)])
        self.assertEqual([r.get("lo") for r in rows], [1, None])
        self.assertIsNotNone(rows[0]["s"])   # the engine still ranks by it
        js = (ROOT / "site" / "match.js").read_text()
        self.assertIn('"Not enough ratings yet"', js)
        self.assertNotIn("Picks Score ${cc.m.s}.</p>", js)

    def test_how_we_score_explains_it(self):
        html = info_pages.score_page()
        self.assertIn("Not enough ratings yet", html)
        self.assertIn(f"{score.SHOW_MIN_VOTES} TMDB votes", html)
        self.assertNotIn("{min_votes}", html)


class TwoDebuts(unittest.TestCase):
    """Brent, Dec 11 2026: when a movie streams first and airs on TV days later, show both dates, the first one as
    the premiere. The second debut is premiere "then", hand-entered from the network's own page."""

    TODAY = date(2026, 12, 11)
    GAF = {"date": "2026-12-04", "how": "streaming", "where": "Great American Pure Flix",
           "then": {"date": "2026-12-06", "how": "tv", "where": "Great American Family"}}
    HALLMARK = {"date": "2026-12-12", "how": "tv", "where": "Hallmark Channel",
                "then": {"date": "2026-12-13", "how": "streaming", "where": "Hallmark+"}}

    def movie(self, premiere, **extra):
        return {"id": "m1", "tmdb_id": 1, "title": "Movie 1", "year": 2026, "release_date": premiere["date"], "lang": "en",
                "premiere": copy.deepcopy(premiere), "score": {"picks": None, "confidence": "low"}, "popularity": 1,
                "providers": {}, "runtime": 90, **extra}

    def test_the_second_line_reads_the_same_before_and_after_the_day(self):
        self.assertEqual(seasons.then_sentence(self.movie(self.GAF)), "TV premiere Dec 6, 2026 on Great American Family.")
        self.assertEqual(seasons.then_sentence(self.movie(self.HALLMARK)), "Streaming from Dec 13, 2026 on Hallmark+.")
        self.assertEqual(seasons.premiere_sentence(self.movie(self.GAF), self.TODAY),
                         "Premiered Dec 4, 2026 on Great American Pure Flix.")   # the first date stays the premiere

    def test_one_debut_or_a_broken_second_one_adds_no_line(self):
        one = {"date": "2026-12-04", "how": "tv", "where": "Hallmark Channel"}
        self.assertEqual(seasons.then_sentence(self.movie(one)), "")
        for bad in ({"date": "2026-12-06", "how": "tv"}, {"date": "soon", "how": "tv", "where": "CBS"},
                    {"date": "2026-12-06", "how": "theaters", "where": "AMC"}, "Dec 6"):
            self.assertEqual(seasons.then_sentence(self.movie(one | {"then": bad})), "", bad)
        self.assertEqual(seasons.then_sentence({"premiere": None}), "")

    def test_the_movie_page_shows_both_dates(self):
        m = catalog.build_record(fixture("tmdb_elf.json"))
        pipeline.finalise([m], {"launch_limit": None})
        m |= {"year": 2026, "release_date": "2026-12-04", "premiere": copy.deepcopy(self.GAF)}
        html = site.movie_page(m, "Dec 11, 2026", today=self.TODAY)
        self.assertIn("Premiered Dec 4, 2026 on Great American Pure Flix.<br>TV premiere Dec 6, 2026 on Great American "
                      "Family.</p>", html)
        del m["premiere"]["then"]
        html = site.movie_page(m, "Dec 11, 2026", today=self.TODAY)
        self.assertIn("Premiered Dec 4, 2026 on Great American Pure Flix.</p>", html)
        self.assertNotIn("TV premiere", html)

    def test_the_card_answers_to_both_filter_chips(self):
        self.assertIn('data-how="streaming tv"', site.release_card(self.movie(self.GAF, poster=None), self.TODAY))
        self.assertIn('data-how="tv streaming"', site.release_card(self.movie(self.HALLMARK, poster=None), self.TODAY))
        css = (ROOT / "site" / "style.css").read_text()
        for how in ("theaters", "tv", "streaming"):
            self.assertIn(f".card:not([data-how~={how}])", css)     # one word of the list, not the whole value
            self.assertNotIn(f"[data-how={how}]", css)
        # the TV chip is offered when the only TV debuts are second ones
        cinema = self.movie({"date": "2026-11-25", "how": "theaters", "where": None})
        self.assertIn('id="how-tv"', new_pages.how_filter([self.movie(self.GAF), cinema]))
        self.assertEqual(new_pages.how_filter([self.movie({"date": "2026-12-04", "how": "streaming", "where": "Netflix"}),
                                               self.movie({"date": "2026-12-05", "how": "streaming", "where": "Hulu"})]), "")

    def test_the_tv_guide_gets_the_tv_day_not_the_streaming_day(self):
        days = [date(2026, 12, d) for d in range(4, 15)]
        rows = airings.from_tmdb([self.movie(self.GAF), self.movie(self.HALLMARK)], days)
        self.assertEqual([(r["network"], r["et"][:10], r["premiere"]) for r in rows],
                         [("Great American Family", "2026-12-06", True), ("Hallmark Channel", "2026-12-12", True)])

    def test_a_listing_on_either_network_matches_the_movie(self):
        gaf = self.movie(self.GAF, title="A Christmas Wish")
        other = self.movie({"date": "2025-12-01", "how": "tv", "where": "Lifetime"}, id="m2", tmdb_id=2,
                           title="A Christmas Wish", popularity=50)
        idx = airings.title_index([gaf, other])
        self.assertEqual(airings.match(["A Christmas Wish"], idx, network="Great American Family")[0]["id"], "m1")
        self.assertEqual(airings.match(["A Christmas Wish"], idx, network="Lifetime")[0]["id"], "m2")

    def test_the_streaming_first_premiere_is_still_a_great_american_movie(self):
        r = {"tmdb_id": 1, "title": "Movie 1", "year": 2026, "genres": ["TV Movie"], "keywords": [], "production_companies": [],
             "premiere": copy.deepcopy(self.GAF)}
        self.assertIn("gaf", tags.derive(r))
        self.assertEqual(tags.release_type(r, {"gaf"}), "tv")

    def test_a_fact_with_a_broken_second_debut_is_refused(self):
        def apply(premiere):
            r = {"tmdb_id": 1, "title": "Movie 1", "year": 2026}
            pipeline.apply_facts(r, {"premiere": premiere, "source": "https://example.org"})
            return r
        self.assertEqual(apply(self.GAF)["premiere"], self.GAF)
        self.assertEqual(apply(self.HALLMARK)["premiere"]["then"]["where"], "Hallmark+")
        first = {k: v for k, v in self.GAF.items() if k != "then"}
        for bad in ({"date": "2026-12-06", "how": "streaming", "where": "GFAM+"},              # the premiere's own kind
                    {"date": "2026-12-03", "how": "tv", "where": "Great American Family"},     # before the premiere
                    {"date": "2026-12-06", "how": "tv", "where": ""},                          # no network
                    {"date": "2026-12-06", "how": "theaters", "where": "AMC"},                 # not a second home debut
                    {"date": "2026-12-06", "how": "tv", "where": "CBS", "time": "8p"},         # an unknown key
                    {"date": "2026-12-06", "how": "tv"}):
            with self.assertRaises(ValueError, msg=bad):
                apply(first | {"then": bad})

    def test_every_second_debut_in_curation_is_well_formed_and_sourced(self):
        facts = pipeline.load_curation()["facts"]
        two = {k: v for k, v in facts.items() if isinstance(v, dict) and (v.get("premiere") or {}).get("then")}
        self.assertGreaterEqual(len(two), 18)
        for key, fact in two.items():
            with self.subTest(key):
                pipeline.apply_facts({"tmdb_id": int(key), "title": "", "year": 2026}, fact)   # raises when malformed
                self.assertRegex(fact["source"], r"greatamericanfamily\.com|hallmarkchannel\.com")   # the network's own page
                self.assertLessEqual((date.fromisoformat(fact["premiere"]["then"]["date"])
                                      - date.fromisoformat(fact["premiere"]["date"])).days, 7)


class StreamingFirstScript(unittest.TestCase):
    """tools/audit/streaming_first.py reads the network's lineup page; a made-up page in the same shape stands in."""

    PAGE = """<html><style>p{color:red}</style><body><h1>The 2026 lineup</h1>
    <p><b>A Made Up Christmas</b>, starring Some One and Any Body, World Premiere, streaming Thursday, December 3,
    Great American Pure Flix, premiering Great American Family and GFAM+, Saturday, December 5 (8p).</p>
    <p><b>Comma Inside Christmas,</b> starring Some One, World Premiere Friday, December 11, Great American Pure Flix,
    premiering Great American Family and GFAM+, Sunday, December 13 (8p).</p>
    <p><b>Only On TV Christmas</b>, starring Some One, premiering Great American Family and GFAM+, Saturday,
    December 19 (8p).</p>
    <p><b>Backwards Christmas</b>, starring Some One, World Premiere, streaming Thursday, December 10, Great American
    Pure Flix, premiering Great American Family and GFAM+, Saturday, December 5 (8p).</p></body></html>"""

    def test_it_reads_only_entries_that_state_both_dates_in_order(self):
        self.assertEqual(streaming_first.slate(" ".join(self.PAGE.split())),
                         {"A Made Up Christmas": ("2026-12-03", "2026-12-05"),
                          "Comma Inside Christmas": ("2026-12-11", "2026-12-13")})

    def test_a_title_matches_only_that_years_movie_by_exact_title_or_alias(self):
        movies = [{"tmdb_id": 1, "title": "A Made-Up Christmas", "year": 2026},
                  {"tmdb_id": 2, "title": "Comma Inside Christmas", "year": 2025},
                  {"tmdb_id": 3, "title": "Punctuation Party", "year": 2026}]
        hits = streaming_first.match(["A Made Up Christmas", "Comma Inside Christmas"], movies, {"3": ["Comma Inside Christmas"]})
        self.assertEqual({t: m["tmdb_id"] for t, m in hits.items()}, {"A Made Up Christmas": 1, "Comma Inside Christmas": 3})

    def test_the_fact_it_writes_passes_the_curation_check(self):
        fact = streaming_first.fact("2026-12-03", "2026-12-05", "A Made Up Christmas")
        self.assertEqual(fact["premiere"], {"date": "2026-12-03", "how": "streaming", "where": "Great American Pure Flix",
                                            "then": {"date": "2026-12-05", "how": "tv", "where": "Great American Family"}})
        self.assertEqual(fact["source"], "https://www.greatamericanfamily.com/2026/")
        r = {"tmdb_id": 1, "title": "A Made Up Christmas", "year": 2026}
        pipeline.apply_facts(r, fact)
        self.assertEqual(r["premiere"]["then"]["date"], "2026-12-05")


class RefreshNudge(unittest.TestCase):
    """F-02: GitHub never fired the refresh's own schedule on the new repo, so the airings workflow starts it."""
    DEC = datetime(2026, 12, 12, 10, 41, tzinfo=timezone.utc)

    def run_at(self, hours_ago, now=None, **kw):
        at = (now or self.DEC) - timedelta(hours=hours_ago)
        return {"created_at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "completed", "conclusion": "success", **kw}

    def test_december_is_daily(self):
        self.assertFalse(refresh_nudge.due([self.run_at(1.3)], self.DEC))    # the refresh ran on its own this morning
        self.assertFalse(refresh_nudge.due([self.run_at(19)], self.DEC))
        self.assertTrue(refresh_nudge.due([self.run_at(25)], self.DEC))      # yesterday's was the last one
        self.assertTrue(refresh_nudge.due([], self.DEC))

    def test_a_failed_run_does_not_count_and_a_running_one_does(self):
        failed = self.run_at(2, conclusion="failure")
        self.assertTrue(refresh_nudge.due([failed, self.run_at(30)], self.DEC))
        self.assertFalse(refresh_nudge.due([failed, self.run_at(6)], self.DEC))
        self.assertFalse(refresh_nudge.due([self.run_at(0.1, status="in_progress", conclusion=None)], self.DEC))
        self.assertFalse(refresh_nudge.due([self.run_at(0.1, status="queued", conclusion=None)], self.DEC))

    def test_the_rest_of_the_year_is_weekly(self):
        jan = datetime(2027, 1, 18, 10, 41, tzinfo=timezone.utc)
        self.assertFalse(refresh_nudge.due([self.run_at(7 * 24, now=jan)], jan))
        self.assertTrue(refresh_nudge.due([self.run_at(9 * 24, now=jan)], jan))

    def test_it_never_fails_the_airings_run(self):
        with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "", "GITHUB_TOKEN": ""}):
            self.assertEqual(refresh_nudge.main([]), 0)
        with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "t"}), \
                mock.patch.object(refresh_nudge, "api", side_effect=OSError("network down")):
            self.assertEqual(refresh_nudge.main([]), 0)

    def test_it_starts_the_refresh_on_main_only_when_due(self):
        calls = []

        def api(method, path, token, body=None):
            calls.append((method, path, body))
            return {"workflow_runs": []} if method == "GET" else {}
        with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "t"}), \
                mock.patch.object(refresh_nudge, "api", side_effect=api):
            refresh_nudge.main([])
        self.assertEqual(calls[-1], ("POST", "/repos/o/r/actions/workflows/refresh.yml/dispatches", {"ref": "main"}))

    def test_the_airings_workflow_runs_it_with_the_right_permission(self):
        wf = (ROOT / ".github" / "workflows" / "airings.yml").read_text()
        self.assertIn("actions: write", wf)
        self.assertIn("python tools/refresh_nudge.py", wf)
        self.assertIn("workflow_dispatch", (ROOT / ".github" / "workflows" / "refresh.yml").read_text())

    def run_main(self, api, argv_extra=()):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nudge.jsonl"
            with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "t"}), \
                    mock.patch.object(refresh_nudge, "api", side_effect=api):
                self.assertEqual(refresh_nudge.main(["--out", str(out), *argv_extra]), 0)
            return json.loads(out.read_text().strip().splitlines()[-1])

    def test_it_reports_for_brent_when_the_refresh_did_not_start_on_its_own(self):
        # F-14, Brent approved Dec 11: the alert for a refresh that does not start.
        line = self.run_main(lambda m, p, t, b=None: {"workflow_runs": []} if m == "GET" else {})
        self.assertEqual((line["action"], line["status"], line["needs_brent"]), ("started", "partial", True))
        line = self.run_main(mock.Mock(side_effect=OSError("network down")))
        self.assertEqual((line["action"], line["status"], line["needs_brent"]), ("failed", "failed", True))

    def test_it_stays_quiet_when_the_refresh_started_on_its_own(self):
        recent = datetime.now(timezone.utc) - timedelta(hours=2)
        run = {"created_at": recent.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "completed", "conclusion": "success"}
        line = self.run_main(lambda m, p, t, b=None: {"workflow_runs": [run]})
        self.assertEqual((line["action"], line["status"], line["needs_brent"]), ("not_needed", "ok", False))

    def test_the_airings_workflow_posts_the_alert(self):
        wf = (ROOT / ".github" / "workflows" / "airings.yml").read_text()
        self.assertIn('refresh_nudge.py --out "$RUNNER_TEMP/nudge.jsonl"', wf)
        self.assertIn('--job "Refresh backup"', wf)
        self.assertIn("--attention-if needs_brent", wf)


if __name__ == "__main__":
    unittest.main()
