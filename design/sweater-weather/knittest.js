const { chromium } = require('playwright');
const enc = s => "url(\"data:image/svg+xml," + s.replace(/#/g,'%23').replace(/</g,'%3C').replace(/>/g,'%3E').replace(/"/g,"'") + "\")";
const V = (w,h,o) => {
  const dys = [-2*h,-h,0,h,2*h];
  const leg = (dy,k) => { const t=[o.x1, dy+o.y1], b=[o.x2, dy+o.y1+o.len]; return k<0 ? `M${t[0]} ${t[1]}L${b[0]} ${b[1]}` : `M${w-t[0]} ${t[1]}L${w-b[0]} ${b[1]}`; };
  const legs = dys.map(dy => leg(dy,-1)+leg(dy,1)).join('');
  const hi = dys.map(dy => `M${o.x1-o.sw*.22} ${dy+o.y1+.4}L${o.x1-o.sw*.22+(o.x2-o.x1)*.5} ${dy+o.y1+o.len*.5}M${w-o.x1-o.sw*.22} ${dy+o.y1+.4}L${w-o.x1-o.sw*.22-(o.x2-o.x1)*.5} ${dy+o.y1+o.len*.5}`).join('');
  const lo = dys.map(dy => `M${o.x2-.6} ${dy+o.y1+o.len-.2}h1.2M${w-o.x2-.6} ${dy+o.y1+o.len-.2}h1.2`).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><mask id="m"><rect width="${w}" height="${h}" fill="#fff"/><path d="${legs}" stroke="#000" stroke-width="${o.sw}" stroke-linecap="round"/></mask><rect width="${w}" height="${h}" fill="#000" fill-opacity="${o.d}" mask="url(#m)"/><path d="${lo}" stroke="#000" stroke-opacity="${o.sh}" stroke-width="${o.sw*.9}" stroke-linecap="round" fill="none"/><path d="${hi}" stroke="#fff" stroke-opacity="${o.hl}" stroke-width="${o.sw*.3}" stroke-linecap="round" fill="none"/></svg>`;
};
const variants = {
  A: V(12,9,{x1:2.9,x2:4.1,y1:0,len:8.2,sw:4.8,d:.42,sh:.12,hl:.16}),
  B: V(14,10,{x1:3.3,x2:4.9,y1:0,len:9,sw:5.4,d:.45,sh:.13,hl:.18}),
  C: V(10,8,{x1:2.4,x2:3.5,y1:0,len:7.2,sw:4,d:.42,sh:.12,hl:.16}),
  D: V(16,12,{x1:3.7,x2:5.7,y1:0,len:11,sw:6.2,d:.48,sh:.14,hl:.2}),
};
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 520 }, deviceScaleFactor: 2 });
  const cols = ['#B3122B', '#0E6B3B', '#F1E4C8'];
  const css = Object.entries(variants).map(([k, v]) => cols.map((c, i) => `.${k}${i}{height:165px;padding:8px;background:${enc(v)},linear-gradient(180deg,rgba(255,255,255,.06),rgba(0,0,0,.1)),${c};background-color:${c}}`).join('')).join('');
  await p.setContent(`<style>${css}</style><body style="margin:0;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;background:#222;font:14px sans-serif;color:#fff">${Object.keys(variants).map(k => `<div>${cols.map((c, i) => `<div class="${k}${i}">${k}</div>`).join('')}</div>`).join('')}</body>`);
  await p.screenshot({ path: 'shots/knit.png' });
  require('fs').writeFileSync('knit-variants.json', JSON.stringify(Object.fromEntries(Object.entries(variants).map(([k, v]) => [k, enc(v)]))));
  await b.close();
})();
