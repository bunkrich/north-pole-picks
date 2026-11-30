import json
import tempfile
import unittest
from pathlib import Path

from npp import catalog, pipeline, site
from tests.helpers import fixture


class SiteBuild(unittest.TestCase):
    def test_build_renders_pages_and_escapes_text(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        evil = catalog.build_record(fixture("tmdb_elf.json") | {"id": 1, "title": '<script>x</script> "Noël"'})
        records = [elf, evil]
        pipeline.finalise(records, {"launch_limit": None})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            self.assertEqual(site.build(records, out, updated="Dec 1, 2026"), 2)
            index = (out / "index.html").read_text()
            self.assertIn("/movie/elf-2003/", index)
            self.assertNotIn("<script>x</script>", index)
            page = (out / "movie" / "elf-2003" / "index.html").read_text()
            self.assertIn("Max", page)
            self.assertIn('"@type": "Movie"', page)
            data = json.loads((out / "movies.json").read_text())
            self.assertEqual({r["id"] for r in data}, {r["id"] for r in records})
            for f in ("about/index.html", "404.html", "sitemap.xml", "style.css", "app.js", "robots.txt"):
                self.assertTrue((out / f).exists(), f)

    def test_featured_limit(self):
        rs = [{"tmdb_id": i, "ratings": {"tmdb": {"value": 7, "votes": i}}} for i in range(10)]
        pipeline.mark_featured(rs, 3)
        self.assertEqual({r["tmdb_id"] for r in rs if r["featured"]}, {7, 8, 9})

    def test_empty_catalog_builds(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(site.build([], Path(d) / "dist"), 0)


if __name__ == "__main__":
    unittest.main()
