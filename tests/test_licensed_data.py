"""tools/licensed_data.py against a local bare repo standing in for the private data repo (no network)."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("licensed_data", ROOT / "tools" / "licensed_data.py")
ld = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ld)


def sh(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class LicensedData(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bare = self.tmp / "private.git"
        sh("git", "init", "-q", "--bare", "-b", "main", str(self.bare), cwd=self.tmp)
        seed = self.tmp / "seed"
        seed.mkdir()
        sh("git", "init", "-q", "-b", "main", cwd=seed)
        for f in ld.FILES:
            (seed / f).write_text(json.dumps({"file": f, "v": 1}))
        sh("git", "add", ".", cwd=seed)
        sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "seed", cwd=seed)
        sh("git", "push", "-q", str(self.bare), "main", cwd=seed)
        self.v1 = sh("git", "rev-parse", "HEAD", cwd=seed)
        self.data = self.tmp / "data"
        self.data.mkdir()
        self.lock = self.data / "licensed.lock"
        self.lock.write_text(json.dumps({"repo": "bunkrich/north-pole-picks-data", "commit": self.v1}))
        self.env = mock.patch.dict(os.environ, {"DATA_REPO_URL": str(self.bare)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def kw(self, name="clone"):
        return {"lock": self.lock, "data": self.data, "clone": self.tmp / name}

    def test_pull_copies_the_pinned_version(self):
        self.assertEqual(ld.pull(**self.kw()), self.v1)
        for f in ld.FILES:
            self.assertEqual(json.loads((self.data / f).read_text()), {"file": f, "v": 1})

    def test_push_publishes_only_the_named_files_and_pins_the_new_commit(self):
        ld.pull(**self.kw())
        (self.data / "movies.json").write_text('{"v": 2}')
        (self.data / "airings.json").write_text('{"v": "local edit, not pushed"}')
        sha = ld.push(["movies.json"], "data: refresh", **self.kw())
        self.assertNotEqual(sha, self.v1)
        self.assertEqual(ld.read_lock(self.lock)["commit"], sha)
        other = self.tmp / "other-data"
        other.mkdir()
        ld.pull(lock=self.lock, data=other, clone=self.tmp / "clone2")
        self.assertEqual((other / "movies.json").read_text(), '{"v": 2}')
        self.assertEqual(json.loads((other / "airings.json").read_text())["v"], 1)

    def test_a_job_never_overwrites_files_another_job_pushed(self):
        # airings job pulled the old pin; meanwhile the refresh pushed a new movies.json
        ld.pull(**self.kw("airings"))
        stale_lock = self.lock.read_text()
        refresh_data = self.tmp / "refresh-data"
        refresh_data.mkdir()
        ld.pull(lock=self.lock, data=refresh_data, clone=self.tmp / "refresh")
        (refresh_data / "movies.json").write_text('{"v": "fresh movies"}')
        ld.push(["movies.json"], "refresh", lock=self.lock, data=refresh_data, clone=self.tmp / "refresh")
        self.lock.write_text(stale_lock)
        (self.data / "airings.json").write_text('{"v": "fresh airings"}')
        ld.push(["airings.json"], "airings", **self.kw("airings"))
        ld.pull(lock=self.lock, data=self.data, clone=self.tmp / "check")
        self.assertEqual((self.data / "movies.json").read_text(), '{"v": "fresh movies"}')
        self.assertEqual((self.data / "airings.json").read_text(), '{"v": "fresh airings"}')

    def test_push_with_no_changes_pins_the_current_head(self):
        ld.pull(**self.kw())
        self.assertEqual(ld.push(["movies.json"], "noop", **self.kw()), self.v1)

    def test_rejected_data_goes_to_a_side_branch_and_leaves_the_pin(self):
        ld.pull(**self.kw())
        (self.data / "movies.json").write_text('{"v": "bad"}')
        ld.push(["movies.json"], "rejected run", branch="rejected", **self.kw())
        self.assertEqual(ld.read_lock(self.lock)["commit"], self.v1)
        ld.pull(**self.kw("fresh"))
        self.assertEqual(json.loads((self.data / "movies.json").read_text())["v"], 1)

    def test_first_push_to_an_empty_private_repo(self):
        empty = self.tmp / "empty.git"
        sh("git", "init", "-q", "--bare", "-b", "main", str(empty), cwd=self.tmp)
        for f in ld.FILES:
            (self.data / f).write_text(f'"{f} today"')
        with mock.patch.dict(os.environ, {"DATA_REPO_URL": str(empty)}):
            sha = ld.push(list(ld.FILES), "first copy", **self.kw("boot"))
            for f in ld.FILES:
                (self.data / f).unlink()
            ld.pull(**self.kw("after"))
        self.assertEqual(ld.read_lock(self.lock)["commit"], sha)
        self.assertEqual((self.data / "airings.json").read_text(), '"airings.json today"')

    def test_only_licensed_files_can_be_pushed(self):
        with self.assertRaises(ld.DataError):
            ld.push(["curation.json"], "nope", **self.kw())

    def test_errors_never_print_the_token(self):
        with mock.patch.dict(os.environ, {"DATA_REPO_URL": str(self.tmp / "nowhere.git"),
                                          "DATA_REPO_TOKEN": "s3cret-token"}):
            with self.assertRaises(ld.DataError) as e:
                ld.git("ls-remote", str(self.tmp / "s3cret-token" / "missing.git"), cwd=self.tmp)   # error echoes the path
        self.assertNotIn("s3cret-token", str(e.exception))


class PublicRepo(unittest.TestCase):
    def test_licensed_files_are_never_committed_here(self):
        tracked = sh("git", "ls-files", "data", cwd=ROOT).splitlines()
        for f in ld.FILES:
            self.assertNotIn(f"data/{f}", tracked, f"{f} is licensed data: it lives in the private repo")
        ignored = (ROOT / ".gitignore").read_text()
        for f in ld.FILES:
            self.assertIn(f"data/{f}", ignored)


if __name__ == "__main__":
    unittest.main()
