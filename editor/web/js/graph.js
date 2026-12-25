// Finds a way for the ball between two shapes that shows as little as possible. The ball
// never lifts, so a move across open sand is a visible line. Retracing a line that is already
// there, or running along the wall, is not. The exception is the inside of a letter or another
// filled shape: a second pass over its hatch leaves a band, so the way goes around on the outline.
// The lines of the last cleaning pass can be ways too. They run past every shape and meet at the wall.
import { RING, UNIT, alongWall, dist, inRing, onWall, toWall } from './geom.js';

// NEAR: a line this close to another one does not show as its own. STEP is small enough for two lines that
// cross to have points that near to each other.
const STEP = 6 * UNIT, NEAR = 4.5 * UNIT, CELL = 6 * UNIT;
export const COST = { drawn: 0.03, wall: 0.25, open: 1, hop: 1, inside: 4, swept: 0.05, beside: 0.3 };   // per mm; `inside` and `beside` come on top of the others
const APART = 15;                                   // open sand costs this much more when there are cleaning lines to follow: metres of them for one short link
const BESIDE = 12 * UNIT;                           // a cleaning line this close to a drawn one: following it pushes sand onto that line

/** A filled shape as the router sees it: its outline, its holes and their bounds. */
export function solid(rings) {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const [x, y] of rings[0]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  return { rings, x0, x1, y0, y1 };
}
const within = (p, s) => p[0] > s.x0 && p[0] < s.x1 && p[1] > s.y0 && p[1] < s.y1 && inRing(p, s.rings[0]) && !s.rings.slice(1).some(r => inRing(p, r));
/** From a point to a straight piece of line. */
export const toLine = (p, a, b) => { const x = b[0] - a[0], y = b[1] - a[1], q = x * x + y * y, t = q ? Math.max(0, Math.min(1, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / q)) : 0; return Math.hypot(p[0] - a[0] - t * x, p[1] - a[1] - t * y); };

export class Trails {
  /**
   * `solids`: every filled shape of the drawing, also those that come later. `swept`: the line of
   * the last cleaning pass, when the ball may travel along it.
   */
  constructor(solids = [], swept = null) {
    this.solids = solids; this.toll = []; this.swept = !!swept;
    this.x = []; this.y = []; this.adj = []; this.kind = []; this.grid = new Map();
    this.cost = []; this.prev = []; this.stamp = []; this.done = []; this.gen = 0; this.drawn = 0;
    this.last = -1;
    this.addPath([...RING, RING[0]], 'wall');
    this.rim = this.x.length;
    if (swept) this.addPath(swept, 'swept');
    this.last = -1;
  }

  key(x, y) { return Math.floor(x / CELL) * 4096 + Math.floor(y / CELL); }

  node(x, y, kind, before) {
    const n = this.x.length;
    this.x.push(x); this.y.push(y); this.adj.push([]); this.kind.push(kind); this.toll.push(0);
    this.cost.push(0); this.prev.push(-1); this.stamp.push(0); this.done.push(0);
    const near = [];
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const cell = this.grid.get(this.key(x + i * CELL, y + j * CELL));
      if (cell) for (const m of cell) { const d = Math.hypot(this.x[m] - x, this.y[m] - y); if (d <= NEAR && m !== before) near.push([d, m]); }
    }
    near.sort((a, b) => a[0] - b[0]);
    for (const [d, m] of near.slice(0, 4)) { const w = d * COST.open + (d < 0.05 ? 0 : COST.hop) + (d < 1 ? 0 : COST.inside * (kind === 'inside' || this.kind[m] === 'inside' ? d : this.crossing([x, y], [this.x[m], this.y[m]]))); this.adj[n].push(m, w); this.adj[m].push(n, w); }
    const k = this.key(x, y), cell = this.grid.get(k);
    if (cell) cell.push(n); else this.grid.set(k, [n]);
    return n;
  }

  /** Remember a line the ball has drawn; `last` becomes its end. */
  addPath(pts, kind = 'drawn') {
    const f = kind === 'inside' ? COST.drawn + COST.inside : COST[kind];
    let prev = -1;
    for (let i = 0; i < pts.length; i++) {
      const b = pts[i], a = i ? pts[i - 1] : b, L = dist(a, b), n = Math.max(1, Math.ceil(L / STEP));
      for (let k = i ? 1 : 0; k <= (i ? n : 0); k++) {
        const m = this.node(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, kind, prev);
        if (prev >= 0) { const w = L / n * f + 1e-4; this.adj[prev].push(m, w); this.adj[m].push(prev, w); }
        prev = m;
        if (this.swept && kind === 'drawn') this.brush(this.x[m], this.y[m]);
      }
    }
    this.last = prev;
  }

  /** Nodes within `r` of a place. */
  * around(x, y, r) {
    const k = Math.ceil(r / CELL);
    for (let i = -k; i <= k; i++) for (let j = -k; j <= k; j++) for (const n of this.grid.get(this.key(x + i * CELL, y + j * CELL)) || []) if (Math.hypot(this.x[n] - x, this.y[n] - y) <= r) yield n;
  }

  touches([x, y]) { for (const n of this.around(x, y, NEAR)) if (this.toll[n] < COST.inside) return true; return false; }

  /** A line is drawn here: cleaning lines next to it are better left alone. */
  brush(x, y) { for (const n of this.around(x, y, BESIDE)) if (this.kind[n] === 'swept' && !this.toll[n]) this.toll[n] = COST.beside * STEP; }

  /** A filled shape is drawn: whatever lies under it is no longer a way to hide on. */
  cover(s) {
    for (let i = Math.floor(s.x0 / CELL); i <= Math.floor(s.x1 / CELL); i++) for (let j = Math.floor(s.y0 / CELL); j <= Math.floor(s.y1 / CELL); j++) {
      for (const n of this.grid.get(i * 4096 + j) || []) {
        const p = [this.x[n], this.y[n]];
        if (this.kind[n] === 'inside' || !within(p, s) || s.rings.some(r => r.some((a, k) => toLine(p, a, r[(k + 1) % r.length]) < NEAR / 2))) continue;
        this.toll[n] = COST.inside * STEP;
      }
    }
  }

  /** How many mm of a straight move lie inside filled shapes; stops counting at `enough`. */
  crossing(a, b, enough = Infinity) {
    const L = dist(a, b), x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
    let mm = 0;
    if (L < 1e-6) return 0;
    for (const s of this.solids) {
      if (x1 < s.x0 || x0 > s.x1 || y1 < s.y0 || y0 > s.y1) continue;
      if (mm >= enough) break;
      const ts = [], dx = b[0] - a[0], dy = b[1] - a[1];
      for (const r of s.rings) for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
        const p = r[j], q = r[i];
        if ((p[0] < x0 && q[0] < x0) || (p[0] > x1 && q[0] > x1) || (p[1] < y0 && q[1] < y0) || (p[1] > y1 && q[1] > y1)) continue;
        const sp = dx * (p[1] - a[1]) - dy * (p[0] - a[0]), sq = dx * (q[1] - a[1]) - dy * (q[0] - a[0]);
        if (sp > 0 === sq > 0) continue;             // both ends on one side; a corner on the line counts for one side only
        const v = sp / (sp - sq), t = ((p[0] + v * (q[0] - p[0]) - a[0]) * dx + (p[1] + v * (q[1] - p[1]) - a[1]) * dy) / (L * L);
        if (t > 0 && t < 1) ts.push(t);
      }
      ts.push(1); ts.sort((p, q) => p - q);
      let from = 0, inside = null;                   // known from the first stretch that is long enough to tell
      for (const t of ts) {
        if (inside === null && (t - from) * L > 0.3) inside = within([a[0] + dx * (t + from) / 2, a[1] + dy * (t + from) / 2], s);
        if (inside) mm += (t - from) * L;
        if (inside !== null) inside = !inside;
        from = t;
      }
    }
    return mm;
  }

  /**
   * Cheapest way from the ball's place (or from anywhere on the wall when nothing is drawn yet)
   * to one of the candidate points. Returns {pts, open, at}: the way, the length of its part
   * over open sand, and which candidate it reaches.
   */
  route(cands) {
    if (this.last < 0 && !this.swept) {             // the cleaning pass brings the ball to any point of the wall
      let at = 0, least = Infinity;
      cands.forEach((p, i) => { const q = toWall(p); let d = dist(p, q); if (d < least && (d += COST.inside * this.crossing(q, p)) < least) { least = d; at = i; } });
      const w = toWall(cands[at]);
      return { pts: [w, cands[at]], open: dist(w, cands[at]), at };
    }
    const stride = Math.max(1, Math.ceil(cands.length / 60)), coarse = [];
    for (let i = 0; i < cands.length; i += stride) coarse.push(i);
    let mx = 0, my = 0, rad = 0;
    for (const i of coarse) { mx += cands[i][0]; my += cands[i][1]; }
    mx /= coarse.length; my /= coarse.length;
    for (const p of cands) rad = Math.max(rad, Math.hypot(p[0] - mx, p[1] - my));
    const g = ++this.gen, heap = [];
    const seen = (n, c, p) => { this.stamp[n] = g; this.cost[n] = c; this.prev[n] = p; hpush(heap, c, n); };
    if (this.last >= 0) seen(this.last, 0, -1); else for (let n = 0; n < this.rim; n++) seen(n, 0, -1);
    const leg = d => (d <= NEAR || !this.swept ? d : d * APART), touch = new Map();      // touch: the nodes that are at a candidate already
    if (this.swept) cands.forEach((p, i) => { for (const n of this.around(p[0], p[1], NEAR)) { const d = dist(p, [this.x[n], this.y[n]]), t = touch.get(n); if (!t || d < t[0]) touch.set(n, [d, i]); } });
    let best = Infinity, bn = -1, bi = 0;
    while (heap.length) {
      const n = hpop(heap), c = this.cost[n];
      if (this.done[n] === g) continue;
      this.done[n] = g;
      if (c >= best) break;
      const x = this.x[n], y = this.y[n];
      const t = touch.get(n);
      if (t && c + t[0] < best) { best = c + t[0]; bn = n; bi = t[1]; }
      if (c + leg(Math.max(0, Math.hypot(x - mx, y - my) - rad)) < best) {
        const near = [];
        for (const i of coarse) { const d = c + leg(Math.hypot(cands[i][0] - x, cands[i][1] - y)); if (d < best) near.push([d, i]); }
        if (near.length > 1) near.sort((p, q) => p[0] - q[0]);
        for (const [d, i] of near) { if (d >= best) break; const e = d + COST.inside * this.crossing([x, y], cands[i], (best - d) / COST.inside); if (e < best) { best = e; bn = n; bi = i; } }
      }
      const e = this.adj[n];
      for (let i = 0; i < e.length; i += 2) {
        const m = e[i], d = c + e[i + 1] + this.toll[m];
        if (this.done[m] !== g && (this.stamp[m] !== g || d < this.cost[m])) seen(m, d, n);
      }
    }
    const at = [this.x[bn], this.y[bn]];
    for (let i = Math.max(0, bi - stride); i <= Math.min(cands.length - 1, bi + stride); i++) if (dist(cands[i], at) < dist(cands[bi], at)) bi = i;
    const pts = [cands[bi]];
    for (let n = bn; n >= 0; n = this.prev[n]) pts.push([this.x[n], this.y[n]]);
    pts.reverse();
    return { pts, open: dist(at, cands[bi]), at: bi };
  }

  /** The way along the walls, for a shape that asks for it. */
  byWall(from, cands) {
    let bi = 0, bd = Infinity;
    cands.forEach((p, i) => { const d = dist(p, toWall(p)); if (d < bd) { bd = d; bi = i; } });
    const b = cands[bi], w = toWall(b);
    if (!from) return { pts: [w, b], open: bd, at: bi };
    const a = toWall(from);
    return { pts: [from, a, ...alongWall(a, w), b], open: dist(from, a) + bd, at: bi, whole: true };
  }
}

export { onWall };

function hpush(h, c, n) {
  let i = h.push([c, n]) - 1;
  while (i) { const p = (i - 1) >> 1; if (h[p][0] <= h[i][0]) break; const t = h[p]; h[p] = h[i]; h[i] = t; i = p; }
}
function hpop(h) {
  const top = h[0][1], x = h.pop();
  if (h.length) {
    h[0] = x;
    for (let i = 0; ;) {
      const l = 2 * i + 1, r = l + 1; let m = i;
      if (l < h.length && h[l][0] < h[m][0]) m = l;
      if (r < h.length && h[r][0] < h[m][0]) m = r;
      if (m === i) break;
      const t = h[m]; h[m] = h[i]; h[i] = t; i = m;
    }
  }
  return top;
}
