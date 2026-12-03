// Checks docs/slides/slides_graphic.html offline (file://) in headless Chromium at 1920x1080.
// 1) Steps through every slide with the RIGHT ARROW only and captures a frame at every build step (overflow check per step).
// 2) Steps back once with the LEFT ARROW on every slide that has builds (back navigation check).
// 3) Opens with prefers-reduced-motion: reduce and checks that every fragment is visible and every mask hidden.
// 4) Optional: --pdf <file> writes the print layout (final state of every slide).
// Usage (from the repo root): NODE_PATH=<dir with playwright> PLAYWRIGHT_BROWSERS_PATH=<dir> LD_LIBRARY_PATH=<libs> node scripts/54_slides_graphic_check.js <outdir> [--pdf <file.pdf>]
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
const pdfIdx = process.argv.indexOf('--pdf'); const pdfOut = pdfIdx > 0 ? process.argv[pdfIdx + 1] : null;
const url = 'file://' + path.resolve('docs/slides/slides_graphic.html');
const overflowProbe = () => {
  const s = Reveal.getCurrentSlide(); const r = s.getBoundingClientRect(); const bad = [];
  s.querySelectorAll('*').forEach(e => {
    if (e.closest('.katex-mathml') || e.closest('aside')) return;
    const st = getComputedStyle(e); if (st.visibility === 'hidden' || st.display === 'none') return;
    const q = e.getBoundingClientRect();
    if (q.width > 0 && q.height > 0 && (q.right > r.right + 2 || q.bottom > r.bottom + 2 || q.left < r.left - 2 || q.top < r.top - 2)) bad.push(e.tagName + ' ' + Math.round(q.right) + 'x' + Math.round(q.bottom));
  });
  const src = s.querySelector('.src'); let overlap = [];
  if (src) { const sr = src.getBoundingClientRect(); s.querySelectorAll('*').forEach(e => { if (src.contains(e) || e === src || e.closest('aside') || e.closest('.katex-mathml')) return; if (e.querySelector('*')) return; const st = getComputedStyle(e); if (st.visibility === 'hidden' || +st.opacity === 0) return; const q = e.getBoundingClientRect(); if (q.height > 0 && q.width > 0 && q.bottom > sr.top + 4 && q.top < sr.bottom) overlap.push(e.tagName + ':' + (e.textContent || '').trim().slice(0, 30)); }); }
  return { overflow: bad.slice(0, 5), overlapSrc: overlap.slice(0, 5), notes: !!s.querySelector('aside.notes'), id: s.id };
};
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
    const nfrag = await page.evaluate(() => Reveal.getCurrentSlide().querySelectorAll('.fragment').length);
    let step = 0; const probs = [];
    for (;;) {
      await page.waitForTimeout(step === 0 ? 900 : 1700);
      const info = await page.evaluate(overflowProbe);
      if (info.overflow.length || info.overlapSrc.length) probs.push({ step, ...info });
      await page.screenshot({ path: path.join(out, `s${String(i + 1).padStart(2, '0')}_step${String(step).padStart(2, '0')}.png`) });
      if (await page.evaluate(() => !Reveal.availableFragments().next)) break;
      await page.keyboard.press('ArrowRight'); step++;
    }
    let back = 'n/a';
    if (step > 0) {   // one step back with the left arrow, then forward again
      const f1 = await page.evaluate(() => Reveal.getIndices().f);
      await page.keyboard.press('ArrowLeft'); await page.waitForTimeout(400);
      const f0 = await page.evaluate(() => Reveal.getIndices().f);
      await page.keyboard.press('ArrowRight'); await page.waitForTimeout(1800);
      const f2 = await page.evaluate(() => Reveal.getIndices().f);
      back = (f0 === f1 - 1 && f2 === f1) ? 'PASS' : `FAIL (${f1}->${f0}->${f2})`;
    }
    const notes = await page.evaluate(() => !!Reveal.getCurrentSlide().querySelector('aside.notes'));
    const id = await page.evaluate(() => Reveal.getCurrentSlide().id);
    report.push({ slide: i + 1, id, fragments: nfrag, steps: step, back, notes, problems: probs });
    if (i < total - 1) { await page.keyboard.press('ArrowRight'); await page.waitForTimeout(700); }
  }
  for (const r of report) console.log(JSON.stringify(r));
  // reduced motion: final state everywhere
  const ctx = await b.newContext({ viewport: { width: 1920, height: 1080 }, reducedMotion: 'reduce' });
  const p3 = await ctx.newPage(); await p3.goto(url, { waitUntil: 'load' }); await p3.waitForTimeout(2500);
  const rm = await p3.evaluate(() => {
    let hiddenFrag = 0, visibleMask = 0;
    document.querySelectorAll('.reveal .slides .fragment').forEach(f => { const st = getComputedStyle(f); if (f.classList.contains('mask')) { if (st.visibility !== 'hidden' && +st.opacity > 0) visibleMask++; } else if (+st.opacity < 1 || st.visibility === 'hidden') hiddenFrag++; });
    return { hiddenFrag, visibleMask, morphX1: document.getElementById('morphLine') && document.getElementById('morphLine').getAttribute('x1'), raceW: [...document.querySelectorAll('rect.race')].map(r => r.getAttribute('width')).join(',') };
  });
  console.log('reduced motion:', JSON.stringify(rm));
  for (let i = 0; i < total; i++) { await p3.evaluate(k => Reveal.slide(k), i); await p3.waitForTimeout(500); await p3.screenshot({ path: path.join(out, `rm_s${String(i + 1).padStart(2, '0')}.png`) }); }
  console.log('external requests:', external.length ? external : 'none', '| page errors:', errs.length ? errs : 'none');
  if (pdfOut) {
    const p2 = await b.newPage({ viewport: { width: 1920, height: 1080 } });
    await p2.goto(url + '?print-pdf', { waitUntil: 'load' }); await p2.waitForTimeout(4000);
    await p2.pdf({ path: pdfOut, width: '1920px', height: '1080px', printBackground: true, preferCSSPageSize: true });
    console.log('pdf written', pdfOut);
  }
  await b.close();
})().catch(e => { console.error(String(e).slice(0, 800)); process.exit(1); });
