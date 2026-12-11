// Browse page: service pills, vibe pills, search and sort on top of the server-rendered grid.
// Without JavaScript the full grid still shows; this only re-orders and hides cards.
// Filters live in the URL (/?svc=netflix,hulu&vibe=comedy,romance) so a TikTok link can open a filtered view.
(() => {
  const $ = (s) => document.querySelector(s);
  const grid = $("#grid"), secretGrid = $("#grid-secretly"), count = $("#count");
  const q = $("#q"), sort = $("#sort");
  const finder = $("#browse"), active = $("#active");
  const ftoggle = $("#ftoggle"), fpanel = $("#fpanel"), fscrim = $("#fscrim"), fshow = $("#fshow"), fcount = $("#fcount");
  // "Let it snow": the switch in the home hero. Off until tapped; the choice stays on this device (no cookie).
  // The flakes pause while the hero is off screen, and style.css hides the lot when the device asks for less motion.
  const snowBtn = $("#snow"), snow = $(".snow");
  if (snowBtn && snow) {
    let on = false;
    try { on = localStorage.getItem("npp:snow") === "on"; } catch { /* private mode */ }
    const draw = () => { snowBtn.setAttribute("aria-pressed", on); snow.hidden = !on; };
    draw();
    snowBtn.hidden = false;
    snowBtn.addEventListener("click", () => {
      on = !on; draw();
      try { localStorage.setItem("npp:snow", on ? "on" : "off"); } catch { /* private mode */ }
    });
    if ("IntersectionObserver" in window) new IntersectionObserver(([e]) => snow.classList.toggle("off", !e.isIntersecting)).observe(snow.parentElement);
  }
  if (!grid) return;
  // The first sort option is the page's own order: "Most popular" on the home page, "Ranked" on a list page
  const DEFAULT_SORT = sort.options[0].value;

  // "Secretly Christmas" movies (set at Christmas, not about it) live in their own grid below the main ranking
  const cards = new Map([...grid.children, ...(secretGrid?.children ?? [])].map((el) => [el.dataset.id, el]));
  // Only the top cards are server-rendered; the rest are drawn from /movies.json (about 200 KB gzipped).
  // It is fetched on first use, not on every visit: when you focus or tap the search and filters, when you
  // scroll near the end of the list, or straight away if the page opens with a filter (a link or a saved service).
  const svcLabels = JSON.parse(grid.dataset.svcLabels || "{}");
  const IMG = "https://image.tmdb.org/t/p";
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const runtime = (m) => !m ? "" : `${Math.floor(m / 60) ? Math.floor(m / 60) + "h" : ""}${m % 60 ? (m >= 60 ? " " : "") + (m % 60) + "m" : ""}`;
  // Same rule as npp/site.py placeholder(): sum of the id's code points picks one of six designs
  const placeholder = (r) => `<div class="poster ph ph-${[...String(r.id)].reduce((n, c) => n + c.codePointAt(0), 0) % 6}" role="img" aria-label="${esc(r.y ? `${r.t} (${r.y})` : r.t)}"><span class="ph-t">${esc(r.t)}</span>${r.y ? `<span class="ph-y">${esc(r.y)}</span>` : ""}<span class="ph-b">North Pole Picks</span></div>`;
  function makeCard(r) {
    const a = document.createElement("a");
    a.className = "card"; a.href = `/movie/${r.id}/`;
    // On a list page a card keeps its place on the list ("9."), like npp/layout.py card(rank=...)
    a.dataset.id = r.id; a.dataset.track = r.rank == null ? "open-movie" : "open-list"; a.dataset.movie = r.id;
    const art = r.p
      ? `<img class="poster" src="${IMG}/w342${esc(r.p)}" srcset="${IMG}/w185${esc(r.p)} 185w, ${IMG}/w342${esc(r.p)} 342w, ${IMG}/w500${esc(r.p)} 500w" sizes="(max-width:600px) 45vw, 200px" width="342" height="513" alt="${esc(r.t)} poster" loading="lazy" decoding="async">`
      : placeholder(r);
    // Same rules as npp/site.py card(): "New" = premiered this season; no Picks Score = "Not scored yet"
    const badge = r.nw ? `<span class="score new" title="New this season">New</span>`
      : r.tp ? `<span class="score pick" title="Top pick: one of the best-scored Christmas movies" aria-label="Top pick">🎄</span>` : "";
    const stars = r.g ? `<p class="stars">${esc(r.g)}</p>` : r.s == null ? `<p class="stars unscored">Not scored yet</p>` : "";
    const meta = [r.y, runtime(r.rt), r.c].filter(Boolean).join(" · ");
    const sv = r.w.map((k) => svcLabels[k]).filter(Boolean);
    const on = sv.length ? `<span class="on">${esc(sv[0])}${sv.length > 1 ? " +" + (sv.length - 1) : ""}</span>`
      : r.tv ? `<span class="on soon-tv">${esc(r.tv)}</span>` : r.o ? `<span class="on">${esc(r.o)}</span>` : r.b ? `<span class="on buy">Rent or buy</span>` : "";
    a.innerHTML = `<div class="art">${art}${badge}</div><h3>${r.rank == null ? "" : `<span class=rank>${r.rank + 1}.</span> `}${esc(r.t)}</h3><p class="meta">${esc(meta)}</p>${stars}${on}`;
    return a;
  }
  const cardFor = (r) => cards.get(r.id) ?? cards.set(r.id, makeCard(r)).get(r.id);
  // Accents fold away (Père → pere) but every script's letters stay, so 東京ゴッドファーザーズ finds
  // Tokyo Godfathers instead of matching everything. Punctuation is dropped: "36.15" finds "3615".
  const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, "").replace(/\s+/g, " ").trim();
  const params = new URLSearchParams(location.search);
  // Pills are multi-select: tap to add or remove; "All" / "Anywhere" clears that row.
  // Services match ANY picked (the ones you pay for). Vibes narrow: a movie needs EVERY picked
  // vibe (Comedy + Romance = rom-coms), except "where it's from" tags, where one is enough
  // (Hallmark + Lifetime = either channel, since no movie is both).
  const known = (attr, v) => !!v && !!document.querySelector(`.pill[data-${attr}="${CSS.escape(v)}"]`);
  const pick = (attr, raw) => new Set((raw || "").split(",").filter((v) => known(attr, v)));
  const legacy = location.hash.slice(1);   // old links used /#comedy
  const SAVED = "npp:svc";                 // remember "where are you watching" per browser
  const saved = (() => { try { return localStorage.getItem(SAVED) || ""; } catch { return ""; } })();
  const state = {
    q: params.get("q") || "",
    sort: [...sort.options].some((option) => option.value === params.get("sort")) ? params.get("sort") : DEFAULT_SORT,
    vibe: pick("vibe", params.get("vibe") ?? legacy),
    svc: pick("svc", params.has("svc") ? params.get("svc") : saved),
  };
  q.value = state.q;
  sort.value = state.sort;
  const syncUrl = () => {
    const p = new URLSearchParams();
    if (state.q) p.set("q", state.q);
    if (state.sort !== DEFAULT_SORT) p.set("sort", state.sort);
    if (state.svc.size) p.set("svc", [...state.svc].join(","));
    if (state.vibe.size) p.set("vibe", [...state.vibe].join(","));
    const qs = p.toString().replace(/%2C/g, ",");
    history.replaceState(null, "", (qs ? `?${qs}` : location.pathname) + (location.hash === "#browse" ? "#browse" : ""));
  };
  // Remember services only when you pick them yourself: opening a friend's ?svc=disney link, typing a search
  // or tapping "Clear all" must not overwrite the services you saved (here and in the Matchmaker).
  const saveSvc = () => { try { localStorage.setItem(SAVED, [...state.svc].join(",")); } catch { /* private mode */ } };
  const jump = document.querySelector(".jump");
  const HOLIDAY_PAGES = [[/thanksgiving|friendsgiving/i, "/thanksgiving/", "🦃 See all our Thanksgiving movies"],
    [/hanukk?ah|chanukk?ah|menorah/i, "/hanukkah/", "🕎 See all our Hanukkah movies"]];
  const hint = document.createElement("p");
  hint.className = "hint"; hint.hidden = true;
  count.after(hint);
  let rows = [];
  let prepared = [];             // rows indexed for site/search.js
  let loaded = false;
  let loading = null;            // the movies.json request, once started
  let failed = false;
  const results = grid.closest(".results");
  const total = Number(grid.dataset.total || 0);   // movies in the main list (only the top ones are in the HTML)
  const PAGE = 120;              // cards drawn at a time; the button loads the next page
  let limit = PAGE;
  const more = document.createElement("button");
  more.className = "btn more";
  more.type = "button";
  more.textContent = "Show more movies";
  more.hidden = total <= grid.children.length;   // offer the rest before movies.json has arrived
  grid.after(more);
  const track = (name, props) => window.nppTrack?.(name, props);
  let searchTimer;
  let svcTapped = params.has("svc");   // picked a service on this visit (or followed a filtered link)

  const ORIGINS = new Set(["hallmark", "lifetime", "netflix-original", "gaf", "theatrical"]);   // where it premiered: pick several, see any
  const vibeMatch = (v) => {
    if (!state.vibe.size) return true;
    const picked = [...state.vibe], origins = picked.filter((x) => ORIGINS.has(x));
    return picked.every((x) => ORIGINS.has(x) || v.includes(x)) && (!origins.length || origins.some((x) => v.includes(x)));
  };

  const sorters = {
    rank: (a, b) => a.rank - b.rank,   // a list page's order.json
    picks: (a, b) => (b.s ?? -1) - (a.s ?? -1) || b.pop - a.pop,
    popular: (a, b) => b.pop - a.pop,
    new: (a, b) => (b.y ?? 0) - (a.y ?? 0),
    old: (a, b) => (a.y ?? 9999) - (b.y ?? 9999),
    az: (a, b) => a.key.localeCompare(b.key),
  };

  const press = (row, key, set) => document.querySelectorAll(`${row} .pill`).forEach((p) =>
    p.setAttribute("aria-pressed", String(p.dataset[key] ? set.has(p.dataset[key]) : set.size === 0)));
  const pressPills = () => { press(".vibes", "vibe", state.vibe); press(".svcs", "svc", state.svc); };
  pressPills();   // show restored / linked picks right away, before movies.json arrives

  function render() {
    // The New for 2026 strip sits between the filters and the results, so it steps aside once someone
    // filters. A service remembered from a past visit doesn't count, or regulars would never see it.
    const strip = document.querySelector(".newstrip");
    if (strip) strip.hidden = Boolean(state.q || state.vibe.size || state.sort !== DEFAULT_SORT || (svcTapped && state.svc.size));
    pressPills();
    drawActive();
    if (!loaded) {   // Keep the server-rendered cards while loading, including after a failure.
      if (loading && !failed) { count.textContent = "Loading all the movies…"; results?.setAttribute("aria-busy", "true"); }
      return;
    }
    results?.removeAttribute("aria-busy");
    // site/search.js: word-start matching on titles, other titles and cast, category words ("hallmark"),
    // near spellings when nothing matches. With a search and the default sort, best title match comes first.
    const typed = state.q.trim();
    const found = typed ? window.nppSearch.search(prepared, typed) : null;
    const hit = found && new Map(found.rows.map(({ row, score }) => [row.r, score]));
    const byMatch = (a, b) => hit.get(b) - hit.get(a) || b.pop - a.pop;
    const shown = (typed && !found ? [] : found ? [...hit.keys()] : rows)   // only punctuation typed: match nothing
      .filter((r) => vibeMatch(r.v) && (!state.svc.size || r.w.some((w) => state.svc.has(w))))
      .sort(found && state.sort === DEFAULT_SORT ? byMatch : sorters[state.sort]);
    const main = shown.filter((r) => !r.x), secret = shown.filter((r) => r.x);
    grid.replaceChildren(...main.slice(0, limit).map(cardFor));
    more.hidden = main.length <= limit;
    if (secretGrid) {
      secretGrid.replaceChildren(...secret.map(cardFor));
      secretGrid.parentElement.hidden = secret.length === 0;
    }
    const near = found?.fuzzy && main.length ? `Close matches for “${typed}”: ` : "";
    // Thanksgiving and Hanukkah have their own pages: say so when someone searches for them elsewhere
    const other = HOLIDAY_PAGES.find(([re, href]) => re.test(typed) && location.pathname !== href);
    if (hint) {
      hint.hidden = !other;
      if (other) hint.innerHTML = `<a href="${other[1]}" data-track="holiday-hint">${other[2]} →</a>`;
    }
    count.textContent = main.length ? `${near}${main.length.toLocaleString("en-US")} ${main.length === 1 ? "movie" : "movies"}`
      : secret.length ? "Only in Secretly Christmas below." : "No movies match. Try another filter.";
    if (fshow) fshow.textContent = main.length ? `Show ${main.length.toLocaleString("en-US")} ${main.length === 1 ? "movie" : "movies"}`
      : secret.length ? `Show ${secret.length} in Secretly Christmas` : "No matches yet";
    if (jump) { jump.hidden = !secret.length; jump.textContent = `🎁 Secretly Christmas (${secret.length}) ↓`; }
  }

  // Chips for every filter in use (tap × to drop one), plus a count on each dropdown and on the phone's Filters button
  const labelOf = (attr, v) => document.querySelector(`.pill[data-${attr}="${CSS.escape(v)}"]`)?.textContent ?? v;
  function drawActive() {
    const picks = [...[...state.svc].map((v) => ["svc", v]), ...[...state.vibe].map((v) => ["vibe", v])];
    if (active) {
      active.replaceChildren();
      for (const [attr, v] of picks) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "chipx"; b.dataset.drop = `${attr}:${v}`;
        b.setAttribute("aria-label", `Remove ${labelOf(attr, v)}`);
        b.innerHTML = `${esc(labelOf(attr, v))}<span aria-hidden="true">×</span>`;
        active.append(b);
      }
      if (picks.length || state.q || state.sort !== DEFAULT_SORT) {
        const clear = document.createElement("button");
        clear.type = "button"; clear.className = "linkbtn"; clear.dataset.clear = ""; clear.textContent = "Clear all";
        active.append(clear);
      }
      active.hidden = !active.children.length;
    }
    document.querySelectorAll(".dd").forEach((dd) => {
      const n = new Set([...dd.querySelectorAll('.pill[aria-pressed="true"]')].map((p) => p.dataset.svc || p.dataset.vibe).filter(Boolean)).size;
      dd.classList.toggle("on", n > 0);
      dd.querySelector("summary .n").textContent = n || "";
    });
    if (fcount) { fcount.textContent = picks.length; fcount.hidden = !picks.length; }
  }

  // The home page reads /movies.json; a holiday page (/thanksgiving/) reads its own catalog (data-src).
  // A list page (/best/hallmark/) reads /movies.json too, plus its order.json (data-order): which movies are
  // on the list, best first. Its rows are only those, in that order.
  const getJson = (url) => fetch(url).then((r) => {
    if (!r.ok) throw new Error("Catalog request failed");
    return r.json();
  });
  const load = () => loading ??= Promise.all([getJson(grid.dataset.src || "/movies.json"),
    grid.dataset.order ? getJson(grid.dataset.order) : null]).then(([data, order]) => {
    if (order) {
      const byId = new Map(data.map((r) => [r.id, r]));
      data = order.map((id, rank) => byId.has(id) && { ...byId.get(id), rank }).filter(Boolean);
    }
    rows = data.map((r) => ({ ...r, key: fold(r.t).replace(/^(the|a|an) /, "") }));
    prepared = rows.map(window.nppSearch.prepare);
    loaded = true;
    render();
  }).catch(() => {
    failed = true;
    results?.removeAttribute("aria-busy");
    // the grid can't be filtered now, so don't show a remembered service as if it were applied
    state.svc.clear(); pressPills(); drawActive();
    count.textContent = "The full catalog could not load. Showing the initial picks. Reload to try search and filters again.";
    q.disabled = true;
    sort.disabled = true;
    more.hidden = true;
    document.querySelectorAll(".svcs .pill, .vibes .pill").forEach((pill) => { pill.disabled = true; });
  });
  // A page that opens filtered (a shared ?vibe= link, a saved service) needs the full list right away.
  if (state.q || state.vibe.size || state.svc.size || state.sort !== DEFAULT_SORT) load();
  // Otherwise start loading as soon as someone reaches for the search or filters (focus or tap, the phone's
  // Filters button included), so it has usually arrived by the time they pick something...
  finder.addEventListener("focusin", load, { once: true });
  finder.addEventListener("pointerdown", load, { once: true });
  // ...or when they scroll to within a couple of screens of the end of the server-rendered cards.
  if ("IntersectionObserver" in window && !more.hidden) {
    const near = new IntersectionObserver((seen) => {
      if (seen.some((x) => x.isIntersecting)) { near.disconnect(); load(); }
    }, { rootMargin: "0px 0px 1500px 0px" });
    near.observe(more);
  }
  more.addEventListener("click", () => {
    const previousCount = grid.children.length;
    limit += PAGE;
    const show = () => { render(); grid.children[previousCount]?.focus(); };
    if (loaded) { show(); return; }
    more.disabled = true; more.textContent = "Loading more movies…";
    load().then(() => { more.disabled = false; more.textContent = "Show more movies"; if (loaded) show(); });
  });
  const clearAll = () => {
    state.q = ""; state.sort = DEFAULT_SORT;
    state.svc.clear(); state.vibe.clear();
    q.value = ""; sort.value = DEFAULT_SORT; limit = PAGE;
    syncUrl(); render();
  };

  q.addEventListener("input", () => {
    state.q = q.value; limit = PAGE; syncUrl(); render();
    clearTimeout(searchTimer);   // one event per finished search, not per keystroke
    searchTimer = setTimeout(() => state.q.trim() && track("search", { q: state.q.trim().toLowerCase().slice(0, 40) }), 1200);
  });
  sort.addEventListener("change", () => { state.sort = sort.value; limit = PAGE; syncUrl(); render(); track("sort", { by: sort.value }); });
  // Tap a pill to toggle it ("Anywhere", with an empty value, clears services). The same filter can show
  // twice (a quick pick and inside a dropdown); both copies stay in step through pressPills().
  const toggle = (set, v) => { if (!v) set.clear(); else if (!set.delete(v)) set.add(v); };
  finder.addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill, [data-clear], .chipx");
    if (!b || !finder.contains(b)) return;
    if (b.matches("[data-clear]")) { clearAll(); track("filter-clear", {}); return; }
    let key, v;
    if (b.matches(".chipx")) [key, v] = b.dataset.drop.split(/:(.*)/s);
    else { key = "svc" in b.dataset ? "svc" : "vibe"; v = b.dataset[key]; }
    if (b.matches(".chipx")) state[key].delete(v); else toggle(state[key], v);
    limit = PAGE;
    if (key === "svc") { svcTapped = true; saveSvc(); }
    const prop = key === "svc" ? "service" : "vibe";
    track(key === "svc" ? "filter-service" : "filter-vibe", { [prop]: state[key].size ? [...state[key]].sort().join(",") : (key === "svc" ? "any" : "all") });
    syncUrl(); render();
    if (b.matches(".chipx")) (active.querySelector(".chipx, .linkbtn") ?? q).focus();
  });

  // iPad and up: Streaming / Type / Mood / Story are dropdowns; one open at a time, closed by Esc or a tap outside.
  // Phones: the Filters button opens them all as a bottom sheet.
  const phone = matchMedia("(max-width: 700px)");
  const dds = [...document.querySelectorAll(".dd")];
  dds.forEach((dd) => dd.addEventListener("toggle", () => {
    if (dd.open && !phone.matches) dds.forEach((o) => { if (o !== dd) o.open = false; });
  }));
  document.addEventListener("click", (ev) => {
    if (phone.matches || ev.target.closest(".dd")) return;
    dds.forEach((dd) => { dd.open = false; });
  });
  let lastFocus = null;
  const setSheet = (open) => {
    document.documentElement.classList.toggle("sheet-open", open);
    ftoggle?.setAttribute("aria-expanded", String(open));
    if (fscrim) fscrim.hidden = !open;
    if (fpanel) {
      if (open) { fpanel.setAttribute("role", "dialog"); fpanel.setAttribute("aria-modal", "true"); }
      else { fpanel.removeAttribute("role"); fpanel.removeAttribute("aria-modal"); }
    }
    if (open) {
      lastFocus = document.activeElement;
      if (!dds.some((dd) => dd.open)) { const first = dds.find((dd) => dd.classList.contains("on")) ?? dds[0]; if (first) first.open = true; }
      $("#fclose")?.focus();
      track("filters-open", {});
    } else if (lastFocus) { lastFocus.focus(); lastFocus = null; }
  };
  ftoggle?.addEventListener("click", () => setSheet(true));
  [$("#fclose"), fscrim, fshow].forEach((el) => el?.addEventListener("click", () => setSheet(false)));
  phone.addEventListener("change", () => { setSheet(false); dds.forEach((dd) => { dd.open = false; }); });
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape") return;
    if (document.documentElement.classList.contains("sheet-open")) { setSheet(false); return; }
    const open = dds.find((dd) => dd.open);
    if (open) { open.open = false; open.querySelector("summary").focus(); }
  });
  // Keep Tab inside the sheet while it's open
  fpanel?.addEventListener("keydown", (ev) => {
    if (ev.key !== "Tab" || !document.documentElement.classList.contains("sheet-open")) return;
    const f = [...fpanel.querySelectorAll("button, summary, [href]")].filter((el) => el.offsetParent !== null);
    if (!f.length) return;
    if (ev.shiftKey && document.activeElement === f[0]) { ev.preventDefault(); f.at(-1).focus(); }
    else if (!ev.shiftKey && document.activeElement === f.at(-1)) { ev.preventDefault(); f[0].focus(); }
  });
})();
