// Search quality check for site/search.js (Dec 9, 2026 audit). Runs in CI after the build:
//   python3 -m npp build && node tools/search_check.mjs
// Part 1 uses a tiny made-up catalog to pin each rule down. Part 2 runs real searches people type against the
// built dist/movies.json and checks the movie they mean comes first (or that a filter word finds its movies).
// Prints every failure and exits 1 if there are any.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const S = require("../site/search.js");

let fails = 0;
const top = (rows, q) => {
  const res = S.search(rows, q);
  if (!res) return [];
  return res.rows.sort((a, b) => b.score - a.score || b.row.r.pop - a.row.r.pop).map((x) => x.row.r);
};
const expect = (ok, msg) => { if (!ok) { fails++; console.log("FAIL", msg); } };

// ---- Part 1: rules, on a made-up catalog
const mk = (t, extra = {}) => S.prepare({ t, y: 2000, v: [], w: [], pop: 1, ...extra });
const mini = [
  mk("Spirited", { pop: 9 }), mk("Ted's Christmas", { pop: 1 }), mk("A Very Harold & Kumar Christmas"),
  mk("Four Christmases"), mk("Falling for Christmas", { ca: "Lindsay Lohan, Chord Overstreet", v: ["netflix-original"] }),
  mk("Crown for Christmas", { v: ["hallmark"] }), mk("Home Alone II"), mk("Tokyo Godfathers", { a: "東京ゴッドファーザーズ" }),
  mk("Santa Claus Is Comin' to Town", { y: 1970 }), mk("Christmas in Connecticut"),
];
const t1 = (q) => top(mini, q).map((r) => r.t);
expect(!t1("ted").includes("Spirited"), "'ted' must not match the middle of Spirited");
expect(t1("ted")[0] === "Ted's Christmas", "'ted' finds Ted's Christmas");
expect(t1("harold and kumar")[0] === "A Very Harold & Kumar Christmas", "'and' matches '&'");
expect(t1("4 christmases")[0] === "Four Christmases", "digits match number words");
expect(t1("lindsay lohan")[0] === "Falling for Christmas", "cast is searchable");
expect(t1("hallmark")[0] === "Crown for Christmas", "'hallmark' finds Hallmark movies");
expect(t1("netflix")[0] === "Falling for Christmas", "'netflix' finds Netflix originals");
expect(t1("home alone 2")[0] === "Home Alone II", "2 matches II");
expect(t1("東京")[0] === "Tokyo Godfathers", "non-Latin original titles");
expect(t1("santa claus is coming to town")[0] === "Santa Claus Is Comin' to Town", "word prefixes: comin/coming");
expect(t1("chirstmas in conecticut")[0] === "Christmas in Connecticut", "typos fall back to near spellings");
expect(S.search(mini, "!!!") === null, "punctuation only is not a search");

// ---- Part 2: real searches against the built catalog
const data = JSON.parse(readFileSync(new URL("../dist/movies.json", import.meta.url)));
const rows = data.map(S.prepare);
const firstIs = {   // query → title that must come first ("~Grinch": any title containing Grinch)
  "elf": "Elf", "grinch": "The Grinch", "home alone": "Home Alone", "home alon": "Home Alone",
  "its a wonderful life": "It's a Wonderful Life", "it's a wonderful life": "It's a Wonderful Life",
  "christmas vacation": "National Lampoon's Christmas Vacation", "national lampoon": "National Lampoon's Christmas Vacation",
  "a christmas story": "A Christmas Story", "christmas story": "A Christmas Story", "the holiday": "The Holiday",
  "love actually": "Love Actually", "polar express": "The Polar Express", "klaus": "Klaus",
  "santa clause": "The Santa Clause", "four christmases": "Four Christmases", "4 christmases": "Four Christmases",
  "harold and kumar": "A Very Harold & Kumar Christmas", "white christmas": "White Christmas",
  "nightmare before christmas": "The Nightmare Before Christmas", "muppet christmas carol": "The Muppet Christmas Carol",
  "christmas prince": "A Christmas Prince", "knight before christmas": "The Knight Before Christmas",
  "chirstmas vacation": "National Lampoon's Christmas Vacation", "grinsh": "~Grinch", "polar expres": "The Polar Express",
  "miracle on 34th st": "Miracle on 34th Street", "charlie brown": "A Charlie Brown Christmas",
};
for (const [q, want] of Object.entries(firstIs)) {
  const got = top(rows, q)[0]?.t;
  expect(got === want || (want[0] === "~" && got?.includes(want.slice(1))), `"${q}" → first result "${got}", wanted "${want}"`);
}
const findsTagged = { hallmark: "hallmark", lifetime: "lifetime", hanukkah: "hanukkah", netflix: "netflix-original" };
for (const [q, tag] of Object.entries(findsTagged)) {
  const n = top(rows, q).filter((r) => r.v.includes(tag)).length, all = data.filter((r) => r.v.includes(tag)).length;
  expect(n === all, `"${q}" finds ${n} of the ${all} movies tagged ${tag}`);
}
expect(!top(rows, "ted").some((r) => r.t === "Spirited"), "'ted' must not find Spirited");

console.log(fails ? `${fails} search check(s) failed` : `search checks passed (${Object.keys(firstIs).length} real queries, ${rows.length} movies)`);
process.exit(fails ? 1 : 0);
