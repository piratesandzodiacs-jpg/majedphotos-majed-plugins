/* ═══ لوتي داخل محرّك الموشن ═══
   أي ملف Lottie (من موديل scripts/42_lottie.py، أو LottieFiles، أو After Effects) ينرسم داخل المشهد بوقت الفيلم.
     import { lottie } from '/motion/lottie.js';
     async setup(ctx) { this.star = await lottie('assets/star.json'); }
     draw(t, lt, ctx) { this.star.draw(ctx.X, lt, { x: 540, y: 900, size: 600 }); }
   حتمي مثل المحرّك: الفريم يعتمد على الوقت بس، والحركة تتنعّم لـ60 فريم حتى لو الملف 8 فريم. */
let lib;
const load = () => lib ||= new Promise((ok, no) => {
  const s = document.createElement('script');
  s.src = '/motion/vendor/lottie/lottie_canvas.min.js';
  s.onload = () => ok(window.lottie); s.onerror = () => no(new Error('ما انفتح مشغّل لوتي'));
  document.head.appendChild(s);
});

/* الموديل يضبط الشكل والحركة، بس ألوانه ما تلتزم بالوصف دايم — فلوّنها من الهوية:
   tint: { 0: '#14171A' } يلوّن طبقة كاملة برقمها (0 = الأقرب للعين) · recolor: { '#FF0000': '#D97757' } يبدّل لون بلون.
   px = دقة الرسم الداخلية (المربع). */
export async function lottie(src, { px = 1080, recolor, tint } = {}) {
  const player = await load();
  const url = /^(\/|https?:)/.test(src) ? src : '/proj/' + src;
  const r = await fetch(url); if (!r.ok) throw new Error('لوتي ناقص: ' + src);
  const data = await r.json();
  if (recolor) swap(data, recolor);
  for (const [i, c] of Object.entries(tint || {})) if (data.layers[i]) swap(data.layers[i], null, rgb(c));
  const k = px / Math.max(data.w, data.h);
  const c = document.createElement('canvas'); c.width = Math.round(data.w * k); c.height = Math.round(data.h * k);
  const g = c.getContext('2d');
  const a = player.loadAnimation({ renderer: 'canvas', loop: false, autoplay: false, animationData: data, rendererSettings: { context: g, clearCanvas: true, preserveAspectRatio: 'xMidYMid meet' } });
  const frames = data.op - data.ip, dur = frames / data.fr;
  return {
    data, canvas: c, dur,
    /* t بالثواني · loop: يعيد · speed · x,y المركز · size أطول ضلع */
    draw(X, t, { x = 540, y = 960, size = 600, loop = true, speed = 1, alpha = 1, rot = 0 } = {}) {
      let s = Math.max(0, t * speed);
      s = loop ? s % dur : Math.min(s, dur - 1e-3);
      a.goToAndStop(s * data.fr, true);
      const z = size / Math.max(c.width, c.height);
      X.save(); X.globalAlpha *= alpha; X.translate(x, y); X.rotate(rot);
      X.drawImage(c, -c.width * z / 2, -c.height * z / 2, c.width * z, c.height * z); X.restore();
    }
  };
}

const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
function swap(o, map, all) {
  const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < .06);
  const pairs = Object.entries(map || {}).map(([a, b]) => [rgb(a), rgb(b)]);
  const one = v => { if (all) return [...all, ...v.slice(3)]; const p = pairs.find(([a]) => near(v.slice(0, 3), a)); return p ? [...p[1], ...v.slice(3)] : v; };
  (function walk(n) {
    if (Array.isArray(n)) return n.forEach(walk);
    if (!n || typeof n !== 'object') return;
    if ((n.ty === 'fl' || n.ty === 'st') && n.c) {
      if (n.c.a === 1) n.c.k.forEach(f => { if (f.s) f.s = one(f.s); }); else n.c.k = one(n.c.k);
    }
    Object.values(n).forEach(walk);
  })(o);
}
