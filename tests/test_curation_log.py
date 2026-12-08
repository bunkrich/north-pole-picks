"""tools/curation_log.py: the who/when/why log for data/curation.json (Brent, Dec 7 2026)."""
import csv
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("curation_log", ROOT / "tools" / "curation_log.py")
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)


class CurationLog(unittest.TestCase):
    def test_diff_reports_each_kind_of_change(self):
        old = {"vibes": {"1": ["kids"]}, "facts": {}, "exclude": [5], "exclude_why": {"5": "old"}}
        new = {"vibes": {"1": ["-kids", "family"]}, "facts": {"2": {"year": 1974, "source": "https://x", "why": "w"}},
               "exclude": [5, 6], "exclude_why": {"5": "old", "6": "Six (2000): junk"}}
        rows = {(r["section"], r["tmdb_id"], r["change"]): r for r in cl.diff(old, new, {"2": "Two (1974)"})}
        self.assertIn(("vibes", "1", "changed"), rows)
        fact = rows[("facts", "2", "added")]
        self.assertEqual((fact["title"], fact["source"], fact["reason"]), ("Two (1974)", "https://x", "w"))
        self.assertEqual(rows[("exclude", "6", "added")]["reason"], "Six (2000): junk")

    def test_log_file_has_the_right_columns(self):
        with (ROOT / "data" / "curation-log.csv").open() as f:
            self.assertEqual(next(csv.reader(f)), cl.COLS)


if __name__ == "__main__":
    unittest.main()
