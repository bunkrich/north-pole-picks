"""Phase 1, part 2: turn the six sample-check result files into error rates per field and rank band.

The result files are written by the sample checkers (one per band, 20 movies each) and live outside the repo,
because their inputs carry licensed text. Run:

    python tools/audit/phase1_errors.py <folder with result-*.json>

Writes docs/audit-2026-12-11/phase1-error-rates.json and phase1-sample-findings.json (no licensed text:
ids, titles, verdicts, the value a public source gave, and that source's URL).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.audit.common import OUT  # noqa: E402

CHECKED = "2026-12-11"
METHOD = "web search result summaries (pages could not be opened in this session)"
BANDS = ["1-100", "101-300", "301-1000", "1001-1500", "1501-2500", "2501plus"]
FIELDS = ["inclusion", "identity", "year", "premiere", "network", "certification", "credits"]
VERDICTS = ["ok", "wrong", "missing_fillable", "unverifiable", "n/a"]


def wilson(wrong: int, n: int, z: float = 1.645) -> list[float] | None:
    """90% Wilson interval for wrong/n, in percent. None when nothing could be verified."""
    if not n:
        return None
    p = wrong / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(100 * max(0.0, mid - half), 1), round(100 * min(1.0, mid + half), 1)]


def verdict_of(row: dict, field: str) -> dict:
    v = row.get(field)
    if field == "year" and not isinstance(v, dict):   # two checkers renamed the clashing key
        v = row.get("year_check")
    return v if isinstance(v, dict) else {}


def rate(counts: dict) -> dict:
    verifiable = counts["ok"] + counts["wrong"]
    return {**counts, "verifiable": verifiable,
            "error_rate_pct": round(100 * counts["wrong"] / verifiable, 1) if verifiable else None,
            "error_rate_90pct_interval": wilson(counts["wrong"], verifiable)}


def main(folder: Path) -> None:
    rates: dict = {"checked": CHECKED, "method": METHOD, "sample_per_band": 20, "bands": {}, "all": {}}
    findings: list[dict] = []
    total = {f: dict.fromkeys(VERDICTS, 0) for f in FIELDS}
    tag_total = {"movies": 0, "tags_checked": 0, "tags_wrong": 0, "tags_missing": 0, "movies_with_wrong": 0,
                 "movies_with_missing": 0}
    with (OUT / "phase1-sample.csv").open() as fh:
        n_tags = {int(r["tmdb_id"]): len([t for t in r["our_tags"].split(";") if t]) for r in csv.DictReader(fh)}
    for band in BANDS:
        rows = json.loads((folder / f"result-{band}.json").read_text())["movies"]
        label = band.replace("plus", "+")
        per = {f: dict.fromkeys(VERDICTS, 0) for f in FIELDS}
        tags = dict.fromkeys(tag_total, 0)
        cover = {"good": 0, "thin": 0, "none": 0}
        for r in rows:
            cover[r.get("coverage") or "none"] = cover.get(r.get("coverage") or "none", 0) + 1
            for f in FIELDS:
                v = verdict_of(r, f)
                verdict = v.get("verdict") if v.get("verdict") in VERDICTS else "unverifiable"
                per[f][verdict] += 1
                total[f][verdict] += 1
                if verdict in ("wrong", "missing_fillable"):
                    findings.append({"band": label, "rank": r["rank"], "tmdb_id": r["tmdb_id"], "title": r["title"],
                                     "field": f, "verdict": verdict, "found": v.get("found"), "note": v.get("note") or "",
                                     "source": v.get("source"), "date_checked": CHECKED, "method": METHOD,
                                     "source_opened": False})
            tags["movies"] += 1
            tags["tags_checked"] += n_tags.get(r["tmdb_id"], 0)
            for key in ("tags_wrong", "tags_missing"):
                items = r.get(key) or []
                tags[key] += len(items)
                tags["movies_with_" + key.split("_")[1]] += bool(items)
                for t in items:
                    findings.append({"band": label, "rank": r["rank"], "tmdb_id": r["tmdb_id"], "title": r["title"],
                                     "field": "tags", "verdict": "wrong" if key == "tags_wrong" else "missing",
                                     "found": t.get("tag"), "note": t.get("reason") or "", "source": t.get("source"),
                                     "confidence": t.get("confidence"), "date_checked": CHECKED, "method": METHOD,
                                     "source_opened": False})
        for k in tag_total:
            tag_total[k] += tags[k]
        rates["bands"][label] = {"coverage": cover, "fields": {f: rate(per[f]) for f in FIELDS}, "tags": tags}
    rates["all"] = {"fields": {f: rate(total[f]) for f in FIELDS}, "tags": tag_total}
    rates["not_measured"] = {"availability": "needs JustWatch/TMDB pages; the session's network blocks them. See Phase 3."}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "phase1-error-rates.json").write_text(json.dumps(rates, indent=1) + "\n")
    (OUT / "phase1-sample-findings.json").write_text(json.dumps(findings, indent=1, ensure_ascii=False) + "\n")
    for f in FIELDS:
        row = [f"{rates['bands'][b.replace('plus', '+')]['fields'][f]['wrong']}/"
               f"{rates['bands'][b.replace('plus', '+')]['fields'][f]['verifiable']}" for b in BANDS]
        print(f"{f:14}", *row, "| all", f"{total[f]['wrong']}/{total[f]['ok'] + total[f]['wrong']}", sep="  ")
    print(len(findings), "findings written")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
