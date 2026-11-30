import unittest

from npp import catalog
from tests.helpers import fixture


class BuildRecord(unittest.TestCase):
    def setUp(self):
        self.r = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))

    def test_identity(self):
        self.assertEqual(self.r["id"], "elf-2003")
        self.assertEqual((self.r["tmdb_id"], self.r["imdb_id"], self.r["year"]), (10719, "tt0319343", 2003))

    def test_ratings_from_both_sources(self):
        self.assertEqual(self.r["ratings"], {
            "tmdb": {"value": 6.6, "votes": 4100}, "imdb": {"value": 7.1, "votes": 312345},
            "rt": {"value": 85}, "metacritic": {"value": 64}})

    def test_details(self):
        self.assertEqual(self.r["certification"], "PG")
        self.assertEqual(self.r["trailer"], "trailer1")          # official trailer beats teaser
        self.assertEqual(self.r["director"], "Jon Favreau")
        self.assertEqual(self.r["vibes"], ["comedy", "family", "magic"])

    def test_providers(self):
        p = self.r["providers"]
        self.assertEqual([x["name"] for x in p["flatrate"]], ["Max"])
        self.assertEqual([x["name"] for x in p["rent"]], ["Apple TV"])
        self.assertEqual(p["buy"], [])

    def test_without_omdb_keeps_tmdb_only(self):
        r = catalog.build_record(fixture("tmdb_elf.json"))
        self.assertEqual(list(r["ratings"]), ["tmdb"])


class Helpers(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(catalog.slugify("It's a Wonderful Life", 1946), "its-a-wonderful-life-1946")
        self.assertEqual(catalog.slugify("Amélie: Noël!", 2001), "amelie-noel-2001")

    def test_omdb_number_parsing(self):
        self.assertIsNone(catalog._num("N/A"))
        self.assertEqual(catalog._num("1,234", int), 1234)
        self.assertEqual(catalog._num("85%", int), 85)

    def test_dedupe(self):
        rs = [{"id": "x-2020", "tmdb_id": 2}, {"id": "x-2020", "tmdb_id": 1}]
        catalog.dedupe_ids(rs)
        self.assertEqual(sorted(r["id"] for r in rs), ["x-2020", "x-2020-2"])

    def test_classic_vibe(self):
        d = fixture("tmdb_elf.json") | {"release_date": "1946-12-20"}
        self.assertIn("classic", catalog.vibes_for(d))


if __name__ == "__main__":
    unittest.main()
