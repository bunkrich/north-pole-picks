import unittest

from npp.score import catalog_means, confidence, crowd, normalise, score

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
        self.assertEqual((s["picks"], s["critics"], s["audience"], s["crowd"]), (90, 90, None, None))

    def test_crowd_is_log_scaled_votes(self):
        self.assertEqual(crowd({"imdb": {"value": 7, "votes": 1_000}}), 0)
        self.assertAlmostEqual(crowd({"imdb": {"value": 7, "votes": 31_623}}), 50, delta=0.5)
        self.assertEqual(crowd({"imdb": {"value": 7, "votes": 5_000_000}}), 100)
        self.assertEqual(crowd({"tmdb": {"value": 7, "votes": 12_500}}), crowd({"imdb": {"value": 7, "votes": 100_000}}))
        self.assertIsNone(crowd({}))

    def test_a_crowd_pleaser_beats_a_film_class_pick(self):
        # same audience rating; one has 20x the viewers and lukewarm critics
        pleaser = score({"imdb": {"value": 7.1, "votes": 350_000}, "metacritic": {"value": 66}}, MEANS)
        niche = score({"imdb": {"value": 7.1, "votes": 17_000}, "metacritic": {"value": 80}}, MEANS)
        self.assertGreater(pleaser["picks"], niche["picks"])

    def test_audience_only_is_flagged(self):
        self.assertTrue(score({"imdb": {"value": 7, "votes": 9000}}, MEANS)["audience_only"])
        self.assertFalse(score({"imdb": {"value": 7, "votes": 9000}, "rt": {"value": 80}}, MEANS)["audience_only"])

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


class ZeroVotes(unittest.TestCase):
    """Dec 7 audit: Say Cheese (2026) had TMDB 10.0 from 0 votes and scored 60, the catalog average,
    while a movie with 100 real votes scored about 30."""
    def test_a_zero_vote_rating_is_no_rating(self):
        s = score({"tmdb": {"value": 10.0, "votes": 0}}, MEANS)
        self.assertIsNone(s["picks"])
        self.assertEqual(s["confidence"], "low")

    def test_zero_vote_ratings_do_not_move_the_catalog_mean(self):
        recs = [{"ratings": {"tmdb": {"value": 6.0, "votes": 50}}}, {"ratings": {"tmdb": {"value": 10.0, "votes": 0}}}]
        self.assertEqual(catalog_means(recs)["tmdb"], 60.0)

    def test_confidence_counts_tmdb_votes_like_everything_else(self):
        # 275 TMDB votes ≈ 2,200 IMDb-sized votes: medium, like Ebenezer (2026) with a Metascore
        self.assertEqual(confidence({"tmdb": {"value": 6.5, "votes": 275}, "metacritic": {"value": 46}}), "medium")


class ShelfRank(unittest.TestCase):
    """Hallmark / Lifetime / GAF movies are ranked against each other (Brent, Dec 9 2026)."""

    def test_rating_and_crowd_both_count_and_unrated_go_last(self):
        from npp.score import shelf_order, shelf_scores
        mk = lambda i, v, n: {"tmdb_id": i, "popularity": 0, "ratings": {"tmdb": {"value": v, "votes": n}} if n else {}}
        shelf = [mk(1, 6.0, 20), mk(2, 7.2, 170), mk(3, 9.5, 2), mk(4, 6.6, 250), mk(5, None, 0)]
        sc = shelf_scores(shelf)
        self.assertNotIn(5, sc)
        self.assertGreater(sc[2], sc[4])          # better rated, similar crowd
        self.assertGreater(sc[2], sc[3])          # 2 votes at 9.5 don't beat 170 at 7.2
        self.assertEqual([r["tmdb_id"] for r in shelf_order(shelf)][-1], 5)
        self.assertEqual(len(set(sc.values())), len(sc))   # it actually tells them apart
