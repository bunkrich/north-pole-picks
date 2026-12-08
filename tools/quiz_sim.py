"""Play the Matchmaker quiz 300 times with pretend viewers and print how it does.

    python3 tools/quiz_sim.py            # uses data/movies.json, no network

Each pretend viewer has a movie in mind (better-rated movies more often, as real people pick), answers every question
truthfully, skips at each question's skip rate, and taps "Something else" when no option fits. We measure questions
asked, movies left at the stop, whether their movie made the main picks, and the average Picks Score of the picks.
This is a regression check for the engine, not the goal: after launch, Watch taps are what count (docs/QUIZ.md).
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from npp import quiz  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def simulate(movies: list[dict], n: int = 300, seed: int = 7) -> dict:
    rows = quiz.rows([m for m in movies if m.get("featured", True)])
    every = {k for k, _ in quiz.site.SERVICE_LABELS.items()}
    rng = random.Random(seed)
    weight = lambda r: 2 ** (((r["s"] if r["s"] is not None else 45) - 60) / 10)
    qs, left, hits, scores, stops, unscored = [], [], 0, [], Counter(), 0
    for _ in range(n):
        eng = quiz.Engine(rows, "me", every, rent=True)
        tgt = rng.choices(eng.all, [weight(m) for m in eng.all])[0]
        while (nq := eng.next_question()):
            q, opts = nq
            if rng.random() < q["skip"]:
                eng.answer(q, opts, None)
                continue
            ok = [o[0] for o in opts if o[2](tgt)]
            if q["id"] == "len":
                ok = ok[:1]          # people name the tightest length that fits
            eng.answer(q, opts, rng.choice(ok) if ok else "*")
        picks = eng.picks()
        qs.append(len(eng.hist)); left.append(len(eng.pool)); hits += tgt["id"] in {p["id"] for p in picks}
        scores += [p["s"] for p in picks if p["s"] is not None]; unscored += sum(p["s"] is None for p in picks)
        stops["5 or fewer left" if len(eng.pool) <= quiz.TARGET else "10 questions" if len(eng.hist) >= quiz.MAX_Q
              else "no good split"] += 1
    p90 = lambda xs: sorted(xs)[int(0.9 * (len(xs) - 1))]
    return {"runs": n, "movies": len(rows), "questions_median": st.median(qs), "questions_p90": p90(qs),
            "left_median": st.median(left), "left_p90": p90(left), "hit_rate": round(hits / n, 3),
            "avg_picks_score": round(st.mean(scores), 1), "unscored_picks_shown": unscored, "stops": dict(stops)}


if __name__ == "__main__":
    movies = json.loads((ROOT / "data" / "movies.json").read_text())
    for seed in (7, 11, 23):
        print(json.dumps(simulate(movies, seed=seed)))
