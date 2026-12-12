// On every page: the phone menu, and replaying the knit's motion.

// Phone menu: under 860px the five links stay folded behind one round Menu button until you open it
// (Brent, Dec 12, 2026). Without JavaScript the full menu bar simply stays open at the bottom of the screen.
(() => {
  const nav = document.getElementById("menu");
  if (!nav) return;
  const svg = d => `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="${d}"/></svg>`;
  const MENU = svg("M4 7h16M4 12h16M4 17h10"), CLOSE = svg("M6 6l12 12M18 6 6 18");
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "menubtn";
  btn.setAttribute("aria-controls", "menu");
  btn.dataset.track = "menu";
  nav.after(btn);
  const root = document.documentElement;
  const isOpen = () => root.classList.contains("menu-open");
  btn.innerHTML = MENU + CLOSE + "<span>Menu</span>";   // built once: CSS shows one icon (swapping them mid-tap would lose the tap's target)
  const word = btn.querySelector("span");
  const set = open => {
    root.classList.toggle("menu-open", open);
    btn.setAttribute("aria-expanded", String(open));
    word.textContent = open ? "Close" : "Menu";
  };
  set(false);
  root.classList.add("menu-fold");
  btn.addEventListener("click", () => set(!isOpen()));
  nav.addEventListener("click", ev => { if (ev.target.closest("a")) set(false); });
  document.addEventListener("click", ev => { if (isOpen() && !ev.composedPath().some(n => n === nav || n === btn)) set(false); });
  document.addEventListener("keydown", ev => { if (ev.key === "Escape" && isOpen()) { set(false); btn.focus(); } });
})();

// Motion: the knit moves for about 5 seconds when a page opens, then rests. With JavaScript it plays again each time a
// panel scrolls back into view, and when the panel itself is tapped. No pause switch (Brent, Dec 12, 2026): each run is
// short enough not to need one (WCAG 2.2.2). Off when the device asks for reduced motion.
(() => {
  const heroes = document.querySelectorAll("main .hero");
  if (!heroes.length || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const play = hero => { hero.classList.remove("play"); void hero.offsetWidth; hero.classList.add("play"); };
  heroes.forEach(hero => {
    hero.classList.add("play");    // the first run is the one already playing from the stylesheet
    hero.addEventListener("click", ev => { if (!ev.target.closest("a, button, input, label, select, summary")) play(hero); });
    if (!("IntersectionObserver" in window)) return;
    let seen = true;
    new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !seen) play(hero);
      seen = e.isIntersecting;
    }, { threshold: 0.25 }).observe(hero);
  });
  document.documentElement.classList.add("motion");
})();

// Browser-bar colour: Safari 26 on iOS tints its status bar and toolbar from the body's background colour (it ignores
// theme-color), so the knit only reaches the very top and bottom of an iPhone if that colour follows the page: the
// opening knit while it touches the top of the screen, the footer's knit once the footer is on screen, the felt between.
// The colour is never seen on the page itself (the felt is painted over it). Without JavaScript the bars keep the
// opening knit's colour. Also kept in step: the colour shown when the page is pulled past either end, and theme-color.
(() => {
  const root = document.documentElement, body = document.body;
  const css = getComputedStyle(root);
  const knit = root.style.getPropertyValue("--tint").trim();
  const felt = css.getPropertyValue("--ground").trim(), cuff = css.getPropertyValue("--ground-2").trim();
  const hero = knit && document.querySelector("main > .hero:first-child");
  const foot = document.querySelector("body > .foot");
  const meta = document.querySelector('meta[name="theme-color"]');
  if (!felt) return;
  let now = "", queued = false;
  const update = () => {
    queued = false;
    const c = hero && hero.getBoundingClientRect().bottom > 1 ? knit
      : foot && scrollY > 8 && foot.getBoundingClientRect().top < innerHeight - 1 ? cuff : felt;
    if (c === now) return;
    now = c;
    root.style.backgroundColor = body.style.backgroundColor = c;
    if (meta) meta.content = c;
  };
  const soon = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
  addEventListener("scroll", soon, { passive: true });
  addEventListener("resize", soon);
  update();
})();
