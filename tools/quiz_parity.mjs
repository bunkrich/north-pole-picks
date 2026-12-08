// Replays answer paths from tools/quiz_parity.py through site/match.js with a minimal stand-in for the page.
import fs from "node:fs";
const [, , dataPath, jsPath] = process.argv;
const data = JSON.parse(fs.readFileSync(dataPath, "utf8"));
const src = fs.readFileSync(jsPath, "utf8");
const cases = JSON.parse(fs.readFileSync(0, "utf8"));

const run = async (c) => {
  let handler, html = "", count = null;
  const store = { "npp:svc": c.svcs.join(",") };
  const btn = (ds, attrs = {}) => ({ dataset: ds, closest() { return this; }, hasAttribute: (k) => k in attrs, getAttribute: (k) => attrs[k], setAttribute() {} });
  const root = {
    dataset: { src: "x" }, classList: { add() {} }, contains: () => true,
    addEventListener: (t, f) => { if (t === "click") handler = f; },
    set innerHTML(v) { html = v; }, get innerHTML() { return html; },
    querySelector: () => null,
  };
  const g = {
    document: { getElementById: (id) => (id === "mm" ? root : id === "mm-n" ? { set textContent(v) { count = v; } } : null),
      createElement: () => ({ setAttribute() {}, addEventListener() {}, showModal() {}, close() {} }), body: { append() {} } },
    window: { scrollTo() {} }, matchMedia: () => ({ matches: true }), localStorage: { getItem: (k) => store[k] ?? null, setItem() {} },
    fetch: async () => ({ json: async () => data }), location: { search: "", pathname: "/match/", origin: "" },
    history: { replaceState() {} }, performance, requestAnimationFrame: (f) => f(0), navigator: {},
  };
  new Function(...Object.keys(g), src)(...Object.values(g));
  await new Promise((r) => setTimeout(r, 0));
  const click = (b) => handler({ target: b });
  const left = () => Number(String(count).replace(/,/g, ""));
  const errs = [];
  click(btn({ who: c.who }));
  if (html.includes('data-act="rent-no"')) click(btn({ act: "rent-no" }));
  for (const [i, s] of c.steps.entries()) {
    const offered = [...html.matchAll(/data-a="([^"]*)"/g)].map((m) => m[1].replace(/&lt;/g, "<")).filter((k) => k && k !== "*");
    if (JSON.stringify(offered) !== JSON.stringify(s.opts)) { errs.push(`step ${i} ${s.q}: options ${offered} vs ${s.opts}`); break; }
    click(btn({ a: s.a == null ? "" : s.a }));
    if (left() !== s.left) { errs.push(`step ${i} ${s.q}: ${left()} left vs ${s.left}`); break; }
  }
  if (!errs.length) {
    if (!html.includes("mm-done")) errs.push("no results screen after the last step");
    const picks = [...(html.split('class="mm-picks"')[1] || "").matchAll(/<h3><a href="\/movie\/([^/]+)\//g)].map((m) => m[1]);
    if (JSON.stringify(picks) !== JSON.stringify(c.picks)) errs.push(`picks ${picks} vs ${c.picks}`);
    const cc = (html.match(/data-track="match-close" data-movie="([^"]+)"/) || [])[1] || null;
    if (cc !== c.close) errs.push(`close call ${cc} vs ${c.close}`);
  }
  return errs;
};

let bad = 0, steps = 0;
for (const [i, c] of cases.entries()) {
  steps += c.steps.length;
  const errs = await run(c);
  if (errs.length) { bad++; if (bad <= 5) console.log(`case ${i} (${c.who}, ${c.svcs}):`, errs.join("; ")); }
}
console.log(`${cases.length - bad}/${cases.length} paths match (${steps} answers compared)`);
process.exit(bad ? 1 : 0);
