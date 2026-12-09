import unittest

from npp import catalog
from tests.helpers import fixture, imdb_on


class BuildRecord(unittest.TestCase):
    def setUp(self):
        self.r = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))

    def test_identity(self):
        self.assertEqual(self.r["id"], "elf-2003")
        self.assertEqual((self.r["tmdb_id"], self.r["imdb_id"], self.r["year"]), (10719, "tt0319343", 2003))

    def test_ratings_from_licensed_sources(self):
        # IMDb is off until IMDb grants permission, so its value in the fixture is left out
        self.assertEqual(self.r["ratings"], {
            "tmdb": {"value": 6.6, "votes": 4100},
            "rt": {"value": 85, "via": "wikidata"}, "metacritic": {"value": 64, "via": "wikidata"}})

    def test_imdb_dataset_rating_used_once_licensed(self):
        with imdb_on():
            r = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        self.assertEqual(r["ratings"]["imdb"], {"value": 7.1, "votes": 312345, "via": "imdb-dataset"})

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

    def test_without_other_sources_keeps_tmdb_only(self):
        r = catalog.build_record(fixture("tmdb_elf.json"))
        self.assertEqual(list(r["ratings"]), ["tmdb"])

    def test_director_comes_from_tmdb_credits(self):
        d = fixture("tmdb_elf.json")
        d["credits"]["crew"].append({"name": "Second Person", "job": "Director"})
        self.assertEqual(catalog.build_record(d)["director"], "Jon Favreau, Second Person")
        d.pop("credits")
        self.assertIsNone(catalog.build_record(d)["director"])


class Licensing(unittest.TestCase):
    """Only licensed sources reach the score: Wikidata (CC0) and TMDB, plus IMDb's own dataset once IMDb allows it."""

    def test_unlicensed_ratings_are_ignored_when_building(self):
        extra = {"imdb": {"value": 7.1, "votes": 9}, "rt": {"value": 90, "via": "omdb"},
                 "metacritic": {"value": 60, "via": "wikidata"}}
        r = catalog.build_record(fixture("tmdb_elf.json"), extra)
        self.assertEqual(set(r["ratings"]), {"tmdb", "metacritic"})

    def test_strip_drops_old_omdb_values(self):
        r = {"ratings": {"tmdb": {"value": 7, "votes": 10}, "imdb": {"value": 7.8, "votes": 100},
                         "metacritic": {"value": 84}, "rt": {"value": 98, "via": "wikidata"}}}
        self.assertEqual(catalog.strip_unlicensed(r), 2)
        self.assertEqual(set(r["ratings"]), {"tmdb", "rt"})

    def test_imdb_is_off_until_licensed(self):
        r = catalog.build_record(fixture("tmdb_elf.json"))
        self.assertFalse(catalog.add_imdb(r, {"value": 8.0, "votes": 5, "via": "imdb-dataset"}))
        self.assertFalse(catalog.add_imdb(r, {"value": 8.0, "votes": 5}))
        self.assertNotIn("imdb", r["ratings"])
        r["ratings"]["imdb"] = {"value": 8.0, "votes": 5, "via": "imdb-dataset"}
        self.assertEqual(catalog.strip_unlicensed(r), 1)

    def test_add_imdb_only_takes_the_dataset(self):
        r = catalog.build_record(fixture("tmdb_elf.json"))
        with imdb_on():
            self.assertFalse(catalog.add_imdb(r, {"value": 8.0, "votes": 5}))
            self.assertTrue(catalog.add_imdb(r, {"value": 8.0, "votes": 5, "via": "imdb-dataset"}))
        self.assertEqual(r["ratings"]["imdb"], {"value": 8.0, "votes": 5, "via": "imdb-dataset"})

    def test_add_critics_only_from_wikidata(self):
        r = catalog.build_record(fixture("tmdb_elf.json"))
        self.assertEqual(catalog.add_critics(r, {"rt": 90}, "omdb"), 0)
        self.assertEqual(catalog.add_critics(r, {"rt": 90, "metacritic": 70}, "wikidata"), 2)


class Helpers(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(catalog.slugify("It's a Wonderful Life", 1946), "its-a-wonderful-life-1946")
        self.assertEqual(catalog.slugify("Amélie: Noël!", 2001), "amelie-noel-2001")

    def test_dedupe(self):
        rs = [{"id": "x-2020", "tmdb_id": 2}, {"id": "x-2020", "tmdb_id": 1}]
        catalog.dedupe_ids(rs)
        self.assertEqual(sorted(r["id"] for r in rs), ["x-2020", "x-2020-2"])

    def test_classic_vibe(self):
        d = fixture("tmdb_elf.json") | {"release_date": "1946-12-20"}
        self.assertIn("classic", catalog.vibes_for(d))


if __name__ == "__main__":
    unittest.main()


class DerivedVibes(unittest.TestCase):
    """Dec 4 catalog audit: origin shelves came from production-company names only."""

    def rec(self, **kw):
        base = {"title": "X", "genres": [], "keywords": [], "vibes": [], "premiere": None}
        return base | kw

    def test_premiere_network_sets_origin(self):
        chron = self.rec(premiere={"date": "2018-11-22", "how": "streaming", "where": "Netflix"})
        wraps = self.rec(premiere={"date": "2014-11-29", "how": "tv", "where": "Hallmark Channel"})
        mm = self.rec(premiere={"date": "2014-11-29", "how": "tv", "where": "Hallmark Movies & Mysteries"})
        pals = self.rec(premiere={"date": "2018-12-15", "how": "tv", "where": "Lifetime"})
        self.assertIn("netflix-original", catalog.derived_vibes(chron))
        self.assertIn("hallmark", catalog.derived_vibes(wraps))
        self.assertIn("hallmark", catalog.derived_vibes(mm))
        self.assertIn("lifetime", catalog.derived_vibes(pals))

    def test_theatrical_note_or_streaming_offer_is_not_an_origin(self):
        klaus = self.rec(premiere={"date": "2019-11-08", "how": "theaters", "where": None})
        self.assertNotIn("netflix-original", catalog.derived_vibes(klaus))

    def test_concerts_leave_musicals(self):
        garth = self.rec(title="Garth & Trisha Live! A Holiday Concert Event", genres=["Music", "TV Movie"],
                         keywords=["christmas", "holiday"], vibes=["musical"])
        rieu = self.rec(title="André Rieu's 2024 Christmas Concert", genres=["Music"],
                        keywords=["christmas concert"], vibes=["musical"])
        self.assertEqual(catalog.derived_vibes(garth), ["concert"])
        self.assertEqual(catalog.derived_vibes(rieu), ["concert"])

    def test_real_musicals_stay_musicals(self):
        white = self.rec(title="White Christmas", genres=["Comedy", "Music", "Romance"],
                         keywords=["christmas", "musical", "floor show"], vibes=["musical", "comedy"])
        muppet = self.rec(title="The Muppet Christmas Carol", genres=["Comedy", "Family", "Music"],
                          keywords=["christmas carols", "charles dickens"], vibes=["musical", "family"])
        self.assertIn("musical", catalog.derived_vibes(white))
        self.assertIn("musical", catalog.derived_vibes(muppet))


class CastAndNetworks(unittest.TestCase):
    """Dec 9, 2026 audit: cast for search and "Starring"; TMDB's free-text release note cleaned to a network."""

    def test_cast_is_top_billed_in_order(self):
        d = fixture("tmdb_elf.json")
        d["credits"]["cast"] = [{"name": "B", "order": 1}, {"name": "A", "order": 0}, {"name": "A", "order": 2}] + [
            {"name": f"X{i}", "order": 3 + i} for i in range(9)]
        self.assertEqual(catalog.build_record(d)["cast"], ["A", "B", "X0", "X1", "X2"])
        d["credits"] = {}
        self.assertEqual(catalog.build_record(d)["cast"], [])

    def test_clean_network(self):
        c = catalog.clean_network
        self.assertEqual(c("Hallmark Channel"), "Hallmark Channel")
        self.assertEqual(c("ION Television"), "ION")
        self.assertEqual(c("UpTV"), "UPtv")
        self.assertEqual(c("PBS (duration: 55:10)"), "PBS")
        self.assertEqual(c("Aired as part of the Hallmark Hall of Fa"), "Hallmark Hall of Fame")
        self.assertEqual(c("Amazon Prime, https://www.amazon.com/gp/"), "Prime Video")
        self.assertEqual(c("TV One"), "TV One")
        for junk in ("Source: Facebook", "video premiere", "Final Release", "English Version 2021",
                     "Philadelphia, Pennsylvania broadcast reg", "", None):
            self.assertIsNone(c(junk), junk)

