"""Best-of lists: title matching, the Buzz bonus, Secretly Christmas routing, and the refresh lookup."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from npp import catalog, lists, pipeline
from npp.__main__ import main
from npp.score import BUZZ_MAX, buzz, catalog_means, score
from tests.helpers import fixture

DATA = Path(__file__).resolve().parent.parent / "data"


def rec(tid, title, year, overview="", pop=1.0, **extra):
    return {"tmdb_id": tid, "title": title, "original_title": extra.pop("original_title", title), "year": year,
            "overview": overview, "popularity": pop, "keywords": [], "vibes": [], "ratings": {}, **extra}


def lists_of(*lists_):
    return {"lists": [{"id": f"l{i}", "items": items, **opts} for i, (items, opts) in enumerate(lists_)]}


class Matching(unittest.TestCase):
    def test_norm_ignores_punctuation_articles_and_brand_prefixes(self):
        self.assertEqual(lists.norm("Kiss Kiss, Bang Bang"), lists.norm("Kiss Kiss Bang Bang"))
        self.assertEqual(lists.norm("Dr. Seuss' The Grinch"), lists.norm("The Grinch"))
        self.assertEqual(lists.norm("Miracle on 34th St."), lists.norm("Miracle on 34th Street"))
        self.assertEqual(lists.norm("A Very Harold & Kumar Christmas"), lists.norm("A Very Harold and Kumar Christmas"))

    def test_norm_keeps_non_latin_titles(self):
        key = lists.norm("東京ゴッドファーザーズ")
        self.assertTrue(key.startswith("東京"))   # accents/voicing marks fold away, letters stay
        self.assertNotEqual(key, lists.norm("Tokyo Godfathers"))

    def test_year_picks_the_right_remake_and_tolerates_one_year(self):
        recs = [rec(1, "Miracle on 34th Street", 1947), rec(2, "Miracle on 34th Street", 1994, pop=50)]
        lists.apply(recs, lists_of(([{"title": "Miracle on 34th Street", "year": 1948}], {})))
        self.assertEqual(recs[0].get("lists"), ["l0"])
        self.assertNotIn("lists", recs[1])

    def test_pinned_id_beats_a_different_tmdb_title(self):
        recs = [rec(13188, "Scrooge", 1951), rec(17979, "A Christmas Carol", 2009)]
        lists.apply(recs, lists_of(([{"title": "A Christmas Carol", "year": 1951, "tmdb": 13188}], {})))
        self.assertEqual(recs[0]["lists"], ["l0"])
        self.assertNotIn("lists", recs[1])

    def test_original_title_matches(self):
        recs = [rec(5, "Merry Christmas", 2005, original_title="Joyeux Noël")]
        lists.apply(recs, lists_of(([{"title": "Joyeux Noel", "year": 2005}], {})))
        self.assertEqual(recs[0]["lists"], ["l0"])

    def test_missing_skipped_and_coverage_only_lists(self):
        recs = [rec(1, "Elf", 2003)]
        data = lists_of(([{"title": "Elf", "year": 2003}, {"title": "Brazil", "year": 1985},
                          {"title": "Gasman", "year": 1998, "skip": "short film"}], {}),
                        ([{"title": "Elf", "year": 2003}], {"coverage_only": True}))
        missing, matched = lists.apply(recs, data)
        self.assertEqual([m["title"] for m in missing], ["Brazil"])
        self.assertEqual(matched, {1})
        self.assertEqual(recs[0]["lists"], ["l0"])   # the coverage-only list doesn't count

    def test_pick_requires_the_same_title(self):
        results = [{"id": 1, "title": "Evil Dead II", "vote_count": 9000}, {"id": 2, "title": "The Dead", "vote_count": 300}]
        self.assertEqual(lists.pick(results, "The Dead"), 2)
        self.assertIsNone(lists.pick(results[:1], "The Dead"))


class Buzz(unittest.TestCase):
    RATINGS = {"imdb": {"value": 7.0, "votes": 50000}, "tmdb": {"value": 7.0, "votes": 5000}}

    def test_curve(self):
        self.assertEqual(buzz(0, 20), 0)
        self.assertEqual(buzz(20, 20), BUZZ_MAX)
        self.assertAlmostEqual(buzz(5, 20), BUZZ_MAX / 2)
        self.assertEqual(buzz(3, 0), 0)

    def test_bonus_only_ever_adds_and_caps_at_100(self):
        means = catalog_means([{"ratings": self.RATINGS}])
        base = score(self.RATINGS, means)
        boosted = score(self.RATINGS, means, 20, 20)
        self.assertNotIn("buzz", base)
        self.assertEqual(boosted["picks"], min(100, base["picks"] + BUZZ_MAX))
        self.assertEqual(boosted["buzz"], {"lists": 20, "of": 20, "bonus": BUZZ_MAX})
        top = {"imdb": {"value": 10, "votes": 9_000_000}, "tmdb": {"value": 10, "votes": 900_000}, "rt": {"value": 100}}
        self.assertLessEqual(score(top, means, 20, 20)["picks"], 100)

    def test_lists_alone_never_make_a_score(self):
        self.assertIsNone(score({}, {}, 20, 20)["picks"])


class Publishing(unittest.TestCase):
    CUR = {"secretly_christmas": {}, "require_christmas_mention": True, "launch_limit": None}

    def test_listed_movie_without_a_christmas_mention_goes_to_secretly_christmas(self):
        recs = [rec(1, "Kiss Kiss Bang Bang", 2005, "A thief poses as an actor in Los Angeles."),
                rec(2, "Elf", 2003, "Buddy, raised by Santa's elves at the North Pole."),
                rec(3, "Some Thriller", 2001, "No holiday here.")]
        data = lists_of(([{"title": "Kiss Kiss Bang Bang", "year": 2005}, {"title": "Elf", "year": 2003}], {}))
        pipeline.finalise(recs, self.CUR, data)
        by = {r["tmdb_id"]: r for r in recs}
        self.assertTrue(by[1]["secretly"] and by[1]["featured"])
        self.assertFalse(by[2]["secretly"])
        self.assertTrue(by[2]["featured"])
        self.assertFalse(by[3]["featured"])   # not on any list, no mention: still held back for review

    def test_hand_approved_movies_keep_their_place(self):
        recs = [rec(9, "Approved Pick", 2010, "Snow.")]
        data = lists_of(([{"title": "Approved Pick", "year": 2010}], {}))
        pipeline.finalise(recs, {**self.CUR, "approved": {"9": "Approved Pick"}}, data)
        self.assertFalse(recs[0]["secretly"])
        self.assertTrue(recs[0]["featured"])


class RefreshLookup(unittest.TestCase):
    def test_list_titles_the_keywords_missed_are_found_by_search(self):
        elf = fixture("tmdb_elf.json")
        brazil = {**elf, "id": 68, "title": "Brazil", "original_title": "Brazil", "release_date": "1985-02-20",
                  "runtime": 132, "external_ids": {"imdb_id": "tt0088846"}}
        short = {**elf, "id": 70, "title": "Gasman", "original_title": "Gasman", "release_date": "1998-01-01", "runtime": 15}
        hidden = {**elf, "id": 71, "title": "Female Trouble", "original_title": "Female Trouble",
                  "release_date": "1974-10-04", "runtime": 89, "external_ids": {"imdb_id": "tt0072979"}}
        details = {elf["id"]: elf, 68: brazil, 70: short, 71: hidden}
        data = lists_of(([{"title": "Elf", "year": 2003}, {"title": "Brazil", "year": 1985},
                          {"title": "Gasman", "year": 1998},
                          {"title": "Female Trouble", "year": 1974, "imdb": "tt0072979"}], {}))
        curation = {"keywords": [], "include": [elf["id"]], "exclude": [], "min_runtime": 20}
        searches = {"Brazil": [{"id": 68, "title": "Brazil", "release_date": "1985-02-20", "vote_count": 2000}],
                    "Gasman": [{"id": 70, "title": "Gasman", "release_date": "1998-01-01", "vote_count": 10}]}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pipeline, "CATALOG", Path(tmp) / "movies.json"),
            patch.object(pipeline, "RUNLOG", Path(tmp) / "runs.jsonl"),
            patch.object(pipeline, "CHANGES", Path(tmp) / "changes.json"),   # never the real data files
            patch.object(pipeline, "LEAVING", Path(tmp) / "leaving.json"),
            patch.object(pipeline, "CACHE", Path(tmp) / "cache"),
            patch.dict("os.environ", {"SA_RAPIDAPI_KEY": ""}),
            patch.object(pipeline, "load_curation", return_value=curation),
            patch.object(pipeline.lists, "load", return_value=data),
            patch.object(pipeline, "TMDB") as tmdb,
            patch.object(pipeline, "OMDb") as omdb,
            patch.object(pipeline, "Wikidata") as wiki,
        ):
            tmdb.return_value.discover.return_value = []
            tmdb.return_value.details.side_effect = lambda tid: details[tid]
            tmdb.return_value.search.side_effect = lambda title, year=None: searches.get(title, [])
            tmdb.return_value.find_imdb.side_effect = lambda imdb: [{"id": 71, "title": "Female Trouble"}] if imdb == "tt0072979" else []
            tmdb.return_value.http.live_requests = 0
            omdb.return_value.by_imdb_id.return_value = None
            omdb.return_value.enabled, omdb.return_value.stopped = False, None
            omdb.return_value.http.live_requests = 0
            wiki.return_value.critics.return_value, wiki.return_value.failed = {}, None
            wiki.return_value.broadcasters.return_value = {}
            wiki.return_value.broadcaster_failed = None
            catalog.save(pipeline.CATALOG, [])
            main(["fetch"])
            titles = {r["title"] for r in catalog.load(pipeline.CATALOG)}
            run = json.loads(pipeline.RUNLOG.read_text())
        self.assertIn("Brazil", titles)
        self.assertIn("Female Trouble", titles)            # found through its IMDb id pin
        self.assertNotIn("Gasman", titles)                 # a 15-minute short isn't added
        self.assertEqual(run["list_titles_added"], 2)
        self.assertEqual(run["missing_titles"], ["Gasman (1998)"])   # and the run log says so


class CommittedData(unittest.TestCase):
    def test_lists_file_is_valid_and_stores_no_rankings(self):
        data = lists.load()
        self.assertGreaterEqual(len(lists.scoring_lists(data)), 20)
        for L in data["lists"]:
            self.assertTrue(L["url"].startswith("https://"), L["id"])
            for i in L["items"]:
                self.assertLessEqual(set(i), {"title", "year", "tmdb", "imdb", "skip"}, L["id"])

    def test_every_list_movie_we_have_is_published(self):
        records = json.loads((DATA / "movies.json").read_text())
        pipeline.finalise(records, pipeline.load_curation())
        hidden = [(r["title"], r["year"]) for r in records if r.get("lists") and not r.get("featured")]
        self.assertEqual(hidden, [], "movies named on best-of lists but not published")


if __name__ == "__main__":
    unittest.main()
