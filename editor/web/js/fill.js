// Filling a shape with one unbroken line that starts and ends at the same outline point.
import { DEG, UNIT, closeRing, dist } from './geom.js';
import { distanceField, levelRings } from './raster.js';

function net(n) {
  const adj = Array.from({ length: n }, () => []);
  const link = (a, b, w) => { adj[a].push(b, w); adj[b].push(a, w); };     // w: a cost, or a function that gives it
  /** Cheapest way from a node to any node in `goals` (a Set). */
  const route = (from, goals) => {
    if (goals.has(from)) return [from];
    const cost = new Map([[from, 0]]), prev = new Map(), done = new Set(), heap = [[0, from]];
    while (heap.length) {
      const [c, u] = pop(heap);
      if (done.has(u)) continue;
      done.add(u);
      if (goals.has(u)) { const out = [u]; let k = u; while (k !== from) { k = prev.get(k); out.push(k); } return out.reverse(); }
      const e = adj[u];
      for (let i = 0; i < e.length; i += 2) {
        const v = e[i], w = e[i + 1], d = c + (typeof w === 'number' ? w : w());
        if (!done.has(v) && d < (cost.get(v) ?? Infinity)) { cost.set(v, d); prev.set(v, u); push(heap, [d, v]); }
      }
    }
    return null;
  };
  return { link, route };
}
function push(h, x) { let i = h.push(x) - 1; while (i) { const p = (i - 1) >> 1; if (h[p][0] <= h[i][0]) break; [h[p], h[i]] = [h[i], h[p]]; i = p; } }
function pop(h) {
  const top = h[0], x = h.pop();
  if (h.length) { h[0] = x; for (let i = 0; ;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < h.length && h[l][0] < h[m][0]) m = l; if (r < h.length && h[r][0] < h[m][0]) m = r; if (m === i) break; [h[m], h[i]] = [h[i], h[m]]; i = m; } }
  return top;
}

/**
 * Parallel lines across a shape with holes. Returns {core, loop}: `core` runs from the
 * outline's first point over the whole hatch and back to it, `loop` is the outline itself.
 * The way from one part to the next goes along the outline: a line that is drawn again after its
 * neighbours stands out from them.
 */
export function hatch({ outer, holes }, pitch, angle, edges = true) {
  const c = Math.cos(-angle * DEG), s = Math.sin(-angle * DEG);
  const rot = ([x, y]) => [x * c - y * s, x * s + y * c], unrot = ([x, y]) => [x * c + y * s, -x * s + y * c];
  const rings = [outer, ...holes].map(r => r.map(rot));
  let lo = Infinity, hi = -Infinity;
  for (const p of rings[0]) { lo = Math.min(lo, p[1]); hi = Math.max(hi, p[1]); }
  const count = Math.max(1, Math.floor((hi - lo) / pitch)), first = (lo + hi) / 2 - (count - 1) * pitch / 2 + 1e-5;

  // crossings of every hatch line with every ring
  const P = [], onRing = rings.map(() => []), lines = [];
  const node = p => P.push(p) - 1;
  for (let k = 0; k < count; k++) {
    const y = first + k * pitch, hits = [];
    rings.forEach((r, ri) => {
      for (let i = 0; i < r.length; i++) {
        const a = r[i], b = r[(i + 1) % r.length];
        if ((a[1] > y) === (b[1] > y)) continue;
        const t = (y - a[1]) / (b[1] - a[1]), n = node([a[0] + t * (b[0] - a[0]), y]);
        onRing[ri].push([i + t, n]); hits.push([P[n][0], n]);
      }
    });
    hits.sort((p, q) => p[0] - q[0]);
    const row = [];
    for (let i = 0; i + 1 < hits.length; i += 2) if (hits[i + 1][0] - hits[i][0] > 1.5 * UNIT) row.push({ a: hits[i][1], b: hits[i + 1][1], xa: hits[i][0], xb: hits[i + 1][0] });
    lines.push(row);
  }

  // walk of each ring: its corners and its crossings, in order
  const walk = rings.map((r, ri) => {
    const all = r.map((p, i) => [i, node(p)]).concat(onRing[ri]).sort((p, q) => p[0] - q[0]);
    return all.map(e => e[1]);
  });
  const G = net(P.length), where = new Map();
  const cum = walk.map((w, ri) => {
    const d = [0];
    w.forEach((n, i) => { where.set(n, [ri, i]); const m = w[(i + 1) % w.length], L = dist(P[n], P[m]); G.link(n, m, L + 1e-6); d.push(d[i] + L); });
    return d;
  });
  // Passing a line that is still to come, or straight back over the last one, leaves no trace.
  let last = null;
  for (const row of lines) for (const sp of row) G.link(sp.a, sp.b, () => { const L = sp.xb - sp.xa; return sp === last ? L * 0.5 : left.has(sp.cell) ? L * 1.5 + 2 : L * 25 + 25; });

  const along = (u, v) => {                         // step from one line to the next, on the outline if it stays between them
    const [ru, iu] = where.get(u), [rv, iv] = where.get(v);
    const jump = [v];
    if (ru !== rv) return jump;
    const w = walk[ru], n = w.length, total = cum[ru][n], f = (cum[ru][iv] - cum[ru][iu] + total) % total;
    const lo = Math.min(P[u][1], P[v][1]) - 0.1 * pitch, hi = Math.max(P[u][1], P[v][1]) + 0.1 * pitch;
    const step = f <= total - f ? 1 : n - 1, close = Math.min(f, total - f) <= 4 * pitch;
    for (const s of [step, n - step]) {
      const out = [];
      for (let i = iu; i !== iv;) { i = (i + s) % n; const q = P[w[i]]; if (!(close && s === step) && (q[1] < lo || q[1] > hi)) break; out.push(w[i]); }
      if (out[out.length - 1] === v) return out;
    }
    return jump;
  };

  // blocks of lines that follow each other without splitting
  const over = (p, q) => p.xa < q.xb && q.xa < p.xb;
  const cells = [];
  lines.forEach((row, k) => row.forEach(sp => {
    const up = k ? lines[k - 1].filter(q => over(q, sp)) : [];
    if (up.length === 1 && row.filter(q => over(q, up[0])).length === 1) { sp.cell = up[0].cell; sp.cell.push(sp); }
    else cells.push(sp.cell = [sp]);
  }));

  const start = walk[0][0], path = [start];
  const left = new Set(cells);
  const go = goals => { const r = G.route(path[path.length - 1], goals); last = null; if (r) path.push(...r.slice(1)); return !!r; };
  // The outline of a hole is drawn as soon as all lines that end on it are there, while the ball is close by.
  const bare = new Set(edges ? walk.keys() : []); bare.delete(0);
  const touches = (cell, ri) => cell.some(sp => where.get(sp.a)[0] === ri || where.get(sp.b)[0] === ri);
  const rim = ri => {
    if (!go(new Set(walk[ri]))) return;
    const w = walk[ri], i = w.indexOf(path[path.length - 1]);
    for (let k = 1; k <= w.length; k++) path.push(w[(i + k) % w.length]);
    bare.delete(ri);
  };
  while (left.size) {
    const ends = new Map();
    for (const cell of left) for (const [sp, dir] of [[cell[0], 1], [cell[cell.length - 1], -1]]) for (const side of ['a', 'b']) if (!ends.has(sp[side])) ends.set(sp[side], [cell, dir, side]);
    if (!go(new Set(ends.keys()))) break;
    const [cell, dir, side0] = ends.get(path[path.length - 1]);
    let side = side0;
    const seq = dir > 0 ? cell : cell.slice().reverse();
    seq.forEach((sp, i) => {
      if (i) path.push(...along(path[path.length - 1], sp[side]));
      side = side === 'a' ? 'b' : 'a';
      path.push(sp[side]);
    });
    left.delete(cell); last = seq[seq.length - 1];
    for (const ri of [...bare]) if (touches(cell, ri) && ![...left].some(c => touches(c, ri))) { rim(ri); last = seq[seq.length - 1]; }
  }
  for (const ri of [...bare]) rim(ri);
  go(new Set([start]));
  const world = path.map(n => unrot(P[n]));
  return { core: world.filter((p, i) => !i || dist(p, world[i - 1]) > 1e-3), loop: closeRing(outer) };
}

/**
 * Rings that follow the outline inward. Each ring hangs on a neighbour that is one step away, so
 * the way between two of them never leaves the shape, however it bends. The ball walks the
 * outline, turns off to the rings that hang on it, and comes back; the outline itself is drawn last.
 */
export function contourFill({ outer, holes }, pitch) {
  const step = Math.max(1, Math.min(4 * UNIT, pitch / 2)), rings = [];
  const add = (r, level) => {                       // points close enough together to find the shortest way across
    const pts = [];
    r.forEach((a, i) => { const b = r[(i + 1) % r.length], n = Math.max(1, Math.ceil(dist(a, b) / step)); for (let k = 0; k < n; k++) pts.push([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n]); });
    rings.push({ pts, level, kids: [] });
  };
  add(outer, 0);
  for (const h of holes) add(h, 0);
  const field = distanceField([outer, ...holes], 2);
  let deepest = 0;
  if (field) for (const v of field.f) if (v > deepest) deepest = v;
  for (let level = 1; level * pitch < deepest; level++) for (const r of levelRings(field, level * pitch)) add(r, level);

  // the shortest way between every two rings that lie next to each other
  const cell = 2.2 * pitch, grid = new Map(), key = (x, y) => Math.floor(x / cell) * 65536 + Math.floor(y / cell), ways = new Map();
  rings.forEach((r, ri) => r.pts.forEach((p, i) => { const k = key(p[0], p[1]); if (grid.has(k)) grid.get(k).push([ri, i]); else grid.set(k, [[ri, i]]); }));
  rings.forEach((r, ri) => r.pts.forEach((p, i) => {
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (const [qi, j] of grid.get(key(p[0] + dx * cell, p[1] + dy * cell)) || []) {
      if (qi <= ri || Math.abs(rings[qi].level - r.level) > 1) continue;
      const d = dist(p, rings[qi].pts[j]), k = ri * 65536 + qi, w = ways.get(k);
      if (d <= cell && (!w || d < w.d)) ways.set(k, { d, a: ri, i, b: qi, j });
    }
  }));
  const near = rings.map(() => []), hung = new Set([0]);
  for (const w of ways.values()) { near[w.a].push(w); near[w.b].push(w); }
  const hang = (from, i, to, j) => { rings[from].kids.push({ i, to, j }); hung.add(to); };
  while (hung.size < rings.length) {
    let best = null;
    for (const r of hung) for (const w of near[r]) if (hung.has(w.a) !== hung.has(w.b) && (!best || w.d < best.d)) best = w;
    if (best) { if (hung.has(best.a)) hang(best.a, best.i, best.b, best.j); else hang(best.b, best.j, best.a, best.i); continue; }
    const lost = rings.findIndex((_, i) => !hung.has(i));                  // nothing next to it: take the nearest there is
    let d = Infinity, at = null;
    for (const r of hung) rings[r].pts.forEach((p, i) => { const e = dist(p, rings[lost].pts[0]); if (e < d) { d = e; at = [r, i]; } });
    hang(at[0], at[1], lost, 0);
  }

  const out = [];
  const draw = (ri, from, whole) => {               // first what hangs on a ring, then the ring, so every ring ends up on top of the next one in
    const { pts, kids } = rings[ri], n = pts.length;
    for (const k of kids) {                         // the first place after `from` that is as good as the best one
      const to = rings[k.to].pts, limit = dist(pts[k.i], to[k.j]) * 1.15 + 0.2;
      search: for (let s = 0; s < n; s++) { const i = (from + s) % n; for (let j = 0; j < to.length; j++) if (dist(pts[i], to[j]) <= limit) { k.i = i; k.j = j; break search; } }
    }
    kids.sort((a, b) => (a.i - from + n) % n - (b.i - from + n) % n);
    let at = 0;
    const step = d => { at += d; out.push(pts[(from + at + n) % n]); };
    out.push(pts[from]);
    for (const k of kids) { while (at < (k.i - from + n) % n) step(1); draw(k.to, k.j, true); out.push(pts[k.i]); }
    if (whole) for (let k = 1; k <= n; k++) out.push(pts[(from + at + k) % n]);
    if (at <= n / 2) while (at > 0) step(-1); else while (at < n) step(1);
  };
  draw(0, 0, false);                                // the outline itself comes last, as `loop`
  return { core: out, loop: closeRing(outer) };
}
