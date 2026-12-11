const { chromium } = require('playwright'); const fs = require('fs');
const enc = s => 'url("data:image/svg+xml,' + s.replace(/\s+/g, ' ').replace(/#/g, '%23').replace(/</g, '%3C').replace(/>/g, '%3E').replace(/"/g, "'") + '")';
const svg = (w, h, body, extra = '') => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" ${extra}>${body}</svg>`;
const twill = `<pattern id="t" width="4" height="4" patternUnits="userSpaceOnUse"><path d="M-1 1l2-2M0 4l4-4M3 5l2-2" stroke="#000" stroke-opacity=".2" stroke-width="1"/><path d="M-1 3l4-4M1 5l4-4" stroke="#fff" stroke-opacity=".07" stroke-width="1"/></pattern>`;
const F = {};
F.knit = JSON.parse(fs.readFileSync('knit-variants.json'))['B'];
// cable knit: two mirrored columns of slanted stitches (a plait) between purl ribs. overlay.
{ const w = 40, h = 10, dys = [-20, -10, 0, 10, 20];
  const caps = dys.map(d => `M9.500 ${9.500 + d}L17 ${0.500 + d}M30.500 ${9.500 + d}L23 ${0.500 + d}`).join('');
  const hi = dys.map(d => `M9 ${7.800 + d}L14.500 ${1.200 + d}M28.500 ${8.800 + d}L23.500 ${2.800 + d}`).join('');
  F.cable = enc(svg(w, h, `<mask id="m"><rect x="5" width="30" height="${h}" fill="#fff"/><path d="${caps}" stroke="#000" stroke-width="5.200" stroke-linecap="round"/></mask><rect x="5" width="30" height="${h}" fill="#000" fill-opacity=".4" mask="url(#m)"/><path d="${hi}" stroke="#fff" stroke-opacity=".2" stroke-width="1.400" stroke-linecap="round" fill="none"/><path d="M5.500 0v${h}M34.500 0v${h}" stroke="#000" stroke-opacity=".3" stroke-width="1.400"/><path d="M0.800 2.500h3.200M0.800 7.500h3.200M36 2.500h3.200M36 7.500h3.200" stroke="#000" stroke-opacity=".2" stroke-width="2.600" stroke-linecap="round"/><path d="M0.800 1.800h3.200M0.800 6.800h3.200M36 1.800h3.200M36 6.800h3.200" stroke="#fff" stroke-opacity=".16" stroke-width="1" stroke-linecap="round"/>`)); }
// fair isle: colour cells on the same 14x10 grid as the knit stitch, so the knit overlay lines up
const fair = (rows, cols) => { const cw = 14, ch = 10, W = rows[0].length * cw; let b = '';
  rows.forEach((r, y) => { let x = 0; while (x < r.length) { const c = r[x]; let n = 1; while (x + n < r.length && r[x + n] === c) n++; if (cols[c]) b += `<rect x="${x * cw}" y="${y * ch}" width="${n * cw}" height="${ch}" fill="${cols[c]}"/>`; x += n; } });
  return [enc(svg(W, rows.length * ch, b, 'shape-rendering="crispEdges"')), W, rows.length * ch]; };
const zig = ['X...X...', '.X.X.X.X', '..X...X.'], flake = ['...X....', '.X.X.X..', '..XXX...', 'XXX.XXX.', '..XXX...', '.X.X.X..', '...X....'], tree = ['...o....', '..ooo...', '.ooooo..', '...o....'];
const full = ['oooooooo', '........', ...zig, '........', ...flake, '........', ...zig.slice().reverse(), '........', 'oooooooo', '........', ...tree, '........'];
[F.fairisle] = fair(full, { X: '#FFF6E4', o: '#E8A91C' });
const band = ['oooooooo', '........', ...flake, '........', 'oooooooo'];
const bnd = fair(band, { X: '#FFF6E4', o: '#F2B632' }); F.fiband = bnd[0]; F._fibandH = bnd[2];
// tartans: opaque
const tartan = (base, bands) => { const S = 96; const v = bands.map(([p, w, c, o]) => `<rect x="${p}" width="${w}" height="${S}" fill="${c}" fill-opacity="${o}"/>`).join(''), hz = bands.map(([p, w, c, o]) => `<rect y="${p}" height="${w}" width="${S}" fill="${c}" fill-opacity="${o}"/>`).join('');
  return enc(svg(S, S, `${twill}<rect width="${S}" height="${S}" fill="${base}"/>${v}${hz}<rect width="${S}" height="${S}" fill="url(#t)"/>`)); };
F.tartan = tartan('#B3122B', [[0, 24, '#0B4D2C', .62], [34, 8, '#15233F', .6], [52, 2.500, '#FFF6E4', .8], [64, 8, '#15233F', .6], [80, 2.500, '#F2C230', .85], [90, 6, '#0B4D2C', .62]]);
F.tartanGreen = tartan('#0E5A36', [[0, 26, '#0E1B38', .62], [36, 3, '#0A0F1A', .7], [48, 2.500, '#F2C230', .85], [60, 3, '#0A0F1A', .7], [74, 12, '#0E1B38', .62], [90, 2.500, '#C8102E', .9]]);
F.buffalo = enc(svg(64, 64, `${twill}<rect width="64" height="64" fill="#C8102E"/><rect x="32" width="32" height="64" fill="#160808" fill-opacity=".55"/><rect y="32" width="64" height="32" fill="#160808" fill-opacity=".55"/><rect width="64" height="64" fill="url(#t)"/>`));
// gingham: overlay of white checks
F.gingham = enc(svg(28, 28, `${twill}<rect x="14" width="14" height="28" fill="#fff" fill-opacity=".5"/><rect y="14" width="28" height="14" fill="#fff" fill-opacity=".5"/><rect width="28" height="28" fill="url(#t)" opacity=".5"/>`));
// quilted: diamond seams with a puff in each diamond. overlay.
F.quilt = enc(svg(48, 48, `<radialGradient id="g"><stop offset="0" stop-color="#fff" stop-opacity=".2"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient><path d="M0 0L48 48M48 0L0 48M-24 24L24 72M24 -24L72 24M-24 24L24 -24M24 72L72 24" stroke="#000" stroke-opacity=".28" stroke-width="5" fill="none"/><path d="M0 0L48 48M48 0L0 48" stroke="#fff" stroke-opacity=".6" stroke-width="1.200" stroke-dasharray="3.200 2.800" fill="none"/>${[[24, 0], [0, 24], [48, 24], [24, 48]].map(([x, y]) => `<circle cx="${x}" cy="${y - 3}" r="15" fill="url(#g)"/>`).join('')}`));
// burlap / linen: a plain weave. overlay.
F.burlap = enc(svg(8, 8, `<path d="M0 2h8M0 6h8" stroke="#000" stroke-opacity=".16" stroke-width="2.200"/><path d="M2 0v8M6 0v8" stroke="#fff" stroke-opacity=".13" stroke-width="2.200"/><path d="M1 1h2v2H1zM5 5h2v2H5z" fill="#000" fill-opacity=".2"/><path d="M5 1h2v2H5zM1 5h2v2H1z" fill="#fff" fill-opacity=".14"/>`));
// herringbone tweed. overlay.
F.herring = enc(svg(16, 8, `<path d="M0 0L8 8M0 -4L8 4M0 4L8 12M8 8L16 0M8 4L16 -4M8 12L16 4" stroke="#000" stroke-opacity=".3" stroke-width="1.700" fill="none"/><path d="M0 -2L8 6M0 2L8 10M8 6L16 -2M8 10L16 2" stroke="#fff" stroke-opacity=".1" stroke-width="1.300" fill="none"/>`));
// sherpa / fleece: opaque, lit turbulence
F.sherpa = enc(svg(160, 160, `<filter id="f" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".09" numOctaves="3" seed="8" stitchTiles="stitch"/><feDiffuseLighting lighting-color="#fffdf6" surfaceScale="2.600" diffuseConstant="1.150"><feDistantLight azimuth="235" elevation="58"/></feDiffuseLighting></filter><rect width="160" height="160" filter="url(#f)"/>`));
// css-only fabrics
F.cord = 'repeating-linear-gradient(90deg,rgba(0,0,0,.3) 0 1.500px,rgba(255,255,255,.13) 1.500px 3.500px,rgba(255,255,255,0) 3.500px 6px,rgba(0,0,0,.14) 6px 8px)';
F.velvet = 'linear-gradient(112deg,rgba(255,255,255,.2),rgba(255,255,255,0) 26%,rgba(0,0,0,.26) 58%,rgba(255,255,255,.1) 86%,rgba(0,0,0,.12))';
fs.writeFileSync('fabrics.json', JSON.stringify(F));
(async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1320, height: 560 }, deviceScaleFactor: 2 });
  const sw = [['knit', '#B3122B'], ['cable', '#F4E9D2'], ['cable', '#0E6B3B'], ['fairisle', '#1F3157', 1], ['tartan', '#000'], ['tartanGreen', '#000'], ['buffalo', '#000'], ['gingham', '#0E7A3B'], ['quilt', '#BFDDE4'], ['quilt', '#1F3157'], ['burlap', '#C9A66B'], ['herring', '#6B5A4A'], ['sherpa', '#fff'], ['cord', '#DFA51F'], ['cord', '#0E6B3B'], ['velvet', '#5A1E3C'], ['velvet', '#B3122B'], ['fiband', '#B3122B', 1]];
  const css = sw.map(([n, c, k], i) => `.s${i}{background:${k ? F.knit + ',' : ''}${F[n]},${c};background-color:${c}}`).join('');
  await p.setContent(`<style>${css}div{height:270px;color:#fff;font:13px sans-serif;padding:6px;text-shadow:0 1px 2px #000}</style><body style="margin:0;display:grid;grid-template-columns:repeat(9,1fr);gap:4px;background:#222">${sw.map(([n], i) => `<div class="s${i}">${n}</div>`).join('')}</body>`);
  await p.screenshot({ path: 'shots/fabrics.png' }); await b.close(); })();
