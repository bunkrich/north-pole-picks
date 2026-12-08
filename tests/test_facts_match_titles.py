"""Every curation fact must be about the movie it's filed under (Dec 8 2026).

Gemini's #68 audit filed 17 facts one row off in network schedules: Holiday Road Trip got A Snow Globe
Christmas's premiere date, and so on. Each fact's "why" starts with the title its source used, so a
mismatch with the movie's own title (or a listed "aka") catches that kind of shift."""
import json
import re
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s).lower())


class FactsMatchTitles(unittest.TestCase):
    def test_why_names_the_same_movie(self):
        facts = json.loads((ROOT / "data" / "curation.json").read_text())["facts"]
        movies = {str(m["tmdb_id"]): m for m in json.loads((ROOT / "data" / "movies.json").read_text())}
        bad = []
        for tid, f in facts.items():
            m = movies.get(tid)
            if tid.startswith("_") or not m or ":" not in f.get("why", ""):
                continue
            named = norm(f["why"].split(":")[0].split(" (")[0])
            titles = {norm(m["title"]), norm(m.get("original_title") or ""), norm(f.get("aka", ""))} - {""}
            if not any(named in t or t in named for t in titles):
                bad.append(f'{tid} {m["title"]!r}: why names {f["why"].split(":")[0]!r}')
        self.assertFalse(bad, "facts filed under the wrong movie:\n" + "\n".join(bad))


if __name__ == "__main__":
    unittest.main()
