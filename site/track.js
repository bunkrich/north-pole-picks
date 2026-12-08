// Cookie-free analytics, live site only. Cloudflare Web Analytics counts visits; Umami counts taps
// (data-track="event" + data-* props on any element). Visit /me on a device to stop counting it.
(() => {
  const cfg = window.NPP_ANALYTICS || {};
  const live = (cfg.live_hosts || []).includes(location.hostname);
  let off = false;
  try {
    if (new URLSearchParams(location.search).has("me")) { localStorage.setItem("umami.disabled", "1"); location.replace("/me/"); return; }
    off = !!localStorage.getItem("umami.disabled");
  } catch (e) {}
  if (!live || off) { window.nppTrack = () => {}; return; }

  const add = (src, data) => { const s = document.createElement("script"); s.defer = true; s.src = src; Object.assign(s.dataset, data); document.head.append(s); };
  if (cfg.cloudflare_token) add("https://static.cloudflareinsights.com/beacon.min.js", { cfBeacon: JSON.stringify({ token: cfg.cloudflare_token }) });
  if (cfg.umami_website_id) add("https://cloud.umami.is/script.js", { websiteId: cfg.umami_website_id, domains: cfg.live_hosts.join(",") });

  const queue = [];
  const track = (name, props) => {
    try {
      if (window.umami?.track) { while (queue.length) window.umami.track(...queue.shift()); window.umami.track(name, props); }
      else if (queue.length < 50) queue.push([name, props]);
    } catch (e) {}
  };
  window.nppTrack = track;
  document.addEventListener("click", (ev) => {
    const el = ev.target.closest("[data-track]");
    if (!el) return;
    const { track: name, ...props } = el.dataset;
    track(name, props);
  }, { capture: true });
})();
