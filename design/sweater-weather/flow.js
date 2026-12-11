const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const errs=[];
  const mk = async (w,h,scheme) => { const ctx = await b.newContext({viewport:{width:w,height:h}, colorScheme:scheme||'light', hasTouch:w<500}); const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message)); return p; };
  const url='file://'+__dirname+'/dist/index.html';
  let p = await mk(430,932);
  await p.goto(url+'#browse'); await p.waitForTimeout(1000);
  await p.click('[data-open-filters]'); await p.waitForTimeout(700);
  await p.click('#filters [data-svc="netflix"]'); await p.click('#filters [data-tag="comedy"]');
  await p.screenshot({path:'shots/f-sheet-m.png'});
  await p.click('#show-n'); await p.waitForTimeout(400);
  await p.click('.seg [data-dense="true"]'); await p.waitForTimeout(300);
  await p.screenshot({path:'shots/f-filtered-m.png'});
  console.log('count:', await p.textContent('#count'));
  await p.click('[data-clear]').catch(()=>{});
  await p.fill('#q','grinch'); await p.waitForTimeout(300);
  console.log('search grinch:', await p.textContent('#count'));
  // click through to a movie and back
  await p.click('#grid a.pc'); await p.waitForTimeout(900);
  console.log('hash', await p.evaluate(()=>location.hash), 'title', await p.title());
  await p.click('[data-back]'); await p.waitForTimeout(900);
  console.log('back hash', await p.evaluate(()=>location.hash), 'q kept:', await p.inputValue('#q'));
  // unwrap
  await p.goto(url+'#home'); await p.waitForTimeout(800);
  await p.click('[data-unwrap]'); await p.waitForTimeout(600);
  await p.screenshot({path:'shots/f-unwrap1-m.png'});
  await p.click('[data-tear]'); await p.waitForTimeout(1300);
  await p.screenshot({path:'shots/f-unwrap2-m.png'});
  // presets
  await p.goto(url+'#best-cozy'); await p.waitForTimeout(700);
  console.log('preset cozy ->', await p.evaluate(()=>location.hash), await p.textContent('#count'));
  await p.goto(url+'#streaming-netflix'); await p.waitForTimeout(700);
  console.log('preset netflix ->', await p.evaluate(()=>location.hash), await p.textContent('#count'));
  await p.goto(url+'#wrapped'); await p.waitForTimeout(700);
  await p.click('[data-door]'); await p.waitForTimeout(900);
  await p.screenshot({path:'shots/f-wrapped-m.png'});
  p = await mk(1440,900);
  for (const r of ['wrapped','system','notes','new','streaming-hulu','on-tv']) { await p.goto(url+'#'+r); await p.waitForTimeout(900); if(r==='wrapped'){await p.click('[data-open-doors]'); await p.waitForTimeout(900);} await p.screenshot({path:`shots/f-${r}-d.png`}); }
  await p.goto(url+'#notes'); await p.waitForTimeout(600); await p.evaluate(()=>window.scrollTo(0,700)); await p.waitForTimeout(700); await p.screenshot({path:'shots/f-notes2-d.png'});
  await p.goto(url+'#system'); await p.waitForTimeout(600); await p.evaluate(()=>window.scrollTo(0,1750)); await p.waitForTimeout(700); await p.screenshot({path:'shots/f-system2-d.png'});
  console.log('errors:', errs);
  await b.close();
})();
