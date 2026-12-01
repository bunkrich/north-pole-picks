import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from npp import catalog, pipeline
from npp.__main__ import main
from npp.score import score_all
from tests.helpers import fixture


class RefreshTests(unittest.TestCase):
    def refresh(self, omdb_response=None, wiki_response=None, imdb_id="tt0319343"):
        details = fixture("tmdb_elf.json")
        saved = catalog.build_record(details, fixture("omdb_elf.json"))
        saved["ratings"]["rt"]["via"] = "wikidata"
        details["external_ids"]["imdb_id"] = imdb_id
        details["vote_average"] = 7.8
        curation = {"keywords": [], "include": [details["id"]], "exclude": [], "min_runtime": 0}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(pipeline, "CATALOG", Path(tmp) / "movies.json"),
            patch.object(pipeline, "RUNLOG", Path(tmp) / "runs.jsonl"),
            patch.object(pipeline, "load_curation", return_value=curation),
            patch.object(pipeline, "TMDB") as tmdb,
            patch.object(pipeline, "OMDb") as omdb,
            patch.object(pipeline, "Wikidata") as wiki,
        ):
            tmdb.return_value.details.return_value = details
            tmdb.return_value.http.live_requests = 0
            omdb.return_value.by_imdb_id.return_value = omdb_response
            omdb.return_value.enabled = bool(omdb_response)
            omdb.return_value.stopped = None if omdb_response else "quota"
            omdb.return_value.http.live_requests = 0
            wiki.return_value.critics.return_value = wiki_response or {}
            wiki.return_value.failed = None
            catalog.save(pipeline.CATALOG, [saved])
            main(["fetch"])
            return saved, catalog.load(pipeline.CATALOG)[0], json.loads(pipeline.RUNLOG.read_text())

    def test_outage_preserves_prior_sources_before_scoring(self):
        saved, updated, run = self.refresh()
        saved["ratings"]["tmdb"]["value"] = 7.8
        score_all([saved])
        self.assertEqual(updated["ratings"], saved["ratings"])
        self.assertEqual(updated["score"], saved["score"])
        self.assertEqual(run["ratings_retained"], 3)
        self.assertEqual(run["status"], "partial")

    def test_current_sources_win_over_saved_values(self):
        response = {"imdbRating": "8.0", "imdbVotes": "42"}
        _, updated, run = self.refresh(response, {"tt0319343": {"rt": 90}})
        self.assertEqual(updated["ratings"]["imdb"], {"value": 8.0, "votes": 42})
        self.assertEqual(updated["ratings"]["rt"], {"value": 90, "via": "wikidata"})
        self.assertEqual(updated["ratings"]["metacritic"], {"value": 64})
        self.assertEqual(run["ratings_retained"], 1)

    def test_corrected_imdb_identity_does_not_inherit_old_scores(self):
        _, updated, run = self.refresh(imdb_id="tt9999999")
        self.assertEqual(set(updated["ratings"]), {"tmdb"})
        self.assertEqual(run["ratings_retained"], 0)
