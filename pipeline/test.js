// Smoke test: load each page at desktop and phone widths, switch every receiver view, report counts and errors.
// usage: node test.js <wr.html> <rb.html>
const { chromium } = require('playwright'); const fs = require('fs');
const wrap = f => fs.readFileSync(f, 'utf8');
const info = p => p.evaluate(() => [document.querySelector('.eyebrow').textContent, document.querySelectorAll('#rows .row').length,
  document.querySelectorAll('#cmp tr').length, document.querySelectorAll('#lc path').length, document.querySelectorAll('.list li').length,
  document.documentElement.scrollWidth - innerWidth]);
(async () => {
  const b = await chromium.launch();
  for (const [w, scheme] of [[1100, 'light'], [400, 'dark']]) {
    for (const f of process.argv.slice(2)) {
      const p = await b.newPage({ viewport: { width: w, height: 1000 }, colorScheme: scheme });
      p.on('console', m => m.type() === 'error' && console.log('ERR', f, m.text())); p.on('pageerror', e => console.log('PAGEERR', f, e.message));
      await p.setContent(wrap(f)); await p.waitForTimeout(800);
      const views = await p.$('#klass') ? ['2026', '2025', '2025-career'] : [null];
      for (const k of views) { if (k) { await p.selectOption('#klass', k); await p.waitForTimeout(300); } console.log(w, f.split('/').pop(), k || '', JSON.stringify(await info(p))); }
      await p.close();
    }
  }
  await b.close();
})();
