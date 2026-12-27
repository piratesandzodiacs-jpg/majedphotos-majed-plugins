// قائمة وحدة للفيلم كله: ملف الموديل + الوصف العربي + لون اللوحة
import { lottie } from '/motion/lottie.js';
export const ITEMS = [
  { f: 'star', z: 1.5, label: 'نجمة تلف', bg: 'ink', fg: 'bg' },
  { f: 'play', label: 'زر تشغيل ينبض', bg: 'acc', fg: 'ink', tint: { 0: 'acc', 1: 'ink', 2: 'ink', 3: 'ink', 4: 'ink' } },
  { f: 'bars', z: 2.1, tint: { 0: 'ink' }, label: 'موجة صوت تتحرك', bg: 'sky', fg: 'ink' },
  { f: 'gear', z: 1.35, tint: { 0: 'hi' }, label: 'ترس يدور', bg: 'green', fg: 'bg' },
  { f: 'heart', z: 1.55, label: 'قلب يدق', bg: 'bg', fg: 'ink' },
];
let cache;
/* tint بأسماء ألوان الهوية: طبقة ← لون */
export const load = P => cache ||= Promise.all(ITEMS.map(async it => ({ ...it, L: await lottie(`assets/${it.f}.json`, { px: 1080, tint: Object.fromEntries(Object.entries(it.tint || {}).map(([i, c]) => [i, P[c]])) }) })));
/* z: يقرّب الرسمة داخل لوحتها (الموديل يترك هامش حولها) */
export const icon = (X, it, t, x, y, size, o = {}) => it.L.draw(X, t, { x: x + (it.dx || 0) * size, y: y + (it.dy || 0) * size, size: size * (it.z || 1), ...o });
export function rr(X, x, y, w, h, r) { X.beginPath(); X.roundRect(x, y, w, h, r); }
