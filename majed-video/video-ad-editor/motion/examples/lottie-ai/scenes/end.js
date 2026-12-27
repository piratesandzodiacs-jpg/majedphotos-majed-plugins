import { load, icon } from './items.js';
MOTION.scene({ id: 'end',
  async setup(ctx) { this.items = await load(ctx.P); },
  draw(t, lt, ctx) {
    const { X, P, at } = ctx;
    X.fillStyle = P.ink; X.fillRect(0, 0, ctx.W, ctx.H);
    icon(X, this.items[0], Math.max(0, lt), 540, 500, 520);
    const k = at(lt, .1, .55, 'expoOut');
    ctx.text(X, 'OmniLottie', 540, 930 + (1 - k) * 60, { family: 'num', weight: 900, size: 168, color: P.bg, dir: 'ltr', letterSpacing: -6, alpha: k, maxWidth: 900 });
    ['مفتوح المصدر', 'يشتغل على جهازك', 'بلا رصيد'].forEach((s, i) => {
      const q = at(lt, .66 + i * .25, .96 + i * .25, 'expoOut'), y = 1090 + i * 128;
      ctx.text(X, s, 540 + (1 - q) * 70, y, { family: 'display', weight: 800, size: 84, color: i === 2 ? P.acc : P.bg, alpha: q });
    });
  } });
