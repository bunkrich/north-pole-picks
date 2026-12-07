import unittest
from datetime import date

from npp import research


class ResearchTest(unittest.TestCase):
    def test_hubs_roll_up_neighborhoods_and_states(self):
        self.assertEqual(research.hubs_for({"place": "Upper West Side, Manhattan"}), [("new-york-city", "New York City")])
        self.assertEqual(research.hubs_for({"place": "Chicago suburbs (Winnetka area)", "region": "Illinois"}),
                         [("chicago", "Chicago")])
        self.assertEqual(research.hubs_for({"place": "Nashville", "region": "Tennessee", "country": "US"}),
                         [("tennessee", "Tennessee")])
        self.assertEqual(research.hubs_for({"place": "Bath", "country": "GB"}), [("uk", "the UK")])
        self.assertEqual(research.hubs_for({"place": "North Pole", "fictional": True}), [("north-pole", "the North Pole")])

    def test_fictional_town_with_no_region_gets_no_hub(self):
        self.assertEqual(research.hubs_for({"place": "Aldovia", "fictional": True}), [])
        self.assertEqual(research.hubs_for({"place": "London", "fictional": True, "country": "GB"}), [])

    def test_street_addresses_are_dropped(self):
        self.assertEqual(research.place_text({"place": "Winnetka (McCallister house, 671 Lincoln Ave)", "region": "Illinois"}),
                         "Winnetka, Illinois")

    def test_interest_rank_and_score(self):
        pv = {"1": {"article": "A", "monthly": {"202512": 1000, "202611": 10}},
              "2": {"article": "B", "monthly": {"202512": 10}}}
        s = research.interest_scores(pv)
        self.assertEqual((s["1"]["rank"], s["1"]["score"], s["2"]["rank"]), (1, 100, 2))

    def test_build_merges_sources_and_skips_past_airings(self):
        movies = [{"id": "a-2000", "tmdb_id": 1, "imdb_id": "tt1", "title": "A", "year": 2000, "premiere": {"how": "theaters"}},
                  {"id": "a-2-2002", "tmdb_id": 2, "imdb_id": "tt2", "title": "A 2", "year": 2002}]
        data = {"web": {"1": {"set_in": [{"place": "Chicago", "region": "Illinois"}],
                              "christmas_level": {"value": 4, "why": "x"},
                              "connections": [{"type": "sequel", "title": "A 2", "year": 2002}]}},
                "wikidata": {"2": {"wikidata": "Q2", "set_in": [{"name": "Boston", "within": "Massachusetts", "cc": "US"}]}},
                "pageviews": {}, "tv": {"airings": [{"tmdb_id": 1, "date": "2026-12-01", "channel": "X"},
                                                    {"tmdb_id": 1, "date": "2026-12-10", "channel": "Y"}]}}
        x = research.build(movies, data, today=date(2026, 12, 6))
        self.assertEqual(x["a-2000"]["connections"][0]["movie"], "a-2-2002")
        self.assertEqual([a["channel"] for a in x["a-2000"]["tv"]], ["Y"])
        self.assertEqual(x["a-2-2002"]["set_in"][0]["place"], "Boston")
        self.assertEqual(x["a-2-2002"]["set_in"][0]["source"], "https://www.wikidata.org/wiki/Q2")


    def test_checked_movies_get_no_unchecked_fill_ins(self):
        movies = [{"id": "a-2000", "tmdb_id": 1, "imdb_id": "tt1", "title": "A", "year": 2000}]
        wd = {"1": {"wikidata": "Q1", "set_in": [{"name": "Boston", "within": "Massachusetts", "cc": "US"}]}}
        base = {"wikidata": wd, "pageviews": {}, "tv": {}}
        x = research.build(movies, dict(base, web={"1": {}}), today=date(2026, 12, 6))
        y = research.build(movies, dict(base, web={"1": {"checked": True}}), today=date(2026, 12, 6))
        self.assertTrue(x["a-2000"].get("set_in"))
        self.assertFalse((y.get("a-2000") or {}).get("set_in"))

if __name__ == "__main__":
    unittest.main()


class MergeVerdictsTest(unittest.TestCase):
    def test_fix_and_drop_use_raw_indexes(self):
        import importlib.util, pathlib
        spec = importlib.util.spec_from_file_location("rm", pathlib.Path(__file__).resolve().parents[1] / "tools" / "research_merge.py")
        rm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rm)
        r = {"facts": [{"text": "a"}, {"text": "b"}, {"text": "c"}], "box_office": {"worldwide_usd": 5}}
        rm.apply_verdicts(r, [{"field": "facts", "index": 0, "verdict": "drop"},
                              {"field": "facts", "index": 2, "verdict": "fix", "fixed": {"text": "C"}},
                              {"field": "box_office", "index": 0, "verdict": "drop"}])
        self.assertEqual([f["text"] for f in r["facts"]], ["b", "C"])
        self.assertIsNone(r["box_office"])
