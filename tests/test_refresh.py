import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from npp import catalog, pipeline
from npp.__main__ import main
from npp.score import score_all
import contextlib

from tests.helpers import fixture, imdb_on


class RefreshTests(unittest.TestCase):
    def refresh(self, imdb_response=None, wiki_response=None, imdb_id="tt0319343", saved_ratings=None,
                drop_cert=False, critics_failed=None, nets=None, imdb=False):
        with imdb_on() if imdb else contextlib.nullcontext():
            return self._refresh(imdb_response, wiki_response, imdb_id, saved_ratings, drop_cert, critics_failed, nets)

    def _refresh(self, imdb_response, wiki_response, imdb_id, saved_ratings, drop_cert, critics_failed, nets):
        details = fixture("tmdb_elf.json")
        saved = catalog.build_record(details, fixture("ratings_elf.json"))
        if saved_ratings is not None:
            saved["ratings"] = saved_ratings
        if drop_cert:   # this fetch: TMDB no longer lists a US rating
            for country in details.get("release_dates", {}).get("results", []):
                for rel in country.get("release_dates", []):
                    rel["certification"] = ""
        details["external_ids"]["imdb_id"] = imdb_id
        details["vote_average"] = 7.8
        curation = {"keywords": [], "include": [details["id"]], "exclude": [], "min_runtime": 0}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pipeline, "CATALOG", Path(tmp) / "movies.json"),
            patch.object(pipeline, "RUNLOG", Path(tmp) / "runs.jsonl"),
            patch.object(pipeline, "CHANGES", Path(tmp) / "changes.json"),
            patch.object(pipeline, "LEAVING", Path(tmp) / "leaving.json"),
            patch.object(pipeline, "CACHE", Path(tmp) / "cache"),
            patch.dict("os.environ", {"SA_RAPIDAPI_KEY": ""}),
            patch.object(pipeline, "load_curation", return_value=curation),
            patch.object(pipeline.lists, "load", return_value={"lists": []}),
            patch.object(pipeline, "TMDB") as tmdb,
            patch.object(pipeline, "IMDbRatings") as imdb,
            patch.object(pipeline, "Wikidata") as wiki,
        ):
            tmdb.return_value.details.return_value = details
            tmdb.return_value.http.live_requests = 0
            imdb.return_value.ratings.return_value = {imdb_id: imdb_response} if imdb_response else {}
            imdb.return_value.failed = None if imdb_response else "HTTPError: 503"
            wiki.return_value.critics.return_value = wiki_response or {}
            wiki.return_value.broadcasters.return_value = nets or {}
            wiki.return_value.failed = critics_failed
            wiki.return_value.broadcaster_failed = None
            catalog.save(pipeline.CATALOG, [saved])
            main(["fetch"])
            return saved, catalog.load(pipeline.CATALOG)[0], json.loads(pipeline.RUNLOG.read_text())

    def test_outage_preserves_prior_sources_before_scoring(self):
        saved, updated, run = self.refresh(imdb=True)
        saved["ratings"]["tmdb"]["value"] = 7.8
        score_all([saved])
        self.assertEqual(updated["ratings"], saved["ratings"])
        self.assertEqual(updated["score"], saved["score"])
        self.assertEqual(run["ratings_retained"], 3)
        self.assertEqual(run["status"], "partial")
        self.assertTrue(run["imdb"].startswith("failed"))

    def test_current_sources_win_over_saved_values(self):
        response = {"value": 8.0, "votes": 42, "via": "imdb-dataset"}
        _, updated, run = self.refresh(response, {"tt0319343": {"rt": 90}}, imdb=True)
        self.assertEqual(updated["ratings"]["imdb"], {"value": 8.0, "votes": 42, "via": "imdb-dataset"})
        self.assertEqual(updated["ratings"]["rt"], {"value": 90, "via": "wikidata"})
        self.assertEqual(updated["ratings"]["metacritic"], {"value": 64, "via": "wikidata"})
        self.assertEqual(run["ratings_retained"], 1)
        self.assertEqual((run["imdb"], run["imdb_matched"], run["status"]), ("ok", 1, "ok"))

    def test_imdb_off_skips_the_dataset(self):
        response = {"value": 8.0, "votes": 42, "via": "imdb-dataset"}
        _, updated, run = self.refresh(response, {"tt0319343": {"rt": 90}})
        self.assertNotIn("imdb", updated["ratings"])
        self.assertEqual((run["imdb"], run["imdb_matched"], run["status"]), ("off", 0, "ok"))

    def test_corrected_imdb_identity_does_not_inherit_old_scores(self):
        _, updated, run = self.refresh(imdb_id="tt9999999")
        self.assertEqual(set(updated["ratings"]), {"tmdb"})
        self.assertEqual(run["ratings_retained"], 0)

    def test_old_omdb_values_are_never_carried_forward(self):
        old = {"tmdb": {"value": 6.6, "votes": 4100}, "imdb": {"value": 7.1, "votes": 312345},
               "rt": {"value": 85}, "metacritic": {"value": 64}}
        _, updated, run = self.refresh(saved_ratings=old)
        self.assertEqual(set(updated["ratings"]), {"tmdb"})
        self.assertEqual((run["ratings_retained"], run["unlicensed_dropped"]), (0, 3))


    def test_known_rating_survives_a_fetch_without_one(self):
        saved, updated, run = self.refresh(drop_cert=True)
        self.assertTrue(saved["certification"])
        self.assertEqual(updated["certification"], saved["certification"])
        self.assertEqual(run["certifications_retained"], 1)

    def test_rating_is_not_inherited_by_a_different_imdb_match(self):
        _, updated, _ = self.refresh(drop_cert=True, imdb_id="tt9999999")
        self.assertIsNone(updated["certification"])

    def test_broadcaster_still_fetched_when_critics_query_fails(self):
        _, updated, run = self.refresh(critics_failed="TimeoutError", nets={"tt0319343": ["Hallmark Channel"]})
        self.assertEqual(updated["broadcaster"], ["Hallmark Channel"])
        self.assertEqual((run["wikidata_broadcaster"], run["with_broadcaster"]), ("ok", 1))
        self.assertEqual(run["status"], "partial")

class IMDbDataset(unittest.TestCase):
    def test_parse_keeps_only_wanted_rows(self):
        from npp.sources import IMDbRatings
        lines = ["tt0319343\t7.1\t312345\n", "tt0000001\t5.7\t2100\n", "tt0099785\tbad\t1\n", "junk\n"]
        self.assertEqual(IMDbRatings.parse(lines, {"tt0319343", "tt0099785"}),
                         {"tt0319343": {"value": 7.1, "votes": 312345, "via": "imdb-dataset"}})

    def test_reads_the_gzip_and_never_raises(self):
        import gzip
        from npp.sources import IMDbRatings
        with tempfile.TemporaryDirectory() as tmp:
            src = IMDbRatings(Path(tmp))
            with gzip.open(src.path, "wt") as f:
                f.write("tconst\taverageRating\tnumVotes\ntt0319343\t7.1\t312345\n")
            self.assertEqual(src.ratings(["tt0319343"])["tt0319343"]["votes"], 312345)
            self.assertIsNone(src.failed)
            broken = IMDbRatings(Path(tmp) / "none", url="https://invalid.invalid/x.tsv.gz")
            self.assertEqual(broken.ratings(["tt0319343"]), {})
            self.assertTrue(broken.failed)


class FailedRunLog(unittest.TestCase):
    """A rejected refresh publishes nothing but still leaves an honest line in the run log."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / "runs.jsonl"
        self.patch = patch.object(pipeline, "RUNLOG", self.log)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def lines(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()]

    def test_validation_failure_turns_this_runs_line_into_failed(self):
        pipeline.append_run({"at": "2026-12-01T09:00:00+00:00", "status": "ok"})
        pipeline.append_run({"at": "2026-12-02T09:00:00+00:00", "status": "partial", "changed": 5})
        main(["fail", "validation failed"])
        old, new = self.lines()
        self.assertEqual(old["status"], "ok")                       # yesterday's run is untouched
        self.assertEqual((new["status"], new["fetched_status"], new["error"], new["changed"]),
                         ("failed", "partial", "validation failed", 5))

    def test_already_failed_line_keeps_its_error(self):
        pipeline.append_run({"status": "failed", "error": "HTTPError: 500"})
        main(["fail", "validation failed"])
        (entry,) = self.lines()
        self.assertEqual(entry["error"], "HTTPError: 500; validation failed")

    def test_new_adds_a_line_without_touching_the_previous_run(self):
        pipeline.append_run({"at": "2026-12-01T09:00:00+00:00", "status": "ok"})
        main(["fail", "--new", "publish failed"])
        old, new = self.lines()
        self.assertEqual(old, {"at": "2026-12-01T09:00:00+00:00", "status": "ok"})
        self.assertEqual((new["status"], new["error"]), ("failed", "publish failed"))
        self.assertIn("at", new)

    def test_failed_runs_never_set_the_sites_updated_date(self):
        pipeline.append_run({"at": "2026-12-01T09:00:00+00:00", "status": "ok"})
        main(["fail", "--new", "publish failed"])
        from npp import site
        self.assertEqual(site.data_updated(self.log), "Dec 1, 2026")
