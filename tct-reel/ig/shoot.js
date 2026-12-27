// node shoot.js posts    → out/post_1..9.png (1080×1350)
// node shoot.js profile  → out/profile.png (phone mockup, 3x)
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs'), http = require('http');
const ROOT = path.join(__dirname, '..'), mode = process.argv[2] || 'posts';
const T = { '.html': 'text/html', '.js': 'text/javascript', '.png': 'image/png', '.jpg': 'image/jpeg', '.ttf': 'font/ttf' };
const srv = http.createServer((q, r) => { const f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': T[path.extname(f)] || 'application/octet-stream' }); r.end(d); }); });
srv.listen(0, '127.0.0.1', async () => {
  const port = srv.address().port, out = path.join(__dirname, 'out'); fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  if (mode === 'posts') {
    const page = await browser.newPage({ viewport: { width: 1080, height: 1400 }, deviceScaleFactor: 1 });
    await page.goto(`http://127.0.0.1:${port}/ig/posts.html`); await page.evaluate(() => window.ready);
    for (let i = 1; i <= 9; i++) await (await page.$('#p' + i)).screenshot({ path: path.join(out, `post_${i}.png`) });
  } else {
    const page = await browser.newPage({ viewport: { width: 1200, height: 1400 }, deviceScaleFactor: 2 });
    await page.goto(`http://127.0.0.1:${port}/ig/profile.html`); await page.evaluate(() => window.ready);
    await (await page.$('#board')).screenshot({ path: path.join(out, 'profile.png') });
  }
  await browser.close(); srv.close(); console.log('done', mode);
});
