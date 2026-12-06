// Browse page: service pills, vibe pills, search and sort on top of the server-rendered grid.
// Without JavaScript the full grid still shows; this only re-orders and hides cards.
// Filters live in the URL (/?svc=netflix,hulu&vibe=comedy,romance) so a TikTok link can open a filtered view.
(() => {
  const $ = (s) => document.querySelector(s);
  const grid = $("#grid"), secretGrid = $("#grid-secretly"), count = $("#count");
  const q = $("#q"), sort = $("#sort");
  const reset = $("#reset");
  if (!grid) return;

  // "Secretly Christmas" movies (set at Christmas, not about it) live in their own grid below the main ranking
  const cards = new Map([...grid.children, ...(secretGrid?.children ?? [])].map((el) => [el.dataset.id, el]));
  // Only the top cards are server-rendered; the rest are drawn from /movies.json on first use.
  const svcLabels = JSON.parse(grid.dataset.svcLabels || "{}");
  const IMG = "https://image.tmdb.org/t/p";
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const runtime = (m) => !m ? "" : `${Math.floor(m / 60) ? Math.floor(m / 60) + "h" : ""}${m % 60 ? (m >= 60 ? " " : "") + (m % 60) + "m" : ""}`;
  // Same rule as npp/site.py placeholder(): sum of the id's code points picks one of six designs
  const placeholder = (r) => `<div class="poster ph ph-${[...String(r.id)].reduce((n, c) => n + c.codePointAt(0), 0) % 6}" role="img" aria-label="${esc(r.y ? `${r.t} (${r.y})` : r.t)}"><span class="ph-t">${esc(r.t)}</span>${r.y ? `<span class="ph-y">${esc(r.y)}</span>` : ""}<span class="ph-b">North Pole Picks</span></div>`;
  function makeCard(r) {
    const a = document.createElement("a");
    a.className = "card"; a.href = `/movie/${r.id}/`;
    a.dataset.id = r.id; a.dataset.track = "open-movie"; a.dataset.movie = r.id;
    const art = r.p
      ? `<img class="poster" src="${IMG}/w342${esc(r.p)}" srcset="${IMG}/w185${esc(r.p)} 185w, ${IMG}/w342${esc(r.p)} 342w, ${IMG}/w500${esc(r.p)} 500w" sizes="(max-width:600px) 45vw, 200px" width="342" height="513" alt="${esc(r.t)} poster" loading="lazy" decoding="async">`
      : placeholder(r);
    const tier = r.s >= 75 ? "hi" : r.s >= 60 ? "mid" : "lo";
    const badge = r.s == null ? "" : `<span class="score ${tier}" title="Picks Score">${r.s}</span>`;
    const meta = [r.y, runtime(r.rt), r.c].filter(Boolean).join(" · ");
    const sv = r.w.map((k) => svcLabels[k]).filter(Boolean);
    const on = sv.length ? `<span class="on">${esc(sv[0])}${sv.length > 1 ? " +" + (sv.length - 1) : ""}</span>`
      : r.b ? `<span class="on buy">Rent or buy</span>` : "";
    a.innerHTML = `<div class="art">${art}${badge}</div><h3>${esc(r.t)}</h3><p class="meta">${esc(meta)}</p>${on}`;
    return a;
  }
  const cardFor = (r) => cards.get(r.id) ?? cards.set(r.id, makeCard(r)).get(r.id);
  // Accents fold away (Père → pere) but every script's letters stay, so 東京ゴッドファーザーズ finds
  // Tokyo Godfathers instead of matching everything. Punctuation is dropped: "36.15" finds "3615".
  const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, "").replace(/\s+/g, " ");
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
    sort: [...sort.options].some((option) => option.value === params.get("sort")) ? params.get("sort") : "picks",
    vibe: pick("vibe", params.get("vibe") ?? legacy),
    svc: pick("svc", params.has("svc") ? params.get("svc") : saved),
  };
  q.value = state.q;
  sort.value = state.sort;
  const syncUrl = () => {
    const p = new URLSearchParams();
    if (state.q) p.set("q", state.q);
    if (state.sort !== "picks") p.set("sort", state.sort);
    if (state.svc.size) p.set("svc", [...state.svc].join(","));
    if (state.vibe.size) p.set("vibe", [...state.vibe].join(","));
    const qs = p.toString().replace(/%2C/g, ",");
    history.replaceState(null, "", (qs ? `?${qs}` : location.pathname) + (location.hash === "#browse" ? "#browse" : ""));
    try { localStorage.setItem(SAVED, [...state.svc].join(",")); } catch { /* private mode */ }
  };
  let rows = [];
  let loaded = false;
  const PAGE = 120;              // cards drawn at a time; the button loads the next page
  let limit = PAGE;
  const more = document.createElement("button");
  more.className = "btn more";
  more.type = "button";
  more.textContent = "Show more movies";
  more.hidden = true;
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
    const active = Boolean(state.q || state.svc.size || state.vibe.size || state.sort !== "picks");
    if (reset) reset.hidden = !active;
    // The New for 2026 strip sits between the filters and the results, so it steps aside once someone
    // filters. A service remembered from a past visit doesn't count, or regulars would never see it.
    const strip = document.querySelector(".newstrip");
    if (strip) strip.hidden = Boolean(state.q || state.vibe.size || state.sort !== "picks" || (svcTapped && state.svc.size));
    pressPills();
    if (!loaded) return; // Keep the server-rendered cards while loading, including after a failure.
    const terms = fold(state.q).split(" ").filter(Boolean);
    const blank = state.q.trim() && !terms.length;   // only punctuation typed: match nothing, not everything
    const shown = rows
      .filter((r) => vibeMatch(r.v)
        && (!state.svc.size || r.w.some((w) => state.svc.has(w)))
        && !blank && terms.every((t) => r.search.includes(t)))
      .sort(sorters[state.sort]);
    const main = shown.filter((r) => !r.x), secret = shown.filter((r) => r.x);
    grid.replaceChildren(...main.slice(0, limit).map(cardFor));
    more.hidden = main.length <= limit;
    if (secretGrid) {
      secretGrid.replaceChildren(...secret.map(cardFor));
      secretGrid.parentElement.hidden = secret.length === 0;
    }
    count.textContent = main.length ? `${main.length.toLocaleString("en-US")} ${main.length === 1 ? "movie" : "movies"}`
      : secret.length ? "Only in Secretly Christmas below." : "No movies match. Try another filter.";
  }

  fetch("/movies.json").then((r) => {
    if (!r.ok) throw new Error("Catalog request failed");
    return r.json();
  }).then((data) => {
    rows = data.map((r) => ({
      ...r, key: fold(r.t).replace(/^(the|a|an) /, ""), search: fold(`${r.t} ${r.y ?? ""} ${r.a ?? ""}`),
    }));
    loaded = true;
    render();
  }).catch(() => {
    count.textContent = "The full catalog could not load. Showing the initial picks. Reload to try search and filters again.";
    q.disabled = true;
    sort.disabled = true;
    document.querySelectorAll(".svcs .pill, .vibes .pill").forEach((pill) => { pill.disabled = true; });
    if (reset) reset.hidden = true;
  });
  more.addEventListener("click", () => {
    const previousCount = grid.children.length;
    limit += PAGE;
    render();
    grid.children[previousCount]?.focus();
  });
  reset?.addEventListener("click", () => {
    state.q = ""; state.sort = "picks";
    state.svc.clear(); state.vibe.clear();
    q.value = ""; sort.value = "picks"; limit = PAGE;
    syncUrl(); render(); q.focus();
  });

  q.addEventListener("input", () => {
    state.q = q.value; limit = PAGE; syncUrl(); render();
    clearTimeout(searchTimer);   // one event per finished search, not per keystroke
    searchTimer = setTimeout(() => state.q.trim() && track("search", { q: state.q.trim().toLowerCase().slice(0, 40) }), 1200);
  });
  sort.addEventListener("change", () => { state.sort = sort.value; limit = PAGE; syncUrl(); render(); track("sort", { by: sort.value }); });
  // Tap a pill to toggle it; the first pill in each row ("All" / "Anywhere", empty value) clears the row
  const toggle = (set, v) => { if (!v) set.clear(); else if (!set.delete(v)) set.add(v); };
  const onPills = (row, key, event, prop) => document.querySelector(row).addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill");
    if (!b) return;
    toggle(state[key], b.dataset[key]); limit = PAGE;
    if (key === "svc") svcTapped = true;
    track(event, { [prop]: state[key].size ? [...state[key]].sort().join(",") : (key === "svc" ? "any" : "all") });
    syncUrl(); render();
  });
  onPills(".vibes", "vibe", "filter-vibe", "vibe");
  onPills(".svcs", "svc", "filter-service", "service");
})();
