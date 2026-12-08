"""Open-data research pass: Wikidata facts + Wikipedia pageviews for every shown movie.

Runs in GitHub Actions (.github/workflows/research.yml), never at build time. Writes two files:

  data/research/wikidata.json   where each movie is set and filmed, sequels/series/source material,
                                awards and box office, from Wikidata (CC0). Every value keeps the
                                Wikidata item it came from, so each fact has a source.
  data/research/pageviews.json  monthly English Wikipedia pageviews (human traffic only) from the
                                Wikimedia Pageviews API (CC0): our legal stand-in for "how much do
                                people look this movie up".

Google Trends has no public API that allows automated use, so it isn't used. Search Console only
covers clicks to our own site, so it comes in separately once it's connected.

Standard library only. Usage:  python tools/research_fetch.py [--limit N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from npp.http import Http  # noqa: E402

SPARQL = "https://query.wikidata.org/sparql"
PAGEVIEWS = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"
OUT = ROOT / "data" / "research"
BATCH = 80

PREFIX = "PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> "


def values(ids: list[str]) -> str:
    return " ".join(f'"{i}"' for i in ids if re.fullmatch(r"tt\d+", i or ""))


def q_core(ids: list[str]) -> str:
    return f"""SELECT ?imdb ?item ?article ?boAmt ?boUnit ?boArea ?costAmt ?costUnit WHERE {{
  VALUES ?imdb {{ {values(ids)} }}
  ?item wdt:P345 ?imdb .
  OPTIONAL {{ ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }}
  OPTIONAL {{ ?item p:P2142 ?bo . ?bo psv:P2142 [ wikibase:quantityAmount ?boAmt ; wikibase:quantityUnit ?boUnit ] .
             OPTIONAL {{ ?bo pq:P3005 ?boArea }} }}
  OPTIONAL {{ ?item p:P2130 ?cost . ?cost psv:P2130 [ wikibase:quantityAmount ?costAmt ; wikibase:quantityUnit ?costUnit ] . }}
}}"""


def q_places(ids: list[str]) -> str:
    return f"""SELECT ?imdb ?kind ?loc ?locLabel ?adminLabel ?countryLabel ?cc WHERE {{
  VALUES ?imdb {{ {values(ids)} }}
  ?item wdt:P345 ?imdb .
  {{ ?item wdt:P915 ?loc . BIND("filmed" AS ?kind) }} UNION {{ ?item wdt:P840 ?loc . BIND("set" AS ?kind) }}
  OPTIONAL {{ ?loc wdt:P131 ?admin . }}
  OPTIONAL {{ ?loc wdt:P17 ?country . OPTIONAL {{ ?country wdt:P297 ?cc . }} }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}"""


def q_links(ids: list[str]) -> str:
    return f"""SELECT ?imdb ?rel ?o ?oLabel ?oImdb ?oDate WHERE {{
  VALUES ?imdb {{ {values(ids)} }}
  ?item wdt:P345 ?imdb .
  {{ ?item wdt:P155 ?o . BIND("follows" AS ?rel) }}
  UNION {{ ?item wdt:P156 ?o . BIND("followed_by" AS ?rel) }}
  UNION {{ ?item wdt:P179 ?o . BIND("series" AS ?rel) }}
  UNION {{ ?item wdt:P144 ?o . BIND("based_on" AS ?rel) }}
  UNION {{ ?o wdt:P144 ?item . BIND("adapted_as" AS ?rel) }}
  UNION {{ ?item wdt:P4969 ?o . BIND("derivative" AS ?rel) }}
  UNION {{ ?o wdt:P5881 ?item . BIND("remade_as" AS ?rel) }}
  UNION {{ ?item wdt:P5881 ?o . BIND("remake_of" AS ?rel) }}
  OPTIONAL {{ ?o wdt:P345 ?oImdb . }}
  OPTIONAL {{ ?o wdt:P577 ?oDate . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}"""


def q_awards(ids: list[str]) -> str:
    return f"""SELECT ?imdb ?kind ?award ?awardLabel ?when WHERE {{
  VALUES ?imdb {{ {values(ids)} }}
  ?item wdt:P345 ?imdb .
  {{ ?item p:P166 ?st . ?st ps:P166 ?award . BIND("won" AS ?kind) }}
  UNION {{ ?item p:P1411 ?st . ?st ps:P1411 ?award . BIND("nominated" AS ?kind) }}
  OPTIONAL {{ ?st pq:P585 ?when . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}"""


def qid(uri: str | None) -> str | None:
    return uri.rsplit("/", 1)[-1] if uri else None


def v(b: dict, k: str) -> str | None:
    return b.get(k, {}).get("value")


def sparql(http: Http, query: str, log: dict) -> list[dict]:
    """Up to 3 tries with a pause (the public endpoint times out or 502s now and then)."""
    for attempt in range(3):
        try:
            res = http.get_json(SPARQL, {"query": PREFIX + query, "format": "json"},
                                {"Accept": "application/sparql-results+json"})
            return res.get("results", {}).get("bindings", [])
        except Exception as e:  # keep going; the run log says what failed
            if attempt == 2:
                log["errors"].append(f"sparql: {type(e).__name__}: {str(e)[:160]}")
                return []
            log["retries"] = log.get("retries", 0) + 1
            time.sleep(15 * (attempt + 1))
    return []


USD, WORLDWIDE = "Q4917", "Q13780930"


def fetch_wikidata(http: Http, movies: list[dict], log: dict) -> dict:
    by_imdb = {m["imdb_id"]: m for m in movies if m.get("imdb_id")}
    ids = sorted(by_imdb)
    out: dict[str, dict] = {}

    def rec(imdb: str) -> dict:
        m = by_imdb[imdb]
        return out.setdefault(str(m["tmdb_id"]), {"id": m["id"], "imdb_id": imdb, "set_in": [], "filmed_in": [],
                                                  "links": [], "awards": [], "box_office": None, "budget": None})

    for n in range(0, len(ids), BATCH):
        chunk = ids[n:n + BATCH]
        for b in sparql(http, q_core(chunk), log):
            r = rec(v(b, "imdb"))
            r["wikidata"] = qid(v(b, "item"))
            if v(b, "article"):
                r["enwiki"] = urllib.parse.unquote(v(b, "article").rsplit("/wiki/", 1)[-1])
            if v(b, "boAmt") and qid(v(b, "boUnit")) == USD:
                amt, area = round(float(v(b, "boAmt"))), qid(v(b, "boArea"))
                cur = r["box_office"]
                # Prefer a worldwide figure; otherwise keep the biggest figure we were given.
                if cur is None or (area == WORLDWIDE and cur.get("area") != WORLDWIDE) or \
                        (area == cur.get("area") and amt > cur["usd"]):
                    r["box_office"] = {"usd": amt, "area": area}
            if v(b, "costAmt") and qid(v(b, "costUnit")) == USD:
                r["budget"] = {"usd": round(float(v(b, "costAmt")))}
        for b in sparql(http, q_places(chunk), log):
            r = rec(v(b, "imdb"))
            key = "filmed_in" if v(b, "kind") == "filmed" else "set_in"
            place = {"qid": qid(v(b, "loc")), "name": v(b, "locLabel"), "within": v(b, "adminLabel"),
                     "country": v(b, "countryLabel"), "cc": v(b, "cc")}
            if place["name"] and not re.fullmatch(r"Q\d+", place["name"]) and \
                    not any(p["qid"] == place["qid"] for p in r[key]):
                r[key].append(place)
        for b in sparql(http, q_links(chunk), log):
            r = rec(v(b, "imdb"))
            link = {"rel": v(b, "rel"), "qid": qid(v(b, "o")), "title": v(b, "oLabel"),
                    "imdb_id": v(b, "oImdb"), "year": int(v(b, "oDate")[:4]) if v(b, "oDate") else None}
            if link["title"] and not re.fullmatch(r"Q\d+", link["title"]):
                old = next((x for x in r["links"] if x["rel"] == link["rel"] and x["qid"] == link["qid"]), None)
                if old is None:
                    r["links"].append(link)
                elif link["year"] and (old["year"] is None or link["year"] < old["year"]):
                    old["year"] = link["year"]
        for b in sparql(http, q_awards(chunk), log):
            r = rec(v(b, "imdb"))
            a = {"kind": v(b, "kind"), "qid": qid(v(b, "award")), "name": v(b, "awardLabel"),
                 "year": int(v(b, "when")[:4]) if v(b, "when") else None}
            if a["name"] and not re.fullmatch(r"Q\d+", a["name"]) and a not in r["awards"]:
                r["awards"].append(a)
        log["batches"] += 1
        print(f"wikidata {min(n + BATCH, len(ids))}/{len(ids)}", flush=True)
    return out


def fetch_pageviews(http: Http, wiki: dict, log: dict, today: date) -> dict:
    """Monthly human pageviews for each movie's English Wikipedia article, Jan 2025 to last month."""
    end = (today.replace(day=1) - timedelta(days=1)).strftime("%Y%m%d00")
    out: dict[str, dict] = {}
    titles = [(k, r["enwiki"]) for k, r in wiki.items() if r.get("enwiki")]
    for i, (k, title) in enumerate(titles, 1):
        url = f"{PAGEVIEWS}/{urllib.parse.quote(title.replace(' ', '_'), safe='')}/monthly/2025010100/{end}"
        try:
            items = http.get_json(url).get("items", [])
            out[k] = {"article": title, "monthly": {it["timestamp"][:6]: it["views"] for it in items}}
        except Exception as e:
            log["pageview_errors"] += 1
            if len(log["errors"]) < 40:
                log["errors"].append(f"pageviews {title}: {str(e)[:120]}")
        if i % 250 == 0:
            print(f"pageviews {i}/{len(titles)}", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N shown movies (testing)")
    args = ap.parse_args()
    movies = [m for m in json.loads((ROOT / "data" / "movies.json").read_text()) if m.get("featured", True)]
    if args.limit:
        movies = movies[:args.limit]
    started = time.time()
    log = {"batches": 0, "pageview_errors": 0, "errors": []}
    wd_http = Http(cache_dir=ROOT / ".cache" / "research", ttl_seconds=20 * 3600, min_interval=1.0)
    pv_http = Http(cache_dir=ROOT / ".cache" / "research", ttl_seconds=20 * 3600, min_interval=0.05)
    wiki = fetch_wikidata(wd_http, movies, log)
    views = fetch_pageviews(pv_http, wiki, log, date.today())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {"fetched_at": now, "movies_asked": len(movies)}
    (OUT / "wikidata.json").write_text(json.dumps(
        {"meta": {**meta, "source": "Wikidata (CC0), https://www.wikidata.org", "matched": len(wiki)},
         "movies": dict(sorted(wiki.items(), key=lambda kv: int(kv[0])))}, indent=1, ensure_ascii=False) + "\n")
    (OUT / "pageviews.json").write_text(json.dumps(
        {"meta": {**meta, "source": "Wikimedia Pageviews API (CC0), English Wikipedia, human traffic only",
                  "articles": len(views)},
         "movies": dict(sorted(views.items(), key=lambda kv: int(kv[0])))}, indent=1, ensure_ascii=False) + "\n")
    run = {"at": now, "step": "open-data", "movies": len(movies), "wikidata_matched": len(wiki),
           "with_article": sum(1 for r in wiki.values() if r.get("enwiki")), "pageviews": len(views),
           "set_in": sum(1 for r in wiki.values() if r["set_in"]),
           "filmed_in": sum(1 for r in wiki.values() if r["filmed_in"]),
           "links": sum(1 for r in wiki.values() if r["links"]),
           "box_office": sum(1 for r in wiki.values() if r["box_office"]),
           "sparql_batches": log["batches"], "pageview_errors": log["pageview_errors"],
           "errors": log["errors"][:40], "seconds": round(time.time() - started)}
    with (OUT / "runs.jsonl").open("a") as f:
        f.write(json.dumps(run) + "\n")
    print(json.dumps(run, indent=1))


if __name__ == "__main__":
    main()
