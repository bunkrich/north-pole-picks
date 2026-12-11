"""Backup trigger for the data refresh (Dec 11, 2026 audit, finding F-02; Brent agreed Dec 11).

GitHub has not fired "Refresh data"'s own schedule on this repo since it was re-created on Dec 8, 2026: every refresh
so far was started by hand. GitHub does run "Refresh TV airings" on its schedule (hours late), so that workflow runs
this script as its last step: if no refresh has started lately, it starts one through the workflow_dispatch API.

"Lately" follows the refresh's own cadence: 20 hours in December (daily), 8 days the rest of the year (weekly).
A failed run does not count, so a refresh that failed this morning is tried again on the next airings run.

It still depends on GitHub running the airings schedule. It needs no new secret: the workflow's built-in token
with `actions: write` may start a workflow_dispatch run.

    GITHUB_REPOSITORY=owner/repo GITHUB_TOKEN=... python tools/refresh_nudge.py [--dry-run]

Never exits non-zero: a failed nudge must not fail the airings run. It prints what it did.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

WORKFLOW = "refresh.yml"
BRANCH = "main"            # scheduled workflows only run on the default branch
WAITING = {"queued", "in_progress", "requested", "waiting", "pending"}


def max_age(now: datetime) -> timedelta:
    return timedelta(hours=20) if now.month == 12 else timedelta(days=8)


def last_good_start(runs: list[dict]) -> datetime | None:
    """When the newest run that succeeded, or is still going, was created. Failed and cancelled runs don't count."""
    for run in sorted(runs, key=lambda r: r.get("created_at") or "", reverse=True):
        if run.get("status") in WAITING or run.get("conclusion") == "success":
            return datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
    return None


def due(runs: list[dict], now: datetime) -> bool:
    last = last_good_start(runs)
    return last is None or now - last > max_age(now)


def api(method: str, path: str, token: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(f"https://api.github.com{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "refresh-nudge"})
    with urllib.request.urlopen(req, timeout=30) as res:
        raw = res.read()
    return json.loads(raw) if raw else {}


def main(argv: list[str]) -> int:
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", "")
    if not repo or not token:
        print("refresh nudge: no GITHUB_REPOSITORY or GITHUB_TOKEN, skipped")
        return 0
    try:
        runs = api("GET", f"/repos/{repo}/actions/workflows/{WORKFLOW}/runs?per_page=20", token).get("workflow_runs", [])
        now = datetime.now(timezone.utc)
        last = last_good_start(runs)
        if not due(runs, now):
            print(f"refresh nudge: not needed, a refresh started {last:%Y-%m-%d %H:%M} UTC")
            return 0
        if "--dry-run" in argv:
            print(f"refresh nudge: would start {WORKFLOW} (last good start: {last})")
            return 0
        api("POST", f"/repos/{repo}/actions/workflows/{WORKFLOW}/dispatches", token, {"ref": BRANCH})
        print(f"refresh nudge: started {WORKFLOW} on {BRANCH} (last good start: {last})")
    except Exception as e:  # noqa: BLE001 - never fail the airings run
        print(f"::warning::refresh nudge failed ({type(e).__name__}: {e})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
