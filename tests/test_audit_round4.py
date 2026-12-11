"""Round 4 tag audit (ranks 1001-1500, Dec 10 2026).

Claude, Gemini and ChatGPT each audited the same 500 movies. Only changes two AIs agreed on, or that Claude checked
against a source, went into data/curation.json; plus Brent's Dec 10 answers (Fathom one-night screenings are
theatrical, anthology follow-ups are sequels, a concert host counts as the lead). Full table:
docs/TAG-AUDIT-ROUND4-2026-12-10.csv.

The checks run the offline curation step (pipeline.finalise) on the pinned dataset, so they pass before the next
refresh republishes the data and fail if a later curation edit undoes a fix.
"""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from npp import pipeline

ROOT = Path(__file__).resolve().parent.parent

# tmdb_id: (title, tags that must be present, tags that must be absent)
TAGS = {
    413990: ("Pottersville", {"theatrical", "small-town"}, set()),
    1026561: ("Reindeer in Here", set(), {"snowed-in"}),               # a reindeer named Blizzard
    764316: ("Dashing in December", {"latino-leads"}, {"date-night"}),  # made-for-TV romance
    746467: ("USS Christmas", set(), {"date-night"}),
    149032: ("The Mistle-Tones", {"musical", "black-leads"}, set()),
    1028223: ("Inventing the Christmas Prince", {"black-leads"}, {"royal"}),
    116265: ("Second Star to the Left", {"dogs"}, {"international"}),  # English-language BBC special
    236417: ("A Golden Christmas 3", set(), {"carol"}),
    1003487: ("Single and Ready to Jingle", set(), {"carol"}),
    42443: ("Christmas Vacation '90", set(), {"theatrical"}),          # Italian release only
    245934: ("A Christmas Carol (2000)", {"time-loop"}, set()),
    220980: ("Christmas Comes Home to Canaan", {"sequel"}, set()),
    874238: ("The Santa Stakeout", {"black-leads", "fake-dating"}, set()),
    # Brent's Dec 10 answers
    570556: ("Buttons", {"musical", "theatrical"}, set()),
    631705: ("Christmas Jars", {"theatrical"}, set()),
    639409: ("Time for You to Come Home for Christmas", {"sequel"}, set()),
    1028538: ("Five More Minutes: Moments Like These", {"sequel"}, set()),
    559176: ("A Legendary Christmas with John & Chrissy", {"black-leads"}, set()),
    653765: ("A Nasty Piece of Work", {"horror"}, {"thriller"}),
}
RELEASE = {413990: "theatrical", 1026561: "tv", 654580: "streaming", 1201640: "theatrical", 306449: "tv",
           570556: "theatrical", 631705: "theatrical"}


class AuditRound4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "data" / "movies.json"
        if not path.exists():
            raise unittest.SkipTest("licensed data missing: python tools/licensed_data.py pull")
        records = copy.deepcopy(json.loads(path.read_text()))
        pipeline.finalise(records, pipeline.load_curation())
        cls.movies = {r["tmdb_id"]: r for r in records}

    def test_tags(self):
        for tid, (title, want, gone) in TAGS.items():
            with self.subTest(title):
                vibes = set(self.movies[tid]["vibes"])
                self.assertLessEqual(want, vibes)
                self.assertFalse(gone & vibes)

    def test_release(self):
        for tid, rel in RELEASE.items():
            with self.subTest(self.movies[tid]["title"]):
                self.assertEqual(self.movies[tid]["release"], rel)
