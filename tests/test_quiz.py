import json
import tempfile
import unittest
from pathlib import Path

from npp import catalog, pipeline, quiz, site
from tests.helpers import fixture


def movie(i, vibes=(), score=70, pop=10.0, runtime=95, cert="PG", svc=("netflix",), year=2010, release=None, secretly=False,
          title=None):
    return {"id": f"m{i}", "title": title or f"Movie Number {i}", "year": year, "runtime": runtime, "poster": None,
            "score": {"picks": score}, "popularity": pop, "vibes": list(vibes), "certification": cert, "release": release,
            "secretly": secretly, "providers": {"flatrate": [], "rent": []}, "_svc": list(svc)}


class Fake:
    """Stand-in for site.services so the tests don't depend on provider name mapping."""
    def __enter__(self):
        self.old = site.services
        site.services = lambda m: m.get("_svc", [])
        return self

    def __exit__(self, *a):
        site.services = self.old


VIBES = [("cozy", "romance", "hallmark", "small-town"), ("comedy", "family", "kids", "animated", "santa"),
         ("horror", "spooky", "grown-ups"), ("tearjerker", "drama"), ("comedy", "romance", "fake-dating"),
         ("action", "thriller"), ("musical", "family", "classic"), ("cozy", "kids", "animated", "snowed-in")]


def library(n=160):
    return [movie(i, VIBES[i % len(VIBES)], score=40 + (i * 7) % 60, pop=(i * 13) % 50, runtime=70 + (i * 11) % 80,
                  year=1950 + (i * 3) % 75, release=("tv", "theatrical", "streaming")[i % 3]) for i in range(n)]


def play(eng, pick=lambda q, opts: opts[0][0]):
    while (nq := eng.next_question()):
        q, opts = nq
        eng.answer(q, opts, pick(q, opts))
    return eng


class Tokens(unittest.TestCase):
    def test_kid_filter_needs_evidence(self):
        kid = lambda **kw: "kid" in quiz.tokens(movie(0, **kw))
        self.assertTrue(kid(vibes=("family",)))
        self.assertFalse(kid(vibes=()))                              # no tag, no evidence: not kid-safe
        self.assertFalse(kid(vibes=("family", "spooky")))
        self.assertFalse(kid(vibes=("family",), cert="PG-13"))
        self.assertNotIn("teen", quiz.tokens(movie(0, cert="R")))

    def test_unknown_runtime_never_matches_a_length(self):
        t = quiz.tokens(movie(0, runtime=None))
        self.assertFalse({"any", "u120", "u90"} & set(t))
        self.assertIn("u90", quiz.tokens(movie(0, runtime=85)))


class EngineRules(unittest.TestCase):
    def setUp(self):
        self.fake = Fake().__enter__()
        self.rows = quiz.rows(library())

    def tearDown(self):
        self.fake.__exit__()

    def test_same_answers_same_questions(self):
        a = play(quiz.Engine(self.rows, "me", {"netflix"}))
        b = play(quiz.Engine(self.rows, "me", {"netflix"}))
        self.assertEqual([h[0]["id"] for h in a.hist], [h[0]["id"] for h in b.hist])
        self.assertEqual([m["id"] for m in a.picks()], [m["id"] for m in b.picks()])

    def test_stops_and_never_dead_ends(self):
        for who, _ in quiz.WHO:
            for pick in (lambda q, o: o[0][0], lambda q, o: o[-1][0], lambda q, o: "*", lambda q, o: None):
                eng = play(quiz.Engine(self.rows, who, {"netflix"}), pick)
                self.assertLessEqual(len(eng.hist), quiz.MAX_Q)
                if eng.start:
                    self.assertTrue(eng.pool, who)           # an answer that would empty the pile is ignored

    def test_picks_fit_every_answer(self):
        eng = play(quiz.Engine(self.rows, "me", {"netflix"}))
        for m in eng.picks():
            for q, opts, a in eng.hist:
                if a is not None and len(eng.pool) < len(eng.start):
                    self.assertTrue(eng.fits(m, opts, a) or not any(eng.fits(x, opts, a) for x in eng.start))

    def test_kids_only_see_kid_safe_movies(self):
        eng = quiz.Engine(self.rows, "kids", {"netflix"})
        self.assertTrue(eng.start)
        self.assertTrue(all("kid" in m["ks"] for m in eng.start))

    def test_date_night_asks_mood_first_in_its_own_words(self):
        q, opts = quiz.Engine(self.rows, "date", {"netflix"}).next_question()
        self.assertEqual(q["id"], "mood")
        self.assertTrue({o[0] for o in opts} <= {"funny", "swoony", "cozy"})

    def test_unscored_rank_after_scored(self):
        rows = [dict(r, s=None) if i % 2 else r for i, r in enumerate(self.rows[:10])]
        ranked = quiz.rank(rows)
        seen_unscored = False
        for m in ranked:
            seen_unscored |= m["s"] is None
            if seen_unscored:
                self.assertIsNone(m["s"])

    def test_one_movie_per_franchise(self):
        rows = quiz.rows([movie(1, title="Home Alone", score=90), movie(2, title="Home Alone 2: Lost in New York", score=85),
                          movie(3, title="Elf Something", score=80)])
        self.assertEqual([m["id"] for m in quiz.rank(rows)], ["m1", "m3"])

    def test_gain_counts_each_movie_once(self):
        # Every movie fits both options: asking tells us nothing.
        rows = [dict(r, ks={"comedy", "romance"}) for r in self.rows[:20]]
        q = quiz.Q_BY_ID["mood"]
        opts = [o for o in quiz.options(q, rows) if o[0] in ("funny", "swoony")]
        self.assertEqual(quiz.gain(q, rows, opts), 0.0)


class Page(unittest.TestCase):
    def test_build_writes_quiz_and_page(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build([elf], out, updated="Dec 1, 2026")
            data = json.loads((out / "quiz.json").read_text())
            self.assertEqual([m["id"] for m in data["m"]], ["elf-2003"])
            self.assertTrue(all(isinstance(i, int) for i in data["m"][0]["k"]))
            page = (out / "match" / "index.html").read_text()
            self.assertIn("<noscript>", page)
            self.assertIn("match.js", page)
            self.assertIn("quiz.json?v=", page)
            self.assertIn("/match/", (out / "sitemap.xml").read_text())
            self.assertIn('href="/match/"', (out / "index.html").read_text())
            for f in ("match.css", "toys/santa.webp", "toys/medal.webp"):   # match.css names both toys
                self.assertTrue((out / f).exists(), f)


if __name__ == "__main__":
    unittest.main()
