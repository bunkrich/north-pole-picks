const { chromium } = require('playwright');
// usage: node sw.js <sweater> <m|d> <route> <y> <name>
(async () => { const b = await chromium.launch(); const jobs = JSON.parse(process.argv[2]);
  for (const [sw, k, r, y, name, act] of jobs) { const sz = { m: [430, 932], d: [1440, 900], i: [1180, 820], w: [1920, 1080] }[k];
    const ctx = await b.newContext({ viewport: { width: sz[0], height: sz[1] }, deviceScaleFactor: +(process.argv[3] || 1), hasTouch: k === 'm' }); const p = await ctx.newPage();
    p.on('pageerror', e => console.log('PAGEERROR', name, e.message));
    await p.addInitScript(s => { try { localStorage.setItem('npp-sweater', s); } catch (e) {} }, sw);
    await p.goto('file://' + __dirname + '/dist/index.html#' + r); await p.waitForTimeout(1300);
    if (act === 'doors') await p.click('[data-open-doors]');
    if (act === 'unwrap') { await p.click('.hs-gift'); await p.waitForTimeout(700); }
    if (act === 'unwrap2') { await p.click('.hs-gift'); await p.waitForTimeout(500); await p.click('[data-tear]'); await p.waitForTimeout(1100); }
    if (act === 'sheet') { await p.click('[data-open-filters]'); await p.waitForTimeout(500); const c = await p.$$('dialog[open] .tag'); await c[0].click(); await c[19].click(); await p.waitForTimeout(700); }
    await p.evaluate(v => window.scrollTo(0, v), y); await p.waitForTimeout(900);
    await p.screenshot({ path: `shots/${name}.png` });
    const o = await p.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]); if (o[0] !== o[1]) console.log('OVERFLOW', name, o);
    await ctx.close(); }
  await b.close(); })();
