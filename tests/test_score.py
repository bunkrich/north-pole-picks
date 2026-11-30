import unittest

from npp.score import catalog_means, confidence, normalise, score

MEANS = {"imdb": 60.0, "tmdb": 60.0, "rt": 60.0, "metacritic": 60.0}


class Score(unittest.TestCase):
    def test_few_votes_are_shrunk_toward_the_mean(self):
        few = normalise("imdb", {"value": 9.0, "votes": 40}, MEANS)
        many = normalise("imdb", {"value": 9.0, "votes": 400_000}, MEANS)
        self.assertLess(few, 62)            # 40 votes barely moves it off the mean
        self.assertGreater(many, 89.5)      # 400k votes keeps it almost exactly

    def test_critic_scores_are_not_shrunk(self):
        self.assertEqual(normalise("rt", {"value": 85}, MEANS), 85)

    def test_obscure_perfect_movie_does_not_beat_a_beloved_one(self):
        obscure = score({"imdb": {"value": 9.4, "votes": 35}}, MEANS)
        beloved = score({"imdb": {"value": 7.7, "votes": 600_000}, "rt": {"value": 66}}, MEANS)
        self.assertGreater(beloved["picks"], obscure["picks"])

    def test_missing_sources_renormalise(self):
        s = score({"rt": {"value": 90}}, MEANS)
        self.assertEqual((s["picks"], s["critics"], s["audience"]), (90, 90, None))

    def test_no_ratings(self):
        self.assertEqual(score({}, MEANS)["picks"], None)

    def test_range(self):
        hi = score({"imdb": {"value": 10, "votes": 10**7}, "tmdb": {"value": 10, "votes": 10**7},
                    "rt": {"value": 100}, "metacritic": {"value": 100}}, MEANS)
        self.assertLessEqual(hi["picks"], 100)

    def test_confidence(self):
        self.assertEqual(confidence({"imdb": {"value": 7, "votes": 9000}, "rt": {"value": 80},
                                     "tmdb": {"value": 7, "votes": 100}}), "high")
        self.assertEqual(confidence({"imdb": {"value": 7, "votes": 500}, "tmdb": {"value": 7, "votes": 50}}), "medium")
        self.assertEqual(confidence({"tmdb": {"value": 7, "votes": 12}}), "low")

    def test_catalog_means(self):
        rs = [{"ratings": {"rt": {"value": 50}}}, {"ratings": {"rt": {"value": 70}}}, {"ratings": {}}]
        self.assertEqual(catalog_means(rs)["rt"], 60)


if __name__ == "__main__":
    unittest.main()
