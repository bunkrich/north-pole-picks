(() => {
'use strict';
const D = JSON.parse(document.getElementById('data').textContent);
const M = new Map(D.movies.map(m => [m.id, m]));
const FULL = D.movies.filter(m => m.d);
const CAT = D.cat;
const main = document.getElementById('main');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf = n => Number(n).toLocaleString('en-US');
const hash = s => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };
const icon = (id, cls) => `<svg aria-hidden="true"${cls ? ` class="${cls}"` : ''}><use href="#${id}"/></svg>`;
const LIVE = 'https://northpolepicks.com';

const SVC = {netflix:'Netflix',prime:'Prime Video',disney:'Disney+',hulu:'Hulu',max:'Max',peacock:'Peacock',paramount:'Paramount+',amc:'AMC+',apple:'Apple TV','hallmark-plus':'Hallmark+',philo:'Philo',fubo:'fubo',free:'Free'};
const GROUPS = [
  ['Type', [['Where it premiered', [['hallmark','Hallmark'],['lifetime','Lifetime'],['netflix-original','Netflix originals'],['gaf','Great American Family'],['theatrical','Theatrical releases']]],
            ['Genre and style', [['comedy','Comedy'],['romance','Romance'],['animated','Animated'],['classic','Pre-1975 classics'],['musical','Musicals'],['drama','Drama'],['magic','Fantasy'],['adventure','Adventure'],['action','Action'],['scifi','Sci-fi'],['horror','Horror'],['thriller','Thrillers'],['mystery','Mysteries'],['crime','Crime & heists'],['history','War & history'],['western','Westerns & ranches'],['stop-motion','Stop-motion'],['concert','Concerts & specials'],['documentary','Documentaries'],['international','Non-English']]]]],
  ['Mood & who’s watching', [['', [['cozy','Cozy'],['kids','For kids'],['family','Family'],['date-night','Date night'],['tearjerker','Tearjerkers'],['spooky','Spooky'],['grown-ups','Grown-ups only'],['short','Under 40 minutes']]]]],
  ['Story', [['', [['santa','Santa'],['carol','A Christmas Carol'],['small-town','Small town'],['royal','Royal romance'],['fake-dating','Fake dating'],['swap','Swaps & switches'],['time-loop','Time loops & time travel'],['snowed-in','Snowed in & stranded'],['wedding','Weddings'],['dogs','Dogs & pets'],['true-story','True stories'],['sequel','Sequels'],['faith','Faith & Nativity'],['hanukkah','Hanukkah & interfaith'],['lgbtq','LGBTQ+'],['black-leads','Black leads'],['latino-leads','Latino leads']]]]]
];
const TAG = {};
GROUPS.forEach(g => g[1].forEach(s => s[1].forEach(([k, v]) => TAG[k] = v)));
const QUICK = ['cozy','hallmark','kids','date-night','classic','tearjerker','family','short'];
const TOYS = ['ornament','tree','star','gift','cane','bell','snowman','mug','giftRed','ornamentGreen','stocking','ginger','holly','hat'];
const toy = (n, cls) => `<i class="o3 o-${n}${cls ? ' ' + cls : ''}" aria-hidden="true"></i>`;
const toyFor = m => TOYS[(hash(m.id) >>> 3) % TOYS.length];

/* ---------- pieces ---------- */
const runtime = m => { if (!m.rt) return ''; const h = Math.floor(m.rt / 60), mm = m.rt % 60; return h ? (mm ? `${h}h ${mm}m` : `${h}h`) : `${mm}m`; };
const meta = m => [m.y, runtime(m), m.c].filter(Boolean).join(' · ');
const svcLine = m => m.tv ? m.tv : (m.w && m.w.length ? SVC[m.w[0]] + (m.w.length > 1 ? ` +${m.w.length - 1}` : '') : '');
const cw = m => hash(m.id) % 10;
function plate(m) {
  const h = hash(m.id), L = m.t.length;
  const len = L <= 8 ? ' len-s' : L <= 22 ? '' : L <= 40 ? ' len-l' : ' len-xl';
  return `<span class="plate cw${h % 10}${len}" aria-hidden="true">${toy(toyFor(m))}<b>${esc(m.t)}<i>${m.y || ''}</i></b></span>`;
}
const poster = (m, size) => m.p ? `<img src="https://image.tmdb.org/t/p/${size || 'w342'}${m.p}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : '';
const mat = (m, size) => `<span class="mat">${plate(m)}${poster(m, size)}</span>`;
function seal(m) {
  if (!m.s) return '';
  return `<span class="patch${m.tp ? ' top' : ''}"><b aria-hidden="true">${m.s}</b><span class="sr">Picks Score ${m.s}${m.tp ? ', Top pick' : ''}.</span></span>`;
}
const sticker = `<span class="newtag" aria-hidden="true">NEW</span>`;
function card(m, o = {}) {
  const tilt = o.tilt ? ((hash(m.id) % 5) - 2) * 0.6 : 0;
  const s = svcLine(m);
  return `<li><a class="pc${o.settle ? ' settle' : ''}" href="#movie-${m.id}" data-id="${m.id}" style="--tilt:${tilt}deg">
    <span class="art">${o.rank ? `<span class="rank"><span class="sr">Rank </span>${o.rank}</span>` : ''}${mat(m)}${m.nw && !o.rank ? sticker : ''}${o.stars ? '' : seal(m)}</span>
    <span class="cap"><span class="t">${esc(m.t)}</span><span class="m">${esc(o.when || meta(m))}${m.nw ? '<span class="sr"> New this season.</span>' : ''}</span>${o.stars ? (m.g ? `<span class="tmdb">${esc(m.g)}</span>` : '') : m.s ? '' : '<span class="m"><em>Not scored yet</em></span>'}${m.x ? '<span class="m">Secretly Christmas</span>' : ''}${s ? `<span class="svc">${esc(s)}</span>` : ''}</span></a></li>`;
}
const rownav = `<span class="rownav"><button type="button" data-row="-1" aria-label="Scroll back"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg></button><button type="button" data-row="1" aria-label="Scroll forward"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></button></span>`;
const tagBtn = (k, label, on) => `<button type="button" class="tag" data-tag="${k}" aria-pressed="${on ? 'true' : 'false'}">${esc(label)}</button>`;
const head = (note, title, more, t) => `<div class="sec-head"><div>${t ? toy(t, 'toy') : ''}<div>${note ? `<span class="note">${note}</span>` : ''}<h2 class="stitch">${title}</h2></div></div>${more || ''}</div>`;

/* ---------- browse state ---------- */
const S = { q: '', tags: new Set(), svcs: new Set(), decade: 0, sort: 'popular', dense: false };
const SORTS = { popular: (a, b) => b.pop - a.pop, picks: (a, b) => (b.s || -1) - (a.s || -1) || b.pop - a.pop, new: (a, b) => b.y - a.y || b.pop - a.pop, old: (a, b) => a.y - b.y || b.pop - a.pop, az: (a, b) => a.t.localeCompare(b.t) };
function results() {
  const q = S.q.trim().toLowerCase();
  return FULL.filter(m => (!q || m.t.toLowerCase().includes(q) || (m.ca || '').toLowerCase().includes(q))
    && [...S.tags].every(t => m.v.includes(t))
    && (!S.svcs.size || m.w.some(w => S.svcs.has(w)))
    && (!S.decade || Math.floor(m.y / 10) * 10 === S.decade)).sort(SORTS[S.sort]);
}
const filterCount = () => S.tags.size + S.svcs.size + (S.decade ? 1 : 0);
function paintGrid() {
  const r = results(), grid = document.getElementById('grid');
  if (!grid) return;
  grid.className = 'grid' + (S.dense ? ' dense' : '');
  grid.innerHTML = r.length ? r.map(m => card(m)).join('') : `<li class="empty">${toy('snowman')}<h3>No movies match in this snapshot</h3><p class="muted">Try removing a tag, or clear everything.</p><p><button class="btn red" type="button" data-clear>Clear all filters</button></p></li>`;
  document.getElementById('count').textContent = `${r.length} of ${FULL.length} snapshot movies`;
  const act = [...S.svcs].map(s => [`svc:${s}`, SVC[s]]).concat([...S.tags].map(t => [`tag:${t}`, TAG[t] || t]), S.decade ? [[`dec:${S.decade}`, `${S.decade}s`]] : []);
  document.getElementById('active').innerHTML = act.map(([k, l]) => `<button type="button" class="tag on" data-remove="${k}" aria-label="Remove filter ${esc(l)}">${esc(l)}<span class="x" aria-hidden="true">×</span></button>`).join('');
  const fc = document.getElementById('fcount'); if (fc) fc.textContent = filterCount() ? ` (${filterCount()})` : '';
  document.querySelectorAll('#quick [data-tag], #filters [data-tag]').forEach(b => b.setAttribute('aria-pressed', S.tags.has(b.dataset.tag)));
  document.querySelectorAll('#filters [data-svc]').forEach(b => b.setAttribute('aria-pressed', S.svcs.has(b.dataset.svc)));
  const show = document.getElementById('show-n'); if (show) show.textContent = `Show ${r.length} movies`;
  document.querySelectorAll('.seg [data-dense]').forEach(b => b.setAttribute('aria-pressed', String(S.dense) === b.dataset.dense));
}

/* ---------- pages ---------- */
const SPARK = (x, y, cls) => `<svg class="spark ${cls || ''}" style="left:${x}%;top:${y}%" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2v20M2 12h20M5 5l14 14M19 5L5 19"/></svg>`;
const snowBits = Array.from({ length: 18 }, (_, i) => `<i style="left:${(i * 6.1 + 2) % 100}%;--dx:${(i % 2 ? -1 : 1) * (12 + i * 3)}px;animation-duration:${8 + (i * 1.7) % 7}s;animation-delay:-${(i * 1.3) % 9}s;scale:${.5 + (i % 4) * .22}"></i>`).join('');
let snowOn = true; try { snowOn = localStorage.getItem('npp-snow') !== 'off'; } catch (e) {}
function featured() {
  return FULL.filter(m => m.tp && !m.x && m.w.length && m.d.tagline).sort((a, b) => b.s - a.s).slice(0, 3);
}
const CLOTH = '<i class="cloth" aria-hidden="true"><i></i></i>';
const tile = (href, t, sub, o, f) => `<li><a class="tile knit ${f || 'f-felt k-green'}" href="#${href}">${toy(o)}<b>${t}</b><span>${sub}</span></a></li>`;
function home() {
  const pop = D.order.pop.slice(0, 12).map(id => M.get(id));
  const feats = featured();
  return `
<section class="hero knit hem" id="hero">
  ${CLOTH}<div class="fiband" aria-hidden="true"></div>
  <div class="snow" aria-hidden="true"${snowOn ? '' : ' hidden'}>${snowBits}</div>
  ${SPARK(4, 62, 'blur')}${SPARK(62, 8)}${SPARK(46, 3, 'blur')}${SPARK(92, 54)}
  <div class="hang" aria-hidden="true">${toy('ornament')}</div>
  <div class="hero-copy">
    <p class="hero-top" aria-hidden="true"><span>${nf(CAT.total)} movies</span><span>One score</span><span>Where to watch</span></p>
    <h1 class="stitch">Every Christmas movie, ranked.</h1>
    <p class="lede">${nf(CAT.total)} movies, one Picks Score, and where to stream each one in the US. Updated Dec 11, 2026.</p>
    <form class="searchpill" data-search-form role="search">${icon('i-search')}<label class="sr" for="hero-q">Search ${nf(CAT.total)} movies</label><input type="search" name="q" id="hero-q" placeholder="Search ${nf(CAT.total)} movies" autocomplete="off"><button class="btn red" type="submit">Find</button></form>
    <div class="hero-acts"><button class="btn gold" type="button" data-unwrap>Unwrap a pick</button><a class="linkish" href="#quiz">Take the Matchmaker quiz</a><button class="snowtoggle" type="button" data-snow aria-pressed="${snowOn}"><i></i>Let it snow</button></div>
  </div>
  <div class="hero-stage">
    ${toy('cane', 'hs-cane float c')}${toy('star', 'hs-star float b')}${toy('santa', 'hs-santa float')}${toy('popcorn', 'hs-pop float b')}
    <button class="hs-gift" type="button" data-unwrap aria-label="Unwrap a random Top pick"><small>Shake me</small>${toy('giftRed')}</button>
  </div>
</section>
<div class="wrap">
  <section class="sec" aria-labelledby="h-quick" style="padding-top:22px">
    <h2 class="sr" id="h-quick">Quick picks</h2>
    <div class="tags scroll">${QUICK.map(k => `<a class="tag" href="#best-${k}">${esc(TAG[k])}</a>`).join('')}<a class="tag gold" href="#best-secretly">Secretly Christmas (${CAT.secret})</a></div>
  </section>
  <section class="sec" aria-labelledby="h-feat" style="padding-top:30px">
    ${head('three Top picks you can stream tonight', '<span id="h-feat">Top of the tree</span>', '', 'tree')}
    <ul class="feat">${feats.map((m, i) => `<li class="pillow settle"><a class="pc" href="#movie-${m.id}" data-id="${m.id}" style="--tilt:${[-3, 2, -2][i]}deg" aria-label="${esc(m.t)}"><span class="art">${mat(m)}${seal(m)}</span></a><div><h3>${esc(m.t)}</h3><p class="small muted">${esc(meta(m))}</p><p class="tagline">${esc(m.d.tagline)}</p><a class="btn sm" href="#movie-${m.id}" data-id="${m.id}">${esc(m.d.cta || 'Where to watch')}</a></div></li>`).join('')}</ul>
  </section>
</div>
<section class="panel creamy" aria-labelledby="h-new">
  ${toy('gift', 'peek')}
  <div class="wrap">
    ${head('211 new Christmas movies this season', '<span id="h-new">New for 2026</span>', `<span class="right">${rownav}<a class="more" href="#new">See them all</a></span>`)}
    <ul class="row">${D.order.new.map(([id, when]) => card(M.get(id), { when })).join('')}</ul>
  </div>
</section>
<div class="wrap">
  <section class="sec" aria-labelledby="h-pop">
    ${head('what people are opening right now', '<span id="h-pop">Most popular</span>', `<a class="more" href="#browse">Browse all ${nf(CAT.total)}</a>`, 'popcorn')}
    <ul class="grid six">${pop.map(m => card(m, { settle: 1 })).join('')}</ul>
  </section>
  <section class="sec" aria-labelledby="h-shelf">
    ${head('ranked lists, ready to open', '<span id="h-shelf">Collections</span>', '<a class="more" href="#lists">All 59 lists</a>')}
    <ul class="tiles">${tile('best-hallmark', 'Best Hallmark', `${nf(CAT.tags.hallmark)} movies, ranked`, 'mug', 'f-tartan')}${tile('best-cozy', 'Cozy', `${nf(CAT.tags.cozy)} movies`, 'stocking', 'f-cable k-cream')}${tile('best-classic', 'Pre-1975 classics', `${nf(CAT.tags.classic)} movies`, 'reel', 'f-cord k-gold')}${tile('best-kids', 'For kids', `${nf(CAT.tags.kids)} movies`, 'ginger', 'f-gingham k-green')}</ul>
  </section>
  <section class="sec" aria-labelledby="h-svc">
    ${head('pick the ones you have', '<span id="h-svc">Where to stream</span>', '<a class="more" href="#lists">All services</a>', 'ticket')}
    ${tickets(['netflix', 'prime', 'disney', 'hulu', 'max', 'peacock', 'paramount', 'hallmark-plus'])}
  </section>
</div>
<section class="panel knit hem f-quilt k-navy" aria-labelledby="h-wrap">
  ${CLOTH.replace('cloth', 'cloth b')}
  ${toy('medal', 'peek')}
  <div class="wrap" style="display:grid;gap:14px;justify-items:start">
    <span class="note">a look ahead</span>
    <h2 id="h-wrap" class="stitch" style="font-size:clamp(30px,5vw,50px)">Christmas Movie Wrapped</h2>
    <p style="max-width:56ch">The season in numbers, one gift at a time. Final standings follow December 31.</p>
    <a class="btn" href="#wrapped">Open the preview</a>
  </div>
</section>`;
}
function tickets(keys) {
  return `<ul class="tix-list">${keys.map(k => `<li><a class="tix" href="#streaming-${k}"><span class="stub"><span>${nf(CAT.svc[k] || 0)}<small>movies</small></span></span><span class="nm">${esc(SVC[k])}</span></a></li>`).join('')}</ul>`;
}

function browse() {
  return `
<div class="wrap">
  <div class="pagehead"><h1 class="stitch">Browse</h1><p>Search by title or cast, stack tags, and sort. The live catalog has ${nf(CAT.total)} movies.</p><span class="proto">Prototype shelf: ${FULL.length} of them, real data from Dec 11.</span></div>
  <div class="toolbar">
    <label class="field">${icon('i-search')}<span class="sr">Search</span><input id="q" type="search" placeholder="Search title or cast" autocomplete="off" value="${esc(S.q)}"></label>
    <button class="btn" type="button" data-open-filters>${icon('i-filter')}Filters<span id="fcount"></span></button>
    <select id="sort" aria-label="Sort"><option value="popular">Most popular</option><option value="picks">Picks Score</option><option value="new">Newest</option><option value="old">Oldest</option><option value="az">A–Z</option></select>
  </div>
  <div class="tags scroll" id="quick" aria-label="Quick picks">${QUICK.map(k => tagBtn(k, TAG[k], S.tags.has(k))).join('')}</div>
  <div class="resultline"><span id="count" aria-live="polite"></span><div class="tags" id="active"></div><div class="seg" role="group" aria-label="Grid density"><button type="button" data-dense="false">Big</button><button type="button" data-dense="true">Compact</button></div></div>
  <ul class="grid" id="grid"></ul>
</div>
<dialog class="sheet" id="filters" aria-labelledby="filters-h">
  <header><h2 id="filters-h">Filters</h2><button class="icon-btn" type="button" data-close aria-label="Close filters">${icon('i-x')}</button></header>
  <div class="body">
    <fieldset><legend>Streaming</legend><p class="small muted" style="margin-bottom:10px">Pick all you have.</p><div class="tags">${Object.entries(SVC).map(([k, v]) => `<button type="button" class="tag" data-svc="${k}" aria-pressed="false">${esc(v)}</button>`).join('')}</div></fieldset>
    ${GROUPS.map(([g, subs]) => `<fieldset><legend>${esc(g)}</legend>${subs.map(([sub, tags]) => `${sub ? `<p class="sub">${esc(sub)}</p>` : ''}<div class="tags">${tags.map(([k, v]) => tagBtn(k, v, false)).join('')}</div>`).join('')}</fieldset>`).join('')}
  </div>
  <footer><button class="btn" type="button" data-clear>Clear all</button><button class="btn red" type="button" data-close id="show-n">Show movies</button></footer>
</dialog>`;
}

function level(text) {
  const n = parseInt(text, 10);
  if (!(n >= 0 && n <= 5)) return '';
  return `<span class="pines" role="img" aria-label="${n} of 5">${[1, 2, 3, 4, 5].map(i => `<svg viewBox="0 0 17 20"${i > n ? ' class="off"' : ''}><use href="#pine-s"/></svg>`).join('')}</span>`;
}
function movie(id) {
  const m = M.get(id);
  if (!m) return placard('That movie is not in this prototype', 'The snapshot holds 90 movies. Head back and pick another.', '#browse', 'Browse the snapshot');
  const d = m.d;
  const stage = `
<section class="stage knit hem cw${cw(m)}">
  ${CLOTH}
  ${toy(TOYS[((hash(m.id) >>> 3) + 5) % TOYS.length], 'toy float')}
  <div class="wrap">
    <a class="back" href="#browse" data-back>${icon('i-back')}Back</a>
    <div class="mv">
      <div class="big" data-tilt><span class="art"><span class="mat" style="view-transition-name:poster">${plate(m)}${poster(m, 'w500')}</span>${seal(m)}</span></div>
      <div class="mv-head">
        ${m.nw ? '<span class="note">new this season</span>' : m.x ? '<span class="note">secretly a Christmas movie</span>' : ''}
        <h1 class="stitch">${esc(m.t)}</h1>
        <p class="muted">${esc([meta(m), d && d.genres].filter(Boolean).join(' · '))}</p>
        ${d && d.tagline ? `<p class="tagline">${esc(d.tagline)}</p>` : ''}
      </div>
    </div>
  </div>
</section>`;
  if (!d) return stage + `<div class="wrap"><div class="pillow placard" style="margin-top:90px">${toy('snowman')}<h2>Only the basics are in this snapshot</h2><p class="muted">The prototype carries full details for 90 movies. ${m.s ? `This one has a Picks Score of ${m.s}.` : ''}</p><a class="btn red" href="${LIVE}/movie/${m.id}/" rel="noopener">Open it on the live site</a></div></div>`;
  const sub = d.sub || [];
  const colors = { Audience: 'var(--red)', Critics: '#1FA35A', Crowd: 'var(--gold)' };
  const cert = `
<section class="pillow cert-sec" aria-labelledby="h-score">
  <div class="cert">
    <div class="bigpatch stampin${m.tp ? ' top' : ''}"><b class="tnum"${d.picks ? ` data-count="${d.picks}"` : ''}>${d.picks || '–'}</b>${m.tp ? '<small>Top pick</small>' + toy('star') : ''}</div>
    <div><h2 id="h-score">Picks Score${d.picks ? '' : ': not scored yet'}</h2>
      ${sub.length ? `<ul class="gauges">${sub.map(([k, v]) => `<li><span>${esc(k)}</span><span class="track"><span class="rib" style="--v:${+v};--c:${colors[k] || 'var(--red)'}"></span></span><b>${esc(v)}</b></li>`).join('')}</ul>` : '<p class="muted small" style="margin-top:6px">Too few ratings so far. It gets a score once enough people have weighed in.</p>'}
    </div>
  </div>
  <div class="statline">${(d.rate || []).map(([k, v]) => `<span>${esc(k)} <b>${esc(k === 'TMDB' ? '★ ' + v : v)}</b></span>`).join('')}${d.conf ? `<span class="muted">${esc(d.conf)}</span>` : ''}<a href="#how-we-score">How we score</a></div>
</section>`;
  const groupShort = g => /subscription/i.test(g) ? 'Stream' : /free/i.test(g) ? 'Free' : g.split(' ')[0];
  const watch = `
<section class="watch" id="watch" aria-labelledby="h-watch">
  <h2 id="h-watch" class="stitch">Where to watch</h2>
  ${m.tv ? `<p class="luggage">${esc(m.tv)}</p>` : ''}
  ${(d.moves || []).map(x => `<p class="luggage">${esc(x)}</p>`).join('')}
  ${d.prov && d.prov.length ? d.prov.map(([g, items]) => /^(rent|buy)/i.test(g)
    ? `<h3>${esc(g)}</h3><div class="tags">${items.map(([n]) => `<a class="tag" href="${esc(d.tmdb)}" rel="noopener">${esc(n)}</a>`).join('')}</div>`
    : `<h3>${esc(g)}</h3><ul class="tix-list">${items.map(([n, note]) => `<li><a class="tix" href="${esc(d.tmdb)}" rel="noopener"><span class="stub"><small style="margin:0">${esc(groupShort(g))}</small></span><span class="nm">${esc(n)}${note ? `<small>${esc(note)}</small>` : ''}</span></a></li>`).join('')}</ul>`).join('') : '<p class="muted" style="margin-top:10px">No US streaming, rental or purchase option is listed right now.</p>'}
  <p class="muted small" style="margin-top:16px">US streaming availability as of Dec 11, 2026. Catalogs change often in December, so check the service before you settle in.${d.tmdb ? ` <a href="${esc(d.tmdb)}" rel="noopener">Check watch options via TMDB / JustWatch</a>.` : ''}</p>
</section>`;
  const facts = d.facts && d.facts.length ? `
<section class="pillow facts-sec" aria-labelledby="h-bts">
  <h2 id="h-bts">Behind the scenes</h2>
  <dl class="facts">${d.facts.map(([k, v, s]) => `<div><dt>${esc(k)}</dt><dd>${k === 'Christmas level' ? level(v) : ''}${esc(v.replace(/ ;/g, ';'))}${s ? `<small>${esc(s)}</small>` : ''}</dd></div>`).join('')}</dl>
  ${d.fun && d.fun.length ? `<h3 style="margin:18px 0 8px">Fun facts</h3><ul class="fun">${d.fun.map(f => `<li>${esc(f)}</li>`).join('')}</ul>` : ''}
</section>` : '';
  const ranks = d.ranks && d.ranks.length ? `<section class="ranks-sec" aria-labelledby="h-ranks"><h2 id="h-ranks" style="font-size:24px;margin-bottom:12px">Where it ranks</h2><ul class="ranks">${d.ranks.map(([n, of, label, url]) => `<li><a href="#${url.replace('/', '-')}"><b>${esc(n)}</b><span>${esc(of.replace(' ·', ''))} · ${esc(label)}</span></a></li>`).join('')}</ul></section>` : '';
  const game = d.game && d.game.length ? `<section class="pillow gamecard" id="game" aria-labelledby="h-game">${toy('mug')}<h2 id="h-game">Drinking game</h2><ul>${d.game.map(([, t]) => { const mm = t.match(/^(Take a sip|Drink|Finish your drink)(.*)$/); return `<li>${mm ? `<b>${mm[1]}</b>${esc(mm[2])}` : esc(t)}</li>`; }).join('')}</ul><p class="small" style="opacity:.8">Play responsibly. Hot cocoa works just as well.</p></section>` : '';
  const like = (d.like || []).map(i => M.get(i)).filter(Boolean);
  return stage + `
<div class="wrap">
  <div class="mv-body">
    <div class="col">
      <div class="acts">${d.cta ? `<button class="btn red" type="button" data-scroll="watch">${esc(d.cta)}</button>` : ''}${d.trailer ? `<a class="btn" href="${esc(d.trailer)}" rel="noopener">${icon('i-play')}Watch trailer</a>` : ''}${game ? '<button class="btn" type="button" data-scroll="game">Drinking game</button>' : ''}</div>
      ${d.overview ? `<p class="overview">${esc(d.overview)}</p>` : ''}
      <div class="muted credits" style="display:grid;gap:4px">${(d.credits || []).map(c => `<p>${esc(c)}</p>`).join('')}</div>
      <div class="tags mtags">${(d.tags || []).map(([l, k]) => `<a class="tag" href="#best-${k}">${esc(l)}</a>`).join('')}</div>
      ${watch}
    </div>
    <div class="col">${cert}${facts}${ranks}${game}</div>
  </div>
  ${like.length ? `<section class="sec" aria-labelledby="h-like">${head('', '<span id="h-like">More like this</span>', rownav)}<ul class="row">${like.map(x => card(x)).join('')}</ul></section>` : ''}
</div>`;
}

const COLLECTIONS = {
  'best-hallmark': { cover: ' trim f-velvet k-red', toy: 'medal', note: 'ranked list', title: 'Best Hallmark Christmas movies', n: () => CAT.tags.hallmark, order: () => D.order.hallmark, intro: n => `All ${n} Hallmark Christmas movies, ranked against each other: how viewers rate each one compared with the rest of the channel’s movies, and how many people have rated it. Where to stream each one in the US.` },
  'streaming-hulu': { cover: ' hem f-cord k-green', toy: 'tv', note: 'streaming now', title: 'Christmas movies on Hulu', n: () => CAT.svc.hulu, order: () => D.order.hulu, intro: n => `All ${n} Christmas movies streaming on Hulu in the US right now, best first. Checked Dec 11, 2026; December catalogs change fast, so check before you settle in.` }
};
function collection(key) {
  const c = COLLECTIONS[key], ids = c.order(), n = c.n();
  const ms = ids.map(id => M.get(id));
  return `
<section class="cover knit${c.cover}">
  ${CLOTH}
  ${toy(c.toy, 'toy')}
  <div class="wrap"><a class="back" href="#lists">${icon('i-back')}All lists</a><span class="note">${c.note}</span><h1 class="stitch">${c.title}</h1><p>${c.intro(nf(n))}</p></div>
  <span class="ghost" aria-hidden="true">${n}</span>
</section>
<div class="wrap">
  <p class="proto" style="margin-top:22px">Prototype shows the top ${ms.length}, in the live order from Dec 11.</p>
  <ol class="podium">${ms.slice(0, 3).map((m, i) => card(m, { rank: i + 1, stars: 1 })).join('')}</ol>
  <section class="sec" aria-label="Ranks 4 to ${ms.length}"><ol class="grid" start="4">${ms.slice(3).map((m, i) => card(m, { rank: i + 4, settle: 1, stars: 1 })).join('')}</ol></section>
  <p class="muted" style="margin-top:28px">The other ${nf(n - ms.length)} are on the live list. <a href="${LIVE}/${key.replace('-', '/')}/" rel="noopener">Open it on northpolepicks.com</a></p>
</div>`;
}

function lists() {
  const feat = [['hallmark', 'Best Hallmark', 'mug', 'f-tartan'], ['comedy', 'Comedies', 'santa', 'f-buffalo'], ['romance', 'Romance', 'holly', 'f-velvet k-plum'], ['animated', 'Animated', 'snowman', 'f-quilt k-ice'], ['classic', 'Pre-1975 classics', 'reel', 'f-cord k-gold'], ['cozy', 'Cozy', 'stocking', 'f-cable k-cream'], ['kids', 'For kids', 'ginger', 'f-gingham k-green'], ['santa', 'Santa', 'hat', 'f-fairisle k-navy']];
  return `
<div class="wrap">
  <div class="pagehead"><h1 class="stitch">Lists</h1><p>Every ranked list and every streaming service in one place. The live site has these at /best/ and /streaming/ addresses; this hub is new.</p></div>
  <section class="sec" aria-labelledby="h-l1" style="padding-top:20px">${head('start here', '<span id="h-l1">Ranked lists</span>')}
    <ul class="tiles">${feat.map(([k, t, o, f]) => tile('best-' + k, t, `${nf(CAT.tags[k])} movies`, o, f)).join('')}</ul>
  </section>
  <section class="sec" aria-labelledby="h-l2">${head('', '<span id="h-l2">By decade</span>')}
    <div class="decades">${Object.entries(CAT.dec).filter(([k]) => +k >= 1940).map(([k, v]) => `<a href="#best-${k}s"><b>${k}s</b><span>${nf(v)}</span></a>`).join('')}</div>
  </section>
  ${GROUPS.map(([g, subs], i) => `<section class="sec" aria-labelledby="h-g${i}">${head('', `<span id="h-g${i}">${esc(g)}</span>`)}<div class="chipcloud">${subs.flatMap(s => s[1]).map(([k, v]) => `<a class="tag" href="#best-${k}">${esc(v)} <span class="small tnum" style="opacity:.75">${nf(CAT.tags[k] || 0)}</span></a>`).join('')}</div></section>`).join('')}
  <section class="sec" aria-labelledby="h-l3">${head('counts checked Dec 11', '<span id="h-l3">Where to stream</span>', '', 'ticket')}${tickets(Object.keys(SVC))}</section>
</div>`;
}

function newPage() {
  const strip = D.order.new.map(([id, when]) => [M.get(id), when]);
  const seen = new Set(strip.map(([m]) => m.id));
  const rest = FULL.filter(m => m.nw && !seen.has(m.id)).sort(SORTS.popular);
  return `
<section class="cover knit hem f-cable k-green">${CLOTH}${toy('gift', 'toy')}<div class="wrap"><span class="note">fresh out of the wrapping</span><h1 class="stitch">New for 2026</h1><p>211 new Christmas movies this season. The newest premieres come first.</p></div><span class="ghost" aria-hidden="true">211</span></section>
<div class="wrap"><p class="proto" style="margin-top:22px">Prototype shows ${strip.length + rest.length} of them.</p>
  <section class="sec" style="padding-top:18px" aria-label="Newest premieres"><ul class="grid">${strip.map(([m, when]) => card(m, { when, settle: 1 })).join('')}${rest.map(m => card(m, { settle: 1 })).join('')}</ul></section>
</div>`;
}

function placard(title, body, href, label, o) {
  return `<div class="wrap"><div class="pillow placard" style="margin-top:110px">${toy(o || 'snowman')}<h1 class="stitch" style="font-size:36px">${title}</h1><p class="muted">${body}</p>${href ? `<a class="btn red" href="${href}"${href.startsWith('http') ? ' rel="noopener"' : ''}>${label}</a>` : ''}</div></div>`;
}
const STUBS = {
  'on-tv': ['On TV now', 'This page keeps the schedule it has today and takes on the new look. It is not rebuilt in this prototype.', '/on-tv/', 'tv'],
  games: ['Drinking games', 'This page keeps its content. Each game becomes a cream card like the one on a movie page. It is not rebuilt in this prototype.', '/drinking-games/', 'mug'],
  quiz: ['Matchmaker quiz', 'The quiz stays as it is and takes on the new look. It is not rebuilt in this prototype.', '/', 'santa'],
  'how-we-score': ['How we score', 'The scoring method does not change. This page is not rebuilt in this prototype.', '/how-we-score/', 'medal'],
  about: ['About, contact and privacy', 'These pages keep their content and the contact form. They are not rebuilt in this prototype.', '/about/', 'snowman']
};

const DOORFAB = ['k-red f-knit', 'f-tartan-g', 'f-quilt k-navy', 'f-buffalo', 'f-cable k-cream', 'f-cord k-gold', 'f-herring k-brown', 'f-velvet k-plum'];
function wrapped() {
  const doors = [
    [nf(CAT.total), 'Christmas movies in the catalog', 'Counted on Dec 11, 2026.'],
    ['211', 'new Christmas movies this season', 'From the New for 2026 page.'],
    [nf(CAT.tags.hallmark), 'of them are Hallmark movies', 'That is the largest single shelf.'],
    [nf(CAT.rt), 'hours to watch every one back to back', `About ${Math.round(CAT.rt / 24)} days, counting movies with a listed runtime.`],
    ['16', 'days of Kevin', 'Freeform schedules the original Home Alone on 16 of its 25 holiday programming days.'],
    ['8', 'straight Grinch slots on one Friday', 'On Dec 4, Jim Carrey and the animated Grinch alternate on Freeform from 7:30 in the morning to midnight.']
  ];
  return `
<section class="cover knit hem f-quilt k-navy">${CLOTH}${toy('medal', 'toy')}<div class="wrap"><span class="note">concept preview</span><h1 class="stitch">Christmas Movie Wrapped</h1><p>The season in numbers, as an advent calendar. Tap a square to open it. Final standings follow December 31, so the last two stay shut until then.</p></div></section>
<div class="wrap">
  <p style="margin:22px 0 0"><button class="btn" type="button" data-open-doors>Open every gift</button></p>
  <ul class="doors">${doors.map(([big, label, sm], i) => `<li><button type="button" class="door" aria-expanded="false" data-door><span class="front knit ${DOORFAB[i % DOORFAB.length]}"><b class="stitch">${i + 1}</b></span><span class="back"><b>${big}</b><span>${label}</span><small>${sm}</small></span></button></li>`).join('')}
  ${[7, 8].map(n => `<li><div class="door shut" aria-label="Door ${n} opens after December 31"><span class="front knit ${DOORFAB[(n - 1) % DOORFAB.length]}"><b class="stitch">${n}</b><small>Dec 31</small></span></div></li>`).join('')}</ul>
  <p class="muted small" style="margin-top:18px;max-width:70ch">Numbers 1 to 4 are counted from the live catalog. Numbers 5 and 6 come from the Wrapped working notes on Freeform’s announced schedule. Nothing here is a personal viewing stat: the site keeps no cookies, so Wrapped is about the season, not about you.</p>
</div>`;
}

function system() {
  const sw = [['--ground', 'Felt', 'page ground'], ['--pillow', 'Pillow', 'cards, tags'], ['--hero', 'Knit front', 'hero, covers'], ['--bar', 'Bar', 'navigation, footer'], ['--text', 'Thread', 'text, embroidery'], ['--text-2', 'Soft thread', 'secondary text'], ['--accent', 'Accent', 'services, links'], ['--red', 'Candy red', 'main button, patches'], ['--gold', 'Gold', 'Top pick, NEW'], ['--btn', 'Button', 'pills, tickets']];
  const sample = M.get('elf-2003'), s2 = M.get('home-alone-1990'), s3 = FULL.find(m => m.nw);
  const all = ['ornament', 'ornamentGreen', 'gift', 'giftRed', 'cane', 'popcorn', 'clapper', 'tree', 'star', 'hat', 'mug', 'holly', 'tv', 'ticket', 'snowman', 'ginger', 'bell', 'stocking', 'reel', 'santa', 'medal'];
  return `
<div class="wrap">
  <div class="pagehead"><h1 class="stitch">Tokens and toy box</h1><p>Everything on the other pages is built from the pieces below. Tap the sweater button in the top bar to see all of it in the other two colorways.</p></div>
  <section class="sec spec" aria-labelledby="sy-0">${head('21 objects, made for this prototype', '<span id="sy-0">Toy box</span>')}
    <ul class="toybox pillow">${all.map(n => `<li>${toy(n)}${n}</li>`).join('')}</ul>
    <p class="muted small">Each one is a real 3D model I built from simple shapes and rendered to a small transparent picture (/*TOYKB*/ KB for all of them in this file). Nothing is borrowed from a stock pack or from the reference images. On the page they are plain images that float, wiggle and tilt with CSS.</p>
  </section>
  <section class="sec spec" aria-labelledby="sy-f">${head('14 fabrics, all drawn in code', '<span id="sy-f">Fabric box</span>')}
    <ul class="swatches"><li class="swatch"><i class="knit k-red"></i>Stockinette knit</li><li class="swatch"><i class="knit f-cable k-cream"></i>Cable knit</li><li class="swatch"><i class="knit f-fairisle k-navy"></i>Fair Isle</li><li class="swatch"><i class="knit f-tartan"></i>Tartan</li><li class="swatch"><i class="knit f-tartan-g"></i>Green tartan</li><li class="swatch"><i class="knit f-buffalo"></i>Buffalo plaid</li><li class="swatch"><i class="knit f-gingham k-green"></i>Gingham</li><li class="swatch"><i class="knit f-quilt k-ice"></i>Quilting</li><li class="swatch"><i class="knit f-cord k-gold"></i>Corduroy</li><li class="swatch"><i class="knit f-velvet k-plum"></i>Velvet</li><li class="swatch"><i class="knit f-burlap k-tan"></i>Burlap</li><li class="swatch"><i class="knit f-herring k-brown"></i>Herringbone</li><li class="swatch"><i class="knit f-sherpa k-white"></i>Sherpa</li><li class="swatch"><i class="knit f-felt k-green"></i>Felt</li></ul>
    <p class="muted small">Every fabric is a tiny repeating SVG or gradient laid over a flat color, so any fabric can be dyed any color and none of them is a photo. Point at a swatch or a movie card and the cloth ripples. The big panels have slow folds of light drifting across them, and the knitted band in the home page hero sways.</p>
  </section>
  <section class="sec spec" aria-labelledby="sy-1">${head('', '<span id="sy-1">Color</span>')}
    <ul class="sw">${sw.map(([v, n, use]) => `<li><i style="background:var(${v})"></i><span>${n}<code>${v}</code><code>${use}</code></span></li>`).join('')}</ul>
    <p class="muted small">Three sweaters share these names: Evergreen (default), Cranberry and Cream (the light one). Seven knit colorways (<code>.cw0</code> to <code>.cw6</code>) dress the title plates and movie pages.</p>
  </section>
  <section class="sec spec" aria-labelledby="sy-2">${head('', '<span id="sy-2">Fabric and type</span>')}
    <div class="demo">
      <div class="knit" style="width:210px;height:130px;border-radius:26px;display:grid;place-items:center"><b class="stitch" style="font:700 34px var(--display)">Knit</b></div>
      <div class="knit hem" style="--k:#0E6B3B;position:relative;width:210px;height:130px;border-radius:26px;display:grid;place-items:center;overflow:hidden"><b class="stitch" style="font:700 30px var(--display)">Ribbed hem</b></div>
      <div class="pillow" style="width:210px;height:130px;display:grid;place-items:center"><b style="font:650 24px var(--display)">Felt pillow</b></div>
    </div>
    <div class="pillow" style="display:grid;gap:14px">
      <div><span class="kv">Embroidery · Fredoka 700 with a satin-stitch fill · headlines only</span><p class="stitch" style="font:700 clamp(34px,6vw,60px)/1 var(--display)">Every Christmas movie</p></div>
      <div><span class="kv">Heading · Fredoka 650</span><h2>Top of the tree</h2></div>
      <div><span class="kv">Body · Outfit 400 · 16px / 1.55</span><p>One Picks Score, and where to stream each one in the US.</p></div>
      <div><span class="kv">Note · Grand Hotel · short asides only</span><p class="note">211 new this season</p></div>
    </div>
    <p class="muted small">The knit is one 12 by 8 pixel SVG tile laid over a flat color. The embroidery is live text with a striped fill, so it stays selectable and readable by screen readers.</p>
  </section>
  <section class="sec spec" aria-labelledby="sy-5">${head('', '<span id="sy-5">Components</span>')}
    <div class="pillow spec">
      <div><span class="kv">.pc poster card · score patch, Top pick patch (gold), NEW tag, rank button, loading</span>
        <ul class="demo" style="padding:18px 0 0;align-items:start">${[card(sample), card(s2), s3 ? card(s3) : '', card(M.get(D.order.hallmark[0]), { rank: 1, stars: 1 })].map(c => c.replace('<li>', '<li style="width:150px">')).join('')}<li style="width:150px" class="skel" aria-label="Loading"><span class="mat"></span><div class="l" style="width:80%"></div><div class="l" style="width:50%"></div></li></ul></div>
      <div><span class="kv">.btn · .btn.red · .btn.gold · press them</span><div class="demo"><button class="btn red" type="button">Stream on Prime Video</button><button class="btn" type="button">${icon('i-play')}Watch trailer</button><button class="btn gold" type="button" data-unwrap>Unwrap a pick</button></div></div>
      <div><span class="kv">.tag sew-on label · off, on, gold</span><div class="demo">${tagBtn('demo', 'Cozy', false)}${tagBtn('demo', 'Hallmark', true)}<span class="tag gold">Secretly Christmas</span><span class="luggage">Scheduled to leave Max Jan 1</span></div></div>
      <div><span class="kv">.tix service pill</span>${tickets(['hulu', 'netflix'])}</div>
      <div><span class="kv">.patch · .bigpatch · .gauges</span><div class="demo"><div class="bigpatch"><b>67</b></div><div class="bigpatch top"><b>85</b><small>Top pick</small>${toy('star')}</div><ul class="gauges" style="flex:1;min-width:220px"><li><span>Audience</span><span class="track"><span class="rib" style="--v:67"></span></span><b>67</b></li><li><span>Critics</span><span class="track"><span class="rib" style="--v:77;--c:#1FA35A"></span></span><b>77</b></li></ul></div></div>
    </div>
  </section>
  <section class="sec spec" aria-labelledby="sy-4">${head('', '<span id="sy-4">Motion</span>')}
    <div class="tablewrap"><table class="tok"><thead><tr><th>Token</th><th>Value</th><th>Used for</th></tr></thead><tbody>
      <tr><td><code>--t-press</code></td><td>110ms</td><td>Buttons sink onto their edge</td></tr>
      <tr><td><code>--t-pop</code></td><td>260ms</td><td>Cards hop, patches spin, toys wiggle</td></tr>
      <tr><td><code>--t-settle</code></td><td>520ms</td><td>Sheets rise, the score patch stamps in</td></tr>
      <tr><td><code>--bounce</code></td><td>cubic-bezier(.3,1.6,.5,1)</td><td>Anything soft: a small overshoot, like a squeeze</td></tr>
    </tbody></table></div>
  </section>
</div>`;
}

function notes() {
  return `
<div class="wrap">
  <div class="pagehead"><h1 class="stitch">Design notes</h1><p>Direction four, after the first three missed. Built from two references: a knitted sweater with embroidered lettering, and a deep green app full of plump 3D toys.</p></div>
  <div class="prose">
    <h2>The idea</h2>
    <p><b>Sweater Weather.</b> The site is a Christmas fabric box and the toys that fell out of the stocking. Panels are knit, cable, corduroy, velvet and quilting; movie cards and list tiles each get their own cloth, from tartan to Fair Isle; titles sit on sewn-in labels, headlines are embroidered, scores are sew-on patches, buttons are chunky and sink when pressed, and 3D toys sit on the corners of things.</p>
    <h2>What carries the fun</h2>
    <ul>
      <li><b>The toys.</b> A popcorn bucket, a Santa in cinema 3D glasses, a clapperboard, a retro TV for On TV now, a ticket for Where to stream. They float, wiggle when you point at them, and drift as you scroll.</li>
      <li><b>Shake the gift.</b> The red gift in the hero is a button. Tap it and it pops open to a random Top pick you can stream.</li>
      <li><b>Change sweater.</b> One button swaps the whole site between Evergreen, Cranberry and Cream.</li>
      <li><b>Let it snow.</b> A switch in the hero. It remembers your choice and only runs while the hero is on screen.</li>
      <li><b>Cloth that moves.</b> Slow folds of light drift over the big panels, the Fair Isle band in the hero sways, and a card’s fabric ripples when you point at it. All of it stops when reduced motion is on.</li>
      <li><b>Patches.</b> The Picks Score is a stitched patch that spins a little on hover and stamps in on the movie page.</li>
    </ul>
    <h2>How the 3D is done</h2>
    <p>The toys are real 3D models, built from simple shapes and rendered once to small transparent pictures. The page only shows pictures and moves them with CSS, so there is no 3D engine to download and nothing heavy running on a phone. Poster title plates use the same toys.</p>
    <h2>What stays the same</h2>
    <ul>
      <li>Every address, the catalog, the Picks Score, search, sort, filters, where to watch, credits and analytics.</li>
      <li>Movies are still the main thing on every card. Real posters go where the knit title plates are; the plates only stand in because this viewer blocks outside images.</li>
      <li>No cookies, no ads, no new services.</li>
    </ul>
    <h2>Risks to check before building it for real</h2>
    <ul>
      <li><b>Real posters on saturated felt.</b> Untested here. Busy posters next to busy fabric may need the calmer felt, not the knit, behind grids.</li>
      <li><b>Weight.</b> The toys add about /*TOYKB*/ KB in total. On the real site each would be its own small file, loaded only where it is used.</li>
      <li><b>Embroidered text</b> uses a clipped background. It falls back to plain cream text where that is not supported, and it is used on headlines only.</li>
      <li><b>This prototype needs JavaScript</b> to stand in for separate pages. The real pages would stay static and work with it off.</li>
      <li><b>Color contrast</b> has been eyeballed, not measured, in all three sweaters.</li>
    </ul>
    <h2>Left out on purpose</h2>
    <ul>
      <li>Live 3D in the browser, sound, intro animations, anything that takes over scrolling.</li>
      <li>Snow over the content. It stays in the hero.</li>
      <li>Service logos. Names are set in type.</li>
      <li>Accounts, watchlists or anything that needs a cookie or a backend.</li>
    </ul>
  </div>
</div>`;
}

/* ---------- router ---------- */
const TITLES = { home: 'North Pole Picks', browse: 'Browse', lists: 'Lists', new: 'New for 2026', wrapped: 'Christmas Movie Wrapped', system: 'Tokens and toy box', notes: 'Design notes' };
let lastId = null, viaLink = false;
const scrollMemo = new Map();
let current = '';
function route() { return (location.hash || '#home').slice(1) || 'home'; }
function view(r) {
  if (r === 'home') return [home(), 'home'];
  if (r === 'browse') return [browse(), 'browse'];
  if (r === 'lists') return [lists(), 'lists'];
  if (r === 'new') return [newPage(), 'new'];
  if (r === 'wrapped') return [wrapped(), ''];
  if (r === 'system') return [system(), ''];
  if (r === 'notes') return [notes(), ''];
  if (r.startsWith('movie-')) return [movie(r.slice(6)), ''];
  if (COLLECTIONS[r]) return [collection(r), 'lists'];
  if (STUBS[r]) { const [t, b, p, o] = STUBS[r]; return [placard(t, b, LIVE + p, 'Open it on the live site', o), r]; }
  return [placard('Page not found', 'That address is not part of this prototype.', '#home', 'Go home'), ''];
}
function preset(r) {
  // every other list or service link lands on Browse with that filter applied
  let m;
  if ((m = r.match(/^best-(\d{4})s$/))) { S.tags.clear(); S.svcs.clear(); S.decade = +m[1]; S.q = ''; return true; }
  if ((m = r.match(/^best-(.+)$/)) && !COLLECTIONS[r]) { S.tags.clear(); S.svcs.clear(); S.decade = 0; S.q = ''; if (TAG[m[1]]) S.tags.add(m[1]); S.sort = 'picks'; return true; }
  if ((m = r.match(/^streaming-(.+)$/)) && !COLLECTIONS[r] && SVC[m[1]]) { S.tags.clear(); S.decade = 0; S.q = ''; S.svcs = new Set([m[1]]); S.sort = 'picks'; return true; }
  return false;
}
function render() {
  let r = route();
  if (preset(r)) { history.replaceState(null, '', '#browse'); r = 'browse'; }
  const [html, nav] = view(r);
  main.innerHTML = html;
  current = r;
  document.body.dataset.top = main.firstElementChild && main.firstElementChild.classList.contains('cover') ? 'cover' : '';
  document.querySelectorAll('[data-nav]').forEach(a => a.dataset.nav === nav ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  const mid = r.startsWith('movie-') ? r.slice(6) : null;
  document.title = (mid && M.get(mid) ? `${M.get(mid).t} (${M.get(mid).y})` : TITLES[r] || (main.querySelector('h1') || {}).textContent || 'North Pole Picks') + (r === 'home' ? ' sweater weather' : ' · North Pole Picks');
  if (r === 'browse') { document.getElementById('sort').value = S.sort; paintGrid(); }
  if (!mid && lastId) { const a = main.querySelector(`a.pc[data-id="${lastId}"] .mat`); if (a) a.style.viewTransitionName = 'poster'; }
  const y = !viaLink && scrollMemo.has(r) ? scrollMemo.get(r) : 0;
  window.scrollTo(0, y);
  lastId = mid;
  viaLink = false;
  observeHero();
  countUp();
}
function navigate() {
  document.querySelectorAll('dialog[open]').forEach(d => d.close());
  scrollMemo.set(current, window.scrollY);
  if (document.startViewTransition && !reduce.matches) {
    const vt = document.startViewTransition(render);
    vt.finished.finally(() => main.querySelectorAll('a.pc .mat').forEach(el => el.style.viewTransitionName = ''));
  } else render();
  main.focus({ preventScroll: true });
}
addEventListener('hashchange', navigate);

/* ---------- small behaviors ---------- */
let heroObs;
function observeHero() {
  if (heroObs) heroObs.disconnect();
  const hero = document.getElementById('hero');
  if (!hero || !('IntersectionObserver' in window)) return;
  heroObs = new IntersectionObserver(es => es.forEach(e => hero.classList.toggle('live', e.isIntersecting)));
  heroObs.observe(hero);
}
function countUp() {
  const el = main.querySelector('[data-count]');
  if (!el || reduce.matches) return;
  const to = +el.dataset.count, t0 = performance.now() + 250;
  const step = t => { const p = Math.min(1, Math.max(0, (t - t0) / 600)); el.textContent = Math.round(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(step); };
  el.textContent = '0'; requestAnimationFrame(step);
}
const SWEATERS = ['evergreen', 'cranberry', 'cream'];
function theme() {
  const cur = document.documentElement.dataset.sweater || 'evergreen';
  const next = SWEATERS[(SWEATERS.indexOf(cur) + 1) % SWEATERS.length];
  const apply = () => { document.documentElement.dataset.sweater = next; };
  if (document.startViewTransition && !reduce.matches) document.startViewTransition(apply); else apply();
  try { localStorage.setItem('npp-sweater', next); } catch (e) {}
}
try { const t = localStorage.getItem('npp-sweater'); if (SWEATERS.includes(t)) document.documentElement.dataset.sweater = t; } catch (e) {}

const unwrapDlg = document.getElementById('unwrap');
function unwrap() {
  const pool = FULL.filter(m => m.tp && m.w.length);
  const m = pool[Math.floor(Math.random() * pool.length)];
  unwrapDlg.classList.remove('open');
  document.getElementById('unwrap-inside').innerHTML = `<span class="art" style="display:block">${mat(m)}${seal(m)}</span>`;
  document.getElementById('unwrap-reveal').innerHTML = `<h2 style="font-size:26px">${esc(m.t)}</h2><p>${esc(meta(m))} · ${esc(svcLine(m))}</p><div class="acts" style="justify-content:center"><a class="btn red" href="#movie-${m.id}" data-close>See where to watch</a><button class="btn" type="button" data-unwrap>Wrap another</button></div>`;
  if (!unwrapDlg.open) unwrapDlg.showModal();
}

document.addEventListener('click', e => {
  const t = e.target.closest('a,button');
  if (!t) return;
  if (t.matches('[data-skip]')) { e.preventDefault(); main.focus(); return; }
  if (t.matches('[data-theme-toggle]')) return theme();
  if (t.matches('[data-unwrap]')) return unwrap();
  if (t.matches('[data-snow]')) { snowOn = !snowOn; t.setAttribute('aria-pressed', snowOn); const sn = main.querySelector('.snow'); if (sn) sn.hidden = !snowOn; try { localStorage.setItem('npp-snow', snowOn ? 'on' : 'off'); } catch (e) {} return; }
  if (t.matches('[data-tear]')) { unwrapDlg.classList.add('open'); const b = unwrapDlg.querySelector('.reveal a'); if (b) setTimeout(() => b.focus(), 500); return; }
  if (t.matches('[data-close]')) { const d = t.closest('dialog'); if (d) d.close(); }
  if (t.matches('[data-back]') && history.length > 1 && current.startsWith('movie-')) { e.preventDefault(); history.back(); return; }
  if (t.matches('[data-scroll]')) { const el = document.getElementById(t.dataset.scroll); if (el) el.scrollIntoView({ behavior: reduce.matches ? 'auto' : 'smooth', block: 'start' }); return; }
  if (t.matches('[data-open-filters]')) return document.getElementById('filters').showModal();
  if (t.matches('[data-tag]') && t.dataset.tag !== 'demo') { S.tags.has(t.dataset.tag) ? S.tags.delete(t.dataset.tag) : S.tags.add(t.dataset.tag); return paintGrid(); }
  if (t.matches('[data-tag]')) { t.setAttribute('aria-pressed', t.getAttribute('aria-pressed') !== 'true'); return; }
  if (t.matches('[data-svc]')) { S.svcs.has(t.dataset.svc) ? S.svcs.delete(t.dataset.svc) : S.svcs.add(t.dataset.svc); return paintGrid(); }
  if (t.matches('[data-remove]')) { const [k, v] = t.dataset.remove.split(':'); k === 'svc' ? S.svcs.delete(v) : k === 'tag' ? S.tags.delete(v) : (S.decade = 0); return paintGrid(); }
  if (t.matches('[data-clear]')) { S.tags.clear(); S.svcs.clear(); S.decade = 0; S.q = ''; const q = document.getElementById('q'); if (q) q.value = ''; return paintGrid(); }
  if (t.matches('[data-dense]')) { S.dense = t.dataset.dense === 'true'; return paintGrid(); }
  if (t.matches('[data-row]')) { const row = t.closest('section').querySelector('.row'); if (row) row.scrollBy({ left: +t.dataset.row * row.clientWidth * .8, behavior: reduce.matches ? 'auto' : 'smooth' }); return; }
  if (t.matches('[data-door]')) { t.setAttribute('aria-expanded', t.getAttribute('aria-expanded') !== 'true'); return; }
  if (t.matches('[data-open-doors]')) { main.querySelectorAll('[data-door]').forEach(d => d.setAttribute('aria-expanded', 'true')); return; }
  if (t.matches('[data-focus-search]')) { viaLink = true; setTimeout(() => { const q = document.getElementById('q'); if (q) q.focus(); }, 380); if (current === 'browse') e.preventDefault(); return; }
  if (t.matches('a[href^="#"]')) {
    viaLink = true;
    main.querySelectorAll('a.pc .mat').forEach(el => el.style.viewTransitionName = '');
    if (t.matches('a.pc')) { const big = main.querySelector('.big .mat'); if (big) big.style.viewTransitionName = ''; t.querySelector('.mat').style.viewTransitionName = 'poster'; }
    if (t.getAttribute('href') === location.hash) { e.preventDefault(); window.scrollTo({ top: 0, behavior: reduce.matches ? 'auto' : 'smooth' }); }
  }
});
document.addEventListener('input', e => {
  if (e.target.id === 'q') { S.q = e.target.value; paintGrid(); }
});
document.addEventListener('change', e => {
  if (e.target.id === 'sort') { S.sort = e.target.value; paintGrid(); }
});
document.addEventListener('submit', e => {
  const f = e.target.closest('[data-search-form]');
  if (!f) return;
  e.preventDefault();
  S.q = f.q.value; S.tags.clear(); S.svcs.clear(); S.decade = 0;
  viaLink = true; location.hash = '#browse';
});
// dialogs close on backdrop click
document.addEventListener('click', e => { if (e.target.tagName === 'DIALOG') e.target.close(); });
// real posters, where the viewer allows outside images; otherwise the paper plate stays
document.addEventListener('load', e => { if (e.target.tagName === 'IMG' && e.target.closest('.mat')) e.target.classList.add('ok'); }, true);
document.addEventListener('error', e => { if (e.target.tagName === 'IMG' && e.target.closest('.mat')) e.target.remove(); }, true);
// pointer tilt on the big poster (fine pointers only)
if (matchMedia('(hover:hover) and (pointer:fine)').matches) {
  document.addEventListener('pointermove', e => {
    const big = e.target.closest && e.target.closest('[data-tilt]');
    if (!big || reduce.matches) return;
    const r = big.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    const matEl = big.querySelector('.mat');
    matEl.style.setProperty('--ry', `${(x - .5) * 10}deg`); matEl.style.setProperty('--rx', `${(.5 - y) * 8}deg`);
    matEl.style.setProperty('--mx', `${x * 100}%`); matEl.style.setProperty('--my', `${y * 100}%`);
  });
  document.addEventListener('pointerout', e => { const big = e.target.closest && e.target.closest('[data-tilt]'); if (big && !big.contains(e.relatedTarget)) { const m = big.querySelector('.mat'); m.style.setProperty('--rx', '0deg'); m.style.setProperty('--ry', '0deg'); } });
}
render();
})();
