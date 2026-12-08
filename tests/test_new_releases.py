"""New releases TMDB hasn't keyworded yet (Dec 7 2026): title search hits, TV-schedule titles, runtimes."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from npp import pipeline


class NewReleaseHits(unittest.TestCase):
    def test_keeps_only_christmas_titles_or_plots_we_dont_have(self):
        results = [
            {"id": 1, "title": "Christmas in Canterbury", "overview": "A baker visits England."},
            {"id": 2, "title": "A Very Merry Detour", "overview": "Two strangers share a ride home for Christmas."},
            {"id": 3, "title": "Merry Go Round", "overview": "A summer fair romance."},          # no Christmas word
            {"id": 4, "title": "Mistletoe in Mexico", "overview": ""},
            {"id": 5, "title": "Christmas Already Here", "overview": ""},                     # already have it
            {"id": 6, "title": "Christmas Excluded", "overview": ""},                         # curation excluded
            {"id": 7, "title": "Christmas XXX", "overview": "", "adult": True},
        ]
        self.assertEqual(sorted(pipeline.new_release_hits(results, have={5}, exclude={6})), [1, 2, 4])

    def test_santa_the_saint_or_place_is_not_christmas(self):
        """Dec 8 2026: Santa Cecilia orchestra concerts, Santa Fe, Santana, Santander made the main list."""
        no = ["Wagner: La Valchiria", "At the End of the Santa Fe Trail", "Vem fan är Papi Santana?",
              "SANTANDER 2025", "Terra de Santa Cruz", "Santa Águeda", "Santano",
              "Fallen Angels by Noël Coward"]
        overviews = {"Wagner: La Valchiria": "The Orchestra of the Accademia Nazionale di Santa Cecilia performs."}
        for title in no:
            self.assertFalse(pipeline.mentions_christmas({"title": title, "overview": overviews.get(title, "")}), title)
        yes = ["Santa Claus Operation", "Santa's Slay", "Santas in the Barn", "Dear Santa", "Santa-N the Red Awakening",
               "Santaphobia", "Santa Fe Christmas"]   # the last one says Christmas anyway
        for title in yes:
            self.assertTrue(pipeline.mentions_christmas({"title": title, "overview": ""}), title)


class UnmatchedAiringTitles(unittest.TestCase):
    def test_reads_the_latest_run_and_skips_manual_rows(self):
        rows = [{"unmatched_titles": ["Old Movie · CBS · Dec 01 20:00"]},
                {"unmatched_titles": ["Christmas in Canterbury · Hallmark Channel · Dec 11 20:00",
                                      "Christmas in Canterbury · Hallmark Channel · Dec 14 18:00",
                                      "Frozen · Freeform · Dec 10 (manual)",
                                      "A Very Merry Detour · Lifetime · Dec 12 22:00"]}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "airings_runs.jsonl"
            path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            self.assertEqual(pipeline.unmatched_airing_titles(path),
                             ["Christmas in Canterbury", "A Very Merry Detour"])

    def test_a_missing_log_is_not_an_error(self):
        self.assertEqual(pipeline.unmatched_airing_titles(Path("/nonexistent/airings_runs.jsonl")), [])


class LongEnough(unittest.TestCase):
    def test_runtime_rules(self):
        self.assertTrue(pipeline.long_enough({"runtime": 84}, 20, 2026))
        self.assertFalse(pipeline.long_enough({"runtime": 9}, 20, 2026))
        # TMDB has no runtime until a new movie airs: this year's and next year's premieres stay
        self.assertTrue(pipeline.long_enough({"runtime": 0, "release_date": "2026-12-11"}, 20, 2026))
        self.assertTrue(pipeline.long_enough({"runtime": None, "release_date": "2027-11-20"}, 20, 2026))
        # an old entry with no runtime is still unknown, so it stays out as before
        self.assertFalse(pipeline.long_enough({"runtime": 0, "release_date": "2019-12-01"}, 20, 2026))
        self.assertFalse(pipeline.long_enough({"runtime": 0}, 20, 2026))


if __name__ == "__main__":
    unittest.main()


class TrailerFallback(unittest.TestCase):
    def test_english_first_then_any_language_then_teasers(self):
        from npp.catalog import _trailer
        v = lambda key, lang, typ="Trailer", official=True: {"key": key, "site": "YouTube", "type": typ,
                                                             "iso_639_1": lang, "official": official}
        self.assertEqual(_trailer({"videos": {"results": [v("fr1", "fr"), v("en1", "en", official=False)]}}), "en1")
        self.assertEqual(_trailer({"videos": {"results": [v("fr1", "fr"), v("clip", "en", "Clip")]}}), "fr1")
        self.assertEqual(_trailer({"videos": {"results": [v("tease", "en", "Teaser"), v("full", "en")]}}), "full")
        self.assertEqual(_trailer({"videos": {"results": [v("tease", "ja", "Teaser")]}}), "tease")
        self.assertIsNone(_trailer({"videos": {"results": [v("clip", "en", "Clip")]}}))


class HeldBackHits(unittest.TestCase):
    """Dec 8 2026: title-search hits with nothing behind them (yule logs, amateur uploads) are held off the site."""
    def bare(self, tid=1, title="The Swedish Llama Christmas Special", **extra):
        return {"tmdb_id": tid, "title": title, "imdb_id": None, "ratings": {"tmdb": {"value": None, "votes": 0}},
                "providers": {"link": "x", "flatrate": [], "rent": []}, "broadcaster": [], "studios": [], **extra}

    def test_a_bare_upload_is_not_vouched_for(self):
        self.assertFalse(pipeline.vouched_for(self.bare(), aired=set(), reviewed=set()))

    def test_any_one_signal_vouches(self):
        signals = [{"imdb_id": "tt1"}, {"ratings": {"tmdb": {"value": 6, "votes": 3}}},
                   {"providers": {"free": [{"name": "Tubi"}]}}, {"broadcaster": ["Lifetime"]},
                   {"studios": ["Hallmark Media"]}]
        for s in signals:
            self.assertTrue(pipeline.vouched_for(self.bare(**s), aired=set(), reviewed=set()), s)

    def test_a_tv_schedule_title_or_a_hand_review_vouches(self):
        r = self.bare(title="Love on the Christmas List")   # Lifetime premiere: no IMDb id or votes yet
        self.assertTrue(pipeline.vouched_for(r, aired={"love on the christmas list"}, reviewed=set()))
        self.assertTrue(pipeline.vouched_for(self.bare(tid=5), aired=set(), reviewed={5}))

    def test_aired_titles_reads_matched_and_unmatched_airings(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "airings.json"
            path.write_text(json.dumps({"airings": [{"title": "Snow Globe Town"}]}))
            with mock.patch.object(pipeline, "unmatched_airing_titles",
                                   return_value=["Mending Hearts for Christmas · Lifetime · Dec 12 20:00"]):
                self.assertEqual(pipeline.aired_titles(path), {"snow globe town", "mending hearts for christmas"})

    def test_held_movies_stay_off_the_site_unless_hand_picked(self):
        def rec(tid, held):
            r = {"tmdb_id": tid, "title": f"A Christmas Thing {tid}", "original_title": "", "year": 2026,
                 "overview": "", "popularity": 1.0, "keywords": [], "vibes": [], "ratings": {}}
            if held:
                r["held"] = True
            return r
        recs = [rec(1, True), rec(2, True), rec(3, False)]
        pipeline.finalise(recs, {"require_christmas_mention": True, "feature": {"2": "A Christmas Thing 2"}},
                          {"lists": []})
        self.assertEqual([r["featured"] for r in recs], [False, True, True])

    def test_run_log_names_held_hits(self):
        r = {**self.bare(tid=7), "held": True, "featured": False}
        e = pipeline.run_entry([], [r], {})
        self.assertTrue(any("1 new title-search hit(s) held back" in w and "Swedish Llama" in w
                            for w in e["warnings"]))
