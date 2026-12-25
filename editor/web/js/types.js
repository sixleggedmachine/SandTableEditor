// Every kind of object the editor can draw: its settings and the lines it makes, around (0, 0).
import { AREA, CX, CY, DEG, H, SIZE, TAU, UNIT, W, clamp, closeRing, curve, dist, nice, simplify, simplifyRing, smooth } from './geom.js';
import { trace } from './raster.js';

const num = (k, label, def, min, max, step = 1, hint) => ({ k, label, def, min, max, step, kind: 'num', hint });
const LONG = Math.max(W, H), scaled = (f, top) => (k, label, def, min, max, step, hint) => num(k, label, nice(def * f), Math.min(min, nice(def * f)), Math.max(nice(max * top), min + 1), step, hint);
const mm = scaled(SIZE, Math.max(SIZE, LONG / 1450)), by = scaled(UNIT, Math.max(1, UNIT));        // a length that goes with the size of the table, and a space between lines that goes with the ball
const pick = (k, label, def, options, hint) => ({ k, label, def, options, kind: 'pick', hint });
const yes = (k, label, def, hint) => ({ k, label, def, kind: 'yes', hint });

const ring = pts => [{ pts: closeRing(pts), closed: true }];
const line = pts => [{ pts, closed: false }];
const polar = (f, a0, a1, n) => curve(a => { const r = f(a); return [r * Math.cos(a), r * Math.sin(a)]; }, a0, a1, n);

function roundRect(w, h, r) {
  const x = w / 2, y = h / 2; r = clamp(r, 0, Math.min(x, y));
  if (r < 0.5) return [[-x, -y], [x, -y], [x, y], [-x, y]];
  const out = [];
  for (const [cx, cy, a] of [[x - r, -y + r, -90], [x - r, y - r, 0], [-x + r, y - r, 90], [-x + r, -y + r, 180]])
    for (let i = 0; i <= 12; i++) out.push([cx + r * Math.cos((a + i * 7.5) * DEG), cy + r * Math.sin((a + i * 7.5) * DEG)]);
  return out;
}

/** Round off the corners of a polygon. */
function soften(pts, r) {
  if (r <= 0) return pts;
  const out = [], n = pts.length;
  for (let i = 0; i < n; i++) {
    const p = pts[(i + n - 1) % n], q = pts[i], s = pts[(i + 1) % n];
    const a = Math.min(r, dist(p, q) / 2.05), b = Math.min(r, dist(q, s) / 2.05);
    const u = [q[0] + (p[0] - q[0]) * a / dist(p, q), q[1] + (p[1] - q[1]) * a / dist(p, q)];
    const v = [q[0] + (s[0] - q[0]) * b / dist(q, s), q[1] + (s[1] - q[1]) * b / dist(q, s)];
    for (let k = 0; k <= 8; k++) { const t = k / 8, m = 1 - t; out.push([m * m * u[0] + 2 * m * t * q[0] + t * t * v[0], m * m * u[1] + 2 * m * t * q[1] + t * t * v[1]]); }
  }
  return out;
}

/** Order for parallel lines: out on every second one, back on the rest, so sand is not carried one way. */
export const balanced = n => {
  const a = [], b = [];
  for (let i = 0; i < n; i++) (i % 2 ? b : a).push(i);
  return a.concat(b.reverse());
};

function gilbert(x, y, ax, ay, bx, by, out) {     // Hilbert curve for any rectangle (after Jakub Cerveny)
  const w = Math.abs(ax + ay), h = Math.abs(bx + by), s = Math.sign;
  const dax = s(ax), day = s(ay), dbx = s(bx), dby = s(by);
  if (h === 1) { for (let i = 0; i < w; i++) { out.push([x, y]); x += dax; y += day; } return; }
  if (w === 1) { for (let i = 0; i < h; i++) { out.push([x, y]); x += dbx; y += dby; } return; }
  let ax2 = Math.floor(ax / 2), ay2 = Math.floor(ay / 2), bx2 = Math.floor(bx / 2), by2 = Math.floor(by / 2);
  const w2 = Math.abs(ax2 + ay2), h2 = Math.abs(bx2 + by2);
  if (2 * w > 3 * h) {
    if (w2 % 2 && w > 2) { ax2 += dax; ay2 += day; }
    gilbert(x, y, ax2, ay2, bx, by, out);
    gilbert(x + ax2, y + ay2, ax - ax2, ay - ay2, bx, by, out);
  } else {
    if (h2 % 2 && h > 2) { bx2 += dbx; by2 += dby; }
    gilbert(x, y, bx2, by2, ax2, ay2, out);
    gilbert(x + bx2, y + by2, ax, ay, bx - bx2, by - by2, out);
    gilbert(x + (ax - dax) + (bx2 - dbx), y + (ay - day) + (by2 - dby), -bx2, -by2, -(ax - ax2), -(ay - ay2), out);
  }
}

function lsystem(axiom, rules, angle, depth, draw) {
  let s = axiom;
  for (let i = 0; i < depth; i++) s = s.replace(/[A-Z]/g, c => rules[c] ?? c);
  const pts = [[0, 0]];
  let a = 0, x = 0, y = 0;
  for (const c of s) {
    if (draw.includes(c)) { x += Math.cos(a * DEG); y += Math.sin(a * DEG); pts.push([x, y]); }
    else if (c === '+') a += angle; else if (c === '-') a -= angle;
  }
  return pts;
}

function fit(pts, w, h) {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const [x, y] of pts) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  const s = Math.min(w / (x1 - x0 || 1), h / (y1 - y0 || 1));
  return pts.map(([x, y]) => [(x - (x0 + x1) / 2) * s, (y - (y0 + y1) / 2) * s]);
}

const BORDERS = {                                   // u along the edge, v inward, one repeat of length 1
  plain: () => [[0, 0], [1, 0]],
  wave: () => Array.from({ length: 17 }, (_, i) => [i / 16, 0.5 - 0.5 * Math.cos(TAU * i / 16)]),
  scallop: () => Array.from({ length: 15 }, (_, i) => [i / 14, Math.sin(Math.PI * i / 14)]),
  zigzag: () => [[0, 0], [0.5, 1], [1, 0]],
  key: () => [[0, 0], [0, 1], [0.75, 1], [0.75, 0.35], [0.4, 0.35], [0.4, 0.65], [0.55, 0.65], [0.55, 0.35], [0.75, 0.35], [0.75, 0], [1, 0]],
  loops: () => Array.from({ length: 33 }, (_, i) => { const t = i / 32; return [t - 0.32 * Math.sin(TAU * t), 0.5 - 0.5 * Math.cos(TAU * t)]; }),
};

function border({ w, h, style, size, gap, shape }) {
  if (shape === 'round') {
    const a = w / 2, b = h / 2, at = (t, v) => [(a - v * size) * Math.cos(t), (b - v * size) * Math.sin(t)];
    if (style === 'plain') return ring(curve(t => at(t, 0), 0, TAU, 360).slice(0, -1));
    const n = Math.max(3, Math.round(Math.PI * (a + b) / gap)), out = [];
    for (let k = 0; k < n; k++) for (const [u, v] of BORDERS[style]()) out.push(at(TAU * (k + u) / n, v));
    return ring(simplify(out, 0.05));
  }
  if (style === 'plain') return ring(roundRect(w, h, 0));
  const corners = [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], out = [];
  for (let i = 0; i < 4; i++) {
    const a = corners[i], b = corners[(i + 1) % 4], L = dist(a, b), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
    const m = size, n = Math.max(1, Math.round((L - 2 * m) / gap)), s = (L - 2 * m) / n;
    out.push(a);
    for (let k = 0; k < n; k++) for (const [u, v] of BORDERS[style]()) { const d = m + (k + u) * s; out.push([a[0] + ux * d - uy * v * size, a[1] + uy * d + ux * v * size]); }
  }
  return ring(simplify(out, 0.05));
}

/** Text or a picture becomes outlines by tracing pixels. The result is kept in the design,
 *  so it looks the same on a device that does not have the font. */
export const bakeKey = (type, p) => (type === 'text' ? [p.text, p.font, p.size, p.weight, p.italic, p.align, p.leading, p.spacing].join('|')
  : [p.level, p.invert, p.w, p.detail].join('|'));

const FONTS = [['Georgia, serif', 'Georgia'], ['"Times New Roman", Times, serif', 'Times'], ['Arial, Helvetica, sans-serif', 'Arial'],
  ['"Arial Black", Arial, sans-serif', 'Arial Black'], ['Impact, "Arial Narrow", sans-serif', 'Impact'], ['"Trebuchet MS", sans-serif', 'Trebuchet'],
  ['Verdana, sans-serif', 'Verdana'], ['"Courier New", monospace', 'Courier'], ['"Comic Sans MS", "Chalkboard SE", cursive', 'Comic Sans'],
  ['"Brush Script MT", "Segoe Script", "Snell Roundhand", cursive', 'Brush script'], ['"Segoe Script", "Bradley Hand", cursive', 'Handwriting'],
  ['Papyrus, fantasy', 'Papyrus'], ['system-ui, sans-serif', 'System']];

export function traceText(p) {
  if (typeof document === 'undefined') return [];
  const text = String(p.text ?? ''), rows = text.split('\n'), cv = document.createElement('canvas'), k = Math.min(1.5, 2400 / (p.size * Math.max(1, ...rows.map(r => r.length))));
  const font = `${p.italic ? 'italic ' : ''}${p.weight} ${p.size * k}px ${p.font}`, g = cv.getContext('2d', { willReadFrequently: true });
  g.font = font;
  const wide = s => [...s].reduce((a, c) => a + g.measureText(c).width + p.spacing * k, -p.spacing * k);
  const widths = rows.map(r => (r ? (p.spacing ? wide(r) : g.measureText(r).width) : 0)), pad = Math.ceil(p.size * k * 0.6);
  const lead = p.size * k * p.leading;
  cv.width = Math.ceil(Math.max(1, ...widths) + 2 * pad); cv.height = Math.ceil(lead * rows.length + 2 * pad);
  if (cv.width * cv.height > 16e6) return [];
  g.font = font; g.textBaseline = 'alphabetic';
  rows.forEach((r, i) => {
    let x = pad + (Math.max(...widths) - widths[i]) * { left: 0, center: 0.5, right: 1 }[p.align];
    const y = pad + lead * i + p.size * k * 0.8;
    if (!p.spacing) g.fillText(r, x, y); else for (const c of r) { g.fillText(c, x, y); x += g.measureText(c).width + p.spacing * k; }
  });
  const px = g.getImageData(0, 0, cv.width, cv.height).data, a = new Float32Array(cv.width * cv.height);
  for (let i = 0; i < a.length; i++) a[i] = px[i * 4 + 3];
  const rings = trace(a, cv.width, cv.height, 127).map(r => r.map(([x, y]) => [x / k, -y / k])).filter(r => r.length > 5);
  return centre(rings.map(r => simplifyRing(r, 0.18)));
}

function centre(rings) {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const r of rings) for (const [x, y] of r) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  return rings.map(r => r.map(([x, y]) => [+(x - (x0 + x1) / 2).toFixed(2), +(y - (y0 + y1) / 2).toFixed(2)]));
}

/** Grey picture stored as base64, one byte per pixel, 0 black. */
function pixels(p) {
  if (!p.gray) return null;
  const s = atob(p.gray), g = new Float32Array(s.length);
  for (let i = 0; i < s.length; i++) g[i] = p.invert ? s.charCodeAt(i) : 255 - s.charCodeAt(i);
  return g;                                         // now 255 = dark, which is what gets drawn
}
function blur(g, w, h, n) {
  for (let k = 0; k < n; k++) for (const [dx, dy] of [[1, 0], [0, 1]]) {
    const o = g.slice();
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const at = d => o[clamp(y + dy * d, 0, h - 1) * w + clamp(x + dx * d, 0, w - 1)];
      g[y * w + x] = (at(-1) + 2 * at(0) + at(1)) / 4;
    }
  }
  return g;
}
export function tracePicture(p) {
  const g = pixels(p);
  if (!g) return [];
  blur(g, p.gw, p.gh, Math.round(10 - p.detail));
  const s = p.w / p.gw, small = 60 - 5 * p.detail;
  return centre(trace(g, p.gw, p.gh, 255 - p.level * 2.55).map(r => simplifyRing(r.map(([x, y]) => [x * s, -y * s]), 0.4))
    .filter(r => { let a = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += r[j][0] * r[i][1] - r[i][0] * r[j][1]; return Math.abs(a / 2) > small; }));
}

export const GROUPS = ['Shapes', 'Lines', 'Fields', 'Other'];

export const TYPES = {
  rect: { label: 'Rectangle', group: 'Shapes', area: true, set: [mm('w', 'Width', 200, 5, 1450), mm('h', 'Height', 140, 5, 1450), mm('r', 'Corner', 0, 0, 400)],
    gen: p => ring(roundRect(p.w, p.h, p.r)) },
  ellipse: { label: 'Ellipse', group: 'Shapes', area: true, set: [mm('w', 'Width', 180, 5, 1450), mm('h', 'Height', 180, 5, 1450)],
    gen: p => ring(curve(t => [p.w / 2 * Math.cos(t), p.h / 2 * Math.sin(t)], 0, TAU, 360)) },
  polygon: { label: 'Polygon', group: 'Shapes', area: true, set: [num('n', 'Sides', 6, 3, 24), mm('r', 'Radius', 100, 5, 700), mm('soft', 'Round corners', 0, 0, 200)],
    gen: p => ring(soften(Array.from({ length: p.n }, (_, i) => [p.r * Math.cos(TAU * i / p.n + Math.PI / 2), p.r * Math.sin(TAU * i / p.n + Math.PI / 2)]), p.soft)) },
  star: { label: 'Star', group: 'Shapes', area: true, set: [num('n', 'Points', 5, 3, 24), mm('r', 'Radius', 110, 5, 700), num('inner', 'Inner size', 42, 10, 95, 1, '%'), mm('soft', 'Round corners', 0, 0, 100)],
    gen: p => ring(soften(Array.from({ length: p.n * 2 }, (_, i) => { const r = i % 2 ? p.r * p.inner / 100 : p.r, a = Math.PI * i / p.n + Math.PI / 2; return [r * Math.cos(a), r * Math.sin(a)]; }), p.soft)) },
  heart: { label: 'Heart', group: 'Shapes', area: true, set: [mm('size', 'Size', 200, 20, 1000)],
    gen: p => ring(curve(t => [16 * Math.sin(t) ** 3, 13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t) + 2.5].map(v => v * p.size / 32), Math.PI, Math.PI + TAU, 300)) },
  moon: { label: 'Moon', group: 'Shapes', area: true, set: [mm('r', 'Radius', 100, 10, 600), num('phase', 'Thickness', 45, 10, 95, 1, '%')],
    gen: p => {
      const d = p.r * 2 * p.phase / 100, x = d / 2, y = Math.sqrt(Math.max(0, p.r ** 2 - x * x)), a = Math.atan2(y, x), out = [];
      for (let i = 0; i <= 80; i++) { const t = a + (TAU - 2 * a) * i / 80; out.push([p.r * Math.cos(t), p.r * Math.sin(t)]); }
      for (let i = 1; i < 60; i++) { const u = -(Math.PI - a) - 2 * a * i / 60; out.push([d + p.r * Math.cos(u), p.r * Math.sin(u)]); }
      return ring(out);
    } },
  flower: { label: 'Flower', group: 'Shapes', area: true, set: [num('n', 'Petals', 8, 3, 30), mm('r', 'Radius', 120, 10, 700), num('depth', 'Petal depth', 35, 5, 90, 1, '%'), num('point', 'Pointed', 0, 0, 100, 1, '%')],
    gen: p => ring(polar(a => { const w = Math.abs(Math.cos(p.n * a / 2)), k = Math.pow(w, 1 - p.point / 100 * 0.2) * (1 - p.point / 100) + (1 - Math.abs(Math.sin(p.n * a / 2))) * p.point / 100; return p.r * (1 - p.depth / 100 * (1 - k)); }, 0, TAU, p.n * 60).slice(0, -1)) },
  leaf: { label: 'Leaf', group: 'Shapes', area: true, set: [mm('len', 'Length', 200, 10, 1200), mm('w', 'Width', 80, 5, 600)],
    gen: p => { const side = s => curve(t => [s * p.w / 2 * Math.sin(Math.PI * t) ** 0.9, p.len * (t - 0.5)], 0, 1, 60); return ring(side(1).concat(side(-1).reverse().slice(1, -1))); } },
  drop: { label: 'Drop', group: 'Shapes', area: true, set: [mm('size', 'Height', 160, 10, 1000)],
    gen: p => ring(curve(t => [p.size * 0.33 * Math.sin(t) * Math.sin(t / 2) ** 1.4 * 1.15, p.size / 2 * Math.cos(t)], 0, TAU, 200).slice(0, -1)) },
  gear: { label: 'Gear', group: 'Shapes', area: true, set: [num('n', 'Teeth', 12, 4, 60), mm('r', 'Radius', 110, 10, 700), mm('tooth', 'Tooth height', 22, 2, 200)],
    gen: p => { const out = []; for (let i = 0; i < p.n; i++) for (const [f, r] of [[0, 0], [0.12, 1], [0.38, 1], [0.5, 0]]) { const a = TAU * (i + f) / p.n; out.push([(p.r - (1 - r) * p.tooth) * Math.cos(a), (p.r - (1 - r) * p.tooth) * Math.sin(a)]); } return ring(out); } },

  spiral: { label: 'Spiral', group: 'Lines', set: [num('turns', 'Turns', 10, 1, 80, 0.5), mm('r0', 'Inner radius', 0, 0, 600), mm('r1', 'Outer radius', 200, 10, 900),
    pick('kind', 'Spacing', 'even', [['even', 'Even'], ['fermat', 'Tighter outside'], ['log', 'Wider outside']]), mm('ripple', 'Ripple height', 0, 0, 80), num('lobes', 'Ripples per turn', 12, 2, 60, 0.05)],
    gen: p => line(polar(a => { const u = a / (TAU * p.turns), f = p.kind === 'fermat' ? Math.sqrt(u) : p.kind === 'log' ? (Math.exp(2.2 * u) - 1) / (Math.exp(2.2) - 1) : u, r = p.r0 + (p.r1 - p.r0) * f; return r + p.ripple * Math.min(1, r / 90) * Math.sin(p.lobes * a); }, 0, TAU * p.turns, Math.ceil(p.turns * (p.ripple ? Math.max(120, p.lobes * 20) : 140)))) },
  rose: { label: 'Rose', group: 'Lines', set: [num('n', 'Petals (top)', 5, 1, 15), num('d', 'Petals (bottom)', 3, 1, 15), mm('r', 'Radius', 200, 10, 700)],
    gen: p => { const g = (a, b) => (b ? g(b, a % b) : a), k = g(p.n, p.d), n = p.n / k, d = p.d / k; return ring(polar(a => p.r * Math.cos(n / d * a), 0, Math.PI * d * (n * d % 2 ? 1 : 2), 240 * Math.max(n, d)).slice(0, -1)); } },
  spiro: { label: 'Spirograph', group: 'Lines', set: [num('ring', 'Ring teeth', 96, 20, 180), num('wheel', 'Wheel teeth', 40, 5, 120), num('pen', 'Pen position', 80, 5, 160, 1, '%'), mm('r', 'Radius', 260, 20, 800), yes('outside', 'Roll outside', false)],
    gen: p => { const g = (a, b) => (b ? g(b, a % b) : a), R = p.ring, r = Math.min(p.wheel, p.outside ? 999 : R - 1), s = p.outside ? -1 : 1, d = r * p.pen / 100, q = (R - s * r) / r, laps = r / g(R, r), big = R - s * r + d;
      return ring(curve(t => [((R - s * r) * Math.cos(t) + s * d * Math.cos(q * t)) * p.r / big, ((R - s * r) * Math.sin(t) - d * Math.sin(q * t)) * p.r / big], 0, TAU * laps, Math.ceil(laps * Math.max(180, 40 * q))).slice(0, -1)); } },
  lissajous: { label: 'Lissajous', group: 'Lines', set: [num('a', 'Across', 5, 1, 30), num('b', 'Down', 4, 1, 30), num('phase', 'Phase', 90, 0, 180, 1, '°'), mm('w', 'Width', 600, 10, 1000), mm('h', 'Height', 600, 10, 1500)],
    gen: p => ring(curve(t => [p.w / 2 * Math.sin(p.a * t + p.phase * DEG), p.h / 2 * Math.sin(p.b * t)], 0, TAU, 160 * Math.max(p.a, p.b)).slice(0, -1)) },
  harmono: { label: 'Harmonograph', group: 'Lines', set: [num('a', 'Across', 3, 1, 9), num('b', 'Down', 2, 1, 9), num('detune', 'Drift', 11, 0, 60), num('swings', 'Swings', 40, 5, 120), num('fade', 'Fade', 70, 5, 98, 1, '%'), mm('w', 'Width', 800, 20, 1000), mm('h', 'Height', 1300, 20, 1500)],
    gen: p => { const T = TAU * p.swings / Math.max(p.a, p.b) * 2, k = -Math.log(1 - p.fade / 100) / T; return line(curve(t => { const e = Math.exp(-k * t); return [p.w / 2 * e * Math.sin(p.a * t), p.h / 2 * e * Math.cos((p.b + p.detune / 1000) * t)]; }, 0, T, Math.ceil(p.swings * 220))); } },
  wave: { label: 'Wavy line', group: 'Lines', set: [mm('w', 'Length', 500, 10, 1500), mm('amp', 'Height', 24, 0, 300), num('n', 'Waves', 6, 1, 60), pick('shape', 'Shape', 'sine', [['sine', 'Smooth'], ['zig', 'Zigzag'], ['loop', 'Loops']])],
    gen: p => line(curve(u => { const t = u * p.n; if (p.shape === 'zig') return [p.w * (u - 0.5), p.amp * (2 * Math.abs(2 * (t + 0.25 - Math.floor(t + 0.75))) - 1)]; return [p.w * (u - 0.5) - (p.shape === 'loop' ? p.w / p.n * 0.3 * Math.sin(TAU * t) : 0), p.amp * (p.shape === 'loop' ? -Math.cos(TAU * t) : Math.sin(TAU * t))]; }, 0, 1, p.n * 48)) },
  border: { label: 'Border', group: 'Lines', area: true, set: [num('w', 'Width', Math.max(50, W - 40), 50, W), num('h', 'Height', Math.max(50, H - 40), 50, H), pick('shape', 'Runs around', AREA.shape === 'rect' ? 'rect' : 'round', [['rect', 'A rectangle'], ['round', 'A circle or oval']]), pick('style', 'Pattern', 'scallop', [['plain', 'Plain'], ['wave', 'Waves'], ['scallop', 'Scallops'], ['zigzag', 'Zigzag'], ['loops', 'Loops'], ['key', 'Greek key']]), mm('size', 'Depth', 36, 5, 150), mm('gap', 'Repeat every', 60, 10, 300)],
    gen: border },
  path: { label: 'Drawn line', group: 'Lines', hidden: true, set: [yes('closed', 'Closed shape', false), yes('smooth', 'Smooth through points', false)],
    gen: p => { const pts = p.smooth ? smooth(p.points, p.closed) : p.points; return p.closed ? ring(pts) : line(pts); } },

  rake: { label: 'Raked lines', group: 'Fields', set: [num('w', 'Width', W, 20, LONG), num('h', 'Height', H, 20, LONG), by('gap', 'Spacing', 16, 7, 80), mm('amp', 'Wave height', 14, 0, 120), mm('len', 'Wave length', 420, 40, 2000), num('drift', 'Drift', 20, -100, 100, 1, '%'), yes('balance', 'Out and back', true, 'Draws every second line going out and the rest coming back, so sand is not carried to one side.')],
    gen: p => { const n = Math.max(1, Math.floor((p.h - 2 * p.amp) / p.gap)) + 1, s = (p.h - 2 * p.amp) / Math.max(1, n - 1), out = [];
      (p.balance ? balanced(n) : [...Array(n).keys()]).forEach((i, k) => { const y0 = -p.h / 2 + p.amp + i * s, row = curve(x => [x, y0 + p.amp * Math.sin(TAU * x / p.len + i * p.drift / 100)], -p.w / 2, p.w / 2, p.amp ? Math.ceil(p.w / 6) : 1); out.push(...(k % 2 ? row.reverse() : row)); });
      return line(out); } },
  hilbert: { label: 'Hilbert curve', group: 'Fields', set: [num('w', 'Width', W, 40, LONG), num('h', 'Height', H, 40, LONG), by('gap', 'Spacing', 28, 10, 150)],
    gen: p => { const even = v => Math.max(2, 2 * Math.round(v / 2)), nx = even(p.w / p.gap + 1), ny = even(p.h / p.gap + 1), c = []; if (nx >= ny) gilbert(0, 0, nx, 0, 0, ny, c); else gilbert(0, 0, 0, ny, nx, 0, c); return line(c.map(([i, j]) => [(i / (nx - 1) - 0.5) * p.w, (j / (ny - 1) - 0.5) * p.h])); } },
  gosper: { label: 'Gosper curve', group: 'Fields', set: [mm('size', 'Size', 700, 50, 1400), num('depth', 'Detail', 3, 1, 4)],
    gen: p => line(fit(lsystem('A', { A: 'A-B--B+A++AA+B-', B: '+A-BB--B-A++A+B' }, 60, p.depth, 'AB'), p.size, p.size)) },
  dragon: { label: 'Dragon curve', group: 'Fields', set: [mm('size', 'Size', 700, 50, 1400), num('depth', 'Detail', 9, 3, 12)],
    gen: p => line(fit(lsystem('FX', { X: 'X+YF+', Y: '-FX-Y' }, 90, p.depth, 'F'), p.size, p.size)) },
  ripples: { label: 'Ripples', group: 'Fields', set: [num('n', 'Rings', 14, 2, 60), mm('r0', 'Inner radius', 30, 5, 600), by('gap', 'Spacing', 24, 7, 100), num('squash', 'Height', 100, 20, 250, 1, '%')],
    gen: p => { const pts = []; for (let i = 0; i < p.n; i++) { const r = p.r0 + i * p.gap, way = i % 2 ? -1 : 1; pts.push(...curve(a => [r * Math.cos(a), r * Math.sin(a) * p.squash / 100], -Math.PI / 2, -Math.PI / 2 + way * TAU, 240)); } return line(joinUp(pts)); } },
  burst: { label: 'Sunburst', group: 'Fields', set: [num('n', 'Rays', 36, 3, 180), mm('r0', 'Inner radius', 60, 0, 600), mm('r1', 'Outer radius', 380, 20, 900), num('alt', 'Short rays', 70, 10, 100, 1, '%')],
    gen: p => { const pts = []; for (let i = 0; i < p.n; i++) { const a0 = TAU * i / p.n, a1 = TAU * (i + 1) / p.n, r = p.r0 + (p.r1 - p.r0) * (i % 2 ? p.alt / 100 : 1), c = [Math.cos(a0), Math.sin(a0)];
      pts.push([p.r0 * c[0], p.r0 * c[1]], [r * c[0], r * c[1]], [p.r0 * c[0], p.r0 * c[1]]); for (let k = 1; k <= 4; k++) { const a = a0 + (a1 - a0) * k / 4; pts.push([p.r0 * Math.cos(a), p.r0 * Math.sin(a)]); } } return line(pts); } },
  guilloche: { label: 'Guilloche', group: 'Fields', set: [mm('r0', 'Inner radius', 90, 0, 600), mm('r1', 'Outer radius', 380, 30, 900), num('waves', 'Waves', 13, 3, 60), num('laps', 'Laps', 12, 2, 40), num('squash', 'Height', 100, 30, 250, 1, '%')],
    gen: p => { const m = (p.r0 + p.r1) / 2, a = (p.r1 - p.r0) / 2, k = p.waves + 1 / p.laps; return ring(curve(t => { const r = m + a * Math.cos(k * t); return [r * Math.cos(t), r * Math.sin(t) * p.squash / 100]; }, 0, TAU * p.laps, Math.ceil(p.laps * p.waves * 48)).slice(0, -1)); } },

  text: { label: 'Text', group: 'Other', area: true, set: [{ k: 'text', label: 'Text', def: 'Sand', kind: 'text' }, pick('font', 'Font', FONTS[0][0], FONTS), mm('size', 'Letter size', 180, 30, 900), pick('weight', 'Weight', '700', [['400', 'Regular'], ['700', 'Bold'], ['900', 'Black']]), yes('italic', 'Italic', false), pick('align', 'Align', 'center', [['left', 'Left'], ['center', 'Centre'], ['right', 'Right']]), num('leading', 'Line spacing', 1.1, 0.6, 2.5, 0.05), num('spacing', 'Letter spacing', 0, -40, 120)],
    gen: p => (p.baked?.key === bakeKey('text', p) ? p.baked.rings : traceText(p)).map(r => ({ pts: closeRing(r), closed: true })) },
  picture: { label: 'Picture', group: 'Other', area: true, hidden: true, set: [pick('mode', 'Draw as', 'shape', [['shape', 'Solid shapes'], ['waves', 'Shaded waves']]), mm('w', 'Width', 600, 30, 1200), num('level', 'Threshold', 50, 5, 95, 1, '%'), num('detail', 'Detail', 6, 1, 10), yes('invert', 'Swap light and dark', false), by('gap', 'Wave spacing', 18, 10, 60), by('amp', 'Wave height', 8, 2, 40), by('len', 'Wave length', 16, 8, 60)],
    gen: p => {
      if (p.mode !== 'waves') return (p.baked?.key === bakeKey('picture', p) ? p.baked.rings : tracePicture(p)).map(r => ({ pts: closeRing(r), closed: true }));
      const g = pixels(p); if (!g) return [];
      blur(g, p.gw, p.gh, 2);
      const s = p.w / p.gw, h = p.gh * s, n = Math.max(2, Math.floor(h / p.gap)), out = [];
      for (let i = 0; i < n; i++) { const y0 = h / 2 - (i + 0.5) * h / n, row = [], m = Math.ceil(p.w / 2); let ph = 0;
        for (let k = 0; k <= m; k++) { const x = p.w * k / m, gx = clamp(Math.floor(x / s), 0, p.gw - 1), gy = clamp(Math.floor((h / 2 - y0) / s), 0, p.gh - 1), v = clamp((g[gy * p.gw + gx] / 255 - 0.12) / 0.88, 0, 1); ph += TAU * (p.w / m) / p.len; row.push([x - p.w / 2, y0 + p.amp * v * Math.sin(ph)]); }
        out.push(...simplify(i % 2 ? row.reverse() : row, 0.08)); }
      return line(out);
    } },
  import: { label: 'Imported lines', group: 'Other', hidden: true, area: true, set: [], gen: p => p.paths },
};

function joinUp(pts) { return pts.filter((p, i) => !i || dist(p, pts[i - 1]) > 1e-6); }

export function defaults(type) {
  const p = {};
  for (const s of TYPES[type].set) p[s.k] = s.def;
  return p;
}
export { CX, CY };
