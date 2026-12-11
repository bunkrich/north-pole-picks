// The Matchmaker quiz (/match/). No AI: a fixed question bank and one scoring rule pick each next question.
// The engine below mirrors npp/quiz.py line for line (tools/quiz_sim.py tests that copy); change both together.
// The reasoning behind every rule is in docs/QUIZ.md.
(() => {
  const root = document.getElementById("mm");
  if (!root) return;
  const IMG = "https://image.tmdb.org/t/p";
  const SAVED = "npp:svc";
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const track = (name, props) => { try { window.nppTrack?.(name, props); } catch (e) {} };
  const hm = (m) => (m ? (m >= 60 ? `${Math.floor(m / 60)}h ${m % 60 ? (m % 60) + "m" : ""}`.trim() : `${m}m`) : "");
  // Same words as npp/layout.py: no score = "Not scored yet"; a score resting on a handful of votes = "Not enough ratings yet"
  const scoreText = (m, bold) => (m.s == null ? "Not scored yet" : m.lo ? "Not enough ratings yet" : `Picks Score ${bold ? `<b>${m.s}</b>` : m.s}`);

  let SPEC, ALL, LABEL;
  const S = { gos: [], who: null, svcs: null, rent: false, rentAsked: false, start: [], pool: [], hist: [], view: "who" };

  // -- engine ---------------------------------------------------------------------------------
  const options = (q, pool) => {
    let opts;
    if (q.dynamic === "fame") {
      const pops = pool.map((m) => m.pop).sort((a, b) => a - b), cut = pops[Math.floor(pops.length / 2)];
      opts = [["fav", "Crowd favorite", (m) => m.pop >= cut, "Crowd pleaser, got it."], ["gem", "Hidden gem", (m) => m.pop < cut, "Hidden gems, nice."]];
    } else if (q.dynamic === "era") {
      // a movie with no known year fits no era ("Something else") and doesn't move the cut-offs
      const ys = pool.filter((m) => m.y).map((m) => m.y).sort((a, b) => a - b);
      if (!ys.length) return [];
      const a = ys[Math.floor(ys.length / 3)], b = ys[Math.floor((2 * ys.length) / 3)];
      if (a === b) return [];
      opts = [[`<${a}`, `Before ${a}`, (m) => !!m.y && m.y < a, "Old school, love it."], [`${a}-${b}`, `${a} to ${b - 1}`, (m) => !!m.y && m.y >= a && m.y < b, "Got it."],
        [`${b}+`, `${b} and newer`, (m) => !!m.y && m.y >= b, "Recent ones, got it."]];
    } else {
      opts = q.opts.map(([k, label, toks, react]) => [k, label, (m) => toks.some((t) => m.ks.has(t)), react]);
    }
    let sized = opts.map((o, i) => [pool.filter(o[2]).length, i, o]).filter((x) => x[0] > 0);
    if (sized.length > SPEC.opt_cap) sized = [...sized].sort((x, y) => y[0] - x[0]).slice(0, SPEC.opt_cap).sort((x, y) => x[1] - y[1]);
    return sized.map((x) => x[2]);
  };

  // One vote per movie, split across the answers it fits; the pile after a tap keeps every movie that fits it.
  const gain = (q, pool, opts) => {
    const n = pool.length;
    if (n <= 1 || !opts.length) return 0;
    const votes = new Map(), size = new Map();
    for (const m of pool) {
      let fit = opts.filter((o) => o[2](m)).map((o) => o[0]);
      if (!fit.length) fit = ["*"];
      for (const k of fit) { votes.set(k, (votes.get(k) || 0) + 1 / fit.length); size.set(k, (size.get(k) || 0) + 1); }
    }
    if ([...size.values()].every((s) => s >= n)) return 0;
    let exp = 0;
    for (const [k, v] of votes) exp += (v / n) * Math.log2(size.get(k));
    return Math.max(0, Math.log2(n) - exp) * (1 - q.skip) * q.appeal;
  };

  const byScore = (a, b) => b.s - a.s || b.pop - a.pop || (a.id < b.id ? -1 : 1);
  const byPop = (a, b) => b.pop - a.pop || (a.id < b.id ? -1 : 1);
  const rank = (pool) => {
    const out = [], seen = new Set();
    for (const m of [...pool.filter((m) => m.s != null).sort(byScore), ...pool.filter((m) => m.s == null).sort(byPop)]) {
      if (m.f && seen.has(m.f)) continue;
      seen.add(m.f); out.push(m);
    }
    return out;
  };

  const answerOf = (id) => S.hist.find((h) => h.q.id === id)?.a;
  const nextQuestion = () => {
    if (S.pool.length <= SPEC.target || S.hist.length >= SPEC.max_q) return null;
    const asked = new Set(S.hist.map((h) => h.q.id)), cands = [];
    for (const q of SPEC.q) {
      if (asked.has(q.id)) continue;
      if (q.gate && !Object.entries(q.gate).some(([g, keys]) => keys.includes(answerOf(g)))) continue;
      let opts = options(q, S.pool);
      if (S.who === "date" && q.id === "mood") {
        opts = opts.filter((o) => q.date_opts.includes(o[0]));
        if (opts.length >= 2) return { q, opts };
      }
      const g = gain(q, S.pool, opts);
      if (g > SPEC.min_gain) cands.push({ g, q, opts });
    }
    if (!cands.length) return null;
    cands.sort((x, y) => y.g - x.g || (x.q.id < y.q.id ? -1 : 1));
    return { q: cands[0].q, opts: cands[0].opts };
  };
  const fits = (m, opts, a) => (a === "*" ? !opts.some((o) => o[2](m)) : opts.find((o) => o[0] === a)[2](m));
  // Rebuild the pool from the answers. Each question's options are recomputed from the pool it was asked on,
  // which gives the very same options on an unchanged path (Back), and fresh ones after a change of services.
  // An answer that no longer fits anything there is dropped from the history, so "Why these?" never lists an
  // answer the picks don't actually fit (until Dec 7 it was silently ignored but still listed).
  const replay = () => {
    const need = SPEC.who_needs[S.who], svc = S.svcs || new Set();
    S.start = ALL.filter((m) => (!need || m.ks.has(need)) && (m.w.some((w) => svc.has(w)) || (S.rent && m.r)));
    S.pool = S.start;
    const kept = [];
    for (const h of S.hist) {
      if (h.a == null) { kept.push(h); continue; }
      let opts = options(h.q, S.pool);
      if (S.who === "date" && h.q.id === "mood") opts = opts.filter((o) => h.q.date_opts.includes(o[0]));
      if (h.a !== "*" && !opts.some((o) => o[0] === h.a)) continue;
      const sub = S.pool.filter((m) => fits(m, opts, h.a));
      if (!sub.length) continue;
      kept.push({ ...h, opts });
      S.pool = sub;
    }
    S.hist = kept;
  };
  const closeCall = () => {
    const ids = new Set(S.pool.map((m) => m.id)), answered = S.hist.filter((h) => h.a != null);
    const series = new Set(rank(S.pool).slice(0, SPEC.target).map((m) => m.f).filter(Boolean));   // no sequel of a pick
    for (const m of rank(S.start.filter((m) => !ids.has(m.id) && (m.s || 0) >= SPEC.close_min && !(m.f && series.has(m.f))))) {
      const miss = answered.filter((h) => !fits(m, h.opts, h.a));
      if (miss.length === 1 && !miss[0].q.hard) return { m, miss: miss[0] };
    }
    return null;
  };

  // -- view helpers ---------------------------------------------------------------------------
  const poster = (m, w = 185, cls = "") => m.p
    ? `<img class="mm-post ${cls}" src="${IMG}/w${w}${esc(m.p)}" width="185" height="278" alt="" loading="lazy" decoding="async">`
    : `<span class="mm-post mm-ph ${cls}" aria-hidden="true">${esc(m.t)}</span>`;
  const svcList = () => [...(S.svcs || [])].map((k) => LABEL[k]).filter(Boolean);
  const where = (m) => {
    const mine = m.w.find((w) => S.svcs?.has(w));
    if (mine) return { text: mine === "free" ? "Free to stream" : `On ${LABEL[mine]}`, mine: "yes" };
    if (m.w.length) return { text: m.w[0] === "free" ? "Free to stream" : `On ${LABEL[m.w[0]]}`, mine: "no" };
    if (m.o) return { text: `On ${m.o}`, mine: "no" };   // Hallmark+, MGM+...: not one of the big services
    return { text: m.r ? "Rent or buy" : "Where to watch", mine: "no" };
  };
  const reason = (m) => {
    const bits = [];
    for (const id of SPEC.reason_order) {
      const h = S.hist.find((x) => x.q.id === id && x.a != null && x.a !== "*");
      if (h && fits(m, h.opts, h.a)) bits.push(h.opts.find((o) => o[0] === h.a)[1]);
    }
    bits.splice(3);   // the three answers that matter most, then the length
    if (m.rt) bits.push(hm(m.rt));
    return bits.join(" · ");
  };
  const toGo = () => {
    const n = S.pool.length, answered = S.hist.filter((h) => h.a != null).length;
    if (n <= SPEC.target) return 0;
    const per = answered ? Math.max(1, (Math.log2(S.start.length) - Math.log2(n)) / answered) : 1.5;
    // Never more than the questions left, and never more than the last estimate: a count that goes up feels broken.
    const prev = S.gos[S.hist.length - 1] ?? Infinity;
    const k = Math.max(1, Math.min(Math.round(Math.log2(n / SPEC.target) / per), SPEC.max_q - S.hist.length, prev));
    S.gos[S.hist.length] = k;
    return k;
  };

  let shown = 0;
  const roll = (el, to) => {
    const from = shown; shown = to;
    if (reduce || !el || from === to) { if (el) el.textContent = to.toLocaleString(); return; }
    const t0 = performance.now(), dur = 500;
    const step = (t) => { const k = Math.max(0, Math.min(1, (t - t0) / dur)), v = Math.round(from + (to - from) * (1 - (1 - k) ** 3)); el.textContent = v.toLocaleString(); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };

  const bar = (back = true) => `<div class="mm-bar">
    ${back ? `<button class="mm-back" type="button" data-act="back" aria-label="Back">‹ Back</button>` : "<span></span>"}
    <button class="mm-count" type="button" data-act="peek" data-track="match-peek" aria-haspopup="dialog"><b id="mm-n">${shown.toLocaleString()}</b> left · Peek</button>
  </div>
  ${S.svcs && S.view !== "svc" ? `<p class="mm-svcpill"><span>${esc(svcList().join(" + ") || "No services")}${S.rent ? " + rentals" : ""}</span> · <button type="button" data-act="svc">Change</button></p>` : ""}`;
  const wall = () => `<div class="mm-wall" aria-hidden="true">${rank(S.pool).slice(0, 7).map((m) => poster(m, 92)).join("")}</div>`;

  // -- screens --------------------------------------------------------------------------------
  const screens = {
    who: () => `<section class="mm-screen mm-intro">
      <p class="mm-kicker">The Matchmaker</p>
      <h1 class="mm-q">Let's find your Christmas movie.</h1>
      <p class="mm-lede">A few quick taps narrow every movie on the site down to about five. Each question depends on your last answer.</p>
      <h2 class="mm-ask">Who's watching?</h2>
      <div class="mm-opts">${SPEC.who.map(([k, l]) => `<button class="mm-opt" type="button" data-who="${k}" data-track="match-start">${esc(l)}</button>`).join("")}</div>
    </section>`,
    svc: () => {
      const sel = S.svcs || new Set();
      return `<section class="mm-screen">${S.who ? `<div class="mm-bar"><button class="mm-back" type="button" data-act="back-who">‹ Back</button><span></span></div>` : ""}
      <h2 class="mm-q">Where are you watching?</h2>
      <p class="mm-lede">Pick every service you have. We'll remember them on this device.</p>
      <div class="mm-chips">${SPEC.services.map(([k, l]) => `<button class="mm-chip" type="button" data-svc="${k}" aria-pressed="${sel.has(k)}">${esc(l)}</button>`).join("")}
        <button class="mm-chip" type="button" data-rent aria-pressed="${S.rent}">I'll rent or buy</button></div>
      <button class="mm-go" type="button" data-act="svc-done">Continue</button>
    </section>`;
    },
    rent: () => {
      const inStart = new Set(S.start.map((m) => m.id));
      const extra = ALL.filter((m) => (!SPEC.who_needs[S.who] || m.ks.has(SPEC.who_needs[S.who])) && m.r && !inStart.has(m.id)).length;
      const kidWord = S.who === "kids" ? "kids' movies" : S.who === "teens" ? "teen-friendly movies" : "movies";
      return `<section class="mm-screen">${bar()}
      <h2 class="mm-q">${S.start.length ? `Only ${S.start.length} ${kidWord} match on your services.` : `No ${kidWord} match on your services.`} Include rentals?</h2>
      <p class="mm-lede">Rentals open up ${extra.toLocaleString()} more. You can also change your services.</p>
      <div class="mm-opts"><button class="mm-opt" type="button" data-act="rent-yes">Yes, include rentals</button>
      <button class="mm-opt" type="button" data-act="rent-no">No, just my services</button></div>
    </section>`;
    },
    q: () => {
      const { q, opts } = S.cur, last = S.hist.at(-1), date = S.who === "date" && q.id === "mood";
      const react = last && last.a != null && last.a !== "*" ? last.opts.find((o) => o[0] === last.a)?.[3] : "";
      const rest = S.pool.some((m) => !opts.some((o) => o[2](m)));
      const k = toGo();
      return `<section class="mm-screen">${bar()}
      <p class="mm-progress">${k ? `about ${k} to go` : "almost there"}</p>
      ${wall()}
      <p class="mm-react" aria-live="polite">${esc(react || "")}</p>
      <h2 class="mm-q">${esc(date ? q.date_ask : q.ask)}</h2>
      <div class="mm-opts${opts.length > 5 ? " two" : ""}">${opts.map((o) => `<button class="mm-opt" type="button" data-a="${esc(o[0])}">${esc(o[1])}</button>`).join("")}
        ${rest ? `<button class="mm-opt mm-else" type="button" data-a="*">Something else</button>` : ""}</div>
      <button class="mm-skip" type="button" data-a="">${date ? esc(q.date_skip) : "Skip this one"}</button>
    </section>`;
    },
    done: () => {
      const picks = rank(S.pool).slice(0, SPEC.target), n = S.pool.length, cc = picks.length < SPEC.target ? closeCall() : null;
      const head = !n ? "Nothing fits all of that." : n <= SPEC.target ? `Your ${picks.length === 1 ? "match" : `${picks.length} matches`}` : `Top ${picks.length} of the ${n.toLocaleString()} that fit`;
      track("match-done", { left: String(n), questions: String(S.hist.length) });
      const answered = S.hist.filter((h) => h.a != null).map((h) => {
        const label = h.a === "*" ? "Something else" : h.opts.find((o) => o[0] === h.a)[1];
        return `<li><span>${esc(h.q.id === "mood" && S.who === "date" ? h.q.date_ask : h.q.ask)}</span> ${esc(label)}</li>`;
      }).join("");
      const ids = picks.map((m) => m.id).join(".");
      return `<section class="mm-screen mm-done">${bar()}
      <h2 class="mm-q">${head}</h2>
      ${n > SPEC.target ? `<p class="mm-lede">Your answers fit ${n.toLocaleString()} movies equally well, so these are the best scored.</p>`
        : n > picks.length ? `<p class="mm-lede">${n - picks.length === 1 ? "One more fits, but it's" : `${n - picks.length} more fit, but they're`} from the same series as a pick above, so we show just the best one.</p>` : ""}
      <ol class="mm-picks">${picks.map((m, i) => card(m, i)).join("")}</ol>
      ${cc ? `<p class="mm-close">One more if you're flexible on <b>${esc(cc.miss.a === "*" ? "Something else" : cc.miss.opts.find((o) => o[0] === cc.miss.a)[1])}</b>:
        <a href="/movie/${esc(cc.m.id)}/" data-track="match-close" data-movie="${esc(cc.m.id)}">${esc(cc.m.t)}${cc.m.y ? ` (${cc.m.y})` : ""}</a>${cc.m.lo ? "" : `, Picks Score ${cc.m.s}`}.</p>` : ""}
      <details class="mm-why"><summary>Why these?</summary><ul>
        <li><span>Who's watching?</span> ${esc(SPEC.who.find((w) => w[0] === S.who)?.[1] || "")}</li>
        <li><span>Where?</span> ${esc(svcList().join(", "))}${S.rent ? ", rentals" : ""}</li>${answered}</ul>
        <p>Every pick fits every answer. Ties go to the higher Picks Score, then the more popular movie, and only one movie per series.</p></details>
      <div class="mm-actions"><button class="mm-go" type="button" data-act="share" data-ids="${esc(ids)}" data-track="match-share">Share these picks</button>
      <button class="mm-ghost" type="button" data-act="restart">Start over</button></div>
    </section>`;
    },
    shared: () => {
      const want = (new URLSearchParams(location.search).get("p") || "").split(".").filter(Boolean).slice(0, 10);
      const byId = new Map(ALL.map((m) => [m.id, m]));
      const picks = want.map((id) => byId.get(id)).filter(Boolean), gone = want.length - picks.length;
      return `<section class="mm-screen mm-done">
      <p class="mm-kicker">The Matchmaker</p>
      <h1 class="mm-q">${picks.length ? "Christmas movie picks for you" : "These picks have left the list"}</h1>
      <p class="mm-lede">Someone shared their Matchmaker picks. Where to watch is as of today.${gone ? ` ${gone === 1 ? "One movie has" : `${gone} movies have`} left our list since.` : ""}</p>
      <ol class="mm-picks">${picks.map((m, i) => card(m, i, true)).join("")}</ol>
      <div class="mm-actions"><button class="mm-go" type="button" data-act="restart">Take the quiz yourself</button></div>
    </section>`;
    },
  };
  const card = (m, i, shared = false) => {
    const w = where(m);
    return `<li class="mm-card" style="--i:${i}">
      <a class="mm-cardpost" href="/movie/${esc(m.id)}/" tabindex="-1" aria-hidden="true">${poster(m, 342)}</a>
      <div class="mm-cardbody">
        <h3><a href="/movie/${esc(m.id)}/">${esc(m.t)}</a> <span class="mm-y">${m.y || ""}</span></h3>
        <p class="mm-score">${scoreText(m, true)}</p>
        ${shared ? "" : `<p class="mm-reason">${esc(reason(m))}</p>`}
        <a class="mm-watch" href="/movie/${esc(m.id)}/#watch" data-track="match-watch" data-movie="${esc(m.id)}" data-mine="${w.mine}">${esc(w.text)} ›</a>
      </div></li>`;
  };

  const peekHtml = () => {
    const list = rank(S.pool);
    return `<div class="mm-sheet-in"><div class="mm-grab" aria-hidden="true"></div>
      <h2>${S.pool.length.toLocaleString()} ${S.pool.length === 1 ? "movie" : "movies"} still in play</h2>
      <p class="mm-lede">Ranked the same way as your final picks.</p>
      <ol class="mm-peeklist">${list.slice(0, 30).map((m) => `<li>${poster(m, 92)}<span><b>${esc(m.t)}</b> ${m.y || ""}<br><small>${scoreText(m)}</small></span></li>`).join("")}</ol>
      ${list.length > 30 ? `<p class="mm-lede">and ${(list.length - 30).toLocaleString()} more</p>` : ""}
      <div class="mm-sheet-foot">${S.view === "q" ? `<button class="mm-go" type="button" data-act="finish">Show my matches</button>
      <button class="mm-ghost" type="button" data-act="unpeek">Keep answering</button>` : `<button class="mm-ghost" type="button" data-act="unpeek">Close</button>`}</div></div>`;
  };

  // -- flow -----------------------------------------------------------------------------------
  const paint = () => {
    root.innerHTML = screens[S.view]();
    roll(document.getElementById("mm-n"), S.pool.length);
    const h = root.querySelector(".mm-q");
    if (h && S.painted) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
    S.painted = true;
    window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
  };
  const go = (view) => {
    S.view = view;
    if (!reduce && document.startViewTransition) document.startViewTransition(paint); else paint();
  };
  const advance = () => {
    replay();
    const need = SPEC.who_needs[S.who], inStart = new Set(S.start.map((m) => m.id));
    if (!S.rentAsked && !S.rent && S.start.length < SPEC.few && ALL.some((m) => m.r && (!need || m.ks.has(need)) && !inStart.has(m.id))) { S.rentAsked = true; return go("rent"); }
    S.cur = nextQuestion();
    go(S.cur ? "q" : "done");
  };
  const saveSvcs = () => { try { localStorage.setItem(SAVED, [...S.svcs].join(",")); } catch (e) {} };

  root.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b || !root.contains(b)) return;
    const act = b.dataset.act;
    if (b.dataset.who) { S.who = b.dataset.who; S.hist = []; S.rentAsked = false; S.early = null; return S.svcs?.size ? advance() : go("svc"); }
    if (b.dataset.svc !== undefined || b.hasAttribute("data-rent")) {
      const on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", String(on));
      if (b.hasAttribute("data-rent")) S.rent = on;
      else { S.svcs = S.svcs || new Set(); on ? S.svcs.add(b.dataset.svc) : S.svcs.delete(b.dataset.svc); }
      return;
    }
    if (b.dataset.a !== undefined && S.cur && S.view === "q") {
      const a = b.dataset.a === "" ? null : b.dataset.a;
      S.hist.push({ q: S.cur.q, opts: S.cur.opts, a });
      return advance();
    }
    if (act === "svc-done") { S.svcs = S.svcs || new Set(); if (!S.svcs.size && !S.rent) S.svcs.add("free"); saveSvcs(); S.rentAsked = false; S.early = null; S.before = null; return advance(); }
    // "Change" mid-quiz: Back on the services screen returns to where you were, with your services as they were
    if (act === "svc") { S.before = { view: S.view, svcs: new Set(S.svcs || []), rent: S.rent }; return go("svc"); }
    if (act === "back-who") {
      const b = S.before; S.before = null;
      if (b && b.view !== "who") { S.svcs = b.svcs; S.rent = b.rent; return go(b.view); }
      return go("who");
    }
    if (act === "back") {
      if (S.view === "done" && S.early) { S.cur = S.early; S.early = null; return go("q"); }
      if ((S.view === "done" || S.view === "q") && S.hist.length) { S.hist.pop(); replay(); S.cur = nextQuestion(); return go(S.cur ? "q" : "done"); }
      return go("who");
    }
    if (act === "rent-yes") { S.rent = true; return advance(); }
    if (act === "rent-no") return advance();
    if (act === "peek") { sheet.innerHTML = peekHtml(); sheet.showModal(); return; }
    if (act === "restart") { history.replaceState(null, "", location.pathname); S.hist = []; S.who = null; S.early = null; S.rent = false; S.rentAsked = false; return go("who"); }
    if (act === "share") return share(b.dataset.ids);
  });

  const sheet = document.createElement("dialog");
  sheet.className = "mm-sheet";
  sheet.setAttribute("aria-label", "Movies still in play");
  document.body.append(sheet);
  sheet.addEventListener("click", (ev) => {
    if (ev.target === sheet) return sheet.close();
    const act = ev.target.closest("button")?.dataset.act;
    if (act === "unpeek") sheet.close();
    if (act === "finish") { sheet.close(); S.early = S.cur; go("done"); }
  });

  const share = async (ids) => {
    const url = `${location.origin}/match/?p=${ids}`;
    const btn = root.querySelector('[data-act="share"]');
    try {
      if (navigator.share && matchMedia("(pointer: coarse)").matches) { await navigator.share({ title: "My Christmas movie picks", url }); return; }
      await navigator.clipboard.writeText(url);
      if (btn) { btn.textContent = "Link copied"; setTimeout(() => (btn.textContent = "Share these picks"), 2000); }
    } catch (e) {
      if (btn && e?.name !== "AbortError") btn.outerHTML = `<input class="mm-link" readonly value="${esc(url)}" aria-label="Link to these picks">`;
    }
  };

  // -- boot -----------------------------------------------------------------------------------
  fetch(root.dataset.src).then((r) => r.json()).then((d) => {
    SPEC = d.spec;
    LABEL = Object.fromEntries(SPEC.services);
    ALL = d.m.map((m) => ({ ...m, f: m.f || "", p: m.p || null, ks: new Set(m.k.map((i) => SPEC.tok[i])) }));
    try {
      const saved = (localStorage.getItem(SAVED) || "").split(",").filter((k) => k && LABEL[k]);
      if (saved.length) S.svcs = new Set(saved);
    } catch (e) {}
    shown = ALL.length;
    S.pool = ALL;
    root.classList.add("ready");
    S.view = new URLSearchParams(location.search).get("p") ? "shared" : "who";
    paint();
  }).catch(() => { root.querySelector(".mm-loading")?.replaceChildren(document.createTextNode("The quiz didn't load. Try refreshing, or browse the lists below.")); });
})();
