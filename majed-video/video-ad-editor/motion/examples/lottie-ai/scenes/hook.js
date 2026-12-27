// «اكتب جملة ← يطلع موشن»: قائمة أوصاف، الأول ينفتح ويصير لوحة تتحرك فيها رسمته
import { load, icon, rr, ITEMS } from './items.js';
MOTION.scene({ id: 'hook', blur: [[1.12, 1.6]],
  async setup(ctx) { this.items = await load(ctx.P); },
  draw(t, lt, ctx) {
    const { X, P, at } = ctx;
    X.fillStyle = P.acc; X.fillRect(0, 0, ctx.W, ctx.H);
    const big = (s, y, t0, size, color, x = 540) => {
      const L = ctx.text.layout(X, s, { family: 'display', weight: 900, size });
      ctx.text.drawLayout(X, L, x, y, { color, perWord: i => { const k = at(lt, t0 + i * .07, t0 + i * .07 + .34, 'expoOut'); return { clipUp: 1, dy: (1 - k) * size * 1.1, alpha: k > 0 ? 1 : 0 }; } });
    };
    big('اكتب جملة', 370, -.3, 196, P.ink);
    const o = at(lt, 1.12, 1.6, 'expoInOut'), H = 150, STEP = 186;
    const pill = (i, y, w, h, r, fill) => { X.fillStyle = fill; rr(X, 540 - w / 2, y - h / 2, w, h, r); X.fill(); };
    const words = (i, y, t0, color, alpha) => {
      const L = ctx.text.layout(X, ITEMS[i].label, { family: 'body', weight: 700, size: 66 });
      ctx.text.drawLayout(X, L, 540, y + 22, { color, perWord: j => { const k = at(lt, t0 + j * .09, t0 + j * .09 + .2, 'cubicOut'); return { alpha: k * alpha, dx: (1 - k) * 30 }; } });
    };
    // باقي الأوصاف تنزل وتطلع من تحت لما ينفتح الأول
    for (let i = ITEMS.length - 1; i > 0; i--) {
      const out = at(lt, 1.02 + (4 - i) * .03, 1.4 + (4 - i) * .03, 'cubicIn'), inn = at(lt, -.25 + i * .07, .12 + i * .07, 'expoOut');
      const y = 590 + i * STEP + out * 1400 + (1 - inn) * 160;
      X.save(); X.globalAlpha = inn; pill(i, y, 880, H, 75, P.bg); words(i, y, -.1 + i * .13, P.ink, 1); X.restore();
    }
    // الأول
    const press = 1 - .05 * Math.max(0, 1 - Math.abs(lt - 1.02) / .1);
    const w = ctx.lerp(880, 760, o) * press, h = ctx.lerp(H, 760, o) * press, cy = ctx.lerp(590, 850, o), r = ctx.lerp(75, 60, o);
    pill(0, cy, w, h, r, lt > .96 ? P.ink : P.bg);
    if (o < .5) words(0, cy, -.4, lt > .96 ? P.bg : P.ink, 1 - o * 2);
    if (o > .3) { const k = at(lt, 1.32, 1.8, 'expoOut'); X.save(); rr(X, 540 - w / 2, cy - h / 2, w, h, r); X.clip(); icon(X, this.items[0], lt - 1.2, 540, cy, 720 * (.86 + .14 * k), { alpha: k }); X.restore(); }
    big('يطلع موشن', 1440, 1.36, 158, P.bg, 520);
  } });
