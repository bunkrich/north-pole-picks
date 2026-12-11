"""Categories ("vibes"): every browse filter, list page and movie-page tag, re-derived from the record.

A movie's categories are worked out from fields already in data/movies.json (TMDB genres, keywords,
certification, runtime, premiere network, studios, plot summary), so `python -m npp score` can re-tag the
whole catalog offline and every refresh tags new movies the same way. Hand fixes for the cases rules can't
judge live in data/curation.json under "vibes" ("tag" adds, "-tag" removes).

Four groups, each a row of filters on the home page:

  kind      what sort of movie it is (comedy, animated, horror...), mostly from TMDB genres
  origin    where it first aired (Hallmark, Lifetime, Netflix, Great American Family), plus "theatrical"
            for movies whose first US release was in cinemas (see release_type)
  mood      cozy, tearjerker, spooky: our own tags from TMDB keywords and the plot summary
  audience  who it suits (kids, date night, grown-ups only, short)
  story     what happens (Santa, small town, royal romance, time loop, swap, snowed in...)

Rules on wording are deliberately strict: a tag that's wrong costs more trust than a tag that's missing.
History: the Dec 6 2026 audit (docs/CATEGORY-AUDIT-2026-12-06.md) found Thriller filed as Action, every
TMDB "Music" movie filed as a musical, and Hallmark Entertainment's TNT and NBC films filed as Hallmark.
"""
from __future__ import annotations

import re

from . import catalog, seasons

# -- label tables (the site reads these) -------------------------------------------------------
KIND = ["classic", "comedy", "romance", "drama", "animated", "stop-motion", "musical", "concert", "magic", "adventure",
        "action", "scifi", "thriller", "mystery", "crime", "horror", "history", "western", "documentary", "international"]
ORIGIN = ["hallmark", "lifetime", "netflix-original", "gaf"]
RELEASE = ["theatrical"]
MOOD = ["cozy", "tearjerker", "spooky"]
AUDIENCE = ["kids", "family", "date-night", "grown-ups", "short"]
STORY = ["santa", "carol", "small-town", "royal", "fake-dating", "swap", "time-loop", "snowed-in", "wedding", "dogs",
         "true-story", "sequel", "faith", "hanukkah", "lgbtq", "black-leads", "latino-leads"]
# Hand-picked only: no rule can tell who leads a movie, so these come from data/curation.json "vibes" alone.
CURATED_ONLY = {"black-leads", "latino-leads"}
ALL = KIND + ORIGIN + RELEASE + MOOD + AUDIENCE + STORY

ORIGIN_SET = set(ORIGIN)
KIND_OR_ORIGIN = set(KIND) | ORIGIN_SET

# -- keyword sets (TMDB keyword names, lower case) -------------------------------------------------
ANIMATION_KW = {"stop motion", "claymation", "3d animation", "cartoon", "anime", "animation", "computer animation",
                "hand drawn animation", "adult animation", "animated short", "2d animation", "cgi animation"}
COMEDY_KW = {"romcom", "romantic comedy", "dark comedy", "slapstick comedy", "holiday comedy", "parody", "christmas comedy",
             "black comedy", "spoof"}
ROMANCE_KW = {"christmas romance", "holiday romance", "romcom", "romantic comedy"}
HORROR_KW = {"christmas horror", "holiday horror", "slasher", "killer santa claus", "horror anthology", "krampus", "gore",
             "evil santa"}
MUSICAL_KW = {"musical", "horror musical", "song and dance", "musical comedy", "jukebox musical", "rock musical",
              "christmas musical"}
MUSICAL_TEXT = re.compile(
    r"(?<!school )\b(a|the|this|new|holiday|christmas|animated|live) musical\b"
    r"(?! (christmas|holiday|cricket|classics?|numbers?|guests?|performances?|moments?|talent|special|"
    r"history|journey|career|legacy|instruments?|variety|extravaganza|celebration|tribute|showcase|"
    r"concert|program|evening|night|magic|spirit|gift|memory|memories|treat|wonderland|event|feast|"
    r"tradition|world|story|tale)\b)"
    r"|\bmusical (adaptation|version|comedy|film|retelling|take)\b", re.I)
# Concerts & specials beyond catalog.is_concert (Music genre + "concert"/"special"): filmed ballets and Nutcrackers,
# variety and music specials, choirs and parades. Calibrated on the ~90 hand-added "concert" tags in curation.json.
PERFORMANCE_KW = {"concert", "concert film", "christmas concert", "live concert", "concert footage", "ballet",
                  "ballet performance", "dance performance", "stage performance", "live performance", "stage show",
                  "variety special", "variety show", "music special", "music program", "television special"}
PERFORMANCE_TITLE = re.compile(r"\b(concert|ballet|nutcracker|tabernacle choir|choir|orchestra|rockefeller center|"
                               r"tree lighting|carols from)\b|\blive\b(?!-action)", re.I)
# A film *about* a performance, not a filmed one
STORY_GENRES = {"Romance", "Drama", "Adventure", "Horror", "Thriller", "Crime", "Science Fiction", "Action", "Mystery",
                "War", "Western", "History"}
COZY_KW = {"small town", "cozy", "bakery", "baking", "cooking", "christmas tree farm", "inn", "bed and breakfast",
           "hometown", "christmas spirit", "christmas tradition", "cheerful", "comforting", "lighthearted", "heartwarming",
           "feel-good", "wholesome", "whimsical", "festive", "christmas cookies", "gingerbread", "christmas market",
           "christmas decorations", "christmas lights", "snow", "hopeful", "sweet", "christmas village"}
COZY_TEXT = re.compile(r"small[- ]town|hometown|bakery|cookie|gingerbread|tree farm|\binn\b|bed and breakfast|"
                       r"cocoa|candle shop|christmas market|christmas festival", re.I)
# A widowed lead or a mother who died before the story starts is a romcom set-up, not a tearjerker, so
# backstory keywords ("widower", "death of mother") don't count; grief, illness and loss on screen do.
TEAR_KW = {"grief", "terminal illness", "cancer", "loss of loved one", "dying", "death of child", "death of son",
           "death of daughter", "funeral", "tearjerker", "grieving", "leukemia", "mourning",
           "alzheimer's disease", "bone marrow transplant"}
TEAR_NONHUMAN_DYING = re.compile(
    r"\b(evergreens?|trees?|magic|spirit|christmas|tradition|town|business|parish|show|career|dream|star|wish|industry)"
    r" (is|are) dying\b", re.I)
TEAR_TEXT = re.compile(
    r"terminal(ly)? ill|terminal diagnosis"
    r"|\bdying\b(?! (town|parish|show|tradition|business|mall|shop|career|dream|magic|spirit|evergreens?|trees?|"
    r"wish|star|art|city|village|resort|bakery|inn|farm|store|theater|theatre|cinema|festival|holiday)\b)"
    r"|\bcancer\b|\bgriev(ing|es|e)\b|\bgrief\b|\bfuneral\b|"
    r"(last|final) christmas (together|with)|months to live|\bmourn", re.I)
TEAR_CAROL_TEXT = re.compile(
    r"terminal(ly)? ill|terminal diagnosis|\bcancer\b|\bgriev(ing|es|e)\b|\bgrief\b|"
    r"(last|final) christmas (together|with)|months to live", re.I)
# A friendly ghost (every Christmas Carol) or a witch (Narnia) isn't spooky; horror keywords are.
SPOOKY_KW = {"krampus", "haunted house", "haunting", "ghost story", "christmas horror", "holiday horror", "zombie",
             "supernatural horror", "demon", "evil santa", "killer santa claus"}
KIDS_KW = {"santa claus", "elves", "elf", "reindeer", "north pole", "toys", "toy", "snowman", "talking animal",
           "anthropomorphism", "kids", "children", "based on children's book", "puppet", "puppetry", "puppets",
           "hand puppet", "muppets", "anthropomorphic puppets", "talking dog", "talking cat", "kids on their own",
           "santa's elves", "letter to santa claus", "cartoon", "dog", "animals"}
GROWNUP_KW = {"gore", "nudity", "sex", "sexual content", "drugs", "erotic", "strip club", "prostitution", "cocaine"}
SANTA_KW = {"santa claus", "santa", "mall santa", "santa's elves", "letter to santa claus", "north pole", "mrs. claus",
            "killer santa claus", "evil santa"}
SANTA_TEXT = re.compile(
    r"(?<!secret )\bsanta\b(?! (fe|monica|barbara|ana|cruz|clara|rosa|maria|lucia|rita|anita|catalina|paula|elena)\b)"
    r"|\bkris kringle\b|\bst\.? nick\b|\bsaint nick\b|\bsaint nicholas\b|\bfather christmas\b"
    r"|\bpapa noel\b|\bp[eè]re no[eë]l\b|\bpapai noel\b|\bmrs\.? claus\b|north pole", re.I)
CAROL_KW = {"scrooge", "a christmas carol", "ebenezer scrooge", "charles dickens", "tiny tim"}
CAROL_TITLE = re.compile(r"\bscrooged?\b|christmas carol\b(?!s)|\bebenezer\b", re.I)
CAROL_TEXT = re.compile(
    r"(?<!inner )(?<!modern-day )(?<!modern day )(?<!like a )(?<!real-life )(?<!town )(?<!holiday )(?<!christmas )(?<!play )"
    r"\bscrooged?\b(?!-(like|esque))"
    r"|(?<!famous )(?<!beloved )(?<!traditional )(?<!classic )(?<!favorite )(?<!favourite )(?<!popular )(?<!the )"
    r"\bchristmas carol\b(?!s)|\bebenezer\b|ghosts? of christmas (past|present|future|yet)", re.I)
SMALLTOWN_KW = {"small town", "hometown", "small town life", "village"}
SMALLTOWN_TEXT = re.compile(r"small[- ]town|\bhometown\b|sleepy town|quaint town|tiny town", re.I)
ROYAL_KW = {"royalty", "prince", "princess", "royal family", "crown prince", "king", "queen", "royal wedding"}
# "King" and "Queen" in a summary are as often a surname or the borough (Queens) as a monarch, so only TMDB keywords
# count for those; prince, princess, royal, throne and palace count in the summary (excluding idioms like "prince charming").
ROYAL_METAPHOR = re.compile(r"\b(christmas|holiday|pop|hollywood|music|country|disco|fashion|baking|toy) royalty\b", re.I)
ROYAL_TEXT = re.compile(r"\bprince\b(?! (charming|george|edward|albert)\b)|\bprincess\b|\broyal(s|ty)?\b|\bthrone\b|\bpalace\b", re.I)
FAKE_KW = {"pretend relationship", "fake relationship", "fake boyfriend", "fake girlfriend", "fake engagement",
           "fake dating", "pretend boyfriend", "fake marriage"}
FAKE_TEXT = re.compile(
    r"\b(pose|posing|pretend(ing)?|fake|faking|pass(ing)? (himself|herself) off) (as ((the|her|his|a) )?)?"
    r"(boyfriend|girlfriend|fianc[eé]e?|husband|wife|couple|date|lover|partner)"
    r"|fake (a )?(holiday |christmas )?(relationship|engagement|romance|dating|marriage)"
    r"|pretend(ing)? (that )?(they('re| are) |to be )?(her|his|a|still )?(happily )?"
    r"(boyfriend|girlfriend|fianc[eé]e?|husband|wife|couple|together|engaged|married|dating)"
    r"|pretend(ing)? to (date|be (a )?couple|be engaged|be married)"
    r"|\b(hire|hires|hiring|pay|pays|paying) [^.\n]{0,40} to (play|be|pose as|act as) (his|her|their) "
    r"(boyfriend|girlfriend|fianc[eé]e?|husband|wife|date)", re.I)
SWAP_KW = {"body swap", "switching places", "swap", "house swap", "house swapping", "identity swap", "look-alike",
           "doppelganger", "lookalike", "mistaken identity", "trading places", "switch"}
# A Secret Santa "gift swap" or a "Santa lookalike" (a man in the suit) is not a swap story.
SWAP_TEXT = re.compile(r"(?<!gift )\bswap(s|ped|ping)?\b|switch(es|ed|ing)? (places|lives|bodies|homes)|"
                       r"trad(e|es|ing)[^.\n]{0,25}(places|lives|homes|houses)|"
                       r"(?<!santa )(?<!nick )look-?alike|identical (twin|stranger)|doppelg", re.I)
# Time loops and time travel only. TMDB's "what if" and "alternative reality" also cover every Christmas Carol
# and It's a Wonderful Life, which people don't look for under "time loop".
TIMELOOP_KW = {"time loop", "time travel", "groundhog day", "time warp", "reliving the same day", "time jump"}
TIMELOOP_TEXT = re.compile(r"time loop|same day (over|again)|reliv(e|es|ing) (the same|that) day|back in time|"
                           r"travels? (back )?(in|through) time|time[- ]travel|"
                           r"transported (back )?(in|through) time|travels? from \d{4} to \d{4}|\d+ years (in|into) the past", re.I)
# Snowed in or stranded by weather or travel. "Stranded" alone also covers Santa's sleigh and lost elves.
SNOW_KW = {"snowstorm", "blizzard", "snowed in", "snowbound", "winter storm"}
SNOW_TEXT = re.compile(r"snowed[- ]in|snowstorm|blizzard|snowbound|winter storm|ice storm|"
                       r"storm[^.\n]{0,30}(strands|traps|cancels)|"
                       r"stranded[^.]{0,60}(snow|storm|airport|flight)|(snow|storm|airport|flight)[^.]{0,60}stranded|"
                       r"trapped (by|in) (the )?snow", re.I)
FAITH_KW = {"christian film", "christian faith", "christianity", "nativity", "bible", "jesus christ", "bethlehem",
            "faith-based", "faith-based movie", "nativity of jesus", "virgin mary", "birth of jesus", "christian",
            "christian music", "christian drama", "christian comedy", "gospel", "pastor",
            "christmas pageant", "nativity play"}  # not "church" or "prayer": Die Hard 2 and In Bruges have those
# Nativity stories from the plot summary (Dec 10 2026 audit: Nativity!, Nestor and Angela's Christmas had no faith
# keyword). Not "Bethlehem" alone (Bethlehem, PA) and not a nativity figurine as a plot device.
FAITH_TEXT = re.compile(
    r"\b(the|a|live|school|church|life-sized|magical|biblical) nativity\b(?! scene figurine)"
    r"|\bnativity (play|pageant|story|presentation)\b|\bbirth of (jesus|christ)\b|\bthe christ child\b"
    r"|\bmary,? and joseph\b|\bjoseph and mary\b|\bto bethlehem\b", re.I)
FAITH_TITLE = re.compile(r"\bnativity\b", re.I)
STOPMOTION_KW = {"stop motion", "claymation", "rankin bass", "stop-motion animation", "puppet animation"}
STOPMOTION_TEXT = re.compile(r"\b(stop[- ]motion|claymation)\b", re.I)
SCIFI_KW = {"alien", "robot", "android", "outer space", "space travel", "martian", "extraterrestrial", "cyborg",
            "artificial intelligence (a.i.)", "dystopia"}
CRIME_KW = {"heist", "robbery", "bank robbery", "con artist", "burglar", "burglary", "thief", "gangster", "mafia",
            "organized crime", "detective", "police detective", "hitman", "kidnapping"}
MYSTERY_KW = {"whodunit", "murder mystery", "amateur sleuth", "cozy mystery", "detective"}
WESTERN_KW = {"ranch", "cowboy", "rodeo", "western", "horse ranch", "cattle ranch", "frontier", "old west", "wild west"}
WESTERN_TEXT = re.compile(r"\branch(er|ers|es)?\b|\bcowboys?\b|\bcowgirls?\b|\brodeo\b", re.I)
# The dog has to be part of the story: TMDB keywords, or a dog or puppy named in the plot summary. "Hot dog" and
# "underdog" don't count.
DOG_KW = {"dog", "puppy", "talking dog", "dogs", "dog adoption", "pet", "pets", "golden retriever", "dog shelter",
          "animal shelter", "cat", "kitten", "talking cat"}
DOG_TEXT = re.compile(r"(?<!hot )(?<!under)\b(dog|dogs|puppy|puppies|pups?|kitten|kittens|k-?9)\b|\bcat caf[eé]\b", re.I)
WEDDING_KW = {"wedding", "christmas wedding", "wedding planner", "bride", "groom", "wedding ceremony", "engagement party",
              "destination wedding", "maid of honor", "best man", "bridesmaid"}
WEDDING_TEXT = re.compile(r"\bwedding\b|\bbrides?\b|\bbridesmaids?\b|maid of honou?r", re.I)
TRUE_KW = {"based on true story", "true story", "biography", "based on a true story", "historical event",
           "based on real person", "biopic"}
TRUE_TEXT = re.compile(r"\b(based on|inspired by|based upon) (a |the )?(true story|true events|real[- ]life)\b", re.I)
SEQUEL_KW = {"sequel", "second part", "third part", "part two"}
SEQUEL_TITLE = re.compile(r"(?<!\bto )\b([2-9]|ii|iii|iv|v|vi|part (two|three|four|2|3|4))\s*($|:| [-–])", re.I)   # not "Christmas 9 to 5"
SEQUEL_TEXT = re.compile(r"\bsequel to\b|\bthe sequel is\b", re.I)
HANUKKAH_KW = {"hanukkah", "chanukah", "jewish", "judaism", "interfaith", "menorah", "jewish family", "jewish holiday"}
HANUKKAH_TEXT = re.compile(r"hanukk?ah|chanukk?ah|\bmenorah\b|\bjewish\b|interfaith", re.I)
LGBTQ_KW = {"lgbt", "gay theme", "lesbian", "lesbian relationship", "gay", "queer", "transgender", "gay romance",
            "lgbt christmas", "gay relationship", "bisexual", "same-sex relationship", "gay couple", "lgbtq+",
            "drag queen", "same-sex marriage", "gay protagonist", "lesbian romance"}

# Origins: where it first aired. TMDB's US release note ("Hallmark Channel"), Wikidata's original broadcaster
# and the production company all count; a production company only counts when no other network is known.
NETWORK_ORIGIN = (("hallmark", "hallmark"), ("lifetime", "lifetime"), ("netflix", "netflix-original"),
                  ("great american", "gaf"), ("gac family", "gaf"), ("gaf", "gaf"))
# "Hallmark Entertainment" (now RHI) made films for TNT, NBC and theaters that never aired on Hallmark; it
# doesn't count on its own. Hall of Fame and Crown Media do.
HALLMARK_STUDIOS = ("hallmark hall of fame", "crown media", "hallmark channel", "hallmark media", "hallmark movies",
                    "hallmark cards", "hallmark productions")
HALL_OF_FAME_NETWORKS = ("cbs", "abc", "nbc")
STUDIO_ORIGIN = (("lifetime", "lifetime"), ("netflix", "netflix-original"), ("great american media", "gaf"))
STREAMING_PLATFORMS = (
    "netflix", "hulu", "disney+", "amazon", "prime", "freevee", "apple tv", "paramount+",
    "peacock", "hbo max", "max", "bet+", "tubi", "roku", "discovery+", "crackle",
    "fox nation", "shudder", "pure flix", "allblk", "amc+", "hoopla", "kanopy", "youtube", "tello", "epix", "showtime anytime",
)
GROWNUP_CERTS = {"R", "NC-17", "TV-MA"}
KID_UNSAFE_CERTS = {"PG-13", "R", "NC-17", "TV-14", "TV-MA"}


def _networks(r: dict) -> str:
    p = r.get("premiere") or {}
    parts = [p.get("where") or "" if raw_how(r) in ("tv", "streaming") else ""]
    parts += r.get("broadcaster") or []
    return " | ".join(x for x in parts if x).lower()


def _is_streaming_platform(where: str | None) -> bool:
    if not where:
        return False
    wl = where.lower()
    return any(re.search(rf"(?<![a-z]){re.escape(p)}(?![a-z])", wl) for p in STREAMING_PLATFORMS)


CONCERT_DOC_KW = {"concert", "concert film", "christmas concert", "live concert", "concert footage", "live performance"}
MUSIC_SPECIAL_GENRES = ({"Music"}, {"Music", "TV Movie"}, {"Music", "Family"})
PERFORMANCE_TITLE_GENRES = {"Music", "Family", "TV Movie", "Fantasy"}   # a title like "... Ballet: The Nutcracker"
SPECIAL_KW = {"christmas special", "holiday special", "tv special", "television special"}


def is_concert(r: dict, K: set[str], G: set[str]) -> bool:
    """Concerts & specials: filmed concerts, ballets and Nutcrackers, TV music and variety specials.
    Never animated, never a musical, never a romance; a documentary only when it is concert footage;
    a story film (drama, adventure...) only when TMDB also files it under Music (The Hard Nut, The Royal Ballet)."""
    if catalog.is_concert(r):
        return True
    if "Animation" in G or K & ANIMATION_KW or K & MUSICAL_KW or "Romance" in G:
        return False
    if "Documentary" in G and not K & CONCERT_DOC_KW:
        return False
    if G & STORY_GENRES and "Music" not in G:
        return False
    if K & PERFORMANCE_KW:
        return True
    if PERFORMANCE_TITLE.search(r.get("title") or "") and G <= PERFORMANCE_TITLE_GENRES:
        return True
    # A "TV special" with no genre but TV Movie (Christmas in Washington, Christmas with Snoop)
    if K & SPECIAL_KW and G <= {"TV Movie"}:
        return True
    # A TMDB "Music" title with nothing else but TV Movie or Family is a music special (Kenny & Dolly, The
    # Carpenters at Christmas, A Holly Dolly Christmas); anything with a story genre is a film about musicians.
    return G in MUSIC_SPECIAL_GENRES


def franchise_sequels(records: list[dict], curated: dict) -> int:
    """Tag "Base Title: Subtitle" as a sequel when exactly one earlier movie is called "Base Title" and both
    premiered on the same network (A Godwink Christmas: Meant For Love, Christmas with a Prince: The Royal Baby).
    The same-network check keeps remakes and specials out (Elf: The Musical, Scrooge: A Christmas Carol).
    Needs the whole catalog, so it runs after derive(). A curated "-sequel" still wins. Returns how many it tagged."""
    def where(r: dict) -> str:
        return ((r.get("premiere") or {}).get("where") or "").lower()
    by_title: dict[str, list[dict]] = {}
    for r in records:
        by_title.setdefault((r.get("title") or "").lower(), []).append(r)
    n = 0
    for r in records:
        title = r.get("title") or ""
        if ":" not in title or "sequel" in r["vibes"] or "-sequel" in (curated.get(str(r["tmdb_id"])) or []):
            continue
        base = by_title.get(title.split(":")[0].strip().lower(), [])
        if (len(base) == 1 and base[0] is not r and (base[0].get("year") or 9999) < (r.get("year") or 0)
                and where(r) and where(r) == where(base[0])):
            r["vibes"] = sorted({*r["vibes"], "sequel"})
            n += 1
    return n


def rankin_bass_special(r: dict, G: set[str]) -> bool:
    """Rankin/Bass's animated TV specials are song-driven musicals (Dec 10 2026 audit: 'Twas the Night Before
    Christmas, Jack Frost and The Stingiest Man in Town were missing it). Their Festival of Family Classics
    cartoons (A Christmas Tree) have no TV Movie or Music genre and stay out."""
    return ("Animation" in G and bool(G & {"TV Movie", "Music"})
            and any("rankin" in s.lower() for s in (r.get("studios") or [])))


def _is_carol(r: dict, K: set[str], G: set[str], ov_text: str) -> bool:
    if "Documentary" in G:
        return False
    return bool(K & CAROL_KW or CAROL_TITLE.search(r.get("title") or "") or CAROL_TEXT.search(ov_text))


def origins(r: dict, old: set[str]) -> set[str]:
    net, studios = _networks(r), [s.lower() for s in (r.get("studios") or [])]
    # TMDB files some TV movies' premieres as theatrical; a "TV Movie" never really premiered in theaters
    how = raw_how(r) if "TV Movie" not in (r.get("genres") or []) else "tv"
    found = {tag for key, tag in NETWORK_ORIGIN if re.search(rf"\b{key}\b", net)}
    if found:
        return found if len(found) == 1 else {sorted(found, key=ORIGIN.index)[0]}
    out: set[str] = set()
    if r.get("studios") is not None:
        # studios known (fetched since Dec 6 2026): trust them, but a known other network wins
        if any(h in s for s in studios for h in HALLMARK_STUDIOS) and (not net or any(n in net for n in HALL_OF_FAME_NETWORKS)):
            out.add("hallmark")
        if not net:
            out |= {tag for key, tag in STUDIO_ORIGIN if any(key in s for s in studios)}
    else:
        # older records: keep the origin the production company gave them unless a network contradicts it
        for tag in old & ORIGIN_SET:
            if tag == "netflix-original" or not net or (tag == "hallmark" and any(n in net for n in HALL_OF_FAME_NETWORKS)):
                if not (how == "theaters" and tag != "netflix-original"):
                    out.add(tag)
    kw = {k.lower() for k in r.get("keywords", [])}
    if "hallmark" in kw and not net and how != "video" and not kw & {"parody", "spoof"}:
        out.add("hallmark")
    if {"hallmark", "lifetime"} <= out:
        out.discard("lifetime")
    return out


THEATRICAL_MIN_VOTES = 30
THEATRICAL_NEW_FROM = 2025   # too new to have votes yet; /new/ already treats these as in theaters
RELEASE_LABELS = {"theatrical": "Released in theaters", "tv": "Made for TV",
                  "streaming": "Straight to streaming or digital", "video": "Straight to video"}


def raw_how(r: dict) -> str | None:
    """TMDB's own premiere type, before align_premiere() corrected it (rules that judge TMDB's claim read this)."""
    p = r.get("premiere") or {}
    return p.get("tmdb_how") or p.get("how")


# Premiere notes that name a streaming service, not a TV channel. Wider than STREAMING_PLATFORMS on purpose: that
# list also decides the release type, and a Hallmark+ original is still filed with the Hallmark TV movies.
STREAMING_NOTE = re.compile(r"hallmark\+|hallmark movies now|gfam\+|frndly|\b(streaming|digital|vod|internet|online)\b", re.I)


def align_premiere(r: dict, pinned: bool = False) -> None:
    """How the premiere happened follows the corrected release type (rule R1, Dec 11 2026 audit, finding F-05).

    release_type() is corrected by rules and by hand; premiere.how was TMDB's raw type, so 298 published movies
    said two things at once (Home Alone 4: "made for TV" and a premiere "in theaters"). After this:
    - a cinema date on a movie that is TV, video or streaming takes that type;
    - a cinema date we could not confirm (release unknown) has no type, so nothing says "in theaters";
    - a "digital" date on a TV movie is a TV premiere, unless it names a streaming service (Hallmark+, Pure Flix):
      that really was a streaming debut.
    A disc date stays "video": the date belongs to the disc. A premiere pinned in curation facts is left alone.
    TMDB's type is kept as premiere.tmdb_how when it was changed, so a re-score gives the same answer.
    """
    p = r.get("premiere")
    if not p or pinned:
        return
    raw, rel = raw_how(r), r.get("release")
    how = raw
    if raw == "theaters" and rel != "theatrical":
        how = rel
    elif (raw == "streaming" and rel == "tv" and not _is_streaming_platform(p.get("where"))
          and not STREAMING_NOTE.search(p.get("where") or "")):
        how = "tv"
    p["how"] = how
    if how != raw:
        p["tmdb_how"] = raw
        p.pop("digital", None)   # "left theaters for digital" only means something for a cinema release
    else:
        p.pop("tmdb_how", None)


def release_type(r: dict, vibes: set[str] | None = None) -> str | None:
    """How the movie first reached US viewers: "theatrical", "tv", "streaming", "video", or None (unknown).

    From the earliest dated US release in TMDB's release_dates (catalog._premiere), corrected where TMDB is
    known to be wrong: a Hallmark/Lifetime/GAF origin means it premiered on TV, while a Netflix/Hulu/Disney+
    streaming premiere stays "streaming" even if TMDB also tagged it "TV Movie". "streaming" is TMDB's digital
    release type, which covers streaming originals and direct-to-digital indies alike. Movies with no US
    release (many foreign titles) stay None.
    """
    vibes = vibes if vibes is not None else set(r.get("vibes") or [])
    p = r.get("premiere") or {}
    how, where = raw_how(r), p.get("where")
    if vibes & {"hallmark", "lifetime", "gaf"}:
        return "tv"
    if how == "streaming" and not seasons.late_premiere(r) and ("netflix-original" in vibes or _is_streaming_platform(where)):
        return "streaming"
    if "TV Movie" in (r.get("genres") or []):
        return "tv"
    if "theatrical" in vibes:   # curation said so
        return "theatrical"
    kw = {k.lower() for k in r.get("keywords") or []}
    if kw & {"direct to video", "direct-to-video"} and how != "tv":
        return "video"
    if how == "theaters":
        # TMDB's theatrical dates are reliable for real films but noisy for TV specials and small indies: Animal
        # Planet's Hercules Saves Christmas and CBS's An Elf's Story both carry one. So a theatrical date needs
        # support before we say "released in theaters": a feature length (theatrical cartoons before 1960 were
        # shorts), and some audience (30+ TMDB votes) unless it's old or new. Without it, unknown, not a guess.
        year, mins = r.get("year"), r.get("runtime")
        votes = ((r.get("ratings") or {}).get("tmdb") or {}).get("votes") or 0
        if year is None:
            return "theatrical" if votes >= THEATRICAL_MIN_VOTES else None
        if (mins and mins < 40 and year >= 1960) or (votes < THEATRICAL_MIN_VOTES and 1980 <= year < THEATRICAL_NEW_FROM):
            return None
        return "theatrical"
    if how == "streaming" and seasons.late_premiere(r):
        # a 1998 movie "premiering on YouTube" in 2025 is a digital re-release; how it debuted is unknown.
        # (A late US TV date still says it's a TV special, like The Snowman, so "tv" stays.)
        return None
    if how in ("tv", "streaming", "video"):
        return how
    if r.get("broadcaster"):
        return "tv"
    return "streaming" if "netflix-original" in vibes else None


def derive(r: dict, extra: list[str] | None = None) -> list[str]:
    """Every category for one movie. `extra` is the curation entry: "tag" adds, "-tag" removes."""
    old = set(r.get("vibes") or [])
    curated = list(dict.fromkeys(extra or []))   # in the curator's order
    G = set(r.get("genres") or [])
    K = {k.lower() for k in r.get("keywords") or []}
    ov_text = " ".join(x for x in (r.get("overview"), r.get("tagline")) if x)
    text = " ".join(x for x in (r.get("title"), r.get("overview"), r.get("tagline")) if x)
    cert = r.get("certification")
    year, mins = r.get("year"), r.get("runtime")
    v: set[str] = set()

    # kind
    if "Animation" in G or K & ANIMATION_KW:
        v.add("animated")
    if "Comedy" in G or K & COMEDY_KW:
        v.add("comedy")
    if "Romance" in G or K & ROMANCE_KW:
        v.add("romance")
    if "Drama" in G:
        v.add("drama")
    if "Fantasy" in G:
        v.add("magic")
    if "Adventure" in G:
        v.add("adventure")
    if "Action" in G:
        v.add("action")
    if "Science Fiction" in G or K & SCIFI_KW:
        v.add("scifi")
    if K & STOPMOTION_KW or STOPMOTION_TEXT.search(text):
        v.add("stop-motion")
    if G & {"War", "History"}:
        v.add("history")
    if "Western" in G or K & WESTERN_KW or WESTERN_TEXT.search(text):
        v.add("western")
    if r.get("lang") and r["lang"] != "en":
        v.add("international")
    family_removed = "-family" in curated
    kidlike = ("Family" in G and not family_removed) or "family" in curated or "animated" in v
    if "Horror" in G or (K & HORROR_KW and not kidlike and "Documentary" not in G):
        v.add("horror")
    if "Thriller" in G and "horror" not in v:
        v.add("thriller")
    if ("Mystery" in G or K & MYSTERY_KW) and "horror" not in v:
        v.add("mystery")
    if ("Crime" in G or K & CRIME_KW) and "horror" not in v and "Documentary" not in G:
        v.add("crime")
    if not {"musical", "documentary"} & set(curated) and is_concert(r, K, G):   # hand-picked musicals and docs stay so
        v.add("concert")
    elif (K & MUSICAL_KW or MUSICAL_TEXT.search(text)) and "Documentary" not in G:
        v.add("musical")  # a making-of about a musical isn't one
    elif rankin_bass_special(r, G):
        v.add("musical")
    if "Documentary" in G and "concert" not in v:
        v.add("documentary")
    if year and year < 1975:
        v.add("classic")

    # origin
    v |= origins(r, old)

    # What the curator says a movie IS (kind and origin) applies before the audience and mood rules read it:
    # a hand-tagged Hallmark movie is cozy like any other, a hand-removed "action" no longer makes it dark.
    # Everything curated is applied again at the end, so moods and stories can still be added or removed.
    for tag in curated:
        base = tag[1:] if tag.startswith("-") else tag
        if base in KIND_OR_ORIGIN:
            (v.discard if tag.startswith("-") else v.add)(base)
    # Concerts & specials are mutually exclusive with musicals and documentaries unless explicitly curated together
    if "concert" in v:
        if "musical" not in curated:
            v.discard("musical")
        if "documentary" not in curated:
            v.discard("documentary")

    # audience
    is_carol = _is_carol(r, K, G, ov_text)
    grown = cert in GROWNUP_CERTS or bool(K & GROWNUP_KW)
    # Unrated horror (no US rating, or "NR") is almost always made for adults: indie slashers never go to the
    # MPA. Family and animated horror (The Munsters, Billy and Mandy) and Christmas Carols stay out of it.
    if (not grown and cert in (None, "NR") and "horror" in v
            and not (("Family" in G and not family_removed) or "Animation" in G)
            and "animated" not in v and not is_carol):
        grown = True
    scary = bool(v & {"horror", "thriller"})
    if ("Family" in G or "family" in curated) and not family_removed and not grown:
        v.add("family")
    # kids: made for children, not just clean. A G-rated TV romance or adult music concert is "family", not "kids".
    if (kidlike and not grown and not scary and cert not in KID_UNSAFE_CERTS
            and not (v & {"concert", "documentary"})
            and "adult animation" not in K
            and ("animated" in v or "romance" not in v)
            and ("animated" in v or not (v & {"hallmark", "lifetime", "gaf"}))
            and ("animated" in v or bool(v & {"magic", "adventure"}) or bool(K & KIDS_KW) or cert == "G")):
        v.add("kids")
    if grown:
        v.add("grown-ups")
    if mins and mins < 40:
        v.add("short")
    # Date night is for the big-screen and streaming rom-coms (The Holiday, Love Actually, Happiest Season).
    # Made-for-TV romances (Hallmark, Lifetime, GAF, UPtv...) were 72% of the shelf and buried them; they live
    # on Cozy, Romance and their network shelves instead. A curated "date-night" still puts one back (Brent, Dec 8).
    if ("romance" in v and "family" not in v and "kids" not in v and "animated" not in v
            and not scary and not (v & {"history", "action", "documentary", "concert", "short"})
            and release_type(r, v) != "tv"):
        v.add("date-night")

    # mood
    dark = scary or grown or bool(v & {"action", "history"})
    if not dark and (v & {"hallmark", "gaf"} or K & COZY_KW or COZY_TEXT.search(text)):
        v.add("cozy")
    if not scary and "action" not in v and ("Comedy" not in G or "Drama" in G):
        if is_carol:
            if K & (TEAR_KW - {"funeral", "mourning"}) or TEAR_CAROL_TEXT.search(text):
                v.add("tearjerker")
        else:
            tear_text = TEAR_NONHUMAN_DYING.sub("", text)
            if K & TEAR_KW or TEAR_TEXT.search(tear_text):
                v.add("tearjerker")
    spooky_kw = SPOOKY_KW - {"ghost story"} if is_carol else SPOOKY_KW
    if "horror" in v or K & spooky_kw:
        v.add("spooky")

    # story
    if K & SANTA_KW or SANTA_TEXT.search(text):
        v.add("santa")
    if is_carol:
        v.add("carol")
    if K & SMALLTOWN_KW or SMALLTOWN_TEXT.search(text):
        v.add("small-town")
    if "romance" in v and (K & ROYAL_KW or ROYAL_TEXT.search(ROYAL_METAPHOR.sub("", text))):
        v.add("royal")
    if K & FAKE_KW or FAKE_TEXT.search(text):
        v.add("fake-dating")
    if K & SWAP_KW or SWAP_TEXT.search(text):
        v.add("swap")
    if K & TIMELOOP_KW or TIMELOOP_TEXT.search(text):
        v.add("time-loop")
    if K & SNOW_KW or SNOW_TEXT.search(text):
        v.add("snowed-in")
    if (K & FAITH_KW or FAITH_TITLE.search(r.get("title") or "")
            or (FAITH_TEXT.search(text) and not v & {"concert", "documentary"})):
        v.add("faith")
    if K & LGBTQ_KW:
        v.add("lgbtq")
    if K & WEDDING_KW or WEDDING_TEXT.search(text):
        v.add("wedding")
    if K & DOG_KW or DOG_TEXT.search(text):
        v.add("dogs")
    if "Documentary" not in G and "concert" not in v and (K & TRUE_KW or TRUE_TEXT.search(text)):
        v.add("true-story")
    if (K & SEQUEL_KW or SEQUEL_TITLE.search(r.get("title") or "")
            or SEQUEL_TITLE.search(r.get("original_title") or "") or SEQUEL_TEXT.search(text)):
        v.add("sequel")
    if K & HANUKKAH_KW or HANUKKAH_TEXT.search(text):
        v.add("hanukkah")

    for tag in curated:
        if tag.startswith("-"):
            v.discard(tag[1:])
        else:
            v.add(tag)
    # whether it opened in cinemas: after curation, so a hand-fixed Hallmark origin counts as TV
    if release_type(r, v) == "theatrical" and "-theatrical" not in curated:
        v.add("theatrical")
    return sorted(v)

