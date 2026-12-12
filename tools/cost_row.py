"""Measure this Claude session's usage and append one row to data/cost-log.csv.

Same columns and rules as Clubhouse Tonight's cost log (bravo-watch docs/v2/DECISIONS.md, D-10 / R-13):
measured from the session's own transcript, never estimated; costs are API list prices, not Brent's bill.

Reads the newest transcript under ~/.claude/projects (or --transcript PATH) and its subagents' transcripts.
Counts each API call once (streamed chunks share a message id). Prices come from the per-model table below; for
a model not in the table it falls back to the harness's own running total (the transcript's latest "cost-state"
record) and says so. Calls that no transcript shows (web searches, the harness's side calls) are taken from that
checkpoint too: its cost per model minus what the transcripts priced up to it. Anything after it isn't counted.

Usage:  python tools/cost_row.py --kind build --note "tag review"   (prints the row and appends it)
        python tools/cost_row.py --kind tagcheck --dry-run
Measured "through this step": anything the session does after it runs (commit, push, PR) isn't in the row.
Run it again later in the same session and the new row holds only the usage since the earlier row(s).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "data" / "cost-log.csv"
COLUMNS = ["date", "kind", "minutes", "model", "steps", "tokens_new", "tokens_reread", "tokens_written",
           "tokens_out", "cost_usd_list", "cost_by_model", "session", "note"]

# US$ per million tokens, API list prices: input, output, cache read, cache write (1-hour), cache write (5-minute).
# claude-opus-5-5 measured Dec 7, 2026 by fitting the harness's own cost-state totals (exact fit).
# claude-sonnet-5-5 and claude-haiku-5-5 measured Dec 12, 2026 the same way: headless runs of each model with
# caching on, off and forced to 5 minutes, fitted to the harness's own per-model costUSD ("costBasis": "list");
# every run matched to the last digit (9 runs each). Sonnet stayed flat on a 227k-token prompt.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0, 0.20, 8.0, 5.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 4.0, 2.5),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.20, 0.125),
}
# Long-prompt pricing: a request whose prompt (new + re-read + written tokens) is above the threshold is charged
# these rates instead, for all of its tokens. Haiku 5.5 measured Dec 12, 2026: a 99,172-token prompt was priced
# flat and 100,033 at 5x, on every rate (input, output, cache read, both cache writes), up to 740k tokens.
LONG_PROMPT = {"claude-haiku-5-5": (100_000, (0.50, 2.50, 0.05, 1.0, 0.625))}


def call_cost(model: str, new: int, out: int, reread: int, w1h: int, w5m: int) -> float | None:
    """US$ list price of one API call, or None if the model's price isn't known."""
    if model not in PRICES:
        return None
    rates = PRICES[model]
    long = LONG_PROMPT.get(model)
    if long and new + reread + w1h + w5m > long[0]:
        rates = long[1]
    i, o, cr, w1, w5 = rates
    return (new * i + out * o + reread * cr + w1h * w1 + w5m * w5) / 1e6


def newest_transcript() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    here = "".join(ch if ch.isalnum() else "-" for ch in str(ROOT))   # the harness's folder name for this repo
    files = (glob.glob(os.path.join(base, "projects", glob.escape(here), "*.jsonl"))
             or glob.glob(os.path.join(base, "projects", "*", "*.jsonl")))   # sessions started elsewhere
    if not files:
        raise SystemExit("no session transcript found")
    return Path(max(files, key=os.path.getmtime))


def read_calls(path: Path, calls: dict, times: list | None = None) -> dict | None:
    """Add the transcript's API calls to `calls` (id -> (model, usage, timestamp)); return its latest
    cost-state record, with "_at" set to the newest timestamp written before it."""
    cost_state, last_ts = None, ""
    for line in path.open(encoding="utf-8"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("timestamp"):
            last_ts = max(last_ts, d["timestamp"])
            if times is not None:
                times.append(d["timestamp"])
        if d.get("type") == "cost-state":
            cost_state = d | {"_at": last_ts}
        m = d.get("message")
        if d.get("type") == "assistant" and isinstance(m, dict) and m.get("usage"):
            calls[m.get("id") or d.get("uuid")] = (m.get("model") or "unknown", m["usage"], d.get("timestamp") or "")
    return cost_state


def measure(path: Path) -> dict:
    """Every API call in the session's transcript and its subagents' transcripts (<session>/subagents/*.jsonl),
    each priced on its own. Calls no transcript shows (web searches, the harness's own side calls) come from
    the harness's latest cost-state checkpoint: its cost per model minus what the transcripts priced up to it."""
    calls: dict[str, tuple[str, dict, str]] = {}
    times: list[str] = []
    session = path.stem
    cost_state = read_calls(path, calls, times)
    subagents = sorted(path.with_suffix("").glob("subagents/*.jsonl"))
    for sub in subagents:
        read_calls(sub, calls)
    per: dict[str, dict] = {}
    upto: dict[str, float] = {}   # cost of each model's calls made by the checkpoint
    for model, u, ts in calls.values():
        t = per.setdefault(model, {"steps": 0, "new": 0, "reread": 0, "w1h": 0, "w5m": 0, "out": 0, "cost": 0.0})
        cc = u.get("cache_creation") or {}
        written = u.get("cache_creation_input_tokens") or 0
        c = {"new": u.get("input_tokens") or 0, "reread": u.get("cache_read_input_tokens") or 0,
             "w5m": cc.get("ephemeral_5m_input_tokens") or 0, "out": u.get("output_tokens") or 0}
        c["w1h"] = written - c["w5m"]
        for k, v in c.items():
            t[k] += v
        t["steps"] += 1
        price = call_cost(model, c["new"], c["out"], c["reread"], c["w1h"], c["w5m"]) or 0.0   # per call: long prompts
        t["cost"] += price
        if cost_state and ts and ts <= cost_state["_at"]:
            upto[model] = upto.get(model, 0.0) + price
    notes, costs = [], {}
    if subagents:
        notes.append(f"includes {len(subagents)} subagent transcript(s)")
    harness = (cost_state or {}).get("modelUsage") or {}
    for model, t in per.items():
        if model in PRICES:
            costs[model] = t["cost"]
        elif model in harness:
            costs[model] = harness[model].get("costUSD") or 0.0
            notes.append(f"{model} priced from the harness total at its last checkpoint")
        else:
            notes.append(f"{model}: no price known, cost left out")
    side = {}
    for model, h in harness.items():
        if model in per and model not in PRICES:
            continue   # already taken whole from the harness above
        extra = (h.get("costUSD") or 0.0) - upto.get(model, 0.0)
        if extra > 0.005:   # under half a cent is rounding, not a call
            side[model] = extra
            costs[model] = costs.get(model, 0.0) + extra
    if side:
        searches = sum(h.get("webSearchRequests") or 0 for h in harness.values())
        notes.append("calls no transcript shows, from the harness checkpoint: "
                     + ", ".join(f"{m} ${c:.2f}" for m, c in sorted(side.items()))
                     + (f" ({searches} web searches)" if searches else ""))
    if cost_state:
        t = cost_state.get("totalCostUSD")
        if t is not None:   # written now and then, so it can trail the transcript
            notes.append(f"harness total at its last checkpoint ${t:.2f}")
    ts = sorted(times)
    minutes = ""
    if len(ts) >= 2:
        a, b = (datetime.fromisoformat(x.replace("Z", "+00:00")) for x in (ts[0], ts[-1]))
        minutes = round((b - a).total_seconds() / 60)
    return {"per": per, "costs": costs, "minutes": minutes, "notes": notes, "session": session,
            "start": ts[0] if ts else None}


def row(kind: str, note: str, path: Path) -> dict:
    r = measure(path)
    per, costs = r["per"], r["costs"]
    total = lambda k: sum(t[k] for t in per.values())
    start = r["start"]
    day = (datetime.fromisoformat(start.replace("Z", "+00:00")) if start else datetime.now(timezone.utc))
    notes = [n for n in (note, *r["notes"], "measured through the logging step") if n]
    return {
        "date": day.astimezone(ZoneInfo("America/New_York")).date().isoformat(),
        "kind": kind,
        "minutes": r["minutes"],
        "model": "+".join(sorted(set(per) | set(costs))) or "unknown",
        "steps": total("steps"),
        "tokens_new": total("new"),
        "tokens_reread": total("reread"),
        "tokens_written": total("w1h") + total("w5m"),
        "tokens_out": total("out"),
        "cost_usd_list": f"{sum(costs.values()):.2f}",
        "cost_by_model": "; ".join(f"{m} {c:.2f}" for m, c in sorted(costs.items())),
        "session": r["session"],
        "note": "; ".join(notes),
    }


NUMERIC = ("minutes", "steps", "tokens_new", "tokens_reread", "tokens_written", "tokens_out")


def increment(r: dict, log: Path) -> dict:
    """A session that already has rows (it logged mid-way, then kept working) gets only what it used since:
    the earlier rows' numbers are subtracted, so the log stays a plain sum and nothing is counted twice."""
    if not log.exists() or not r.get("session"):
        return r
    with log.open(newline="", encoding="utf-8") as f:
        before = [x for x in csv.DictReader(f) if x.get("session") == r["session"]]
    if not before:
        return r
    out = dict(r)
    for k in NUMERIC:
        if isinstance(r.get(k), int):
            out[k] = r[k] - sum(int(x[k] or 0) for x in before)
    out["cost_usd_list"] = f"{float(r['cost_usd_list']) - sum(float(x['cost_usd_list'] or 0) for x in before):.2f}"
    out["cost_by_model"] = f"{r['model']} {out['cost_usd_list']}" if "+" not in r["model"] else r["cost_by_model"] + " (session total)"
    out["note"] = f"{r['note']}; adds to {len(before)} earlier row(s) for this session (session total ${r['cost_usd_list']})"
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kind", required=True, help="build, tagcheck, or another short name")
    ap.add_argument("--note", default="")
    ap.add_argument("--transcript", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    r = increment(row(a.kind, a.note, a.transcript or newest_transcript()), LOG)
    print(json.dumps(r, indent=1))
    if a.dry_run:
        return
    new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        w.writerow(r)


if __name__ == "__main__":
    main()
