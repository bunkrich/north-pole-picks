"""Guards from the Dec 11, 2026 accuracy and reliability audit (docs/audit-2026-12-11/).

F-01: licensed data once left this public repo as Actions artifacts ("fetched-data", Dec 9). No workflow may
upload a licensed file, or the whole data folder, as an artifact again.

The verified-*.json files in docs/deep-check/ bank research extras for later features. They share one shape so
a future feature can read any of them: tmdb_id, type, value, source, checked, links.
"""
import json
import re
import unittest
from pathlib import Path

from tools import licensed_data as ld

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
VERIFIED = sorted((ROOT / "docs" / "deep-check").glob("verified-*.json"))
TYPES = {"missing_movie", "fun_fact", "based_on", "sequel", "remake_of", "franchise", "alt_title", "filmed_in", "set_in"}


def artifact_paths(workflow: str) -> list[str]:
    """Every path an actions/upload-artifact step in this workflow uploads."""
    paths = []
    for step in re.split(r"\n\s*- (?=name:|uses:)", workflow):
        if "actions/upload-artifact" not in step:
            continue
        m = re.search(r"\n\s*path:\s*(\|[^\n]*\n(?:\s+.*\n?)+|[^\n]+)", step)
        if m:
            paths += [p.strip() for p in m.group(1).lstrip("|").splitlines() if p.strip()]
    return paths


class NoLicensedArtifacts(unittest.TestCase):
    def test_no_workflow_uploads_licensed_data_as_an_artifact(self):
        for wf in sorted(WORKFLOWS.glob("*.yml")):
            for path in artifact_paths(wf.read_text()):
                clean = path.strip("\"'").rstrip("/")
                with self.subTest(workflow=wf.name, path=path):
                    self.assertNotIn(clean, {"data", "./data", "data/*", "data/**", ".", "./"},
                                     "an artifact of the whole data folder would include licensed files")
                    for f in ld.FILES:
                        self.assertFalse(clean.endswith(f"data/{f}") or clean == f,
                                         f"{f} is licensed data: never upload it as an artifact from this public repo")

    def test_the_parser_sees_the_upload_steps(self):
        found = [p for wf in WORKFLOWS.glob("*.yml") for p in artifact_paths(wf.read_text())]
        uses = sum(wf.read_text().count("actions/upload-artifact") for wf in WORKFLOWS.glob("*.yml"))
        self.assertEqual(len(found), uses, "every upload-artifact step should have a path this test can read")

    def test_the_parser_catches_a_licensed_upload(self):
        bad = "jobs:\n  x:\n    steps:\n      - uses: actions/upload-artifact@v4\n        with:\n          path: data/movies.json\n"
        self.assertEqual(artifact_paths(bad), ["data/movies.json"])


class VerifiedExtras(unittest.TestCase):
    def test_every_file_has_the_fixed_shape(self):
        self.assertTrue(VERIFIED, "docs/deep-check/verified-*.json should exist")
        for path in VERIFIED:
            doc = json.loads(path.read_text())
            self.assertIn("items", doc, path.name)
            for n, item in enumerate(doc["items"]):
                with self.subTest(file=path.name, item=n):
                    self.assertEqual(set(item) - {"note"}, {"tmdb_id", "type", "value", "source", "checked", "links"})
                    self.assertIn(item["type"], TYPES)
                    self.assertTrue(item["tmdb_id"] is None or isinstance(item["tmdb_id"], int))
                    self.assertRegex(item["source"], r"^https://")
                    self.assertRegex(item["checked"], r"^\d{4}-\d{2}-\d{2}$")
                    self.assertTrue(all(isinstance(x, int) for x in item["links"]))
                    self.assertTrue(item["value"])

    def test_no_imdb_or_fan_wiki_sources(self):
        for path in VERIFIED:
            for item in json.loads(path.read_text())["items"]:
                host = item["source"].split("/")[2]
                self.assertNotRegex(host, r"imdb\.com|omdbapi\.com|fandom\.com|wikia\.", f"{path.name}: {item['source']}")


class Corrections(unittest.TestCase):
    """docs/audit-2026-12-11/proposed-corrections.json: what was agreed is in curation.json with its source, and
    nothing waiting for Brent, in conflict or dropped was applied by the script."""

    def setUp(self):
        self.rows = json.loads((ROOT / "docs" / "audit-2026-12-11" / "proposed-corrections.json").read_text())["corrections"]
        self.cur = json.loads((ROOT / "data" / "curation.json").read_text())

    def test_every_row_has_evidence_and_a_known_status(self):
        for c in self.rows:
            with self.subTest(c["id"]):
                self.assertIn(c["status"], {"proposed", "agreed", "dropped", "conflict", "needs Brent"})
                self.assertTrue(c["evidence"] and all(e["source"].startswith("https://") and e["checked"] for e in c["evidence"]))
                self.assertNotRegex(" ".join(e["source"] for e in c["evidence"]), r"imdb\.com|omdbapi\.com|fandom\.com|wikia\.")

    def test_agreed_rows_are_in_curation_with_a_source(self):
        for c in self.rows:
            if c["status"] != "agreed":
                continue
            where, new = c["curation"]["section"], c["curation"]["entry"]
            with self.subTest(c["id"]):
                if where == "facts":
                    fact = self.cur["facts"][str(c["tmdb_id"])]
                    self.assertTrue(fact.get("source"))
                    for k, v in new.items():
                        got = fact[k]
                        if k == "premiere":   # a second debut ("then") added later does not undo the correction
                            got = {a: b for a, b in got.items() if a != "then"}
                        self.assertEqual(got, v)
                elif where == "exclude":   # an agreed exclude: in the list, with its reason
                    self.assertIn(c["tmdb_id"], self.cur["exclude"])
                    self.assertTrue(self.cur["exclude_why"].get(str(c["tmdb_id"]), "").strip())
                else:
                    self.assertIn(new, self.cur["vibes"][str(c["tmdb_id"])])

    def test_a_pinned_premiere_names_a_network_only_for_tv_and_streaming(self):
        for c in self.rows:
            p = c["proposed"] if c["field"] == "premiere" and c["status"] == "agreed" else None
            if p and p["how"] in ("theaters", "video"):
                self.assertIsNone(p["where"], c["id"])


if __name__ == "__main__":
    unittest.main()
