"""Change log for data/curation.json: who changed which movie's data, when, and why.

Brent (Dec 7 2026): "are we marking where all these changes come from in a log so we can fine-tune later?"
data/curation-log.csv answers that. One row per changed entry (a movie's tag override, a sourced fact, an
exclude, an include, a Secretly Christmas pick...), with the PR, the AI that made it and the reason/source
stored in curation.json. Rule-level changes in npp/tags.py don't show up here; they're in the PR and its
build note, and their effect is in the PR's own movie list.

Usage
  python tools/curation_log.py --base origin/main --ai Claude --pr 70 --note "what the session did"
      append rows for everything this branch changed in curation.json compared with --base
  python tools/curation_log.py --backfill
      rebuild the file from git history (one-off; needs full history and, for the AI column, `gh`)

Append-only like data/runs.jsonl: never edit or delete old rows by hand.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "curation-log.csv"
CUR = "data/curation.json"
COLS = ["date", "pr", "ai", "section", "tmdb_id", "title", "change", "detail", "reason", "source", "commit"]
# Sections whose keys are TMDB ids. Everything else (keywords, limits...) is logged as a whole-section change.
ID_SECTIONS = ("vibes", "facts", "exclude_why", "secretly_christmas", "thanksgiving", "aliases", "feature")
LIST_SECTIONS = ("exclude", "include", "approved")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def load_at(ref: str | None) -> dict:
    if ref is None:
        return json.loads((ROOT / CUR).read_text())
    try:
        return json.loads(git("show", f"{ref}:{CUR}"))
    except subprocess.CalledProcessError:
        return {}


def titles() -> dict[str, str]:
    try:
        return {str(m["tmdb_id"]): f'{m["title"]} ({m.get("year") or "?"})'
                for m in json.loads((ROOT / "data" / "movies.json").read_text())}
    except (OSError, ValueError):
        return {}


def _short(v) -> str:
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 240 else s[:237] + "..."


def diff(old: dict, new: dict, names: dict[str, str]) -> list[dict]:
    rows = []

    def row(section, tid, change, detail="", reason="", source=""):
        rows.append({"section": section, "tmdb_id": tid, "title": names.get(str(tid), ""),
                     "change": change, "detail": _short(detail), "reason": _short(reason), "source": source})

    for sec in ID_SECTIONS:
        o, n = old.get(sec) or {}, new.get(sec) or {}
        if isinstance(o, list) or isinstance(n, list):   # older files kept some of these as lists
            o = {str(x): True for x in o} if isinstance(o, list) else o
            n = {str(x): True for x in n} if isinstance(n, list) else n
        for k in sorted(set(o) | set(n), key=str):
            if k.startswith("_") or o.get(k) == n.get(k):
                continue
            ov, nv = o.get(k), n.get(k)
            change = "added" if ov is None else "removed" if nv is None else "changed"
            if sec == "vibes":
                before, after = set(ov or []), set(nv or [])
                detail = " ".join(sorted(after - before) + [f"(dropped {t})" for t in sorted(before - after)])
                row(sec, k, change, detail)
            elif sec == "facts":
                val = nv if nv is not None else ov
                fields = {f: v for f, v in val.items() if f not in ("source", "why")} if isinstance(val, dict) else val
                row(sec, k, change, fields, (val or {}).get("why", "") if isinstance(val, dict) else "",
                    (val or {}).get("source", "") if isinstance(val, dict) else "")
            else:
                row(sec, k, change, "", nv if isinstance(nv, str) else ov if isinstance(ov, str) else "")
    for sec in LIST_SECTIONS:
        o, n = set(map(str, old.get(sec) or [])), set(map(str, new.get(sec) or []))
        why = new.get("exclude_why", {}) if sec == "exclude" else {}
        for k in sorted(n - o):
            row(sec, k, "added", "", why.get(k, ""))
        for k in sorted(o - n):
            row(sec, k, "removed")
    # include_titles: hand-picked movies named by title (no TMDB id known yet); one row per title
    o = {x["title"]: x for x in old.get("include_titles") or []}
    n = {x["title"]: x for x in new.get("include_titles") or []}
    for k in sorted(set(o) | set(n)):
        if o.get(k) != n.get(k):
            val = n.get(k) or o[k]
            rows.append({"section": "include_titles", "tmdb_id": "", "title": f'{k} ({val.get("year") or "?"})',
                         "change": "added" if k not in o else "removed" if k not in n else "changed",
                         "detail": _short({"aka": val["aka"]}) if val.get("aka") else "",
                         "reason": _short(val.get("why", "")), "source": val.get("source", "")})
    for sec in sorted(set(old) | set(new)):
        if (sec not in ID_SECTIONS + LIST_SECTIONS + ("include_titles",) and not sec.startswith("_")
                and old.get(sec) != new.get(sec)):
            row(sec, "", "changed", "section-level setting changed")
    return rows


def append(rows: list[dict], meta: dict) -> int:
    new_file = not LOG.exists()
    with LOG.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new_file:
            w.writeheader()
        for r in rows:
            w.writerow({**{c: "" for c in COLS}, **meta, **r})
    return len(rows)


def ai_for(pr: str, message: str) -> str:
    """Which AI made a PR: from its branch name (claude/, gemini/, codex/ or chatgpt/), else commit trailers."""
    if pr:
        try:
            ref = subprocess.run(["gh", "api", f"repos/bunkrich/north-pole-picks/pulls/{pr}", "--jq", ".head.ref"],
                                 capture_output=True, text=True, check=True).stdout.strip().lower()
            for prefix, name in (("claude/", "Claude"), ("gemini/", "Gemini"), ("codex/", "ChatGPT"),
                                 ("chatgpt/", "ChatGPT")):
                if ref.startswith(prefix):
                    return name
        except (OSError, subprocess.CalledProcessError):
            pass
    if re.search(r"Co-Authored-By: Claude", message, re.I):
        return "Claude"
    return "unknown"


def backfill() -> None:
    if LOG.exists():
        sys.exit(f"{LOG.name} already exists; backfill only builds it from scratch")
    names = titles()
    total = 0
    commits = git("log", "--reverse", "--first-parent", "--format=%H", "HEAD", "--", CUR).split()
    for sha in commits:
        message = git("log", "-1", "--format=%B", sha)
        date = git("log", "-1", "--format=%ad", "--date=short", sha).strip()
        m = re.search(r"\(#(\d+)\)\s*$", message.splitlines()[0])
        pr = m.group(1) if m else ""
        rows = diff(load_at(f"{sha}^"), load_at(sha), names)
        total += append(rows, {"date": date, "pr": pr, "ai": ai_for(pr, message), "commit": sha[:7]})
    print(f"backfilled {total} rows from {len(commits)} commits into {LOG.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--base", default="origin/main", help="git ref to compare the working copy against")
    ap.add_argument("--ai", help="who made the change: Claude, Gemini, ChatGPT or Brent")
    ap.add_argument("--pr", default="", help="PR number, if known")
    ap.add_argument("--date", help="YYYY-MM-DD (default: today)")
    a = ap.parse_args()
    if a.backfill:
        return backfill()
    if not a.ai:
        sys.exit("--ai is required (Claude, Gemini, ChatGPT or Brent)")
    rows = diff(load_at(a.base), load_at(None), titles())
    n = append(rows, {"date": a.date or datetime.date.today().isoformat(), "pr": a.pr, "ai": a.ai, "commit": ""})
    print(f"logged {n} curation changes to {LOG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
