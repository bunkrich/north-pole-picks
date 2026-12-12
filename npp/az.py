"""The A–Z index: /movies/ and /movies/<letter>/ (titles sorted without "The" and "A")."""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from .layout import BASE_URL, card_rating, clip, e, group_plans, page, streams, thin


# -- A–Z index: /movies/ and /movies/<letter>/ ---------------------------------------------------
# The home page renders only the top cards; the rest load with JavaScript. Without these pages,
# hundreds of movie pages had no plain link anywhere on the site, and Google rarely indexes orphans.
ARTICLES = ("the ", "a ", "an ")


def sort_title(t: str) -> str:
    # leading punctuation doesn't decide the letter: 'Twas the Night... is under T, #Xmas under X
    t = re.sub(r"^[^\w]+", "", t.lower().strip()) or t.lower().strip()
    for a in ARTICLES:
        if t.startswith(a) and len(t) > len(a):
            return t[len(a):]
    return t


def az_key(t: str) -> str:
    """'a'..'z' for Latin titles (articles skipped: The Santa Clause is under S), 'other' for the rest."""
    c = unicodedata.normalize("NFKD", sort_title(t))[:1]
    return c if "a" <= c <= "z" else "other"


CURRENT = ' aria-current="page"'
AZ_LABEL = lambda k: "#" if k == "other" else k.upper()


def az_groups(movies: list[dict], today: date) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for m in sorted((m for m in movies if not thin(m, today)), key=lambda m: (sort_title(m["title"]), m.get("year") or 0)):
        out.setdefault(az_key(m["title"]), []).append(m)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] == "other", kv[0])))


def az_nav(groups: dict[str, list[dict]], here: str = "") -> str:
    return ('<nav class="pills wrapline az" aria-label="Movies by letter">' + "".join(
        f'<a class="pill" href="/movies/{k}/"{CURRENT if k == here else ""}>{AZ_LABEL(k)}</a>'
        for k in groups) + "</nav>")


def az_row(m: dict) -> str:
    sv = group_plans(streams(m))
    bits = [str(m["year"])] if m.get("year") else []
    bits += [rating] if (rating := card_rating(m)) else []
    bits += [", ".join(x["name"] for x in sv[:2])] if sv else []
    return (f'<li><a href="/movie/{e(m["id"])}/">{e(m["title"])}</a> <span class="muted">{e(" · ".join(bits))}</span></li>')


def az_index_page(groups: dict[str, list[dict]], links: str = "") -> str:
    total = sum(len(v) for v in groups.values())
    rows = "".join(f'<li><a href="/movies/{k}/">{AZ_LABEL(k)}</a> <span class="muted">{len(v):,} movie{"" if len(v) == 1 else "s"}</span></li>'
                   for k, v in groups.items())
    body = f"""<main>
<section class="hero wrap t-clapper">
  <h1>Every Christmas movie, A–Z</h1>
  <p>All {total:,} Christmas movies on North Pole Picks by title, with their Picks Score and where they stream.
  Titles skip "The" and "A", so The Santa Clause is under S.</p>
  {az_nav(groups)}
</section>
<section class="wrap"><ul class="azlist letters">{rows}</ul></section>
{links}
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Every Christmas movie, A–Z", "item": f"{BASE_URL}/movies/"}]}
    return page("Every Christmas Movie, A–Z · North Pole Picks",
                f"All {total:,} Christmas movies from A to Z, each with its Picks Score and where to stream it in the US.",
                "/movies/", body, jsonld=crumbs)


def az_page(k: str, ms: list[dict], groups: dict[str, list[dict]]) -> str:
    label = AZ_LABEL(k)
    head = f"Christmas movies starting with {label}" if k != "other" else "Christmas movies starting with a number or symbol"
    top = ", ".join(m["title"] for m in ms[:3])
    body = f"""<main>
<section class="hero wrap t-clapper">
  <h1>{e(head)}</h1>
  <p>{len(ms):,} movies, A–Z, with their Picks Score and where they stream in the US.</p>
  {az_nav(groups, k)}
</section>
<section class="wrap"><ul class="azlist">{"".join(az_row(m) for m in ms)}</ul>
<p class="muted small"><a href="/movies/">All letters</a> · <a href="/#browse">Search and filter every movie →</a></p></section>
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Every Christmas movie, A–Z", "item": f"{BASE_URL}/movies/"},
        {"@type": "ListItem", "position": 3, "name": label, "item": f"{BASE_URL}/movies/{k}/"}]}
    title = f"Christmas Movies Starting With {label} · North Pole Picks" if k != "other" else "Christmas Movies, 0–9 & More · North Pole Picks"
    return page(title, clip(f"{head}: {len(ms):,} movies with Picks Scores and where to stream them, including {top}."),
                f"/movies/{k}/", body, jsonld=crumbs)
