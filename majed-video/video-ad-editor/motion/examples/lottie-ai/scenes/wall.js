// الكاميرا ترجع لورا من آخر لوحة: كلها مع بعض تتحرك
import { load, icon, rr } from './items.js';
MOTION.scene({ id: 'wall', blur: [[0, .75]],
  async setup(ctx) { this.items = await load(ctx.P); },
  draw(t, lt, ctx) {
    const { X, P, at } = ctx, n = this.items.length;
    X.fillStyle = P.bg; X.fillRect(0, 0, ctx.W, ctx.H);
    const k = at(lt, 0, .8, 'expoInOut'), S = 440, G = ctx.lerp(520, 36, k);   // الجيران يبدون برّا الشاشة فما يبين القص
    // z=1 جدار كامل، z كبير = لوحة آخر رسمة تملأ الشاشة (تطابق نهاية المشهد السابق)
    const z = Math.exp(ctx.lerp(Math.log(900 / 400), 0, k)), fx = ctx.lerp(540, 540, k), fy = ctx.lerp(850, 850, k);
    X.save(); X.translate(fx, fy); X.scale(z, z); X.translate(-540, -850);
    for (let r = -2; r <= 2; r++) for (let c = -2; c <= 2; c++) {
      const j = ((4 + c + r * 2) % n + n) % n, it = this.items[j];
      const drift = (r % 2 ? 1 : -1) * 46 * Math.max(0, lt - .3) * (r === 0 && c === 0 ? 1 : 1);
      const x = 540 + c * (S + G) + drift * k, y = 850 + r * (S + G);
      X.fillStyle = P[it.bg]; X.globalAlpha = 1; rr(X, x - S / 2, y - S / 2, S, S, 44 * k); X.fill();
      if (it.bg === 'bg') { X.strokeStyle = P.ink; X.lineWidth = 4 * k; if (k > .02) X.stroke(); }
      X.save(); rr(X, x - S / 2, y - S / 2, S, S, 44 * k); X.clip(); icon(X, it, j === 4 && r === 0 && c === 0 ? lt + 1 : lt + j * .3, x, y, 400); X.restore();
    }
    X.restore();
    const b = at(lt, .55, .95, 'expoOut');
    X.fillStyle = P.acc; X.fillRect(0, 1290 + (1 - b) * 640, ctx.W, 640);
    const L = ctx.text.layout(X, 'كلها من موديل واحد', { family: 'display', weight: 900, size: 92 });
    ctx.text.drawLayout(X, L, 515, 1450, { color: P.ink, perWord: i => { const q = at(lt, .72 + i * .06, 1.05 + i * .06, 'expoOut'); return { clipUp: 1, dy: (1 - q) * 130, alpha: q > 0 ? 1 : 0 }; } });
  } });
