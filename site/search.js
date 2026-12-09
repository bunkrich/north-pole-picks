// Search for the browse page (site/app.js uses it; tools/search_check.mjs tests it in Node).
// Dec 9, 2026 audit: the old search matched raw substrings of the title only, so "ted" found Spirited,
// "hallmark", "netflix" and "lindsay lohan" found nothing, and one typo ("chirstmas") emptied the page.
// Now each word of the query has to match the start of a word in the title, other titles or cast, or name a
// category or service ("hallmark", "netflix", "hanukkah"); results are ranked by how well the title matches;
// and when nothing matches, near spellings are tried.
(function (root) {
  // Accents fold away (Père → pere) but every script's letters stay, so 東京ゴッドファーザーズ finds Tokyo
  // Godfathers. "&" reads as "and"; other punctuation is dropped, so "it's" = "its" and "36.15" finds "3615".
  const fold = (s) => String(s ?? "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/&/g, " and ")
    .replace(/[^\p{L}\p{N}\s]/gu, "").replace(/\s+/g, " ").trim();
  // Small words a title may or may not spell out ("Harold & Kumar", "Christmas Carol" vs "A Christmas Carol")
  // and words every movie here has anyway ("christmas movies with dogs" = dogs). They still count toward the
  // exact-title bonus, so "a christmas story" puts A Christmas Story first.
  const OPTIONAL = new Set(["a", "an", "the", "and", "of", "with", "about", "for", "movie", "movies", "film", "films",
    "christmas", "xmas"]);
  const NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
  const ROMAN = { ii: "2", iii: "3", iv: "4", v: "5", vi: "6" };
  // Spellings that mean the same thing in titles
  const SAME = { xmas: ["christmas"], christmas: ["xmas"], st: ["saint", "street"], saint: ["st"], street: ["st"],
    mr: ["mister"], mister: ["mr"], mrs: ["missus"], santa: ["santas"], noel: ["noelle"] };
  // Words that name a filter. A query word that is one of these also matches movies with that category or service.
  // Keys must stay in step with npp/layout.py VIBE_ROWS and SERVICES.
  const TAGS = {
    hallmark: ["v:hallmark", "s:hallmarkplus"], lifetime: ["v:lifetime"], gaf: ["v:gaf"], netflix: ["v:netflix-original", "s:netflix"],
    disney: ["s:disney"], hulu: ["s:hulu"], prime: ["s:prime"], amazon: ["s:prime"], max: ["s:max"], hbo: ["s:max"],
    peacock: ["s:peacock"], paramount: ["s:paramount"], amc: ["s:amc"], free: ["s:free"],
    comedy: ["v:comedy"], comedies: ["v:comedy"], funny: ["v:comedy"], romance: ["v:romance"], romantic: ["v:romance"],
    romcom: ["v:romance"], animated: ["v:animated"], animation: ["v:animated"], cartoon: ["v:animated"], cartoons: ["v:animated"],
    musical: ["v:musical"], musicals: ["v:musical"], horror: ["v:horror"], scary: ["v:horror", "v:spooky"], thriller: ["v:thriller"],
    mystery: ["v:mystery"], action: ["v:action"], drama: ["v:drama"], documentary: ["v:documentary"], documentaries: ["v:documentary"],
    kids: ["v:kids"], kid: ["v:kids"], children: ["v:kids"], family: ["v:family"], cozy: ["v:cozy"], classic: ["v:classic"],
    classics: ["v:classic"], tearjerker: ["v:tearjerker"], sad: ["v:tearjerker"], hanukkah: ["v:hanukkah"], chanukah: ["v:hanukkah"],
    jewish: ["v:hanukkah"], lgbtq: ["v:lgbtq"], lgbt: ["v:lgbtq"], gay: ["v:lgbtq"], lesbian: ["v:lgbtq"], queer: ["v:lgbtq"],
    black: ["v:black-leads"], latino: ["v:latino-leads"], latina: ["v:latino-leads"], hispanic: ["v:latino-leads"],
    santa: ["v:santa"], royal: ["v:royal"], prince: ["v:royal"], princess: ["v:royal"], dog: ["v:dogs"], dogs: ["v:dogs"],
    puppy: ["v:dogs"], wedding: ["v:wedding"], faith: ["v:faith"], christian: ["v:faith"], nativity: ["v:faith"],
    western: ["v:western"], cowboy: ["v:western"], sequel: ["v:sequel"], concert: ["v:concert"], ghost: ["v:carol"],
  };
  const isYear = (t) => /^(19|20)\d\d$/.test(t);
  const latinish = (t) => /^[\p{Script=Latin}\p{N}]+$/u.test(t);

  // Every way a query word may be written in a title
  function variants(t) {
    const out = new Set([t, ...(SAME[t] || [])]);
    const n = NUMBERS.indexOf(t);
    if (n >= 0) out.add(String(n));
    if (/^\d+$/.test(t) && NUMBERS[+t]) out.add(NUMBERS[+t]);
    if (ROMAN[t]) out.add(ROMAN[t]);
    if (t.length > 4 && t.endsWith("ing")) out.add(t.slice(0, -1));   // "coming" finds "Comin'"
    for (const [r, d] of Object.entries(ROMAN)) if (d === t) out.add(r);
    return [...out];
  }

  // Precompute once per catalog row
  function prepare(r) {
    const title = fold(r.t), other = fold(r.a), cast = fold(r.ca);
    return { r, title, titleWords: title.split(" "), otherWords: other ? other.split(" ") : [],
      castWords: cast ? cast.split(" ") : [], blob: `${title} ${other}`, key: title.replace(/^(the|a|an) /, "") };
  }

  const startsAny = (words, v) => words.some((w) => w.startsWith(v));
  const hasTag = (row, tags) => tags.some((x) => x[0] === "v" ? row.r.v.includes(x.slice(2)) : (row.r.w || []).includes(x.slice(2))
    || (x === "s:hallmarkplus" && /hallmark/i.test(row.r.o || "")));

  // How a row matches one query word: "title" | "other" | "cast" | "tag" | "year" | null
  function matchWord(row, t, fuzzy) {
    if (isYear(t) && row.r.y === +t) return "year";
    const vs = variants(t);
    if (!latinish(t)) return row.blob.includes(t) ? "title" : null;   // CJK etc. have no spaces between words
    if (vs.some((v) => startsAny(row.titleWords, v))) return "title";
    if (vs.some((v) => startsAny(row.otherWords, v))) return "other";
    if (t.length >= 3 && vs.some((v) => startsAny(row.castWords, v))) return "cast";
    if (TAGS[t] && hasTag(row, TAGS[t])) return "tag";
    if (fuzzy && t.length >= 4) {
      const max = t.length >= 7 ? 2 : 1;
      if ([...row.titleWords, ...row.castWords].some((w) => close(t, w, max))) return "fuzzy";
    }
    return null;
  }

  // Damerau-Levenshtein distance between a typed word and a title word (or the start of it) is at most max
  function close(a, w, max) {
    if (w.length < 3 || a.length - w.length > max) return false;
    const cands = new Set([w, w.slice(0, a.length), w.slice(0, a.length + 1), w.slice(0, a.length - 1)]);
    return [...cands].some((b) => b.length >= 3 && dist(a, b) <= max);
  }
  function dist(a, b) {
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
    for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
    }
    return d[a.length][b.length];
  }

  // Higher = better match. Exact title, then title starting with the query, then every word in the title.
  const WEIGHT = { title: 3, year: 3, other: 2, cast: 2, tag: 1, fuzzy: 1 };
  function relevance(row, q, hits) {
    let s = hits.reduce((n, h) => n + WEIGHT[h], 0) * 10;
    if (row.title === q || row.key === q.replace(/^(the|a|an) /, "")) s += 1000;
    else if (` ${row.title} `.includes(` ${q}`)) s += 400;   // the whole query, in order, inside the title
    if (hits.every((h) => h === "title" || h === "year")) s += 200;
    return s;
  }

  // rows: prepared rows. Returns { rows: [{row, score}], fuzzy } — empty query returns null (no search).
  function search(rows, raw) {
    const q = fold(raw);
    if (!q) return null;
    const all = q.split(" ");
    const needed = all.filter((t) => !OPTIONAL.has(t));
    const terms = needed.length ? needed : all;   // "the holiday" needs "holiday"; "the" alone still searches
    const run = (fuzzy) => {
      const out = [];
      for (const row of rows) {
        const hits = [];
        let ok = true;
        for (const t of terms) {
          const h = matchWord(row, t, fuzzy);
          if (!h) { ok = false; break; }
          hits.push(h);
        }
        if (ok) out.push({ row, score: relevance(row, q, hits) });
      }
      return out;
    };
    let out = run(false), fuzzy = false;
    if (!out.length) { out = run(true); fuzzy = out.length > 0; }
    return { rows: out, fuzzy };
  }

  const api = { fold, prepare, search, TAGS };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.nppSearch = api;
})(typeof self !== "undefined" ? self : this);
