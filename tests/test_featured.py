"""Which movies get published: the Christmas-mention rule and the frozen approved list."""
import unittest

from npp.pipeline import mark_featured, mentions_christmas


def movie(tid, title, overview="", keywords=("christmas",), votes=100, secretly=False):
    return {"tmdb_id": tid, "title": title, "overview": overview, "keywords": list(keywords), "secretly": secretly,
            "popularity": votes, "ratings": {"tmdb": {"value": 7.0, "votes": votes}}}


class MentionRule(unittest.TestCase):
    def test_christmas_words_count(self):
        self.assertTrue(mentions_christmas(movie(1, "A Christmas Prince")))
        self.assertTrue(mentions_christmas(movie(1, "Klaus", "A postman meets Santa's helpers")))

    def test_holiday_needs_a_christmas_keyword(self):
        summer = movie(1, "Holiday in Greece", "A holiday romance on a Greek island", keywords=["holiday romance", "summer"])
        xmas = movie(2, "Home for the Holidays", "She heads home for the holidays", keywords=["holiday romance", "christmas"])
        self.assertFalse(mentions_christmas(summer))
        self.assertTrue(mentions_christmas(xmas))

    def test_winter_words_need_a_christmas_keyword(self):
        """Run 13: Frozen got in on 'sleigh-pulling reindeer' (TMDB tags it 'reindeer', not 'christmas')."""
        frozen = movie(109445, "Frozen", "She's joined by Kristoff, his sleigh-pulling reindeer Sven, and Olaf",
                       keywords=["reindeer", "snowman", "sister"])
        rudolph = movie(13382, "Rudolph the Red-Nosed Reindeer", "A reindeer with a glowing nose",
                        keywords=["reindeer", "christmas", "santa claus"])
        self.assertFalse(mentions_christmas(frozen))
        self.assertTrue(mentions_christmas(rudolph))

    def test_no_false_matches_inside_words(self):
        self.assertFalse(mentions_christmas(movie(1, "Adventure Time", "They find themselves on a grand adventure",
                                                  keywords=["summer"])))


class ApprovedList(unittest.TestCase):
    def test_famous_untagged_movie_cannot_sneak_in(self):
        """Run 10: Frozen (18k votes) entered the dataset and was auto-featured as 'best-known'."""
        frozen = movie(109445, "Frozen", "A princess sets off to end an eternal winter", votes=18000)
        approved = movie(771, "Home Alone", "A boy is left home alone", votes=13000)   # approved, no Christmas word
        tv = movie(5, "A Very Merry Mix-Up", "A Christmas mix-up", votes=40)
        records = [frozen, approved, tv]
        mark_featured(records, None, None, require_mention=True, feature={771})
        self.assertEqual({r["title"]: r["featured"] for r in records},
                         {"Frozen": False, "Home Alone": True, "A Very Merry Mix-Up": True})

    def test_secretly_christmas_is_not_filtered(self):
        die_hard = movie(562, "Die Hard", "Terrorists take over an office tower", secretly=True)
        mark_featured([die_hard], None, None, require_mention=True)
        self.assertTrue(die_hard["featured"])


if __name__ == "__main__":
    unittest.main()
