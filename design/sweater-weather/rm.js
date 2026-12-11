const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 430, height: 932 }, reducedMotion: 'reduce' })).newPage();
  await p.goto('file://' + __dirname + '/dist/index.html#home'); await p.waitForTimeout(1200);
  console.log('reduced-motion running animations:', await p.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length), 'snow visible:', await p.evaluate(() => getComputedStyle(document.querySelector('.snow')).display));
  await b.close(); })();
