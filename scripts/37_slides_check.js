// Opens docs/slides/index.html offline (file://) in headless Chromium at 1920x1080, advances with the ARROW KEYS only,
// screenshots every slide in its final state, and reports: fragments revealed per slide, KaTeX errors, content overflow,
// and any network request to a non-file URL (must be none). Usage (from the repo root):
//   NODE_PATH=<dir with playwright> PLAYWRIGHT_BROWSERS_PATH=<dir> LD_LIBRARY_PATH=<dir with the four libs> node scripts/37_slides_check.js <outdir> [--pdf <file.pdf>]
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
const pdfIdx = process.argv.indexOf('--pdf'); const pdfOut = pdfIdx > 0 ? process.argv[pdfIdx + 1] : null;
const url = 'file://' + path.resolve('docs/slides/index.html');
(async () => {
  const b = await chromium.launch({ headless: true });
  const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const external = []; page.on('request', r => { if (!r.url().startsWith('file://') && !r.url().startsWith('data:')) external.push(r.url()); });
  const errs = []; page.on('pageerror', e => errs.push(String(e).slice(0, 200))); page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 200)); });
  await page.goto(url, { waitUntil: 'load' }); await page.waitForTimeout(2500);
  const total = await page.evaluate(() => Reveal.getTotalSlides());
  console.log('slides:', total);
  const report = [];
  for (let i = 0; i < total; i++) {
    const frag = await page.evaluate(() => { const s = Reveal.getCurrentSlide(); return s.querySelectorAll('.fragment').length; });
    let presses = 0;
    for (;;) {   // advance fragments with the right arrow until the slide changes
      const before = await page.evaluate(() => Reveal.getSlidePastCount() + ':' + (Reveal.getIndices().f ?? -1));
      if (await page.evaluate(() => !Reveal.availableFragments().next)) break;
      await page.keyboard.press('ArrowRight'); presses++; await page.waitForTimeout(250);
      const after = await page.evaluate(() => Reveal.getSlidePastCount() + ':' + (Reveal.getIndices().f ?? -1));
      if (before === after) break;
    }
    await page.waitForTimeout(1900);
    const info = await page.evaluate(() => {
      const s = Reveal.getCurrentSlide(); const r = s.getBoundingClientRect();
      const bad = []; s.querySelectorAll('*').forEach(e => { const q = e.getBoundingClientRect(); if (q.width > 0 && (q.right > r.right + 2 || q.bottom > r.bottom + 2 || q.left < r.left - 2)) bad.push(e.tagName + '.' + (e.className && e.className.baseVal === undefined ? e.className : '') + ' ' + Math.round(q.bottom) + 'px'); });
      const src = s.querySelector('.src'); let overlap = 0;
      if (src) { const sr = src.getBoundingClientRect(); s.querySelectorAll('*').forEach(e => { if (src.contains(e) || e === src) return; const q = e.getBoundingClientRect(); if (q.height > 0 && q.width > 0 && !e.querySelector('*') && q.bottom > sr.top + 4 && q.top < sr.bottom) overlap++; }); }
      return { katex: s.querySelectorAll('.katex').length, katexErr: s.querySelectorAll('.katex-error').length, overflow: bad.slice(0, 4), overlapWithSource: overlap,
               scrollOver: s.scrollHeight - s.clientHeight, notes: !!s.querySelector('aside.notes'), id: s.id };
    });
    await page.screenshot({ path: path.join(out, `slide_${String(i + 1).padStart(2, '0')}.png`) });
    report.push({ slide: i + 1, id: info.id, fragments: frag, arrowPresses: presses, ...info });
    if (i < total - 1) { await page.keyboard.press('ArrowRight'); await page.waitForTimeout(600); }
  }
  for (const r of report) console.log(JSON.stringify(r));
  console.log('external requests:', external.length ? external : 'none', '| page errors:', errs.length ? errs : 'none');
  if (pdfOut) {
    const p2 = await b.newPage({ viewport: { width: 1920, height: 1080 } });
    await p2.goto(url + '?print-pdf', { waitUntil: 'load' }); await p2.waitForTimeout(4000);
    await p2.pdf({ path: pdfOut, width: '1920px', height: '1080px', printBackground: true, preferCSSPageSize: true });
    console.log('pdf written', pdfOut);
  }
  await b.close();
})().catch(e => { console.error(String(e).slice(0, 800)); process.exit(1); });
