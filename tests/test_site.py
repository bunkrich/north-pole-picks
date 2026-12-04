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
            self.assertIn("NPP_ANALYTICS", index)
            for f in ("about/index.html", "404.html", "sitemap.xml", "style.css", "app.js", "robots.txt", "track.js", "me/index.html"):
                self.assertTrue((out / f).exists(), f)

    def test_featured_limit(self):
        rs = [{"tmdb_id": i, "ratings": {"tmdb": {"value": 7, "votes": i}}} for i in range(10)]
        pipeline.mark_featured(rs, 3)
        self.assertEqual({r["tmdb_id"] for r in rs if r["featured"]}, {7, 8, 9})

    def test_share_card_on_pages_without_their_own_image(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build([], out, updated="Dec 1, 2026")
            self.assertTrue((out / "share.png").exists())
            for f in ("index.html", "about/index.html"):
                html = (out / f).read_text()
                self.assertIn(f'og:image" content="{site.BASE_URL}/share.png"', html)
                self.assertIn('twitter:card" content="summary_large_image"', html)

    def test_drinking_game_and_similar_movies(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        twin = catalog.build_record(fixture("tmdb_elf.json") | {"id": 2, "title": "Elf Two"})
        records = [elf, twin]
        pipeline.finalise(records, {"launch_limit": None})
        games = {"elf-2003": [["sip", "Buddy eats <syrup>"], ["finish", "the city sings"]]}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026", games=games)
            page = (out / "movie" / "elf-2003" / "index.html").read_text()
            self.assertIn("Drinking game</h2>", page)
            self.assertIn("Buddy eats &lt;syrup&gt;", page)
            self.assertIn("Finish your drink", page)
            self.assertIn("More like this", page)
            self.assertIn(f'href="/movie/{twin["id"]}/"', page)
            self.assertIn('data-track="similar"', page)
            other = (out / "movie" / twin["id"] / "index.html").read_text()
            self.assertNotIn("drinking game</h2>", other)
            hub = (out / "drinking-games" / "index.html").read_text()
            self.assertIn("/movie/elf-2003/", hub)
            self.assertNotIn(f"/movie/{twin['id']}/", hub)
            self.assertIn("/drinking-games/", (out / "sitemap.xml").read_text())

    def test_drinking_game_ids_exist(self):
        """Every game in the committed rules should point at a real movie (typos would silently hide it)."""
        ids = {m["id"] for m in catalog.load(site.ROOT / "data" / "movies.json")}
        missing = set(site.load_games()) - ids
        self.assertFalse(missing, f"drinking_games.json ids not in the dataset: {missing}")

    def test_empty_catalog_builds(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(site.build([], Path(d) / "dist"), 0)


if __name__ == "__main__":
    unittest.main()


class SecretlyChristmas(unittest.TestCase):
    def test_flagged_movies_get_their_own_section(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        dh = catalog.build_record(fixture("tmdb_elf.json") | {"id": 562, "title": "Die Hard", "release_date": "1988-07-15"})
        records = [elf, dh]
        pipeline.finalise(records, {"launch_limit": None, "secretly_christmas": {"562": "Die Hard"}})
        self.assertEqual([r["secretly"] for r in records], [False, True])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026")
            index = (out / "index.html").read_text()
            main, secret = index.split('id="secretly"')
            self.assertIn("/movie/elf-2003/", main)
            self.assertNotIn("/movie/die-hard-1988/", main)
            self.assertIn("/movie/die-hard-1988/", secret)
            self.assertTrue(json.loads((out / "movies.json").read_text())[1]["x"] in (True, False))


class RunLog(unittest.TestCase):
    def test_entry_counts_changes(self):
        old = [{"tmdb_id": 1, "score": {"picks": 70}, "providers": {}}, {"tmdb_id": 2, "score": {}, "providers": {}}]
        new = [{"tmdb_id": 1, "score": {"picks": 75}, "providers": {}, "ratings": {"imdb": {}}},
               {"tmdb_id": 3, "score": {}, "providers": {}, "ratings": {}}]
        e = pipeline.run_entry(old, new, {"omdb": "ok"})
        self.assertEqual((e["status"], e["added"], e["removed"], e["changed"], e["with_imdb"]), ("ok", 1, 1, 1, 1))
        self.assertEqual(pipeline.run_entry(old, new, {"omdb": "no key"})["status"], "partial")


class Services(unittest.TestCase):
    def test_channel_variants_fold_into_one_service(self):
        m = {"providers": {
            "flatrate": [{"name": "Netflix Standard with Ads"}, {"name": "HBO Max Amazon Channel"},
                         {"name": "Paramount+ Roku Premium Channel"}, {"name": "AMC Plus Apple TV channel"},
                         {"name": "Shudder"}],
            "ads": [{"name": "Amazon Prime Video Free with Ads"}, {"name": "Tubi TV"}], "free": []}}
        self.assertEqual(site.services(m), ["netflix", "max", "paramount", "amc", "free"])

    def test_no_streaming(self):
        self.assertEqual(site.services({"providers": {}}), [])


class MoviePage(unittest.TestCase):
    def test_provider_without_logo_keeps_its_name(self):
        html = site.provider_row("Stream", [{"name": "A & B", "logo": None}])
        self.assertIn("A &amp; B", html)
        self.assertNotIn("<img", html)

    def test_missing_watch_data_does_not_claim_unavailability(self):
        movie = catalog.build_record(fixture("tmdb_elf.json"))
        movie["providers"] = {}
        self.assertIn("No US watch options listed yet", site.movie_page(movie))

    def test_skip_link_targets_main(self):
        html = site.page("Title", "Description", "/", '<main class="wrap">Content</main>')
        self.assertIn('href="#main">Skip to content', html)
        self.assertIn('<main id="main" class="wrap">', html)

    def test_scores_badge_and_streaming_date(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        html = site.movie_page(elf, "Dec 1, 2026")
        self.assertIn("Crowd", html)
        self.assertIn("as of Dec 1, 2026", html)
        self.assertNotIn("Audience-only", html)
        elf["score"]["audience_only"] = True
        self.assertIn("Audience-only", site.movie_page(elf))


class RatingsDisplay(unittest.TestCase):
    """Only TMDB's rating is republished; IMDb, RT and Metacritic numbers stay out of every page."""

    def test_only_tmdb_rating_is_shown(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        r = elf["ratings"]
        self.assertTrue({"imdb", "rt", "metacritic"} <= set(r))   # the fixture has all of them
        html = site.movie_page(elf, "Dec 1, 2026")
        self.assertIn(f'{r["tmdb"]["value"]:.1f}', html)
        self.assertNotIn(f'{r["rt"]["value"]}%', html)
        self.assertNotIn(f'<b>{r["metacritic"]["value"]}</b>', html)
        self.assertNotIn(f'{r["imdb"]["votes"]:,}', html)
        self.assertNotIn(f'<b>{r["imdb"]["value"]:.1f}', html)
        self.assertNotIn("aggregateRating", html)

    def test_built_site_leaks_no_raw_third_party_ratings(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build([elf], out, updated="Dec 1, 2026")
            text = "".join(p.read_text() for p in out.rglob("*") if p.suffix in (".html", ".json", ".xml"))
            self.assertNotIn(f'{elf["ratings"]["imdb"]["votes"]:,}', text)
            self.assertNotIn(str(elf["ratings"]["imdb"]["votes"]), text)


class CacheBusting(unittest.TestCase):
    def test_assets_carry_a_content_hash(self):
        html = site.page("t", "d", "/", "", scripts=f'<script src="{site.asset("app.js")}"></script>')
        self.assertRegex(html, r'/style\.css\?v=[0-9a-f]{10}')
        self.assertRegex(html, r'/app\.js\?v=[0-9a-f]{10}')


class BigCatalog(unittest.TestCase):
    def test_index_server_renders_only_the_top_cards(self):
        base = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        records = [base | {"tmdb_id": i, "id": f"m-{i}", "popularity": i} for i in range(site.SSR_CARDS + 30)]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026")
            index = (out / "index.html").read_text()
            grid = index.split('id="grid"')[1].split("</div>\n")[0]
            self.assertEqual(grid.count('class="card"'), site.SSR_CARDS)
            self.assertIn("data-svc-labels", index)
            self.assertIn(f"browse all {len(records)}", index)            # no-JS note
            self.assertEqual(len(json.loads((out / "movies.json").read_text())), len(records))  # JS gets them all
            self.assertTrue((out / "movie" / "m-149" / "index.html").exists())                   # every page built


class Unrated(unittest.TestCase):
    def test_movie_with_no_ratings_says_too_new(self):
        new = catalog.build_record(fixture("tmdb_elf.json") | {"vote_count": 0, "vote_average": 0})
        new["ratings"] = {}
        pipeline.finalise([new], {"launch_limit": None})
        self.assertIsNone(new["score"]["picks"])
        html = site.movie_page(new, "Dec 1, 2026")
        self.assertIn("Too new to score", html)
        self.assertNotIn("Picks Score None", html)
        self.assertNotIn('class="scorebox"', html)


class ListPages(unittest.TestCase):
    def test_clip_cuts_at_a_word(self):
        self.assertEqual(site.clip("short"), "short")
        out = site.clip("word " * 60)
        self.assertLessEqual(len(out), 158)
        self.assertTrue(out.endswith("word…"))

    def test_list_pages_sitemap_and_404(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("omdb_elf.json"))
        records = [elf]
        pipeline.finalise(records, {"launch_limit": None})
        old = site.LIST_MIN
        site.LIST_MIN = 1
        try:
            with tempfile.TemporaryDirectory() as d:
                out = Path(d) / "dist"
                site.build(records, out, updated="Dec 1, 2026")
                built = list((out / "best").glob("*/index.html")) + list((out / "streaming").glob("*/index.html"))
                self.assertTrue(built)
                page = built[0].read_text()
                self.assertIn("/movie/elf-2003/", page)
                self.assertIn('"@type": "BreadcrumbList"', page)
                self.assertFalse((out / "best" / "netflix-original").exists())
                sitemap = (out / "sitemap.xml").read_text()
                self.assertIn("<lastmod>", sitemap)
                self.assertIn("/best/", sitemap)
                nf = (out / "404.html").read_text()
                self.assertIn('content="noindex"', nf)
                self.assertNotIn('rel="canonical"', nf)
        finally:
            site.LIST_MIN = old
