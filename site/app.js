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
    grid.replaceChildren(...main.map((r) => cards.get(r.id)));
    if (secretGrid) {
      secretGrid.replaceChildren(...secret.map((r) => cards.get(r.id)));
      secretGrid.parentElement.hidden = secret.length === 0;
    }
    count.textContent = main.length ? `${main.length} ${main.length === 1 ? "movie" : "movies"}`
      : secret.length ? "Only in Secretly Christmas below." : "No movies match. Try another filter.";
    document.querySelectorAll(".vibes .pill").forEach((p) => p.setAttribute("aria-pressed", String(p.dataset.vibe === state.vibe)));
    document.querySelectorAll(".svcs .pill").forEach((p) => p.setAttribute("aria-pressed", String(p.dataset.svc === state.svc)));
  }

  fetch("/movies.json").then((r) => r.json()).then((data) => {
    rows = data.filter((r) => cards.has(r.id)).map((r) => ({
      ...r, key: fold(r.t).replace(/^(the|a|an) /, ""), search: fold(`${r.t} ${r.y ?? ""}`),
    }));
    render();
  });

  q.addEventListener("input", () => {
    state.q = q.value; render();
    clearTimeout(searchTimer);   // one event per finished search, not per keystroke
    searchTimer = setTimeout(() => state.q.trim() && track("search", { q: state.q.trim().toLowerCase().slice(0, 40) }), 1200);
  });
  sort.addEventListener("change", () => { state.sort = sort.value; render(); track("sort", { by: sort.value }); });
  document.querySelector(".vibes").addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill");
    if (!b) return;
    state.vibe = b.dataset.vibe;
    track("filter-vibe", { vibe: state.vibe || "all" });
    syncUrl(); render();
  });
  document.querySelector(".svcs").addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill");
    if (!b) return;
    state.svc = b.dataset.svc;
    track("filter-service", { service: state.svc || "any" });
    syncUrl(); render();
  });
})();
