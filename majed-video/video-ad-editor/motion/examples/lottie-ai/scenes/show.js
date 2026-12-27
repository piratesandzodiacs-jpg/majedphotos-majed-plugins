// كل ثانية: جملة ← رسمتها. اللوحة الجديدة تنفتح دائرة من قلب الرسمة السابقة
import { load, icon, rr } from './items.js';
MOTION.scene({ id: 'show', blur: [[.94, 1.3], [1.94, 2.3], [2.94, 3.3], [3.94, 4.3]],
  async setup(ctx) { this.items = await load(ctx.P); },
  panel(i, lt, ctx) {
    const { X, P, at } = ctx, it = this.items[i], l = lt - i, fg = P[it.fg];
    X.fillStyle = P[it.bg]; X.fillRect(0, 0, ctx.W, ctx.H);
    const k = at(l, .02, .42, 'expoOut');
    icon(X, it, Math.max(0, l), 540, 850, 900 * (.82 + .18 * k));
    // الوصف داخل خانة الكتابة
    const L = ctx.text.layout(X, it.label, { family: 'display', weight: 900, size: 102 });
    ctx.text.drawLayout(X, L, 525, 1430, { color: fg, perWord: j => { const q = at(l, .06 + j * .06, .36 + j * .06, 'expoOut'); return { clipUp: 1, dy: (1 - q) * 130, alpha: q > 0 ? 1 : 0 }; } });
    ctx.text(X, `${i + 1}/${this.items.length}`, 540, 250, { family: 'num', weight: 800, size: 46, color: fg, dir: 'ltr' });
  },
  draw(t, lt, ctx) {
    const { X } = ctx, n = this.items.length, i = Math.max(0, Math.min(n - 1, Math.floor(lt)));
    const k = i ? ctx.at(lt, i, i + .34, 'expoInOut') : 1;
    if (k < 1) this.panel(i - 1, lt, ctx);
    X.save(); if (k < 1) { X.beginPath(); X.arc(540, 850, 1450 * k, 0, 7); X.clip(); }
    this.panel(i, lt, ctx); X.restore();
  } });
