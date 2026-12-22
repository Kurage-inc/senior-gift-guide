// ページの実測（画像切れ・商品名と画像の不一致・空の枠・スマホ幅の横はみ出し）。結果は JSON で出す。
// 使い方: node _tools/check.js <base> page1 page2 ...   （base は file:///.../ か https://.../）
const { chromium } = require('/opt/node-tools/node_modules/playwright-core');
const [, , base, ...pages] = process.argv;
(async () => {
  const b = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' });
  const out = {};
  for (let i = 0; i < pages.length; i += 6) {
    await Promise.all(pages.slice(i, i + 6).map(async n => {
      const r = {};
      for (const w of [1280, 390]) {
        const p = await b.newPage({ viewport: { width: w, height: 900 } });
        try {
          await p.goto(base + n + '.html' + (base.startsWith('http') ? '?v=' + Date.now() : ''), { waitUntil: 'load', timeout: 60000 });
          await p.evaluate(() => document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager'));
          await p.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {});
          const m = await p.evaluate(() => {
            const vis = [...document.images].filter(i => i.width > 2);
            const cards = [...document.querySelectorAll('.pcard')];
            return {
              imgs: vis.length,
              broken: vis.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src).slice(0, 5),
              mism: cards.filter(c => { const i = c.querySelector('img'); const h = c.querySelector('h3'); return !i || i.alt !== h.textContent.trim(); }).length,
              empty: [...document.querySelectorAll('.thumb')].filter(t => !t.querySelector('img') && !t.textContent.trim()).length,
              hscroll: document.documentElement.scrollWidth > innerWidth,
            };
          });
          r[w] = m;
        } catch (e) { r[w] = { error: String(e).slice(0, 200) }; }
        await p.close();
      }
      out[n] = r;
    }));
  }
  console.log(JSON.stringify(out));
  await b.close();
})();
