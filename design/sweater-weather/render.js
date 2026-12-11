const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
(async () => {
  const only = process.argv.slice(2);
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--enable-webgl'] });
  const p = await b.newPage();
  p.on('pageerror', e => console.log('PAGEERROR', e.message)); p.on('console', m => { if (m.type() === 'error' || m.type()==='warning') console.log(m.type(), m.text().slice(0, 300)); });
  await p.route('http://knit.local/**', r => {
    const u = new URL(r.request().url()).pathname; const f = u.startsWith('/three/') ? path.join(__dirname, 'node_modules', u) : path.join(__dirname, 'render', u === '/' ? 'index.html' : u);
    if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: 'nf' });
    r.fulfill({ body: fs.readFileSync(f), contentType: f.endsWith('.html') ? 'text/html' : 'text/javascript' });
  });
  await p.goto('http://knit.local/'); await p.waitForFunction('window.ready', null, { timeout: 60000 });
  const names = (await p.evaluate('window.modelNames')).filter(n => !only.length || only.includes(n));
  fs.mkdirSync('obj', { recursive: true }); const meta = fs.existsSync('obj/meta.json') ? JSON.parse(fs.readFileSync('obj/meta.json')) : {};
  for (const n of names) {
    const r = await p.evaluate(n => window.renderOne(n), n);
    fs.writeFileSync(`obj/${n}.webp`, Buffer.from(r.webp.split(',')[1], 'base64')); fs.writeFileSync(`obj/${n}.png`, Buffer.from(r.png.split(',')[1], 'base64'));
    meta[n] = { w: r.w, h: r.h }; console.log(n, r.w, r.h, Math.round(r.webp.length * 0.75 / 1024) + 'KB');
  }
  fs.writeFileSync('obj/meta.json', JSON.stringify(meta));
  // contact sheet
  const all = Object.keys(meta);
  const html = `<body style="margin:0;background:#175238;display:grid;grid-template-columns:repeat(5,1fr);gap:8px;padding:12px;font:12px sans-serif;color:#fff">${all.map(n => `<figure style="margin:0;text-align:center"><img src="data:image/png;base64,${fs.readFileSync(`obj/${n}.png`).toString('base64')}" style="width:100%;height:230px;object-fit:contain">${n}</figure>`).join('')}</body>`;
  const s = await b.newPage({ viewport: { width: 1300, height: 1040 } }); await s.setContent(html); await s.screenshot({ path: 'obj/sheet.png', fullPage: true });
  await b.close();
})();
