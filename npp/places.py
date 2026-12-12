"""The "set in" pages: /set-in/ and /set-in/<place>/ (from the researched filming/setting facts)."""
from __future__ import annotations

from . import research
from .layout import BASE_URL, TITLE_MAX, card, clip, e, item_list, page
from .list_pages import LIST_MAX


def place_page(slug: str, label: str, ms: list[dict], season: int, others: list[tuple[str, str, int]]) -> str:
    """'Christmas movies set in Chicago': every movie whose story takes place there, best first."""
    where = label
    h1 = f"Christmas movies set in {where}"
    title = f"Christmas Movies Set in {where} ({season})"
    lede = (f"{len(ms)} Christmas movies whose story takes place in {e(where)}, ranked by Picks Score, "
            "with where to stream each one in the US.")
    top = ", ".join(m["title"] for m in ms[:3])
    desc = clip(f"{len(ms)} Christmas movies set in {where}, best first. Top picks: {top}.")
    grid = "".join(card(m, "open-place", rank=i) for i, m in enumerate(ms[:LIST_MAX], 1))
    more = "".join(f'<a class="pill" href="/set-in/{s}/">{e(lab)} <span class="muted">{n}</span></a>'
                   for s, lab, n in others if s != slug)
    body = f"""<main>
<section class="hero wrap t-snowman">
  <h1>{e(h1)}</h1>
  <p>{lede}</p>
</section>
<section class="wrap"><h2 class="vh">The movies</h2><div class="grid">{grid}</div></section>
<section class="wrap lists"><h2>More places</h2><nav class="pills wrapline" aria-label="Movies by place">{more}</nav>
<p class="muted small"><a href="/set-in/">Every place →</a></p></section>
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Where they're set", "item": f"{BASE_URL}/set-in/"},
        {"@type": "ListItem", "position": 3, "name": h1, "item": f"{BASE_URL}/set-in/{slug}/"}]}
    full = f"{title} · North Pole Picks"
    return page(full if len(full) <= TITLE_MAX else title, desc, f"/set-in/{slug}/", body,
                jsonld=[item_list(ms, h1), crumbs])


def places_index_page(places: list[tuple[str, str, int]]) -> str:
    items = "".join(f'<li><a href="/set-in/{s}/">{e(lab.removeprefix("the "))}</a> <span class="muted">{n} movies</span></li>'
                    for s, lab, n in places)
    body = f"""<main>
<section class="hero wrap t-snowman">
  <h1>Christmas movies by where they're set</h1>
  <p>Find Christmas movies that take place in your city, state or country. Places with at least {research.PLACE_MIN} movies get a page.</p>
</section>
<section class="wrap"><ul class="azlist">{items}</ul></section>
</main>"""
    return page("Christmas Movies by Where They're Set · North Pole Picks",
                clip(f"Christmas movies set in {', '.join(lab for _, lab, _ in places[:5])} and more, ranked."),
                "/set-in/", body)
