"""The benchmark: does the Picks Score agree with people who love Christmas movies?

Runs against the committed dataset (and again on every data refresh). The lists come from
Brent's gut check on Nov 30, 2026 plus the classics nobody argues about. If a weight change
or a data refresh breaks these, the score has drifted and CI says so.
"""
import json
import unittest
from pathlib import Path

from npp.score import score_all

DATA = Path(__file__).resolve().parent.parent / "data"

# (title, year): must rank in the main list's top 30
CROWD_FAVORITES = [("Elf", 2003), ("Home Alone", 1990), ("Home Alone 2: Lost in New York", 1992),
                   ("How the Grinch Stole Christmas", 2000), ("Love Actually", 2003),
                   ("National Lampoon's Christmas Vacation", 1989), ("The Muppet Christmas Carol", 1992),
                   ("The Santa Clause", 1994), ("Bad Santa", 2003), ("Scrooged", 1988)]
# must rank in the top 20
CLASSICS = [("It's a Wonderful Life", 1946), ("A Charlie Brown Christmas", 1965), ("Miracle on 34th Street", 1947),
            ("Rudolph the Red-Nosed Reindeer", 1964), ("The Nightmare Before Christmas", 1993),
            ("A Christmas Story", 1983), ("Klaus", 2019), ("The Holdovers", 2023)]
# must rank in the bottom 20
DUDS = [("Home Alone 4", 2002), ("Saving Christmas", 2014)]


def main_ranking() -> dict[tuple[str, int], int]:
    records = json.loads((DATA / "movies.json").read_text())
    score_all(records)
    main = [r for r in records if r.get("featured") and not r.get("secretly") and r["score"]["picks"] is not None]
    main.sort(key=lambda r: r["score"]["picks"], reverse=True)
    return {(r["title"], r["year"]): i + 1 for i, r in enumerate(main)}


class Benchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rank = main_ranking()
        cls.n = len(cls.rank)

    def present(self, items):
        return [(t, self.rank[t]) for t in items if t in self.rank]

    def test_crowd_favorites_rank_high(self):
        found = self.present(CROWD_FAVORITES)
        hits = [t for t, r in found if r <= 30]
        self.assertGreaterEqual(len(hits), len(found) - 1, f"crowd favorites outside the top 30: {found}")

    def test_classics_stay_at_the_top(self):
        for t, r in self.present(CLASSICS):
            self.assertLessEqual(r, 20, f"{t} fell to #{r}")

    def test_duds_sink(self):
        for t, r in self.present(DUDS):
            self.assertGreater(r, self.n - 20, f"{t} is #{r} of {self.n}")

    def test_benchmark_movies_are_in_the_dataset(self):
        missing = [t for t in CROWD_FAVORITES + CLASSICS + DUDS if t not in self.rank]
        self.assertLessEqual(len(missing), 3, f"benchmark movies missing from the main list: {missing}")


if __name__ == "__main__":
    unittest.main()
