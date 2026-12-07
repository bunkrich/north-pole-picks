import json
import unittest
from pathlib import Path

from npp.catalog import add_critics
from npp.sources import Wikidata

FIX = Path(__file__).resolve().parent / "fixtures"


class FailingHttp:
    def get_json(self, *a, **k):
        raise OSError("network down")


class WikidataCritics(unittest.TestCase):
    def test_parse_keeps_newest_tomatometer_and_metascore(self):
        out = Wikidata.parse(json.loads((FIX / "wikidata_critics.json").read_text()))
        self.assertEqual(out["tt0319343"], {"rt": 85, "metacritic": 66})   # newest RT, not the 7.1/10 average
        self.assertEqual(out["tt0099785"], {"rt": 66})                    # junk Metascore ignored

    def test_query_only_takes_real_imdb_ids(self):
        q = Wikidata(None).query(["tt0319343", "nope\"} DROP", None])
        self.assertIn('"tt0319343"', q)
        self.assertNotIn("DROP", q)

    def test_outage_never_breaks_the_run(self):
        w = Wikidata(FailingHttp())
        self.assertEqual(w.critics(["tt0319343"]), {})
        self.assertIn("network down", w.failed)

    def test_broadcaster_failure_is_tracked_apart_from_critics(self):
        w = Wikidata(FailingHttp())
        self.assertEqual(w.broadcasters(["tt0319343"]), {})
        self.assertIn("network down", w.broadcaster_failed)
        self.assertIsNone(w.failed)   # the critics query didn't fail

    def test_broadcaster_batch_retries_once(self):
        class FlakyHttp:
            calls = 0

            def get_json(self, *a, **k):
                FlakyHttp.calls += 1
                if FlakyHttp.calls == 1:
                    raise TimeoutError("slow")
                return {"results": {"bindings": [{"imdb": {"value": "tt0319343"},
                                                  "label": {"value": "Hallmark Channel"}}]}}
        w = Wikidata(FlakyHttp())
        self.assertEqual(w.broadcasters(["tt0319343"]), {"tt0319343": ["Hallmark Channel"]})
        self.assertIsNone(w.broadcaster_failed)

    def test_add_critics_only_fills_gaps(self):
        rec = {"ratings": {"metacritic": {"value": 70}}}
        self.assertEqual(add_critics(rec, {"rt": 85, "metacritic": 60}, "wikidata"), 1)
        self.assertEqual(rec["ratings"], {"metacritic": {"value": 70}, "rt": {"value": 85, "via": "wikidata"}})


if __name__ == "__main__":
    unittest.main()
