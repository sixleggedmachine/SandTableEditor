// Shapes as pixels: outlines traced from a grid, and shapes grown or shrunk by a distance.
import { bbox, simplifyRing } from './geom.js';

/**
 * Trace the line where a grid of values crosses `level` (marching squares).
 * Returns closed rings in grid units, without a repeated last point.
 */
export function trace(v, w, h, level) {
  const next = new Map(), P = w * h;               // edge ids: horizontal y*w+x, vertical P+y*w+x
  const at = (x, y) => (x < 0 || y < 0 || x >= w || y >= h ? -Infinity : v[y * w + x]);
  const id = [(x, y) => (y + 1) * (w + 2) + x + 1, (x, y) => (P + 4 * (w + h + 4)) + (y + 1) * (w + 2) + x + 1];
  const pos = new Map();
  const lerp = (a, b) => (a === -Infinity || b === -Infinity ? 0.5 : (level - a) / (b - a));
  const edge = (side, x, y, a, b, c, d) => {       // corners a(x,y) b(x+1,y) c(x+1,y+1) d(x,y+1)
    let k, p;
    if (side === 0) { k = id[0](x, y); p = [x + lerp(a, b), y]; }
    else if (side === 1) { k = id[1](x + 1, y); p = [x + 1, y + lerp(b, c)]; }
    else if (side === 2) { k = id[0](x, y + 1); p = [x + lerp(d, c), y + 1]; }
    else { k = id[1](x, y); p = [x, y + lerp(a, d)]; }
    if (!pos.has(k)) pos.set(k, p);
    return k;
  };
  // for each case: pairs of (from side, to side), with the shape on the left
  const T = [[], [[0, 3]], [[1, 0]], [[1, 3]], [[2, 1]], null, [[2, 0]], [[2, 3]], [[3, 2]], [[0, 2]], null, [[1, 2]], [[3, 1]], [[0, 1]], [[3, 0]], []];
  for (let y = -1; y < h; y++) for (let x = -1; x < w; x++) {
    const a = at(x, y), b = at(x + 1, y), c = at(x + 1, y + 1), d = at(x, y + 1);
    const m = (a > level ? 1 : 0) | (b > level ? 2 : 0) | (c > level ? 4 : 0) | (d > level ? 8 : 0);
    if (m === 0 || m === 15) continue;
    let segs = T[m];
    if (!segs) {
      const mid = (a + b + c + d) / 4 > level;
      segs = m === 5 ? (mid ? [[2, 3], [0, 1]] : [[0, 3], [2, 1]]) : (mid ? [[3, 0], [1, 2]] : [[1, 0], [3, 2]]);
    }
    for (const [s, e] of segs) next.set(edge(s, x, y, a, b, c, d), edge(e, x, y, a, b, c, d));
  }
  const rings = [];
  while (next.size) {
    const start = next.keys().next().value, ring = [];
    let k = start;
    do { ring.push(pos.get(k)); const n = next.get(k); next.delete(k); k = n; } while (k !== undefined && k !== start);
    if (ring.length > 2) rings.push(ring);
  }
  return rings;
}

/** Squared distance to the nearest cell where src is 0 (Felzenszwalb and Huttenlocher). */
function edt(src, w, h) {
  const n = Math.max(w, h), f = new Float64Array(n), d = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1);
  const g = Float64Array.from(src, s => (s ? 1e12 : 0));
  const pass = len => {
    let k = 0; v[0] = 0; z[0] = -Infinity; z[1] = Infinity;
    for (let q = 1; q < len; q++) {
      let s;
      do { const r = v[k]; s = (f[q] + q * q - (f[r] + r * r)) / (2 * q - 2 * r); } while (s <= z[k] && --k > -1);
      k++; v[k] = q; z[k] = s; z[k + 1] = Infinity;
    }
    k = 0;
    for (let q = 0; q < len; q++) { while (z[k + 1] < q) k++; d[q] = (q - v[k]) * (q - v[k]) + f[v[k]]; }
  };
  for (let x = 0; x < w; x++) { for (let y = 0; y < h; y++) f[y] = g[y * w + x]; pass(h); for (let y = 0; y < h; y++) g[y * w + x] = d[y]; }
  for (let y = 0; y < h; y++) { for (let x = 0; x < w; x++) f[x] = g[y * w + x]; pass(w); for (let x = 0; x < w; x++) g[y * w + x] = d[x]; }
  return g;
}

function frame(lists, margin) {
  const b = bbox(lists);
  if (!b) return null;
  const span = Math.max(b.w, b.h) + 2 * margin, res = Math.min(1.5, Math.max(0.5, span / 1200));
  const x0 = b.x0 - margin - 2 * res, y0 = b.y0 - margin - 2 * res;
  return { x0, y0, res, w: Math.ceil((b.w + 2 * margin) / res) + 5, h: Math.ceil((b.h + 2 * margin) / res) + 5 };
}

/** Cells whose centre is inside the rings (even-odd). */
function fillGrid(rings, { x0, y0, res, w, h }) {
  const g = new Uint8Array(w * h);
  for (let j = 0; j < h; j++) {
    const y = y0 + (j + 0.5) * res, xs = [];
    for (const r of rings) for (let i = 0, k = r.length - 1; i < r.length; k = i++) {
      const a = r[k], b = r[i];
      if ((a[1] > y) !== (b[1] > y)) xs.push(a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0]));
    }
    xs.sort((p, q) => p - q);
    for (let i = 0; i + 1 < xs.length; i += 2) {
      const a = Math.max(0, Math.ceil((xs[i] - x0) / res - 0.5)), b = Math.min(w - 1, Math.floor((xs[i + 1] - x0) / res - 0.5));
      if (b >= a) g.fill(1, j * w + a, j * w + b + 1);
    }
  }
  return g;
}

/** Distance to the edge of the shape in mm, positive inside. */
export function distanceField(rings, margin = 0) {
  const fr = frame(rings, margin);
  if (!fr) return null;
  const g = fillGrid(rings, fr), inn = edt(g, fr.w, fr.h), out = edt(g.map(v => 1 - v), fr.w, fr.h);
  const f = new Float32Array(g.length);
  for (let i = 0; i < f.length; i++) f[i] = (g[i] ? Math.sqrt(inn[i]) - 0.5 : 0.5 - Math.sqrt(out[i])) * fr.res;
  return { ...fr, f };
}

export function levelRings({ f, x0, y0, res, w, h }, level, tol = 0.3) {
  return trace(f, w, h, level)
    .map(r => simplifyRing(r.map(([x, y]) => [x0 + (x + 0.5) * res, y0 + (y + 0.5) * res]), tol)).filter(r => r.length > 2);
}

/** Rings grown by d mm (shrunk when negative). */
export function offsetRings(rings, d) {
  const field = distanceField(rings, Math.max(0, d) + 2);
  return field ? levelRings(field, -d) : [];
}

/** Lines thickened to a band `width` mm wide, as rings. */
export function thicken(lines, width) {
  const fr = frame(lines, width / 2 + 2);
  if (!fr) return [];
  const { x0, y0, res, w, h } = fr, g = new Uint8Array(w * h).fill(1);
  for (const pts of lines) for (let i = 0; i < pts.length; i++) {
    const a = pts[Math.max(0, i - 1)], b = pts[i], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (res * 0.5)));
    for (let k = 0; k <= n; k++) {
      const cx = Math.floor((a[0] + (b[0] - a[0]) * k / n - x0) / res), cy = Math.floor((a[1] + (b[1] - a[1]) * k / n - y0) / res);
      if (cx >= 0 && cy >= 0 && cx < w && cy < h) g[cy * w + cx] = 0;
    }
  }
  const d = edt(g, w, h), f = new Float32Array(d.length);
  for (let i = 0; i < f.length; i++) f[i] = width / 2 - Math.sqrt(d[i]) * res;
  return levelRings({ ...fr, f }, 0, 0.35);
}
