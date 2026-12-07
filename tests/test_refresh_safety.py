"""Dec 7 audit: things that made the daily refresh lose data or fail outright (no network)."""
import json
import os
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from npp import catalog, pipeline
from npp.__main__ import main
from npp.http import Http, HttpError, _retry_after
from npp.sources import OMDb, Wikidata
from tests.helpers import fixture


class OmdbCacheLife(unittest.TestCase):
    def test_rated_answers_last_the_month_unrated_ones_two_days(self):
        self.assertEqual(OMDb.cache_life({"Response": "True", "imdbRating": "7.0"}), float("inf"))
        self.assertEqual(OMDb.cache_life({"Response": "True", "imdbRating": "N/A"}), OMDb.UNRATED_TTL)
        self.assertEqual(OMDb.cache_life({"Response": "False", "Error": "Error getting data."}), OMDb.UNRATED_TTL)

    def test_stale_unrated_answer_is_asked_again(self):
        with tempfile.TemporaryDirectory() as d:
            http = Http(Path(d), ttl_seconds=30 * 24 * 3600)
            url = "https://www.omdbapi.com/?i=tt1"
            http._write_cache(url, {"Response": "True", "imdbRating": "N/A"})
            old = time.time() - 3 * 24 * 3600
            for f in Path(d).iterdir():
                os.utime(f, (old, old))
            self.assertIsNone(http._read_cache(url, OMDb.cache_life))       # 3 days old: re-ask
            http._write_cache(url, {"Response": "True", "imdbRating": "7.1"})
            for f in Path(d).iterdir():
                os.utime(f, (old, old))
            self.assertIsNotNone(http._read_cache(url, OMDb.cache_life))    # rated: still good

    def test_outage_stops_omdb_for_the_run_instead_of_failing_it(self):
        class Down:
            def get_json(self, *a, **k):
                raise HttpError(503, "https://www.omdbapi.com/")
        o = OMDb("key", Down())
        self.assertIsNone(o.by_imdb_id("tt1"))
        self.assertFalse(o.enabled)
        self.assertIn("503", o.stopped)


class HttpRetries(unittest.TestCase):
    def test_read_timeout_is_retried(self):
        calls = []

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"ok": 1}'

        def urlopen(req, timeout):
            calls.append(1)
            if len(calls) == 1:
                raise TimeoutError("The read operation timed out")
            return Resp()
        with patch("urllib.request.urlopen", urlopen), patch("time.sleep"):
            self.assertEqual(Http().get_json("https://example.org/x"), {"ok": 1})
        self.assertEqual(len(calls), 2)

    def test_retry_after_dates_do_not_crash(self):
        self.assertEqual(_retry_after("Wed, 21 Oct 2026 07:28:00 GMT", 4), 4)
        self.assertEqual(_retry_after("3", 4), 3)
        self.assertEqual(_retry_after(None, 4), 4)


class WikidataBatches(unittest.TestCase):
    def test_a_failed_batch_does_not_stop_the_rest(self):
        class Flaky:
            def get_json(self, url, params, headers):
                if '"tt0000001"' in params["query"]:
                    raise urllib.error.URLError("timed out")
                return {"results": {"bindings": [{"imdb": {"value": "tt9000000"}, "by": {"value": "x/Q105584"},
                                                  "score": {"value": "90%"}}]}}
        w = Wikidata(Flaky())
        w.BATCH = 1
        self.assertEqual(w.critics(["tt0000001", "tt9000000"]), {"tt9000000": {"rt": 90}})
        self.assertIn("URLError", w.failed)


class StaleTmdbId(unittest.TestCase):
    def test_a_deleted_tmdb_id_is_skipped_and_logged(self):
        elf = fixture("tmdb_elf.json")
        curation = {"keywords": [], "include": [elf["id"], 999999999], "exclude": [], "min_runtime": 0}

        def details(tid):
            if tid == 999999999:
                raise HttpError(404, "https://api.themoviedb.org/3/movie/999999999")
            return elf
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
            patch.object(pipeline, "OMDb") as omdb,
            patch.object(pipeline, "Wikidata") as wiki,
        ):
            tmdb.return_value.discover.return_value = []
            tmdb.return_value.details.side_effect = details
            tmdb.return_value.http.live_requests = 0
            omdb.return_value.by_imdb_id.return_value = None
            omdb.return_value.enabled, omdb.return_value.stopped = True, None
            omdb.return_value.http.live_requests = 0
            wiki.return_value.critics.return_value, wiki.return_value.failed = {}, None
            wiki.return_value.broadcasters.return_value, wiki.return_value.broadcaster_failed = {}, None
            catalog.save(pipeline.CATALOG, [])
            main(["fetch"])
            titles = [r["title"] for r in catalog.load(pipeline.CATALOG)]
            run = json.loads(pipeline.RUNLOG.read_text())
        self.assertEqual(titles, [elf["title"]])
        self.assertEqual(run["tmdb_gone"], [999999999])
        self.assertEqual(run["status"], "partial")


if __name__ == "__main__":
    unittest.main()
