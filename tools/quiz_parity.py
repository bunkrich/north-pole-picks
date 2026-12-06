"""Check that site/match.js and the Python Engine in npp/quiz.py make the same choices.

    python3 -m npp build && python3 tools/quiz_parity.py      # needs node; no browser, no network

Plays 200 random answer paths through the Python engine, then replays the same taps through match.js (run in node
with a tiny stand-in for the page) and compares, at every step, the options offered, the movies left, and at the end
the picks and the close call. Any difference is printed and the script exits 1.
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from npp import quiz  # noqa: E402


def paths(n: int = 200, seed: int = 3) -> list[dict]:
    data = json.loads((ROOT / "dist" / "quiz.json").read_text())
    tok = data["spec"]["tok"]
    rows = [dict(r, k=[tok[i] for i in r["k"]], p=r.get("p"), f=r.get("f", "")) for r in data["m"]]
    rng, out, svcs = random.Random(seed), [], [k for k, _ in data["spec"]["services"]]
    for _ in range(n):
        who = rng.choice([w for w, _ in quiz.WHO])
        mine = set(svcs) if rng.random() < 0.5 else set(rng.sample(svcs, rng.randint(1, 4)))
        eng = quiz.Engine(rows, who, mine, rent=False)
        steps = []
        while (nq := eng.next_question()):
            q, opts = nq
            keys = [o[0] for o in opts]
            rest = any(not any(o[2](m) for o in opts) for m in eng.pool)
            choices = keys + (["*"] if rest else []) + [None]
            a = rng.choice(choices)
            eng.answer(q, opts, a)
            steps.append({"q": q["id"], "opts": keys, "a": a, "left": len(eng.pool)})
        cc = eng.close_call() if len(eng.picks()) < quiz.TARGET else None
        out.append({"who": who, "svcs": sorted(mine), "start": len(eng.start), "steps": steps,
                    "picks": [m["id"] for m in eng.picks()], "close": cc[0]["id"] if cc else None})
    return out


def main() -> int:
    cases = paths()
    res = subprocess.run(["node", str(ROOT / "tools" / "quiz_parity.mjs"), str(ROOT / "dist" / "quiz.json"),
                          str(ROOT / "site" / "match.js")], input=json.dumps(cases), capture_output=True, text=True)
    if res.returncode:
        print(res.stdout, res.stderr)
        return 1
    print(res.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
