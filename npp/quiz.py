"""The Matchmaker quiz (/match/): asks the question that best splits the movies still in play, until about 5 are left.

No AI runs. The question bank below plus a scoring rule decide everything, so it is free, instant, the same for
everyone and explainable line by line. The full reasoning is in docs/QUIZ.md.

This module writes two things into dist/:
    dist/quiz.json          the question bank + a compact row per movie (tokens instead of raw fields)
    dist/match/index.html   the page; site/match.js runs the quiz in the browser

It also holds a Python copy of the engine (Engine) so tools/quiz_sim.py and the tests can play the quiz without a
browser. site/match.js mirrors it line for line; if you change one, change the other.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter

from . import seasons, site
from .tags import GROWNUP_CERTS, KID_UNSAFE_CERTS
from .similar import franchise

MAX_Q, TARGET, MIN_GAIN, OPT_CAP, FEW, CLOSE_MIN = 10, 5, 0.05, 10, 15, 65

# Q1: who's watching. "kid" and "teen" are hard filters (tokens below); the others don't filter.
WHO = [("me", "Just me"), ("date", "Date night"), ("kids", "Family with little kids"), ("teens", "Family with teens"),
       ("friends", "Friends or a party")]
WHO_NEEDS = {"kids": "kid", "teens": "teen"}

# The question bank. Each option keeps a movie when the movie has ANY of the option's tokens.
# skip = how often people skip it (a question people skip is worth less), appeal = how much we want it early.
# hard = never broken by a close call. gate = only asked after one of these answers to another question.
QUESTIONS = [
    {"id": "mood", "ask": "What's the mood?", "skip": 0.05, "appeal": 1.5,
     "date_ask": "What kind of date-night movie?", "date_opts": ["funny", "swoony", "cozy"], "date_skip": "Surprise me",
     "opts": [["cozy", "Cozy and sweet", ["cozy"], "Cozy it is."],
              ["funny", "Laugh out loud", ["comedy"], "Funny, got it."],
              ["swoony", "Swoony romance", ["romance"], "Romance, noted."],
              ["cry", "A good cry", ["tearjerker"], "Tissues ready."],
              ["thrill", "Thrills or chills", ["thriller", "action", "mystery", "horror", "spooky"], "Edge of your seat, then."]]},
    {"id": "story", "ask": "Pick a storyline", "skip": 0.3, "appeal": 1.1,
     "opts": [["santa", "Santa and the North Pole", ["santa"], "Santa stories, got it."],
              ["carol", "A Christmas Carol", ["carol"], "Ghosts of Christmas past, then."],
              ["town", "Small-town Christmas", ["small-town"], "Small town, big heart."],
              ["royal", "Royals and castles", ["royal"], "Royal it is."],
              ["fake", "Fake dating", ["fake-dating"], "Fake dating, real feelings."],
              ["swap", "Swaps and switches", ["swap"], "Switcheroo, noted."],
              ["loop", "Time loops and do-overs", ["time-loop"], "Again and again, got it."],
              ["snow", "Snowed in", ["snowed-in"], "Snowed in, cozy."],
              ["faith", "Faith and the Nativity", ["faith"], "Faith stories, noted."],
              ["lgbtq", "LGBTQ+ love story", ["lgbtq"], "Love is love, got it."]]},
    {"id": "anim", "ask": "Animated or live action?", "skip": 0.2, "appeal": 1.0,
     "opts": [["anim", "Animated", ["animated"], "Animated, nice."], ["live", "Live action", ["live"], "Live action, got it."]]},
    {"id": "era", "ask": "When's it from?", "skip": 0.25, "appeal": 0.9, "dynamic": "era", "opts": []},
    {"id": "len", "ask": "How long have you got?", "skip": 0.15, "appeal": 0.9, "hard": True,
     "opts": [["u90", "Under 90 minutes", ["u90"], "Short and sweet."], ["u120", "Under 2 hours", ["u120"], "Under two hours, easy."],
              ["any", "Any length", ["any"], "All night if it's good."]]},
    {"id": "rel", "ask": "Made for TV or the big screen?", "skip": 0.2, "appeal": 1.0,
     "opts": [["tv", "Made for TV", ["tv"], "TV movie night."], ["big", "Big-screen release", ["theatrical"], "Big screen, got it."],
              ["stream", "Streaming premiere", ["streaming"], "Streaming originals, noted."]]},
    {"id": "origin", "ask": "A network you love?", "skip": 0.2, "appeal": 1.0, "gate": {"rel": ["tv", "stream"]},
     "opts": [["hallmark", "Hallmark", ["hallmark"], "Hallmark, of course."], ["lifetime", "Lifetime", ["lifetime"], "Lifetime, got it."],
              ["gaf", "Great American Family", ["gaf"], "Great American Family, noted."],
              ["netflix", "Netflix original", ["netflix-original"], "Netflix originals, got it."]]},
    {"id": "songs", "ask": "Singing along?", "skip": 0.2, "appeal": 1.0,
     "opts": [["yes", "Bring on the songs", ["musical", "concert"], "Songs it is."], ["no", "No musicals", ["nosongs"], "No singing, promise."]]},
    {"id": "xmas", "ask": "How Christmassy?", "skip": 0.2, "appeal": 1.0,
     "opts": [["all", "Full-on Christmas", ["allxmas"], "Full Christmas, got it."],
              ["barely", "Christmas in the background", ["barely"], "Secretly Christmas, nice."]]},
    {"id": "fame", "ask": "Crowd favorite or hidden gem?", "skip": 0.15, "appeal": 0.9, "dynamic": "fame", "opts": []},
]
Q_BY_ID = {q["id"]: q for q in QUESTIONS}
REASON_ORDER = ["mood", "story", "anim", "xmas", "rel", "origin", "songs", "fame", "era"]
QUIZ_VIBES = {t for q in QUESTIONS for o in q["opts"] for t in o[2]}
KID_BLOCK = {"horror", "spooky", "thriller", "grown-ups"}


def tokens(m: dict) -> list[str]:
    """Everything the quiz asks about, flattened into short tokens. A missing tag stays missing: the movie then
    counts as "Something else" for that question, never as a match (unknown is not "no")."""
    v = set(m.get("vibes") or [])
    cert, rt = m.get("certification"), m.get("runtime") or 0
    out = set(v & QUIZ_VIBES)
    if "animated" not in v:
        out.add("live")
    if not v & {"musical", "concert"}:
        out.add("nosongs")
    out.add("barely" if m.get("secretly") else "allxmas")
    if m.get("release") in ("tv", "streaming"):
        out.add(m["release"])
    if rt:
        out.add("any")
        if rt <= 120:
            out.add("u120")
        if rt < 90:
            out.add("u90")
    # Kid-safe only on evidence: a kids or family tag, nothing scary or adult, no PG-13 or stronger rating.
    # same certificate lists as npp/tags.py, TV ratings included (TV-14 isn't for little kids, TV-MA isn't for teens)
    if v & {"kids", "family"} and not v & KID_BLOCK and cert not in KID_UNSAFE_CERTS:
        out.add("kid")
    if cert not in GROWNUP_CERTS and "grown-ups" not in v:
        out.add("teen")
    return sorted(out)


def rows(movies: list[dict]) -> list[dict]:
    out = []
    for m in movies:
        p = m.get("providers") or {}
        out.append({"id": m["id"], "t": m["title"], "y": m["year"] or None, "rt": m.get("runtime") or 0, "p": m.get("poster"),
                    "s": (m.get("score") or {}).get("picks"), "pop": round(m.get("popularity") or 0, 2),
                    "w": site.services(m), "r": 1 if (p.get("rent") or p.get("buy")) else 0,
                    "f": franchise(m["title"]), "k": tokens(m), "o": site.other_service(m)})
        if seasons.few_ratings(m):
            out[-1]["lo"] = 1   # match.js says "Not enough ratings yet" in place of the number (rule R8)
    return out


def quiz_json(movies: list[dict]) -> str:
    spec = {"who": WHO, "who_needs": WHO_NEEDS, "q": QUESTIONS, "services": list(site.SERVICE_LABELS.items()),
            "max_q": MAX_Q, "target": TARGET, "min_gain": MIN_GAIN, "opt_cap": OPT_CAP, "few": FEW, "close_min": CLOSE_MIN,
            "reason_order": REASON_ORDER}
    # Tokens go out as numbers into spec["tok"]: the file is about a third smaller.
    rs = rows(movies)
    tok = sorted({t for r in rs for t in r["k"]})
    at = {t: i for i, t in enumerate(tok)}
    spec["tok"] = tok
    for r in rs:
        r["k"] = [at[t] for t in r["k"]]
        if not r["p"]:
            del r["p"]
        if not r["f"]:
            del r["f"]
        if r["w"] or not r["o"]:   # only needed when none of the big services has it
            del r["o"]
        if r["y"] is None:
            del r["y"]
    return json.dumps({"spec": spec, "m": rs}, separators=(",", ":"), ensure_ascii=False)


# -- the engine (Python mirror of site/match.js) -------------------------------------------------
def options(q: dict, pool: list[dict]) -> list[list]:
    """[[key, label, test, reaction], ...] built from the movies still in play. Dynamic questions cut the pool at its
    own median (fame) or thirds (era), so the split is always even. Empty options are dropped and at most OPT_CAP
    (the largest) are shown; everything else falls under "Something else"."""
    if q.get("dynamic") == "fame":
        pops = sorted(m["pop"] for m in pool)
        cut = pops[len(pops) // 2]
        opts = [["fav", "Crowd favorite", lambda m: m["pop"] >= cut, "Crowd pleaser, got it."],
                ["gem", "Hidden gem", lambda m: m["pop"] < cut, "Hidden gems, nice."]]
    elif q.get("dynamic") == "era":
        # A movie with no known year fits no era (it lands in "Something else"), and doesn't move the cut-offs.
        ys = sorted(m["y"] for m in pool if m.get("y"))
        if not ys:
            return []
        a, b = ys[len(ys) // 3], ys[2 * len(ys) // 3]
        if a == b:
            return []
        opts = [[f"<{a}", f"Before {a}", lambda m: bool(m.get("y")) and m["y"] < a, "Old school, love it."],
                [f"{a}-{b}", f"{a} to {b - 1}", lambda m: bool(m.get("y")) and a <= m["y"] < b, "Got it."],
                [f"{b}+", f"{b} and newer", lambda m: bool(m.get("y")) and m["y"] >= b, "Recent ones, got it."]]
    else:
        opts = [[k, label, (lambda need: lambda m: bool(need & m["ks"]))(set(toks)), react] for k, label, toks, react in q["opts"]]
    sized = [(sum(1 for m in pool if o[2](m)), i, o) for i, o in enumerate(opts)]
    sized = [x for x in sized if x[0] > 0]
    if len(sized) > OPT_CAP:
        sized = sorted(sorted(sized, key=lambda x: -x[0])[:OPT_CAP], key=lambda x: x[1])
    return [o for _, _, o in sized]


def gain(q: dict, pool: list[dict], opts: list[list]) -> float:
    """Expected bits of narrowing. Answers overlap (a funny romance fits two moods), so each movie casts ONE vote,
    split equally across the answers it fits ("Something else" if none). P(tap a) = votes(a) / N; the pile after the
    tap is every movie that fits a, so overlapping movies stay in both piles.
        gain = log2 N - sum_a P(a) * log2 |S_a|,  times (1 - skip) times appeal."""
    n = len(pool)
    if n <= 1 or not opts:
        return 0.0
    votes, size = Counter(), Counter()
    for m in pool:
        fit = [o[0] for o in opts if o[2](m)] or ["*"]
        for k in fit:
            votes[k] += 1 / len(fit)
            size[k] += 1
    if all(size[k] >= n for k in size):
        return 0.0
    exp = sum(votes[k] / n * math.log2(size[k]) for k in votes)
    return max(0.0, math.log2(n) - exp) * (1 - q["skip"]) * q["appeal"]


def rank(pool: list[dict]) -> list[dict]:
    """Scored movies first, best Picks Score first; unscored ("Not scored yet") after them by popularity.
    One movie per franchise. Unknown stays unknown: never treated as 0 or 45."""
    scored = sorted((m for m in pool if m["s"] is not None), key=lambda m: (-m["s"], -m["pop"], m["id"]))
    unscored = sorted((m for m in pool if m["s"] is None), key=lambda m: (-m["pop"], m["id"]))
    out, seen = [], set()
    for m in scored + unscored:
        if m["f"] and m["f"] in seen:
            continue
        seen.add(m["f"])
        out.append(m)
    return out


class Engine:
    def __init__(self, movies: list[dict], who: str, svcs: set[str], rent: bool = False):
        self.all = [dict(m, ks=set(m["k"])) for m in movies]
        need = WHO_NEEDS.get(who)
        ok = lambda m: (not need or need in m["ks"]) and (bool(svcs & set(m["w"])) or (rent and m["r"]))
        self.who, self.start = who, [m for m in self.all if ok(m)]
        self.pool, self.hist = list(self.start), []   # hist: (question, opts, answer key | "*" | None)

    def asked(self) -> set[str]:
        return {q["id"] for q, _, _ in self.hist}

    def answer_of(self, qid: str) -> str | None:
        return next((a for q, _, a in self.hist if q["id"] == qid), None)

    def next_question(self):
        """(question, options) to ask next, or None when it's time for results."""
        if len(self.pool) <= TARGET or len(self.hist) >= MAX_Q:
            return None
        asked, cands = self.asked(), []
        for q in QUESTIONS:
            if q["id"] in asked:
                continue
            gate = q.get("gate")
            if gate and not any(self.answer_of(g) in keys for g, keys in gate.items()):
                continue
            opts = options(q, self.pool)
            if self.who == "date" and q["id"] == "mood":
                opts = [o for o in opts if o[0] in q["date_opts"]]
                if len(opts) >= 2:      # date night: the mood question comes first, in date-night words
                    return q, opts
            g = gain(q, self.pool, opts)
            if g > MIN_GAIN:
                cands.append((-g, q["id"], q, opts))
        if not cands:
            return None
        _, _, q, opts = min(cands, key=lambda c: (c[0], c[1]))
        return q, opts

    def answer(self, q: dict, opts: list[list], key: str | None):
        if key == "*":
            sub = [m for m in self.pool if not any(o[2](m) for o in opts)]
        elif key is not None:
            test = next(o[2] for o in opts if o[0] == key)
            sub = [m for m in self.pool if test(m)]
        else:
            sub = self.pool
        if sub:
            self.pool = sub
        self.hist.append((q, opts, key))

    def fits(self, m: dict, opts: list[list], key: str) -> bool:
        return not any(o[2](m) for o in opts) if key == "*" else next(o[2] for o in opts if o[0] == key)(m)

    def picks(self) -> list[dict]:
        return rank(self.pool)[:TARGET]

    def close_call(self):
        """(movie, the answer it misses): a movie that misses exactly one soft answer, keeps every hard one and
        scores CLOSE_MIN or more. Shown on its own line, never in the main picks."""
        ids = {m["id"] for m in self.pool}
        series = {m["f"] for m in self.picks() if m.get("f")}   # never a sequel of a movie already picked
        answered = [(q, o, a) for q, o, a in self.hist if a is not None]
        for m in rank([m for m in self.start if m["id"] not in ids and (m["s"] or 0) >= CLOSE_MIN
                       and not (m.get("f") and m["f"] in series)]):
            miss = [(q, o, a) for q, o, a in answered if not self.fits(m, o, a)]
            if len(miss) == 1 and not miss[0][0].get("hard"):
                return m, miss[0]
        return None


# -- the page ------------------------------------------------------------------------------------
def match_page(data: str, targets: list[tuple[str, str, list[dict]]]) -> str:
    """/match/. The quiz needs JavaScript; without it the page offers the hand-picked list pages instead."""
    v = hashlib.sha256(data.encode()).hexdigest()[:10]
    picks = ("cozy", "comedy", "romance", "kids", "family", "date-night", "hallmark", "animated", "classic", "tearjerker")
    have = {p: h for p, h, _ in targets}
    links = "".join(f'<li><a href="{site.vibe_path(k)}">{site.e(have[site.vibe_path(k)])}</a></li>'
                    for k in picks if site.vibe_path(k) in have)
    body = f"""<main class="match">
<div class="mm" id="mm" data-src="/quiz.json?v={v}" aria-live="polite">
  <noscript><div class="mm-noscript"><h1>The Matchmaker needs JavaScript.</h1>
  <p>It asks a few quick questions and narrows {len(json.loads(data)["m"]):,} Christmas movies down to about five. Without
  JavaScript, these hand-ranked lists are the next best thing:</p><ul>{links}</ul></div></noscript>
  <p class="mm-loading">Loading the Matchmaker…</p>
</div>
</main>"""
    return site.page("Christmas Movie Matchmaker: find your movie in a few taps | North Pole Picks",
                     "Answer a few quick questions and get about five Christmas movies picked for you, with where to stream "
                     "them. Free, no sign-up.", "/match/", body,
                     head=f'<link rel="stylesheet" href="{site.asset("match.css")}">'
                          '<link rel="preload" href="/fonts/fraunces.woff2" as="font" type="font/woff2" crossorigin>',
                     scripts=f'<script src="{site.asset("match.js")}" defer></script>')
