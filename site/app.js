// Browse page: service pills, vibe pills, search and sort on top of the server-rendered grid.
// Without JavaScript the full grid still shows; this only re-orders and hides cards.
// Filters live in the URL (/?svc=netflix&vibe=comedy) so a TikTok link can open a filtered view.
(() => {
  const $ = (s) => document.querySelector(s);
  const grid = $("#grid"), secretGrid = $("#grid-secretly"), count = $("#count");
  const q = $("#q"), sort = $("#sort");
  if (!grid) return;

  // "Secretly Christmas" movies (set at Christmas, not about it) live in their own grid below the main ranking
  const cards = new Map([...grid.children, ...(secretGrid?.children ?? [])].map((el) => [el.dataset.id, el]));
  // Only the top cards are server-rendered; the rest are drawn from /movies.json on first use.
  const svcLabels = JSON.parse(grid.dataset.svcLabels || "{}");
  const IMG = "https://image.tmdb.org/t/p";
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const runtime = (m) => !m ? "" : `${Math.floor(m / 60) ? Math.floor(m / 60) + "h" : ""}${m % 60 ? (m >= 60 ? " " : "") + (m % 60) + "m" : ""}`;
  function makeCard(r) {
    const a = document.createElement("a");
    a.className = "card"; a.href = `/movie/${r.id}/`;
    a.dataset.id = r.id; a.dataset.track = "open-movie"; a.dataset.movie = r.id;
    const art = r.p
      ? `<img class="poster" src="${IMG}/w342${esc(r.p)}" srcset="${IMG}/w185${esc(r.p)} 185w, ${IMG}/w342${esc(r.p)} 342w, ${IMG}/w500${esc(r.p)} 500w" sizes="(max-width:600px) 45vw, 200px" width="342" height="513" alt="${esc(r.t)} poster" loading="lazy" decoding="async">`
      : `<div class="poster ph" role="img" aria-label="${esc(r.t)}"><span>${esc(r.t)}</span></div>`;
    const tier = r.s >= 75 ? "hi" : r.s >= 60 ? "mid" : "lo";
    const badge = r.s == null ? "" : `<span class="score ${tier}" title="Picks Score">${r.s}</span>`;
    const meta = [r.y, runtime(r.rt), r.c].filter(Boolean).join(" · ");
    const sv = r.w.map((k) => svcLabels[k]).filter(Boolean);
    const on = sv.length ? `<span class="on">${esc(sv[0])}${sv.length > 1 ? " +" + (sv.length - 1) : ""}</span>` : "";
    a.innerHTML = `<div class="art">${art}${badge}</div><h3>${esc(r.t)}</h3><p class="meta">${esc(meta)}</p>${on}`;
    return a;
  }
  const cardFor = (r) => cards.get(r.id) ?? cards.set(r.id, makeCard(r)).get(r.id);
  const fold = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]/g, "");
  const params = new URLSearchParams(location.search);
  const known = (attr, v) => !!v && !!document.querySelector(`.pill[data-${attr}="${CSS.escape(v)}"]`);
  const legacy = location.hash.slice(1);   // old links used /#comedy
  const state = {
    q: "", sort: "picks",
    vibe: known("vibe", params.get("vibe")) ? params.get("vibe") : known("vibe", legacy) ? legacy : "",
    svc: known("svc", params.get("svc")) ? params.get("svc") : "",
  };
  const syncUrl = () => {
    const p = new URLSearchParams();
    if (state.svc) p.set("svc", state.svc);
    if (state.vibe) p.set("vibe", state.vibe);
    history.replaceState(null, "", (p.toString() ? `?${p}` : location.pathname) + (location.hash === "#browse" ? "#browse" : ""));
  };
  let rows = [];
  const PAGE = 120;              // cards drawn at a time; more load as you scroll
  let limit = PAGE;
  const more = document.createElement("div");
  more.className = "more"; more.setAttribute("aria-hidden", "true");
  grid.after(more);
  const track = (name, props) => window.nppTrack?.(name, props);
  let searchTimer;

  const sorters = {
    picks: (a, b) => (b.s ?? -1) - (a.s ?? -1) || b.pop - a.pop,
    popular: (a, b) => b.pop - a.pop,
    new: (a, b) => (b.y ?? 0) - (a.y ?? 0),
    old: (a, b) => (a.y ?? 9999) - (b.y ?? 9999),
    az: (a, b) => a.key.localeCompare(b.key),
  };

  function render() {
    const terms = fold(state.q).split(" ").filter(Boolean);
    const shown = rows
      .filter((r) => (!state.vibe || r.v.includes(state.vibe)) && (!state.svc || r.w.includes(state.svc))
        && terms.every((t) => r.search.includes(t)))
      .sort(sorters[state.sort]);
    const main = shown.filter((r) => !r.x), secret = shown.filter((r) => r.x);
    grid.replaceChildren(...main.slice(0, limit).map(cardFor));
    more.hidden = main.length <= limit;
    if (secretGrid) {
      secretGrid.replaceChildren(...secret.map(cardFor));
      secretGrid.parentElement.hidden = secret.length === 0;
    }
    count.textContent = main.length ? `${main.length} ${main.length === 1 ? "movie" : "movies"}`
      : secret.length ? "Only in Secretly Christmas below." : "No movies match. Try another filter.";
    document.querySelectorAll(".vibes .pill").forEach((p) => p.setAttribute("aria-pressed", String(p.dataset.vibe === state.vibe)));
    document.querySelectorAll(".svcs .pill").forEach((p) => p.setAttribute("aria-pressed", String(p.dataset.svc === state.svc)));
  }

  fetch("/movies.json").then((r) => r.json()).then((data) => {
    rows = data.map((r) => ({
      ...r, key: fold(r.t).replace(/^(the|a|an) /, ""), search: fold(`${r.t} ${r.y ?? ""}`),
    }));
    render();
    // Infinite scroll: when the sentinel under the grid comes near the screen, draw the next page
    new IntersectionObserver((entries) => {
      if (!entries.some((x) => x.isIntersecting)) return;
      const fill = () => {   // keep drawing while the sentinel is still near the screen (tall screens)
        if (more.hidden || more.getBoundingClientRect().top > innerHeight + 1200) return;
        limit += PAGE; render(); requestAnimationFrame(fill);
      };
      fill();
    }, { rootMargin: "1200px 0px" }).observe(more);
  });

  q.addEventListener("input", () => {
    state.q = q.value; limit = PAGE; render();
    clearTimeout(searchTimer);   // one event per finished search, not per keystroke
    searchTimer = setTimeout(() => state.q.trim() && track("search", { q: state.q.trim().toLowerCase().slice(0, 40) }), 1200);
  });
  sort.addEventListener("change", () => { state.sort = sort.value; limit = PAGE; render(); track("sort", { by: sort.value }); });
  document.querySelector(".vibes").addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill");
    if (!b) return;
    state.vibe = b.dataset.vibe; limit = PAGE;
    track("filter-vibe", { vibe: state.vibe || "all" });
    syncUrl(); render();
  });
  document.querySelector(".svcs").addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill");
    if (!b) return;
    state.svc = b.dataset.svc; limit = PAGE;
    track("filter-service", { service: state.svc || "any" });
    syncUrl(); render();
  });
})();
