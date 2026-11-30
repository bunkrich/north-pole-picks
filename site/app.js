// Browse page: search, vibe pills, service filter and sort on top of the server-rendered grid.
// Without JavaScript the full grid still shows; this only re-orders and hides cards.
(() => {
  const $ = (s) => document.querySelector(s);
  const grid = $("#grid"), count = $("#count"), q = $("#q"), svc = $("#svc"), sort = $("#sort");
  if (!grid) return;

  const cards = new Map([...grid.children].map((el) => [el.dataset.id, el]));
  const fold = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]/g, "");
  const state = { q: "", vibe: location.hash.slice(1), svc: "", sort: "picks" };
  let rows = [];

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
    const frag = document.createDocumentFragment();
    for (const r of shown) frag.append(cards.get(r.id));
    grid.replaceChildren(frag);
    count.textContent = shown.length ? `${shown.length} ${shown.length === 1 ? "movie" : "movies"}` : "No movies match. Try another filter.";
    document.querySelectorAll(".pill").forEach((p) => p.setAttribute("aria-pressed", String(p.dataset.vibe === state.vibe)));
  }

  fetch("/movies.json").then((r) => r.json()).then((data) => {
    rows = data.filter((r) => cards.has(r.id)).map((r) => ({
      ...r, key: fold(r.t).replace(/^(the|a|an) /, ""), search: fold(`${r.t} ${r.y ?? ""}`),
    }));
    render();
  });

  q.addEventListener("input", () => { state.q = q.value; render(); });
  svc.addEventListener("change", () => { state.svc = svc.value; render(); });
  sort.addEventListener("change", () => { state.sort = sort.value; render(); });
  document.querySelector(".pills").addEventListener("click", (ev) => {
    const b = ev.target.closest(".pill");
    if (!b) return;
    state.vibe = b.dataset.vibe;
    history.replaceState(null, "", state.vibe ? `#${state.vibe}` : location.pathname);
    render();
  });
})();
