"""The Dec 6 2026 catalog audit: 31 verified errors, fixed in data/curation.json ("vibes", "facts", "feature").

The first 27 shipped in PR #35 (A Midnight Clear's R in PR #39); the last three ratings in the follow-up.

Each case checks the committed dataset, so a refresh or re-score that loses a fix fails CI.
Negative controls make sure the fixes stayed narrow (first films aren't sequels, a TNT film isn't Hallmark).
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from npp import pipeline, seasons, site, tags

ROOT = Path(__file__).resolve().parent.parent
MOVIES = {r["tmdb_id"]: r for r in json.loads((ROOT / "data" / "movies.json").read_text())}

# tmdb_id: (title, tags that must be present)
TAGS = {
    1537081: ("Christmas Above the Clouds", {"carol"}),
    1290287: ("Hot Frosty", {"magic"}),
    734265: ("Love Hard", {"grown-ups"}),
    615665: ("Holidate", {"grown-ups"}),
    9647: ("Scrooged", {"carol"}),
    364: ("Batman Returns", {"sequel"}),
    2064: ("While You Were Sleeping", {"fake-dating"}),
    5255: ("The Polar Express", {"musical"}),
    13187: ("A Charlie Brown Christmas", {"faith"}),
    79113: ("A Princess for Christmas", {"hallmark"}),
    364067: ("A Very Murray Christmas", {"netflix-original"}),
    431530: ("A Bad Moms Christmas", {"sequel"}),
    146304: ("The Best Man Holiday", {"sequel"}),
    57854: ("The Christmas Blessing", {"sequel"}),
    51505: ("The Christmas Hope", {"sequel"}),
    96114: ("Twice Upon a Christmas", {"sequel"}),
    25758: ("Christmas Is Here Again", {"musical"}),
    240906: ("Let It Snow (2013)", {"hallmark"}),
    348634: ("A Christmas Detour", {"hallmark"}),
    874166: ("Christmas at Castle Hart", {"hallmark"}),
    299579: ("Northpole", {"hallmark"}),
    339543: ("Northpole: Open for Christmas", {"hallmark"}),
    483548: ("Christmas in Angel Falls", {"hallmark"}),
    1537084: ("Three Wisest Men", {"sequel"}),
}


class AuditFixes(unittest.TestCase):
    def test_tags(self):
        for tid, (title, want) in TAGS.items():
            with self.subTest(title):
                self.assertLessEqual(want, set(MOVIES[tid]["vibes"]))

    def test_ratings(self):
        want = {734265: "TV-MA", 615665: "TV-MA",   # Love Hard, Holidate (Netflix US)
                611207: "TV-14", 810873: "TV-PG",   # The Knight Before Christmas, Single All the Way (Netflix US)
                23908: "R", 844: "R"}               # A Midnight Clear, 2046
        for tid, cert in want.items():
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual(MOVIES[tid]["certification"], cert)
        for tid in (734265, 615665, 23908, 844):    # TV-MA and R → the grown-ups shelf
            self.assertIn("grown-ups", MOVIES[tid]["vibes"])
        for tid in (611207, 810873):                # TV-14 / TV-PG don't make a movie grown-ups only
            self.assertNotIn("grown-ups", MOVIES[tid]["vibes"])

    def test_release(self):
        self.assertEqual(MOVIES[364067]["release"], "streaming")      # A Very Murray Christmas
        for tid in (15167, 13378):                                     # direct-to-video
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual(MOVIES[tid]["release"], "video")
                self.assertNotIn("theatrical", MOVIES[tid]["vibes"])

    def test_frosty_returns_year_and_url(self):
        m = MOVIES[28042]
        self.assertEqual((m["year"], m["id"]), (1992, "frosty-returns-1992"))
        redirects = (ROOT / "site" / "_redirects").read_text()
        self.assertIn("/movie/frosty-returns-1993/  /movie/frosty-returns-1992/  301", redirects)

    def test_three_wisest_men_published(self):
        self.assertTrue(MOVIES[1537084]["featured"])

    def test_negative_controls(self):
        by_title = {(r["title"], r["year"]): r for r in MOVIES.values()}
        for key in (("Batman", 1989), ("The Best Man", 1999), ("Bad Moms", 2016)):
            if key in by_title:   # first films stay first films
                self.assertNotIn("sequel", by_title[key]["vibes"], key)
        carol_1999 = by_title.get(("A Christmas Carol", 1999))   # TNT, not Hallmark
        if carol_1999:
            self.assertNotIn("hallmark", carol_1999["vibes"])
        self.assertIn("theatrical", MOVIES[5255]["vibes"])   # The Polar Express really opened in theaters


class GeminiRound2(unittest.TestCase):
    """Dec 6 evening Gemini QA, checked against sources before fixing (see PR #43)."""

    def test_female_trouble_year_rating_and_old_url(self):
        m = MOVIES[14267]
        self.assertEqual((m["year"], m["id"], m["certification"]), (1974, "female-trouble-1974", "NC-17"))
        self.assertIn("grown-ups", m["vibes"])
        self.assertTrue(m["secretly"])   # Brent (Dec 7): "do what you think" → Secretly Christmas, only the opening is at Christmas
        self.assertIn("/movie/female-trouble-1976/  /movie/female-trouble-1974/  301",
                      (ROOT / "site" / "_redirects").read_text())

    def test_fraggle_rock_premiere_date(self):
        self.assertEqual(MOVIES[1801852]["premiere"]["date"], "2026-12-04")   # Apple TV, Fri Dec 4

    def test_unverifiable_listing_stays_off_the_site(self):
        # A GRCmas Carol is excluded in curation.json, so a fresh refresh drops it from movies.json entirely.
        # Check the rule itself, and that it's never featured if an older movies.json still has it
        # (until Dec 7 this test needed the row to exist, which failed every refresh after the exclude).
        self.assertIn(1761463, pipeline.load_curation()["exclude"])
        self.assertFalse(MOVIES.get(1761463, {}).get("featured", False))


class Facts(unittest.TestCase):
    def test_every_fact_has_a_source_and_known_fields(self):
        facts = pipeline.load_curation().get("facts", {})
        for tid, fact in facts.items():
            if tid.startswith("_"):
                continue
            with self.subTest(tid):
                self.assertTrue(fact.get("source"))
                self.assertLessEqual(set(fact) - {"source", "why", "aka"}, pipeline.FACT_FIELDS)

    def test_apply_facts_moves_url_and_rejects_unsourced(self):
        r = {"tmdb_id": 1, "title": "Frosty Returns", "year": 1993, "id": "frosty-returns-1993"}
        pipeline.apply_facts(r, {"year": 1992, "source": "x"})
        self.assertEqual(r["id"], "frosty-returns-1992")
        with self.assertRaises(ValueError):
            pipeline.apply_facts(dict(r), {"certification": "R"})
        with self.assertRaises(ValueError):
            pipeline.apply_facts(dict(r), {"rating": "R", "source": "x"})




class NetworkResearchBatch1(unittest.TestCase):
    """Dec 7 2026: original networks for TV romances that had none, from published premiere schedules."""

    def test_networks_reach_the_shelves(self):
        for tid in (551701, 554282, 555183, 626310, 630913, 630922, 630898, 631417, 1383642, 1383656):
            self.assertIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (554294, 627468, 627469, 627485):
            self.assertIn("lifetime", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        self.assertEqual(MOVIES[890757]["premiere"]["where"], "CBS")   # A Christmas Proposal: not a Hallmark movie
        self.assertNotIn("hallmark", MOVIES[890757]["vibes"])


class NetworkResearchBatch2(unittest.TestCase):
    """Dec 7 2026, batch 2: 2022-2026 TV romances, from TVLine, AOL and TV Insider premiere schedules."""

    def test_networks_reach_the_shelves(self):
        for tid in (1772765, 1773322, 1773330, 1773334, 1773357, 1773363, 1773374, 1773380, 1545997, 1547921, 1547929):
            self.assertIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (1776532, 1142767, 1087092):
            self.assertIn("gaf", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        self.assertIn("lifetime", MOVIES[1567245]["vibes"])
        self.assertEqual(MOVIES[1178605]["release"], "streaming")   # Roku Channel original
        self.assertEqual(MOVIES[971511]["premiere"]["where"], "CBS")


class FilterAudit20261207(unittest.TestCase):
    """Dec 7 2026 full filter-data audit: per-movie facts, vibes, redirects, and catalog-wide invariants."""

    def test_dtv_and_theatrical_release_fixes(self):
        for tid in (48844, 142308, 24833, 73961, 238302, 27318, 353609, 13610, 12591, 78080, 77499,
                    125504, 43575, 91417, 241742, 365754, 373048, 450545, 426576, 248561, 489420):
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual(MOVIES[tid]["release"], "video")
                self.assertNotIn("theatrical", MOVIES[tid]["vibes"])
        for tid in (1192396, 127916, 13188, 1560148):
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual(MOVIES[tid]["release"], "theatrical")
                self.assertIn("theatrical", MOVIES[tid]["vibes"])
        self.assertEqual(MOVIES[13368]["premiere"]["date"], "1954-10-14")   # White Christmas original release
        self.assertEqual(MOVIES[1372857]["release"], "tv")                 # A Child Is Born (1956 CBS)

    def test_year_fixes_and_redirects(self):
        want = [
            (21865, 1997, "santa-vs-the-snowman-2002", "santa-vs-the-snowman-1997"),
            (52268, 2010, "the-dog-who-saved-christmas-vacation-2013", "the-dog-who-saved-christmas-vacation-2010"),
            (81330, 2011, "desperately-seeking-santa-2012", "desperately-seeking-santa-2011"),
            (178221, 2012, "silent-night-2013", "silent-night-2012-178221"),
            (241999, 2012, "a-star-for-christmas-2013", "a-star-for-christmas-2012"),
            (242555, 2013, "holidaze-2014", "holidaze-2013"),
            (416011, 1969, "j-t-1971", "j-t-1969"),
            (429275, 2006, "mickey-mouse-clubhouse-mickey-saves-santa-2013", "mickey-mouse-clubhouse-mickey-saves-santa-2006"),
            (510030, 1994, "solstice-2018", "solstice-1994"),
            (552365, 2020, "lina-from-lima-2022", "lina-from-lima-2020"),
            (753926, 2020, "toys-of-terror-2021", "toys-of-terror-2020"),
            (834001, 1995, "nutcracker-on-ice", "nutcracker-on-ice-1995"),
            (1015539, 2023, "santastein-2024", "santastein-2023"),
            (1032588, 2023, "a-belgian-chocolate-christmas-2022", "a-belgian-chocolate-christmas-2023"),
            (1132388, 2023, "a-world-record-christmas-2025", "a-world-record-christmas-2023"),
            (1547917, 2025, "melt-my-heart-this-christmas-2026", "melt-my-heart-this-christmas-2025"),
        ]
        redirects = (ROOT / "site" / "_redirects").read_text()
        for tid, year, old_slug, new_slug in want:
            with self.subTest(MOVIES[tid]["title"]):
                self.assertEqual((MOVIES[tid]["year"], MOVIES[tid]["id"]), (year, new_slug))
                self.assertIn(f"/movie/{old_slug}/  /movie/{new_slug}/  301", redirects)
                self.assertIn(f"/movie/{old_slug}   /movie/{new_slug}/  301", redirects)
        # Christmas on the Coast: #68 moved it to 2017, #83 undid that (it first aired Nov 18, 2018 on UPtv; no 2017
        # release found). The 2017 URL was live for a day, so it now redirects back to the 2018 page.
        self.assertEqual((MOVIES[562466]["year"], MOVIES[562466]["id"]), (2018, "christmas-on-the-coast-2018"))
        self.assertIn("/movie/christmas-on-the-coast-2017/  /movie/christmas-on-the-coast-2018/  301", redirects)

    def test_certification_fixes(self):
        for tid in (653765, 765123, 485504, 1051909, 56830, 40154, 888652, 1053419, 1050266, 656968, 1015539, 450545):
            self.assertIn("grown-ups", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        # Bogus R ratings fixed to PG / TV-14
        self.assertEqual(MOVIES[30278]["certification"], "PG")          # Comfort and Joy (1984)
        self.assertNotIn("grown-ups", MOVIES[30278]["vibes"])
        self.assertEqual(MOVIES[149722]["certification"], "TV-14")      # The 12 Disasters of Christmas
        self.assertNotIn("grown-ups", MOVIES[149722]["vibes"])
        # Bogus NC-17 fixed to NR (stays grown-ups as unrated horror)
        self.assertEqual(MOVIES[248561]["certification"], "NR")
        self.assertIn("grown-ups", MOVIES[248561]["vibes"])
        # Bogus PG-13 -> TV-MA drops family
        self.assertNotIn("family", MOVIES[1053419]["vibes"])

    def test_origin_and_network_fixes(self):
        for tid in (144256, 81416, 363476, 80589, 146405, 17639, 777361, 620667, 667247, 1028541):
            self.assertIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (744955, 69016, 81307, 79987, 1394389, 1369064, 560447):
            self.assertNotIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        # 42854 A Christmas Proposal (2008) left this list Dec 8: its "Lifetime premiere" fact came from a different
        # movie (Will You Merry Me?) and was removed in old-repo PR 80, so it is no longer tagged Lifetime.
        for tid in (744955, 69016, 82378, 150015, 150657, 744927, 764104, 993030, 1580225, 77848, 36494):
            self.assertIn("lifetime", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        # 1106722 Christmas in Maple Hills left this list Dec 9: old-repo PR 83 removed its GAF premiere fact (DVD Nov 7
        # 2023 and Fox Nation came first), so fresh data no longer tags it GAF.
        for tid in (1152738, 1131992, 1142366, 1129782, 1463182, 1535440, 1032588):
            self.assertIn("gaf", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (1001865, 531438, 567141, 755339, 643058, 563766, 774259):
            self.assertIn("netflix-original", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        # 550385 Christmas with a View: its curation fact drops the wrong UPtv premiere, so fresh TMDB data shows a later
        # Netflix streaming date; a "-netflix-original" vibe override (Dec 9) keeps it untagged (not a Netflix Original).
        for tid in (1560148, 1398264, 550385):
            self.assertNotIn("netflix-original", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        # Garbage premiere.where cleaned
        self.assertEqual(MOVIES[31066]["premiere"]["where"], "TBS")
        self.assertEqual(MOVIES[13760]["premiere"]["where"], "CBS")
        self.assertEqual(MOVIES[144758]["premiere"]["where"], "A&E")

    def test_key_vibe_fixes(self):
        # Lead-tag corrections
        self.assertNotIn("black-leads", MOVIES[1187005]["vibes"])       # Ladies of the '80s (all-white cast)
        self.assertNotIn("black-leads", MOVIES[1031046]["vibes"])       # Steppin' into the Holiday (Mario Lopez)
        self.assertIn("latino-leads", MOVIES[1031046]["vibes"])
        # High-visibility shelf accuracy
        self.assertNotIn("horror", MOVIES[162]["vibes"])                # Edward Scissorhands
        self.assertIn("date-night", MOVIES[162]["vibes"])
        self.assertIn("tearjerker", MOVIES[9043]["vibes"])              # The Family Stone
        self.assertNotIn("cozy", MOVIES[9043]["vibes"])
        self.assertIn("tearjerker", MOVIES[549053]["vibes"])            # Last Christmas
        self.assertNotIn("santa", MOVIES[549053]["vibes"])
        self.assertIn("tearjerker", MOVIES[872130]["vibes"])            # Zoey's Extraordinary Christmas
        self.assertIn("fake-dating", MOVIES[615665]["vibes"])           # Holidate
        self.assertIn("hanukkah", MOVIES[145840]["vibes"])              # Hitched for the Holidays
        self.assertIn("musical", MOVIES[13247]["vibes"])                # A Muppet Family Christmas
        self.assertNotIn("concert", MOVIES[13247]["vibes"])
        self.assertNotIn("true-story", MOVIES[369060]["vibes"])         # A Christmas Truce (fictional WWII romance)
        self.assertIn("true-story", MOVIES[17639]["vibes"])             # Silent Night (2002)
        self.assertNotIn("cozy", MOVIES[17639]["vibes"])
        self.assertIn("dogs", MOVIES[13246]["vibes"])                   # A Garfield Christmas
        self.assertIn("sequel", MOVIES[876119]["vibes"])                # The Nine Kittens of Christmas
        self.assertNotIn("magic", MOVIES[876119]["vibes"])
        self.assertIn("thriller", MOVIES[726653]["vibes"])              # Silent Tokyo
        self.assertNotIn("horror", MOVIES[726653]["vibes"])

    def test_catalog_has_zero_contradictions_and_no_banned_fact_sources(self):
        featured = [r for r in MOVIES.values() if r.get("featured")]
        for r in featured:
            v = set(r.get("vibes", []))
            title = f"{r['tmdb_id']} {r['title']}"
            if "kids" in v:
                self.assertFalse(v & {"grown-ups", "horror", "thriller", "date-night", "documentary"}, title)
                self.assertNotIn(r.get("certification"), tags.KID_UNSAFE_CERTS, title)
            if "cozy" in v:
                self.assertFalse(v & {"horror", "thriller", "grown-ups", "action", "history"}, title)
            if "date-night" in v:
                self.assertFalse(v & {"family", "kids", "short", "documentary", "concert",
                                      "horror", "thriller", "history", "action"}, title)
            if "documentary" in v:
                self.assertFalse(v & {"romance", "concert"}, title)
            if "concert" in v:
                self.assertNotIn("musical", v, title)
            if "classic" in v:
                self.assertLess(r.get("year") or 9999, 1975, title)
            if "short" in v:
                self.assertLess(r.get("runtime") or 9999, 40, title)
            self.assertLessEqual(len(v & tags.ORIGIN_SET), 1, title)
            if "family" in v:
                self.assertNotIn(r.get("certification"), tags.GROWNUP_CERTS, title)
            self.assertEqual("theatrical" in v, r.get("release") == "theatrical", title)
            if r.get("release") == "theatrical":
                self.assertNotIn((r.get("premiere") or {}).get("how"), ("tv", "video", "streaming"), title)

        banned = ("ibtimes.com", "thecinemaholic.com", "distractify.com", "readysteadycut.com",
                  "hollywoodnorthbuzz.com", "604now.com", "movie-locations.com", "tvcheddar.com",
                  "cheatsheet.com", "heavy.com", "sportskeeda.com")
        for tid, fact in pipeline.load_curation().get("facts", {}).items():
            if tid.startswith("_"):
                continue
            src = (fact.get("source") or "").lower()
            self.assertFalse(any(b in src for b in banned), f"{tid}: banned source {src}")


class AuditDecisionsDec7(unittest.TestCase):
    """Brent (Dec 7 night): "do what you think is best" on the Gemini audit's open calls."""

    def test_leads_and_secretly_and_yearless(self):
        for tid in (1104171, 308084, 768232, 770323):
            self.assertIn("black-leads", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        self.assertIn("latino-leads", MOVIES[27765]["vibes"])
        for tid in (15749, 56830, 726653):
            self.assertTrue(MOVIES[tid]["secretly"], MOVIES[tid]["title"])
        self.assertFalse([m["title"] for m in MOVIES.values() if m["featured"] and not m.get("year")])


class NetworkResearchBatch4(unittest.TestCase):
    """Dec 8 2026, batch 4: 2025-26 TV romances from TVLine's 2026 network schedules and AOL's 2025 list."""

    def test_networks_reach_the_shelves(self):
        for tid in (1733866, 1773006, 1773265, 1773266, 1773270, 1773275, 1773340, 1773353, 1547922, 1547926):
            self.assertIn("hallmark", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (1664264, 1702318, 1754943, 1776645, 1776670, 1776687, 1549234):
            self.assertIn("gaf", MOVIES[tid]["vibes"], MOVIES[tid]["title"])
        for tid in (1695819, 1698629, 1780067, 1418422, 1474878, 1533838, 1541405, 1541407):
            self.assertEqual(MOVIES[tid]["premiere"]["where"], "UPtv", MOVIES[tid]["title"])
        self.assertEqual(MOVIES[1801870]["release"], "streaming")   # Second Chance Holiday: Roku original


class NetworkResearchBatch3(unittest.TestCase):
    """Dec 8 2026, batch 3: the last of the 68. Next TV (Lifetime 2007 lineup), Wikipedia, TVLine."""

    def test_networks_and_shelves(self):
        self.assertEqual(MOVIES[70809]["premiere"]["where"], "Lifetime")
        self.assertIn("lifetime", MOVIES[70809]["vibes"])
        self.assertEqual(MOVIES[332325]["premiere"]["where"], "The Family Channel")
        self.assertEqual(MOVIES[1032364]["premiere"]["where"], "Crackle")
        self.assertEqual(MOVIES[1032364]["release"], "streaming")   # Crackle original

    def test_foreign_tv_movies_stay_off_us_lists(self):
        # Sourced home-broadcaster premieres (ZDF, ARD, TF1...) are NOT stored as "premiere", which means the
        # first US release: storing one would put a German TV movie on the US-only /new/ page.
        # Their home premieres live in "home_premiere" instead (Dec 8: Brent said yes to a separate field).
        for tid in (79384, 163490, 1082238, 1108902, 1437688, 1824823):
            self.assertIsNone((MOVIES[tid].get("premiere") or {}).get("where"), MOVIES[tid]["title"])
            self.assertTrue(MOVIES[tid]["home_premiere"]["where"], MOVIES[tid]["title"])
            if not any((MOVIES[tid].get("providers") or {}).get(k) for k in ("flatrate", "free", "ads", "rent", "buy")) \
                    and MOVIES[tid].get("lang") != "en":
                self.assertFalse(seasons.us_relevant(MOVIES[tid]), MOVIES[tid]["title"])
        self.assertEqual(site.home_premiere_sentence(MOVIES[79384]),
                         "First aired Dec 27, 2000 on ORF eins and Das Erste (Austria and Germany).")
        self.assertEqual(site.home_premiere_sentence(MOVIES[1824823]),
                         "First streamed Nov 13, 2026 on ZDFmediathek (Germany).")
        self.assertEqual(site.home_premiere_sentence(MOVIES[70809]), "")   # US movies don't get the line


class DateRecheck(unittest.TestCase):
    """Dec 8 2026: 8 premiere dates from #68 re-checked against dated trade press / air-date tables."""

    def test_dates(self):
        for tid, d in ((249043, "2013-12-01"), (488067, "2017-12-10"), (426808, "2016-12-04"), (488925, "2017-12-16"),
                       (245792, "2013-12-08"), (1157181, "2024-12-08"), (854146, "2022-11-13"), (993030, "2023-11-18")):
            self.assertEqual(MOVIES[tid]["premiere"]["date"], d, MOVIES[tid]["title"])


if __name__ == "__main__":
    unittest.main()


class NetworkResearchBatch5(unittest.TestCase):
    """Dec 8 2026, batch 5: the 28 TV romances every earlier pass left without a network. 3 sourced."""

    def test_lifetime_premiere(self):
        m = MOVIES[1582700]   # Christmas at Mistletoe Hall: TV Guide's 2026 Lifetime calendar
        self.assertEqual(m["premiere"], {"date": "2026-12-20", "how": "tv", "where": "Lifetime"})
        self.assertIn("lifetime", m["vibes"])

    def test_home_premieres_not_us_premieres(self):
        # Das Erste (filmportal) and CBC Gem's "Exclusive Canadian Premiere" are not first US releases
        for tid in (306986, 944936):
            self.assertIsNone((MOVIES[tid].get("premiere") or {}).get("where"), MOVIES[tid]["title"])
        self.assertEqual(site.home_premiere_sentence(MOVIES[306986]), "First aired Nov 28, 2014 on Das Erste (Germany).")
        self.assertEqual(site.home_premiere_sentence(MOVIES[944936]), "First streamed Dec 12, 2022 on CBC Gem (Canada).")
