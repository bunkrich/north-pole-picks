"""New releases TMDB hasn't keyworded yet (Dec 7 2026): title search hits, TV-schedule titles, runtimes."""
import json
import tempfile
import unittest
from pathlib import Path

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
