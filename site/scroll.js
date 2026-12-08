// Sideways rows (filter pills, New for 2026, More like this) without the browser's grey scroll bar.
// Each row gets a soft fade on whichever edge has more to see, plus round ‹ › buttons on computers
// with a mouse (CSS shows them only for a fine pointer). Phones and iPads just swipe.
(() => {
  const ROWS = ".pills:not(.wrapline), .grid.row";
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  function upgrade(row) {
    if (row.closest(".scroller")) return;
    const box = document.createElement("div");
    box.className = "scroller";
    row.before(box);
    box.append(row);
    const button = (dir, label, glyph) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = `scroll-btn ${dir}`;
      b.tabIndex = -1;                       // keyboard users scroll the row itself; no extra tab stops
      b.setAttribute("aria-label", label);
      b.textContent = glyph;
      b.addEventListener("click", () => {
        const step = Math.max(row.clientWidth * 0.8, 160) * (dir === "prev" ? -1 : 1);
        row.scrollBy({ left: step, behavior: reduce ? "auto" : "smooth" });
      });
      box.append(b);
    };
    button("prev", "Scroll left", "‹");
    button("next", "Scroll right", "›");
    const update = () => {
      const max = row.scrollWidth - row.clientWidth;
      box.classList.toggle("can-prev", row.scrollLeft > 2);
      box.classList.toggle("can-next", row.scrollLeft < max - 2);
    };
    row.addEventListener("scroll", update, { passive: true });
    new ResizeObserver(update).observe(row);
    // The browse script swaps cards in and out; re-check when a row's contents change
    new MutationObserver(update).observe(row, { childList: true });
    update();
  }

  const run = () => document.querySelectorAll(ROWS).forEach(upgrade);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run);
  else run();
})();
