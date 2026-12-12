"""The Sweater Weather design (site/style.css, site/toys, site/fonts): every picture and font the stylesheet or the
pages point at is really in site/, and headings keep their emoji."""
import re
import unittest
from pathlib import Path

from npp import home, layout, list_pages

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site" / "style.css").read_text()


class DesignFilesTest(unittest.TestCase):
    def test_every_file_the_stylesheet_names_exists(self):
        urls = set(re.findall(r"url\((/[^)\"']+)\)", CSS))
        self.assertTrue(any(u.startswith("/toys/") for u in urls) and any(u.startswith("/fonts/") for u in urls))
        for u in urls:
            self.assertTrue((ROOT / "site" / u.lstrip("/")).is_file(), u)

    def test_the_quiz_wears_the_same_look(self):
        quiz = (ROOT / "site" / "match.css").read_text()
        for u in set(re.findall(r"url\((/[^)\"']+)\)", quiz)):
            self.assertTrue((ROOT / "site" / u.lstrip("/")).is_file(), u)
        self.assertNotIn("@font-face", quiz)            # fonts and colors come from style.css
        self.assertNotIn("prefers-color-scheme", quiz)

    def test_snow_is_off_until_the_visitor_turns_it_on(self):
        hero = home.index_page([], "Dec 1, 2026")
        self.assertRegex(hero, r'<button class="snowtoggle"[^>]* hidden>')     # app.js shows it; no JS, no switch
        self.assertIn('<div class="snow" aria-hidden="true" hidden>', hero)
        self.assertEqual(home.SNOW.count("<i "), 18)
        self.assertIn(".snowtoggle,.snow{display:none}", CSS.split("prefers-reduced-motion:reduce")[-1])

    def test_the_skip_link_sits_above_the_header(self):
        z = lambda sel: max(int(n) for n in re.findall(re.escape(sel) + r"\{[^}]*?z-index:(\d+)", CSS))
        self.assertGreater(z(".skip"), z(".top"))

    def test_every_font_has_its_license_beside_it(self):
        for f in ("fredoka", "outfit", "grandhotel"):
            self.assertTrue((ROOT / "site" / "fonts" / f"{f}.woff2").is_file())
            self.assertIn("SIL Open Font License", (ROOT / "site" / "fonts" / f"OFL-{f}.txt").read_text())

    def test_toys_used_in_pages_have_a_class_in_the_stylesheet(self):
        toys = {toy for _v, _label, toy, _fab in list_pages.FEATURED} | set(list_pages.LIST_TOYS.values()) | {"tv", "medal", "reel"}
        toys |= set(re.findall(r"o3 o-(\w+)", home.HERO_TOYS))
        for toy in toys:
            self.assertIn(f".o-{toy}{{", CSS)
            self.assertIn(f".t-{toy}{{", CSS)
        for _v, _label, _toy, fab in list_pages.FEATURED:
            self.assertIn(f".{fab}{{", CSS)

    def test_one_look_for_every_device_and_motion_can_be_turned_off(self):
        self.assertNotIn("prefers-color-scheme", CSS)
        # every animation sits inside a block that only applies when the device has not asked for reduced motion
        blocks = CSS.split("prefers-reduced-motion:no-preference")
        self.assertGreater(len(blocks), 1)
        self.assertFalse("animation:" in blocks[0], "an animation runs outside a reduced-motion check")
        for later in blocks[1:]:
            inside, _, after = later.partition("\n}\n") if later.startswith("){\n") else later.partition("}}")
            self.assertFalse("animation:" in after, "an animation runs outside a reduced-motion check")


class HeadingEmojiTest(unittest.TestCase):
    def test_emoji_in_headings_are_wrapped_and_text_is_untouched(self):
        html = layout.emoji_safe_headings('<main><h1>🍻 Games</h1><h2><a href="/new/">🆕 New for 2026</a></h2>'
                                          '<h3>🎄 not a heading we stitch</h3><p>🎄 Top pick</p></main>')
        self.assertIn('<h1><span class="emo">🍻</span> Games</h1>', html)
        self.assertIn('<h2><a href="/new/"><span class="emo">🆕</span> New for 2026</a></h2>', html)
        self.assertIn("<h3>🎄 not a heading we stitch</h3><p>🎄 Top pick</p>", html)

    def test_a_heading_without_emoji_is_left_alone(self):
        html = "<h1>Elf &amp; friends: 100% ★ fun</h1>"
        self.assertEqual(layout.emoji_safe_headings(html).replace('<span class="emo">★</span>', "★"), html)


if __name__ == "__main__":
    unittest.main()


class CreditsTest(unittest.TestCase):
    def test_tmdb_logo_is_served_from_our_own_site(self):
        # TMDB moved its logo files in 2026 and the old hotlink answered 403, so the credit showed a broken image.
        html = layout.page("t", "d", "/about/", "<main></main>")
        logo = re.search(r'<a class="tmdb"[^>]*><img\s+src="([^"]+)"', html)
        self.assertIsNotNone(logo)
        self.assertTrue(logo.group(1).startswith("/"), logo.group(1))
        svg = (ROOT / "site" / logo.group(1).lstrip("/")).read_text()
        self.assertIn("<svg", svg)
        self.assertNotIn("<script", svg)


class MotionAndPhoneTest(unittest.TestCase):
    def test_hero_motion_settles(self):
        # Brent, Dec 12: the hero plays when the page opens, then rests (WCAG 2.2.2). Only the opt-in snow loops,
        # and the logo's swing while a mouse hovers it.
        motion = re.search(r"@media\(prefers-reduced-motion:no-preference\)\{(.*?)\n\}", CSS, re.S).group(1)
        # No pause switch (Brent took it out, Dec 12), so nothing may loop: each run stops within about 5 seconds.
        loops = [r for r in re.findall(r"[^{}]+\{[^}]*infinite[^}]*\}", motion) if not r.strip().startswith(".snow")]
        self.assertEqual(loops, [])
        self.assertNotIn("motionbtn", CSS + (ROOT / "site" / "ui.js").read_text())
        for secs in re.findall(r"animation:\w+ ([\d.]+)s", motion):
            self.assertLessEqual(float(secs), 5, secs)
        self.assertNotIn('repeatCount="indefinite"', home.HERO_TOYS)

    def test_phone_hero_is_compact(self):
        phone = CSS[CSS.rindex("@media(max-width:600px)"):]
        self.assertIn(".hero-stage{height:142px", phone)
        self.assertIn("min-height:76px", phone)     # text never runs under a page's toy


class QuizHeadingTest(unittest.TestCase):
    def test_every_quiz_screen_has_an_h1(self):
        js = (ROOT / "site" / "match.js").read_text()
        self.assertNotIn('<h2 class="mm-q">', js)
        self.assertGreaterEqual(js.count('<h1 class="mm-q">'), 6)


class FullBleedTest(unittest.TestCase):
    """Brent, Dec 12, 2026: knit panels and fabric bands run edge to edge and up under a header that scrolls away;
    headings and the menu use line icons, not emoji; the phone menu folds behind one button (only with JavaScript)."""

    def test_header_scrolls_away_and_pages_that_open_on_a_panel_run_it_to_the_top(self):
        self.assertIn(".overhero .top{position:absolute", CSS)
        self.assertNotRegex(CSS.split("/* header: a frosted pill")[1].split("/* knit panels")[0], r"\.top\{[^}]*sticky")
        on = layout.page("t", "d", "/x/", '<main>\n<section class="hero wrap t-tv"><h1>X</h1></section></main>')
        off = layout.page("t", "d", "/x/", '<main class="wrap prose"><h1>X</h1></main>')
        self.assertIn('<html lang="en" class="overhero" style="--tint:#B3122B;background-color:#B3122B">', on)
        self.assertIn('<meta name="theme-color" content="#B3122B">', on)   # the iPhone status bar wears the knit too
        self.assertIn('<html lang="en">', off)
        self.assertIn('<meta name="theme-color" content="#0F4A30">', off)
        thanks = layout.page("t", "d", "/x/", '<main>\n<section class="hero wrap h-thanksgiving"><h1>X</h1></section></main>')
        self.assertIn('content="#8A4B1E"', thanks)

    def test_safari_26_bars_take_the_knit_from_the_body_colour(self):
        # Safari 26 on iOS ignores theme-color and tints its bars from the body's background colour (Brent, Dec 12,
        # 2026: the red still stopped short of the top on his iPhone). The felt is an image so that colour stays free.
        body = re.search(r"\nbody\{min-height[^}]*\}", CSS).group(0)
        self.assertIn("background-color:var(--tint,var(--ground))", body)
        self.assertIn("linear-gradient(var(--ground),var(--ground))", body)
        ui = (ROOT / "site" / "ui.js").read_text()
        self.assertIn("body.style.backgroundColor", ui)     # follows the scroll: knit at the top, footer at the bottom
        self.assertIn('"--ground-2"', ui)

    def test_knit_panels_end_in_a_yarn_fringe(self):
        hero = re.search(r"\n\.hero\{-webkit-mask:[^}]*\}", CSS).group(0)
        self.assertIn("var(--fringe-m)", hero)
        self.assertIn("mask:linear-gradient", hero.replace("-webkit-mask", ""))
        self.assertIn("var(--fringe) left bottom/", CSS)
        self.assertRegex(CSS, r"\.hero\{position:relative[^}]*border-bottom:(\d+)px solid transparent")

    def test_menu_has_line_icons_and_folds_only_with_javascript(self):
        menu = layout.nav("/")
        self.assertEqual(menu.count('<svg class="ni"'), 5)
        self.assertIsNone(layout._EMOJI.search(menu))
        self.assertIn('<nav id="menu" aria-label="Main">', layout.page("t", "d", "/", "<main></main>"))
        self.assertIn("html.menu-fold .top nav{", CSS)    # ui.js adds menu-fold; no JS, the menu stays open
        self.assertTrue((ROOT / "site" / "ui.js").is_file())

    def test_no_emoji_in_page_headings(self):
        html = home.index_page([], "Dec 1, 2026")
        for h in re.findall(r"<h[12][^>]*>(.*?)</h[12]>", html, re.S):
            self.assertIsNone(layout._EMOJI.search(re.sub(r"<[^>]+>", "", h)), h)

    def test_bands_and_footer_are_full_width(self):
        self.assertIn(".hero.wrap,.newstrip.wrap,.secretly.wrap{width:auto;margin-inline:0;padding-inline:var(--gx)}", CSS)
        self.assertRegex(CSS, r"\.foot\{position:relative;margin:64px 0 0;[^}]*border-radius:0")
