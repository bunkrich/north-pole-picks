// Controls on every page: the phone menu and the motion switch.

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

// Motion: with JavaScript the knit keeps moving gently (the cloth folds, the toys bob, On TV's Fair Isle band sways),
// and every knit panel gets a switch to pause it; the choice stays on this device (no cookie). Brent, Dec 12, 2026.
// Without JavaScript there's no switch, so the motion plays once and settles (WCAG 2.2.2). Off for reduced motion.
(() => {
  const heroes = document.querySelectorAll("main .hero");
  if (!heroes.length || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const root = document.documentElement;
  let still = false;
  try { still = localStorage.getItem("npp:motion") === "off"; } catch { /* private mode */ }
  const svg = d => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="${d}"/></svg>`;
  const PAUSE = svg("M9 6v12M15 6v12"), PLAY = svg("m8 5.5 10 6.5-10 6.5z");
  const buttons = [...heroes].map(hero => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "motionbtn";
    b.dataset.track = "motion";
    b.innerHTML = PAUSE + PLAY + "<span>Motion</span>";
    (hero.querySelector(".hero-acts") || hero).append(b);
    b.addEventListener("click", () => {
      still = !still;
      draw();
      try { localStorage.setItem("npp:motion", still ? "off" : "on"); } catch { /* private mode */ }
    });
    // a panel that has scrolled out of sight rests, so a long page doesn't keep animating what nobody sees
    if ("IntersectionObserver" in window) new IntersectionObserver(([e]) => hero.classList.toggle("offscreen", !e.isIntersecting)).observe(hero);
    return b;
  });
  function draw() {
    root.classList.toggle("still", still);
    for (const b of buttons) {
      b.setAttribute("aria-pressed", String(!still));
      b.setAttribute("aria-label", still ? "Play the motion" : "Pause the motion");
      b.title = still ? "Play the motion" : "Pause the motion";
    }
  }
  draw();
  root.classList.add("motion");
})();
