import json
import tempfile
import unittest
from pathlib import Path

from npp import catalog, list_pages, pipeline, site
from tests.helpers import fixture, imdb_on


class SiteBuild(unittest.TestCase):
    def test_build_renders_pages_and_escapes_text(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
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
            # netlify.toml caches CSS/JS for a year, so no page may link one without its ?v=<hash>.
            for p in out.rglob("*.html"):
                self.assertNotRegex(p.read_text(), r'(?:href|src)="/[^"?]+\.(?:css|js)"', str(p.relative_to(out)))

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
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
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
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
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
        e = pipeline.run_entry(old, new, {"imdb": "ok", "wikidata": "ok"})
        self.assertEqual((e["status"], e["added"], e["removed"], e["changed"], e["with_imdb"]), ("ok", 1, 1, 1, 1))
        self.assertEqual(pipeline.run_entry(old, new, {"imdb": "failed: HTTP 503"})["status"], "partial")
        self.assertEqual(pipeline.run_entry(old, new, {"wikidata": "failed: timeout"})["status"], "partial")
        self.assertEqual(pipeline.run_entry(old, new, {"imdb": "off", "wikidata": "ok"})["status"], "ok")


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

    def test_plan_variants_share_one_button(self):
        names = ["Netflix", "Netflix Standard with Ads", "Netflix Kids", "Peacock Premium", "Peacock Premium Plus",
                 "Paramount Plus Essential", "Paramount+ Amazon Channel", "Hallmark+ Amazon Channel ",
                 "Hallmark+ Apple TV channel", "HBO Max Amazon Channel"]
        got = [(g["name"], g["note"]) for g in site.group_plans([{"name": n, "logo": None} for n in names])]
        self.assertEqual(got, [("Netflix", "also Standard with Ads"), ("Peacock", "Premium · Premium Plus"),
                               ("Paramount+", "Essential · via Amazon"), ("Hallmark+", "via Amazon, Apple TV"),
                               ("HBO Max", "via Amazon")])

    def test_different_services_stay_separate(self):
        names = ["AMC", "AMC+", "Hallmark TV Amazon Channel", "Hallmark+ Amazon Channel", "Amazon Prime Video"]
        got = [g["name"] for g in site.group_plans([{"name": n, "logo": None} for n in names])]
        self.assertEqual(got, ["AMC", "AMC+", "Hallmark TV", "Hallmark+", "Amazon Prime Video"])

    def test_missing_watch_data_does_not_claim_unavailability(self):
        movie = catalog.build_record(fixture("tmdb_elf.json"))
        movie["providers"] = {}
        self.assertIn("No US watch options listed yet", site.movie_page(movie))

    def test_skip_link_targets_main(self):
        html = site.page("Title", "Description", "/", '<main class="wrap">Content</main>')
        self.assertIn('href="#main">Skip to content', html)
        self.assertIn('<main id="main" class="wrap">', html)

    def test_scores_badge_and_streaming_date(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        html = site.movie_page(elf, "Dec 1, 2026")
        self.assertIn("Crowd", html)
        self.assertIn("as of Dec 1, 2026", html)
        self.assertNotIn("Audience-only", html)
        elf["score"]["audience_only"] = True
        self.assertIn("Audience-only", site.movie_page(elf))

    def test_critics_subscore_needs_two_outlets(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        self.assertIn("<span>Critics</span>", site.movie_page(elf))
        del elf["ratings"]["metacritic"]           # Rotten Tomatoes alone: still scored, not shown on its own
        pipeline.finalise([elf], {"launch_limit": None})
        self.assertIsNotNone(elf["score"]["critics"])
        html = site.movie_page(elf)
        self.assertNotIn("<span>Critics</span>", html)
        self.assertIn("<span>Audience</span>", html)

    def test_no_imdb_credit_while_imdb_is_off(self):
        html = site.page("t", "d", "/", "<main></main>")
        self.assertNotIn("courtesy of IMDb", html)
        self.assertNotIn("omdbapi", html)
        self.assertNotIn("IMDb ratings", site.score_page())

    def test_imdb_credit_line_in_footer_once_licensed(self):
        with imdb_on():
            html = site.page("t", "d", "/", "<main></main>")
        self.assertIn('Information courtesy of IMDb (<a href="https://www.imdb.com">https://www.imdb.com</a>). '
                      'Used with permission.', " ".join(html.split()))
        self.assertNotIn("omdbapi", html)


class RatingsDisplay(unittest.TestCase):
    """Only TMDB's rating is republished; IMDb, RT and Metacritic numbers stay out of every page.
    Run with IMDb switched on, since that's when its numbers could leak."""

    def setUp(self):
        self.enterContext(imdb_on())

    def test_only_tmdb_rating_is_shown(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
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
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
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
        base = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        records = [base | {"tmdb_id": i, "id": f"m-{i}", "popularity": i} for i in range(site.SSR_CARDS + 30)]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026")
            index = (out / "index.html").read_text()
            grid = index.split('id="grid"')[1].split("</div>\n")[0]
            self.assertEqual(grid.count('class="card"'), site.SSR_CARDS)
            self.assertIn("data-svc-labels", index)
            self.assertIn(f'data-total="{len(records)}"', index)   # app.js offers "Show more" before movies.json loads
            self.assertIn(f"browse all {len(records)}", index)            # no-JS note
            self.assertEqual(len(json.loads((out / "movies.json").read_text())), len(records))  # JS gets them all
            self.assertTrue((out / "movie" / "m-149" / "index.html").exists())                   # every page built


class Unrated(unittest.TestCase):
    def test_movie_with_no_ratings_says_not_scored_yet(self):
        new = catalog.build_record(fixture("tmdb_elf.json") | {"vote_count": 0, "vote_average": 0})
        new["ratings"] = {}
        pipeline.finalise([new], {"launch_limit": None})
        self.assertIsNone(new["score"]["picks"])
        html = site.movie_page(new, "Dec 1, 2026")
        self.assertIn("Not scored yet", html)
        self.assertNotIn("Too new to score", html)
        self.assertNotIn("Picks Score None", html)
        self.assertNotIn('class="scorebox"', html)


class ListPages(unittest.TestCase):
    def test_az_index_links_every_indexable_movie(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        other = catalog.build_record(fixture("tmdb_elf.json") | {"id": 2, "title": "The Holiday"})
        odd = catalog.build_record(fixture("tmdb_elf.json") | {"id": 3, "title": "東京ゴッドファーザーズ"})
        records = [elf, other, odd]
        pipeline.finalise(records, {"launch_limit": None})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026")
            hub = (out / "movies" / "index.html").read_text()
            self.assertIn('href="/movies/e/"', hub)
            self.assertIn('href="/movies/h/"', hub)      # "The Holiday" files under H, not T
            self.assertIn('href="/movies/other/"', hub)
            self.assertIn("/movie/elf-2003/", (out / "movies" / "e" / "index.html").read_text())
            sitemap = (out / "sitemap.xml").read_text()
            self.assertIn("/movies/</loc>", sitemap)
            self.assertIn("/movies/h/</loc>", sitemap)
            self.assertIn('href="/movies/"', (out / "about" / "index.html").read_text())   # footer link on every page

    def test_decade_list_and_short_movie_titles(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        records = [elf]
        pipeline.finalise(records, {"launch_limit": None})
        self.assertEqual(site.movie_title(elf), "Elf (2003): Where to Watch & Stream · North Pole Picks")
        long = elf | {"title": "A Very Long Christmas Movie Title That Goes On"}
        # a title too long to fit keeps the movie name and "Where to Watch" whole and drops the extras
        self.assertEqual(site.movie_title(long), "A Very Long Christmas Movie Title That Goes On (2003): Where to Watch")
        old = list_pages.LIST_MIN
        list_pages.LIST_MIN = 1
        try:
            with tempfile.TemporaryDirectory() as d:
                out = Path(d) / "dist"
                site.build(records, out, updated="Dec 1, 2026")
                page = (out / "best" / "2000s" / "index.html").read_text()
                self.assertIn("Best 2000s Christmas movies", page)
                self.assertIn("/movie/elf-2003/", page)
                self.assertIn('href="/best/2000s/"', (out / "index.html").read_text())
                self.assertIn("2000s Christmas Movies", (out / "movie" / "elf-2003" / "index.html").read_text())
        finally:
            list_pages.LIST_MIN = old

    def test_clip_cuts_at_a_word(self):
        self.assertEqual(site.clip("short"), "short")
        out = site.clip("word " * 60)
        self.assertLessEqual(len(out), 158)
        self.assertTrue(out.endswith("word…"))

    def test_list_pages_sitemap_and_404(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        records = [elf]
        pipeline.finalise(records, {"launch_limit": None})
        old = list_pages.LIST_MIN
        list_pages.LIST_MIN = 1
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
                # every list page gets the compact search bar, its own ranking in order.json, and app.js
                for f in built:
                    html = f.read_text()
                    self.assertIn('id="browse" class="wrap finder listbar"', html)
                    self.assertIn('<option value="rank">Ranked</option>', html)
                    order = f.parent / "order.json"
                    self.assertIn(f'data-order="/{order.parent.relative_to(out).as_posix()}/order.json"', html)
                    self.assertEqual(json.loads(order.read_text()), ["elf-2003"])
                    self.assertIn("app.js", html)
                    # a /streaming/ page narrows by kind and mood; every other list by streaming service
                    if "/streaming/" in f.as_posix():
                        self.assertNotIn('data-dd="svc"', html)
                    else:
                        self.assertNotIn('data-dd="type"', html)
                sitemap = (out / "sitemap.xml").read_text()
                self.assertIn("<lastmod>", sitemap)
                self.assertIn("/best/", sitemap)
                nf = (out / "404.html").read_text()
                self.assertIn('content="noindex"', nf)
                self.assertNotIn('rel="canonical"', nf)
        finally:
            list_pages.LIST_MIN = old


class SearchIndex(unittest.TestCase):
    def test_original_titles_and_aliases_are_searchable(self):
        tokyo = {"id": "tokyo-godfathers-2003", "tmdb_id": 13398, "title": "Tokyo Godfathers",
                 "original_title": "東京ゴッドファーザーズ", "year": 2003, "runtime": 92, "poster": None,
                 "popularity": 1, "vibes": [], "providers": {}}
        dial = tokyo | {"id": "dial-code-santa-claus-1990", "tmdb_id": 46959, "title": "Dial Code Santa Claus",
                        "original_title": "36.15 code Père Noël"}
        elf = tokyo | {"id": "elf-2003", "tmdb_id": 10719, "title": "Elf", "original_title": "Elf"}
        rows = {r["id"]: r for r in json.loads(site.client_json([tokyo, dial, elf], {"46959": ["Deadly Games"]}))}
        self.assertEqual(rows["tokyo-godfathers-2003"]["a"], "東京ゴッドファーザーズ")
        self.assertIn("Deadly Games", rows["dial-code-santa-claus-1990"]["a"])
        self.assertNotIn("a", rows["elf-2003"])   # same title: nothing extra to ship

    def test_curation_aliases_load(self):
        self.assertIn("Deadly Games", site.load_aliases()["46959"])


class OriginShelvesInData(unittest.TestCase):
    """Regression cases from the Dec 4 audit, checked against the committed dataset."""

    def test_audit_examples(self):
        movies = {m["tmdb_id"]: m for m in catalog.load(pipeline.CATALOG)}
        if not movies:
            self.skipTest("no dataset")
        expect = {508965: "netflix-original", 527435: "netflix-original", 810873: "netflix-original",
                  299584: "hallmark", 299576: "hallmark", 550648: "lifetime"}
        for tid, tag in expect.items():
            if tid in movies:
                self.assertIn(tag, movies[tid]["vibes"], movies[tid]["title"])
        for tid in (778506, 1339702):   # filmed concerts are not musicals
            if tid in movies:
                self.assertNotIn("musical", movies[tid]["vibes"])
        for tid in (13368, 10437):      # White Christmas, The Muppet Christmas Carol
            if tid in movies:
                self.assertIn("musical", movies[tid]["vibes"])


class MovieSeo(unittest.TestCase):
    def test_structured_data_escaping_nav_and_icons(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        evil = catalog.build_record(fixture("tmdb_elf.json") | {"id": 1, "title": "</script><b>x"})
        records = [elf, evil]
        pipeline.finalise(records, {"launch_limit": None})
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026")
            movie = (out / "movie" / "elf-2003" / "index.html").read_text()
            self.assertIn('"@type": "BreadcrumbList"', movie)
            self.assertIn('"duration": "PT1H37M"', movie)
            self.assertIn('og:type" content="video.movie"', movie)
            self.assertIn("Stream on Max", movie)
            evil_page = next((out / "movie").glob("script*")).joinpath("index.html").read_text()
            self.assertNotIn("</script><b>", evil_page)
            self.assertIn('aria-current="page"', (out / "how-we-score" / "index.html").read_text())
            for f in ("site.webmanifest", "apple-touch-icon.png"):
                self.assertTrue((out / f).exists(), f)


class IndexablePages(unittest.TestCase):
    def test_rank_box_and_ranked_description(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        ranks = [("/streaming/max/", "Christmas movies on Max", 1, 90)]
        html = site.movie_page(elf, "Dec 1, 2026", ranks=ranks)
        self.assertIn("Where Elf ranks", html)
        self.assertIn('<a href="/streaming/max/">Christmas movies on Max</a>', html)
        self.assertIn('content="Elf (2003): TMDB ★ 6.6. Stream it on', html)   # meta description: the rating people know
        self.assertNotIn('name="robots"', html)

    def test_movie_ranks_follow_scored_order(self):
        a = {"id": "a", "score": {"picks": 90}}
        b = {"id": "b", "score": {"picks": None}}
        c = {"id": "c", "score": {"picks": 70}}
        r = site.movie_ranks([a, b, c], [("/best/comedy/", "Christmas Comedies", [a, b, c])])
        self.assertEqual(r["c"], [("/best/comedy/", "Christmas Comedies", 2, 2)])   # list ranks only, no overall "#x of all"
        self.assertNotIn("b", r)

    def test_empty_pages_are_noindexed_and_left_out_of_sitemap(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        bare = catalog.build_record(fixture("tmdb_elf.json") | {"id": 2, "title": "Nobody Saw This"})
        records = [elf, bare]
        pipeline.finalise(records, {"launch_limit": None})
        bare["score"] = {"picks": None}
        bare["providers"] = {}
        self.assertTrue(site.thin(bare))
        self.assertFalse(site.thin(elf))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dist"
            site.build(records, out, updated="Dec 1, 2026")
            self.assertIn('content="noindex"', (out / "movie" / bare["id"] / "index.html").read_text())
            sm = (out / "sitemap.xml").read_text()
            self.assertIn("/movie/elf-2003/", sm)
            self.assertNotIn(f"/movie/{bare['id']}/", sm)


class ListPageBar(unittest.TestCase):
    def test_no_js_link_keeps_the_list_filter(self):
        elf = catalog.build_record(fixture("tmdb_elf.json"), fixture("ratings_elf.json"))
        pipeline.finalise([elf], {"launch_limit": None})
        old = list_pages.LIST_MAX
        list_pages.LIST_MAX = 0   # force the "Showing the top N" line
        try:
            html = list_pages.list_page("/best/comedy/", "Christmas Comedies", [elf], "Dec 1, 2026", 2026)
            self.assertIn('<noscript><p class="muted small">Showing the top 0 of 1. <a href="/?vibe=comedy#browse">', html)
            html = list_pages.list_page("/streaming/netflix/", "Christmas Movies on Netflix", [elf], "Dec 1, 2026", 2026)
            self.assertIn('href="/?svc=netflix#browse"', html)
            html = list_pages.list_page("/best/2000s/", "2000s Christmas Movies", [elf], "Dec 1, 2026", 2026)
            self.assertIn('href="/#browse"', html)
            self.assertIn(list_pages.LIST_NOSCRIPT_CSS, html)   # no JavaScript: the bar and count stay hidden
        finally:
            list_pages.LIST_MAX = old


class ListBarPrune(unittest.TestCase):
    def test_only_pills_that_narrow_the_list(self):
        from npp.layout import finder
        # 20 movies: all cozy (no use as a filter), 6 family, 2 kids (too few), 4 date night
        ms = [{"vibes": ["cozy"] + (["family"] if i < 6 else []) + (["kids"] if i < 2 else [])
               + (["date-night"] if 10 <= i < 14 else [])} for i in range(20)]
        html = finder(ms, placeholder="x", panels=("mood",), quick=False, prune=True)
        self.assertIn('data-vibe="family"', html)
        self.assertIn('data-vibe="date-night"', html)
        self.assertNotIn('data-vibe="cozy"', html)
        self.assertNotIn('data-vibe="kids"', html)
        # one useful pill is not worth a dropdown
        html = finder([{"vibes": ["cozy"] + (["family"] if i < 6 else [])} for i in range(20)],
                      placeholder="x", panels=("mood",), quick=False, prune=True)
        self.assertNotIn('data-dd="mood"', html)
        # the home page (no prune) offers every pill some movie has
        self.assertIn('data-vibe="cozy"', finder(ms, placeholder="x", panels=("mood",), quick=False))
