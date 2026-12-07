// /on-tv/: what's on right now, in the visitor's time zone. The page ships as an Eastern-time
// schedule (works with JavaScript off); this shifts the times, hides what has ended and copies
// what's airing this minute into "On right now". It re-checks every minute.
//
// Times follow each channel's East Coast feed: Central and Mountain watch that feed 1 and 2 hours
// earlier on the clock, and Pacific watches the West feed at the same clock time as Eastern
// (3 hours later in real time).
(() => {
  const KEY = "npp.tz";
  const SHIFT = { et: 0, ct: -1, mt: -2, pt: 0 };   // clock hours vs Eastern
  const LATER = { et: 0, ct: 0, mt: 0, pt: 3 };     // real-time delay of the feed they watch
  const H = 3600e3;
  const rows = [...document.querySelectorAll("#schedule .air")];
  const nowList = document.getElementById("now-list");
  const empty = document.getElementById("now-empty");
  const nextUp = document.getElementById("next-up");
  const sched = document.getElementById("schedule");
  const radios = [...document.querySelectorAll('input[name="tz"]')];
  if (!rows.length && !nowList) return;

  let tz = (() => { try { return localStorage.getItem(KEY) || "et"; } catch { return "et"; } })();
  if (!(tz in SHIFT)) tz = "et";

  // "2026-12-06T20:00" (Eastern clock) shifted by h hours, as plain numbers: no Date time zone guessing.
  const shiftClock = (et, h) => {
    const d = new Date(et + ":00Z");          // treat the Eastern clock as if it were UTC, then shift
    d.setUTCHours(d.getUTCHours() + h);
    return d;
  };
  const fmtTime = (d) => {
    const h = d.getUTCHours(), m = d.getUTCMinutes();
    return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
  };
  const dayKey = (d) => d.toISOString().slice(0, 10);
  const dayLabel = (key, todayKey) => {
    const d = new Date(key + "T12:00:00Z");
    const name = d.toLocaleDateString("en-US", { weekday: "long", month: "short", day: "numeric", timeZone: "UTC" });
    const tomorrow = dayKey(new Date(new Date(todayKey + "T12:00:00Z").getTime() + 24 * H));
    return key === todayKey ? `Today · ${name}` : key === tomorrow ? `Tomorrow · ${name}` : name;
  };
  // Today's date on the visitor's chosen clock (Eastern clock shifted), built from the real time now.
  const todayOnClock = (now) => {
    const et = new Date(now).toLocaleString("sv-SE", { timeZone: "America/New_York" }).replace(" ", "T").slice(0, 16);
    return dayKey(shiftClock(et, SHIFT[tz] + (tz === "pt" ? -3 : 0)));
  };

  function section(key) {
    let s = sched.querySelector(`.tv-day[data-day="${key}"]`);
    if (!s) {
      s = document.createElement("section");
      s.className = "tv-day"; s.dataset.day = key;
      s.innerHTML = '<h2></h2><ol class="tvlist"></ol>';
      const after = [...sched.querySelectorAll(".tv-day")].find((x) => x.dataset.day > key);
      sched.insertBefore(s, after || null);
    }
    return s;
  }

  function render() {
    const now = Date.now();
    const today = todayOnClock(now);
    const live = [];
    let next = null;
    for (const li of rows) {
      const local = shiftClock(li.dataset.et, SHIFT[tz]);
      const start = Date.parse(li.dataset.start) + LATER[tz] * H;
      const end = Date.parse(li.dataset.end) + LATER[tz] * H;
      const tbc = li.hasAttribute("data-tbc");
      const t = li.querySelector(".when");
      if (!tbc) t.textContent = fmtTime(local);
      const key = dayKey(local);
      const list = section(key).querySelector(".tvlist");
      if (li.parentElement !== list) list.appendChild(li);
      li.hidden = tbc ? key < today : end <= now;
      if (!tbc && start <= now && now < end) live.push([li, end]);
      else if (!tbc && start > now && (!next || start < next[1])) next = [li, start];
    }
    // keep each day's rows in time order after moving, and label the days
    for (const s of sched.querySelectorAll(".tv-day")) {
      const ol = s.querySelector(".tvlist");
      [...ol.children].sort((a, b) => shiftClock(a.dataset.et, 0) - shiftClock(b.dataset.et, 0)).forEach((x) => ol.appendChild(x));
      s.querySelector("h2").textContent = dayLabel(s.dataset.day, today);
      s.hidden = s.dataset.day < today || ![...ol.children].some((x) => !x.hidden);
    }
    if (!nowList) return;
    nowList.replaceChildren(...live.map(([li, end]) => {
      const c = li.cloneNode(true);
      c.hidden = false;
      const mins = Math.max(1, Math.round((end - now) / 60e3));
      c.querySelector(".when").textContent = `Ends in ${mins >= 60 ? Math.floor(mins / 60) + " hr " : ""}${mins % 60} min`;
      return c;
    }));
    empty.hidden = live.length > 0;
    if (nextUp) {
      nextUp.textContent = "";
      if (next) {
        const name = next[0].querySelector("h3").textContent.trim();
        const net = next[0].querySelector(".net")?.firstChild?.textContent.trim() || "TV";
        const when = fmtTime(shiftClock(next[0].dataset.et, SHIFT[tz]));
        const day = dayKey(shiftClock(next[0].dataset.et, SHIFT[tz]));
        nextUp.textContent = `Next up: ${name} on ${net}, ${day === today ? "at" : dayLabel(day, today) + " at"} ${when}.`;
      }
    }
  }

  for (const r of radios) {
    r.checked = r.value === tz;
    r.addEventListener("change", () => {
      tz = r.value;
      try { localStorage.setItem(KEY, tz); } catch { /* private mode */ }
      render();
    });
  }
  render();
  setInterval(render, 60e3);
})();
