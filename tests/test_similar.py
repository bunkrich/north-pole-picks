import unittest

from npp import similar


def mv(id, title, vibes, keywords=(), picks=60, director=None, secretly=False, genres=()):
    return {"id": id, "title": title, "vibes": list(vibes), "keywords": list(keywords), "genres": list(genres),
            "director": director, "secretly": secretly, "popularity": 1, "score": {"picks": picks}}


# Filler so keywords like "elves" are rare enough to count (common ones carry no signal by design).
FILLER = [mv(f"f{i}", f"Filler Movie {i}", ["drama"], ["christmas", f"k{i}"]) for i in range(20)]


class Similar(unittest.TestCase):
    def test_shared_rare_keywords_win(self):
        elf = mv("elf", "Elf", ["comedy", "family"], ["christmas", "elves", "north pole"])
        santa = mv("santa", "The Santa Clause", ["comedy", "family"], ["christmas", "elves", "north pole"])
        other = mv("other", "Office Party", ["comedy"], ["christmas", "office"])
        out = similar.similar([elf, santa, other] + FILLER)
        self.assertEqual(out["elf"][0], "santa")
        self.assertNotIn("elf", out["elf"])

    def test_franchise_and_director(self):
        ha = mv("ha", "Home Alone", ["comedy"], director="Chris Columbus")
        ha2 = mv("ha2", "Home Alone 2: Lost in New York", ["comedy"], director="Chris Columbus")
        self.assertEqual(similar.franchise(ha2["title"]), "home alone")
        self.assertEqual(similar.similar([ha, ha2] + FILLER)["ha"][0], "ha2")

    def test_never_mixes_family_and_horror(self):
        kid = mv("kid", "Reindeer Games", ["family", "animated"], ["christmas", "reindeer"])
        scary = mv("scary", "Reindeer Slay", ["horror"], ["christmas", "reindeer"])
        out = similar.similar([kid, scary] + FILLER)
        self.assertNotIn("scary", out["kid"])
        self.assertNotIn("kid", out["scary"])

    def test_main_list_never_recommends_secretly_christmas(self):
        elf = mv("elf", "Elf", ["action"], ["christmas", "skyscraper"])
        dh = mv("dh", "Die Hard", ["action"], ["christmas", "skyscraper"], secretly=True)
        out = similar.similar([elf, dh] + FILLER)
        self.assertNotIn("dh", out["elf"])
        self.assertIn("elf", out["dh"])

    def test_tiny_catalogs(self):
        self.assertEqual(similar.similar([]), {})
        self.assertEqual(similar.similar([mv("a", "Alone", [])]), {"a": []})


if __name__ == "__main__":
    unittest.main()
