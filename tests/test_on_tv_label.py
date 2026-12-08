"""'📺 CBS · Dec 12' on cards for movies that air on TV soon but aren't on a main streaming service (Dec 8 2026)."""
import json
import unittest
from datetime import datetime, timezone

from npp import site


def air(movie, et, network="CBS", end="2026-12-12T03:00:00Z"):
    return {"movie": movie, "network": network, "et": et, "end": end}


class NextOnTv(unittest.TestCase):
    now = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)   # noon ET, Dec 8

    def test_earliest_airing_that_has_not_ended(self):
        got = site.next_on_tv([air("rudolph", "2026-12-12T20:00", end="2026-12-13T02:00:00Z"),
                               air("rudolph", "2026-12-08T07:00", "Freeform", end="2026-12-08T13:30:00Z"),  # over
                               air("rudolph", "2026-12-10T20:00", "ABC", end="2026-12-11T02:00:00Z")], self.now)
        self.assertEqual(got, {"rudolph": "📺 ABC · Dec\u00a010"})

    def test_today_and_tomorrow(self):
        got = site.next_on_tv([air("a", "2026-12-08T20:00", end="2026-12-09T03:00:00Z"),
                               air("b", "2026-12-09T20:00", end="2026-12-10T03:00:00Z")], self.now)
        self.assertEqual(got, {"a": "📺 CBS · Today", "b": "📺 CBS · Tomorrow"})

    def test_unmatched_or_incomplete_airings_are_skipped(self):
        self.assertEqual(site.next_on_tv([air(None, "2026-12-10T20:00"), air("x", "2026-12-10T20:00", network=None)],
                                         self.now), {})


class CardLabel(unittest.TestCase):
    def movie(self, **kw):
        m = {"id": "rudolph-1964", "tmdb_id": 13382, "title": "Rudolph", "year": 1964, "runtime": 47, "poster": None,
             "popularity": 1.0, "vibes": [], "providers": {"link": "x", "flatrate": [], "rent": [], "buy": [{"name": "Apple TV"}]},
             "score": None}
        m.update(kw)
        return m

    def test_on_tv_beats_rent_or_buy_on_cards_and_in_movies_json(self):
        m = self.movie(on_tv="📺 CBS · Dec 12")
        self.assertIn('<span class="on soon-tv">📺 CBS · Dec 12</span>', site.card(m))
        self.assertNotIn("Rent or buy", site.card(m))
        row = json.loads(site.client_json([m]))[0]
        self.assertEqual(row["tv"], "📺 CBS · Dec 12")
        self.assertNotIn("b", row)

    def test_without_an_airing_the_card_is_unchanged(self):
        self.assertIn("Rent or buy", site.card(self.movie()))
        self.assertNotIn("tv", json.loads(site.client_json([self.movie()]))[0])

    def test_release_lists_skip_it_because_the_date_line_names_the_network(self):
        from datetime import date
        self.assertNotIn("soon-tv", site.card(self.movie(on_tv="📺 CBS · Dec 12"), meta="Dec 12 · CBS", today=date(2026, 12, 8)))
