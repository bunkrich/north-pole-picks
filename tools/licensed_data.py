"""Licensed data lives in a private repo; this tool moves it in and out of data/.

    python tools/licensed_data.py pull              # copy the pinned version into data/ (before tests, builds, refreshes)
    python tools/licensed_data.py pull --latest     # the private repo's newest version instead of the pinned one
    python tools/licensed_data.py push --files movies.json changes.json -m "data: refresh"
                                                    # publish changed files to the private repo, then pin that version
    python tools/licensed_data.py push --branch rejected --files movies.json -m "..."
                                                    # park data the tests rejected, for inspection (pin unchanged)
    python tools/licensed_data.py status            # which version is pinned, and do the local files match it

Why: this repo is public (the code is the portfolio), but some data files come from APIs whose terms let
us show the data on the site, not republish it as a dataset: TMDB and JustWatch (movies.json, changes.json,
airings.json's TMDB rows) and the Streaming Availability API (leaving.json, which bars redistribution).
Those files stay at their usual data/ paths, gitignored here, and live in the private repo named in
data/licensed.lock. The lock also pins the exact commit each public commit was built with, so a deploy
preview of an old branch renders the data that branch was tested on, and every data push changes the
lock, which is what tells Netlify to rebuild.

Access: DATA_REPO_TOKEN (a fine-grained token for the private repo only) when set: GitHub Actions uses a
read/write token, Netlify a read-only one. Without it, plain git credentials are used (a Claude session
with the repo attached, or Brent's own machine). DATA_REPO_URL overrides the address (the tests use a
local repo). Standard library only, like the rest of the project.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOCK = DATA / "licensed.lock"
CLONE = ROOT / ".cache" / "licensed"            # .cache/ is gitignored
FILES = ("movies.json", "changes.json", "leaving.json", "airings.json", "holidays.json")
BOT = ("north-pole-bot", "41898282+github-actions[bot]@users.noreply.github.com")


class DataError(RuntimeError):
    pass


def read_lock(lock: Path = LOCK) -> dict:
    return json.loads(lock.read_text())


def write_lock(commit: str, lock: Path = LOCK) -> None:
    info = read_lock(lock)
    info["commit"] = commit
    lock.write_text(json.dumps(info, indent=1) + "\n")


def remote_url(repo: str) -> str:
    if os.environ.get("DATA_REPO_URL"):
        return os.environ["DATA_REPO_URL"]
    token = os.environ.get("DATA_REPO_TOKEN", "").strip()
    return f"https://x-access-token:{token}@github.com/{repo}.git" if token else f"https://github.com/{repo}.git"


def git(*args: str, cwd: Path = CLONE, check: bool = True) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        msg = (p.stderr or p.stdout).strip()
        token = os.environ.get("DATA_REPO_TOKEN", "").strip()
        if token:
            msg = msg.replace(token, "***")       # never let a token reach a public Actions log
        raise DataError(f"git {args[0]} failed: {msg}")
    return p.stdout.strip()


def _clone(repo: str, clone: Path) -> None:
    """An empty local repo pointed at the private one (fetches are shallow: only the version we need)."""
    if not (clone / ".git").exists():
        clone.mkdir(parents=True, exist_ok=True)
        git("init", "-q", cwd=clone)
    git("remote", "remove", "origin", cwd=clone, check=False)
    git("remote", "add", "origin", remote_url(repo), cwd=clone)


def _fetch(ref: str, clone: Path) -> str:
    git("fetch", "-q", "--depth", "1", "origin", ref, cwd=clone)
    git("checkout", "-q", "--force", "--detach", "FETCH_HEAD", cwd=clone)
    git("clean", "-qfdx", cwd=clone)
    return git("rev-parse", "HEAD", cwd=clone)


def pull(latest: bool = False, lock: Path = LOCK, data: Path = DATA, clone: Path = CLONE) -> str:
    info = read_lock(lock)
    if not latest and not info.get("commit"):
        raise DataError(f"{lock.name} pins no commit yet; run push first")
    _clone(info["repo"], clone)
    sha = _fetch("main" if latest else info["commit"], clone)
    missing = [f for f in FILES if not (clone / f).exists()]
    if missing:
        raise DataError(f"{info['repo']}@{sha[:7]} is missing {', '.join(missing)}")
    for f in FILES:
        shutil.copy2(clone / f, data / f)
    return sha


def push(files: list[str], message: str, branch: str = "main", lock: Path = LOCK, data: Path = DATA,
         clone: Path = CLONE) -> str:
    """Commit data/<files> on top of the private repo's newest <branch> and push. Only the named files are
    copied, so a job that changed airings.json never overwrites a newer movies.json. On main the lock
    then pins the new commit; other branches (rejected data) leave the lock alone."""
    bad = [f for f in files if f not in FILES]
    if bad:
        raise DataError(f"not a licensed data file: {', '.join(bad)}")
    info = read_lock(lock)
    _clone(info["repo"], clone)
    for attempt in (1, 2):          # someone else may push between our fetch and push: refetch once
        try:
            _fetch(branch, clone)
        except DataError:
            if branch == "main" and git("ls-remote", "--heads", "origin", cwd=clone):
                raise                # main exists but couldn't be fetched: a real error
            # a brand-new private repo (first push) or the first rejected-data push: start the branch
            git("checkout", "-q", "--orphan", branch, cwd=clone)   # first rejected-data push
            git("rm", "-rfq", "--ignore-unmatch", ".", cwd=clone)
        for f in files:
            shutil.copy2(data / f, clone / f)
        git("add", *files, cwd=clone)
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=clone).returncode == 0:
            sha = git("rev-parse", "HEAD", cwd=clone)      # nothing changed: pin what is already there
            break
        git("-c", f"user.name={BOT[0]}", "-c", f"user.email={BOT[1]}", "commit", "-qm", message, cwd=clone)
        p = subprocess.run(["git", "push", "-q", "origin", f"HEAD:refs/heads/{branch}"]
                           + (["--force"] if branch != "main" else []), cwd=clone, capture_output=True, text=True)
        if p.returncode == 0:
            sha = git("rev-parse", "HEAD", cwd=clone)
            break
        if attempt == 2:
            raise DataError("push to the private data repo was rejected twice")
    if branch == "main":
        write_lock(sha, lock)
    return sha


def status(lock: Path = LOCK, data: Path = DATA, clone: Path = CLONE) -> str:
    info = read_lock(lock)
    lines = [f"pinned: {info['repo']}@{(info.get('commit') or 'none')[:12]}"]
    for f in FILES:
        here = data / f
        if not here.exists():
            lines.append(f"  {f}: missing locally (run: python tools/licensed_data.py pull)")
        elif (clone / f).exists() and git("rev-parse", "HEAD", cwd=clone, check=False) == info.get("commit"):
            same = here.read_bytes() == (clone / f).read_bytes()
            lines.append(f"  {f}: {'matches the pin' if same else 'changed locally'}")
        else:
            lines.append(f"  {f}: present (pull to compare with the pin)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pull")
    p.add_argument("--latest", action="store_true")
    p = sub.add_parser("push")
    p.add_argument("--files", nargs="+", required=True)
    p.add_argument("-m", "--message", required=True)
    p.add_argument("--branch", default="main")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "pull":
            sha = pull(latest=a.latest)
            print(f"licensed data: {', '.join(FILES)} from {read_lock()['repo']}@{sha[:12]}")
        elif a.cmd == "push":
            sha = push(a.files, a.message, branch=a.branch)
            print(f"licensed data: pushed {', '.join(a.files)} -> {a.branch}@{sha[:12]}")
        else:
            print(status())
    except DataError as e:
        print(f"licensed data: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
