"""The refresh safety net (Brent, Dec 9 2026): per-movie data checks warn during a refresh instead of blocking it."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from npp import pipeline
from tests.helpers import DRIFT_LOG_ENV, drift_tolerant


def run_sample() -> unittest.TestResult:
    # Defined here, not at module level, so the test runner doesn't collect the deliberately failing sample.
    @drift_tolerant
    class _Sample(unittest.TestCase):
        def test_drifted(self):
            self.assertIn("gaf", ["comedy"], "Christmas in Maple Hills")

        def test_fine(self):
            self.assertTrue(True)

    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(_Sample).run(result)
    return result


class DriftTolerant(unittest.TestCase):
    def test_hard_failure_without_the_refresh_env(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(DRIFT_LOG_ENV, None)
            result = run_sample()
        self.assertEqual((len(result.failures), len(result.skipped)), (1, 0))

    def test_logged_and_skipped_during_a_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "drift.txt"
            with patch.dict(os.environ, {DRIFT_LOG_ENV: str(log)}):
                result = run_sample()
            self.assertEqual((len(result.failures), len(result.skipped)), (0, 1))
            self.assertIn("_Sample.test_drifted:", log.read_text())
            self.assertIn("Christmas in Maple Hills", log.read_text())

    def test_note_drift_adds_it_to_the_last_run_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            runlog, drift = Path(tmp) / "runs.jsonl", Path(tmp) / "drift.txt"
            runlog.write_text(json.dumps({"status": "ok"}) + "\n" + json.dumps({"status": "ok", "warnings": ["w"]}) + "\n")
            with patch.object(pipeline, "RUNLOG", runlog):
                self.assertIsNone(pipeline.note_drift(drift))          # no file: nothing to note
                drift.write_text("A.test_x: gaf not found\n\n")
                entry = pipeline.note_drift(drift)
            lines = [json.loads(x) for x in runlog.read_text().splitlines()]
            self.assertEqual(lines[0], {"status": "ok"})                # only this run's line changes
            self.assertEqual(lines[1], entry)
            self.assertEqual(entry["status"], "ok")                     # it still published
            self.assertEqual(entry["data_drift"], ["A.test_x: gaf not found"])
            self.assertEqual(entry["warnings"][0], "w")
            self.assertIn("1 audited value", entry["warnings"][1])


if __name__ == "__main__":
    unittest.main()
