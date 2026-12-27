// node capture.js preview t1 t2 ...   → preview/t_<t>.png (half size)
// node capture.js all <fps>          → frames/f_000000.jpg (full size; encode with ffmpeg)
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs'), http = require('http');
const [mode, ...rest] = process.argv.slice(2);
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.ttf': 'font/ttf', '.jpg': 'image/jpeg' };
const srv = http.createServer((q, r) => {
  const f = path.join(__dirname, decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); r.end(d); });
});
srv.listen(0, '127.0.0.1', async () => {
  const port = srv.address().port;
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const scale = mode === 'all' ? 1 : 0.5;
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: scale });
  page.on('pageerror', e => console.log('[page error]', e.message));
  page.on('console', m => { if (m.type() === 'error') console.log('[console]', m.text()); });
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await page.waitForFunction('window.ready === true', null, { timeout: 120000 });
  const dur = await page.evaluate(() => window.DUR);
  const stage = await page.$('#stage');
  if (mode === 'preview') {
    fs.mkdirSync(path.join(__dirname, 'preview'), { recursive: true });
    for (const s of rest) { const t = parseFloat(s); await page.evaluate(t => render(t), t);
      await stage.screenshot({ path: path.join(__dirname, 'preview', `t_${t.toFixed(2)}.png`) }); }
  } else {
    const fps = parseFloat(rest[0] || '30'), n = Math.ceil(dur * fps), dir = path.join(__dirname, 'frames');
    fs.mkdirSync(dir, { recursive: true });
    for (let f = 0; f < n; f++) { await page.evaluate(t => render(t), f / fps);
      await stage.screenshot({ path: path.join(dir, 'f_' + String(f).padStart(6, '0') + '.jpg'), type: 'jpeg', quality: 94 });
      if (f % 150 === 0) console.log(f + '/' + n); }
    console.log('frames', n, 'dur', dur.toFixed(2));
  }
  await browser.close(); srv.close();
});
