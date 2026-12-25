// Plain geometry on [x, y] points, in millimetres, upright as the viewer sees the table:
// x from left to right, y from bottom to top. The drawing area is a rectangle, with or without
// rounded corners, or round or oval.

export const TAU = Math.PI * 2, DEG = Math.PI / 180;

/** The table the project began with. Designs from before there was a choice were made for it. */
export const FIRST = { id: 'main', name: 'Sand table', mech: 'corexy', format: 'xy', home: 'tr', swap: false, ball: 15.85, sand: 3, feed: 1750, hours: 6, card: true, toolmade: true,
  area: { x0: 10, y0: 40, x1: 850, y1: 1490, shape: 'rect', corner: 0 } };

/** Width of the groove a ball leaves: where it meets the surface of the sand. */
export const track = (ball, sand) => { const r = ball / 2; return 2 * Math.sqrt(r * r - (r - Math.min(sand, r)) ** 2); };

/** How wide the line of a ball is, compared with the first table. */
export const unitOf = (ball, sand) => Math.min(ball / FIRST.ball, track(ball, sand) / track(FIRST.ball, FIRST.sand));

/*  TABLE the table's settings   AREA {x0, y0, x1, y1, shape, corner}   W, H, CX, CY its size and centre
    BALL  the ball, SAND the depth of the sand   RING the rim as a polygon, counter-clockwise
    UNIT  how wide a line is here, compared with the first table: spacings and tolerances scale with it
    SIZE  how large the table is, compared with the first: what new shapes start with scales with it  */
export let TABLE, AREA, W, H, CX, CY, BALL, SAND, UNIT, SIZE, RING;
const FACETS = 360, QUARTER = 12;                  // straight pieces of a round rim and of one rounded corner, as in tables.py
let wallWalk, wallCum;

/** Choose the table. Called once, before the modules that work with these numbers are loaded. */
export function useTable(t) {
  TABLE = t; AREA = t.area; BALL = t.ball; SAND = t.sand;
  W = AREA.x1 - AREA.x0; H = AREA.y1 - AREA.y0; CX = (AREA.x0 + AREA.x1) / 2; CY = (AREA.y0 + AREA.y1) / 2;
  UNIT = unitOf(BALL, SAND);
  SIZE = +(Math.min(W, H) / 840).toFixed(3);
  RING = ringOf(AREA);
  wallWalk = walker(RING); wallCum = [0];
  RING.forEach((p, i) => wallCum.push(wallCum[i] + dist(p, RING[(i + 1) % RING.length])));
}
export function ringOf({ x0, y0, x1, y1, shape, corner }) {
  const a = (x1 - x0) / 2, b = (y1 - y0) / 2, r = corner || 0;
  if (shape !== 'rect') return Array.from({ length: FACETS }, (_, i) => [x0 + a + a * Math.cos(TAU * i / FACETS), y0 + b + b * Math.sin(TAU * i / FACETS)]);
  if (!r) return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  return [[x0 + r, y0 + r, 180], [x1 - r, y0 + r, 270], [x1 - r, y1 - r, 0], [x0 + r, y1 - r, 90]].flatMap(([cx, cy, from]) =>
    Array.from({ length: QUARTER + 1 }, (_, i) => { const w = (from + 90 * i / QUARTER) * DEG; return [cx + r * Math.cos(w), cy + r * Math.sin(w)]; }));
}
/** How much a w by h box can grow to just fit an area. */
export const fitScale = (w, h, a = AREA) => (a.shape === 'rect' ? Math.min((a.x1 - a.x0) / w, (a.y1 - a.y0) / h) : 1 / Math.hypot(w / (a.x1 - a.x0), h / (a.y1 - a.y0)));
/** Whole numbers for large sizes, halves for small ones, so scaled settings stay readable. */
export const nice = v => (Math.abs(v) >= 20 || Number.isInteger(v) ? Math.round(v) : Math.round(v * 2) / 2);

export const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const same = (a, b, e = 1e-6) => Math.abs(a[0] - b[0]) < e && Math.abs(a[1] - b[1]) < e;

export function length(pts) {
  let s = 0;
  for (let i = 1; i < pts.length; i++) s += dist(pts[i - 1], pts[i]);
  return s;
}

export function bbox(lists) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const pts of lists) for (const [x, y] of pts) {
    if (x < x0) x0 = x; if (x > x1) x1 = x;
    if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  return x0 > x1 ? null : { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
}

/** scale, then rotate (degrees, counter-clockwise), then move */
export function mapper({ x = 0, y = 0, rot = 0, sx = 1, sy = 1 }) {
  const c = Math.cos(rot * DEG), s = Math.sin(rot * DEG);
  return ([px, py]) => { const u = px * sx, v = py * sy; return [x + u * c - v * s, y + u * s + v * c]; };
}

export function unmapper({ x = 0, y = 0, rot = 0, sx = 1, sy = 1 }) {
  const c = Math.cos(rot * DEG), s = Math.sin(rot * DEG);
  return ([px, py]) => { const u = px - x, v = py - y; return [(u * c + v * s) / (sx || 1e-9), (-u * s + v * c) / (sy || 1e-9)]; };
}

/** Ramer-Douglas-Peucker, iterative so long paths cannot overflow the stack. */
export function simplify(pts, tol = 0.05) {
  const n = pts.length;
  if (n < 3) return pts.slice();
  const keep = new Uint8Array(n); keep[0] = keep[n - 1] = 1;
  const stack = [[0, n - 1]];
  while (stack.length) {
    const [a, b] = stack.pop();
    const [ax, ay] = pts[a], dx = pts[b][0] - ax, dy = pts[b][1] - ay, L2 = dx * dx + dy * dy;
    let worst = tol * tol, at = -1;
    for (let i = a + 1; i < b; i++) {
      const px = pts[i][0] - ax, py = pts[i][1] - ay;
      const t = L2 > 0 ? clamp((px * dx + py * dy) / L2, 0, 1) : 0;
      const ex = px - t * dx, ey = py - t * dy, d = ex * ex + ey * ey;
      if (d > worst) { worst = d; at = i; }
    }
    if (at > 0) { keep[at] = 1; stack.push([a, at], [at, b]); }
  }
  return pts.filter((_, i) => keep[i]);
}

/** A closed ring without its repeated last point, simplified. */
export function simplifyRing(ring, tol) {
  if (ring.length < 5) return ring;
  let far = 0, best = -1;                         // split at the point furthest from the first
  for (let i = 1; i < ring.length; i++) { const d = dist(ring[0], ring[i]); if (d > best) { best = d; far = i; } }
  const a = simplify(ring.slice(0, far + 1), tol), b = simplify(ring.slice(far).concat([ring[0]]), tol);
  return a.concat(b.slice(1, -1));
}

/** Sample f(t) finely, then drop the points that do not matter. */
export function curve(f, t0, t1, n, tol = 0.05) {
  const pts = [];
  for (let i = 0; i <= n; i++) pts.push(f(t0 + (t1 - t0) * i / n));
  return simplify(pts, tol);
}

export function ringArea(r) {
  let a = 0;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += r[j][0] * r[i][1] - r[i][0] * r[j][1];
  return a / 2;
}

export function inRing([x, y], r) {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const yi = r[i][1], yj = r[j][1];
    if ((yi > y) !== (yj > y) && x < (r[j][0] - r[i][0]) * (y - yi) / (yj - yi) + r[i][0]) c = !c;
  }
  return c;
}

export const closeRing = r => (r.length && !same(r[0], r[r.length - 1]) ? r.concat([r[0]]) : r);
export const openRing = r => (r.length > 1 && same(r[0], r[r.length - 1], 1e-4) ? r.slice(0, -1) : r);

/** Rings of any orientation -> [{outer, holes}], by how deeply they are nested (even-odd). */
export function groupRings(rings) {
  const rs = rings.filter(r => r.length > 2 && Math.abs(ringArea(r)) > 1)
    .map(r => ({ r, a: Math.abs(ringArea(r)), b: bbox([r]) })).sort((p, q) => q.a - p.a);
  const out = [];
  rs.forEach((q, i) => {
    let depth = 0, parent = null;
    for (let k = 0; k < i; k++) {
      const p = rs[k];
      if (q.b.x0 >= p.b.x0 && q.b.x1 <= p.b.x1 && q.b.y0 >= p.b.y0 && q.b.y1 <= p.b.y1 && inRing(q.r[0], p.r)) { depth++; parent = p; }
    }
    q.depth = depth;
    if (depth % 2 === 0) { q.group = { outer: q.r, holes: [] }; out.push(q.group); }
    else if (parent?.group) parent.group.holes.push(q.r);
    else out.push({ outer: q.r, holes: [] });
  });
  return out;
}

/** Whether a point of the unit circle is also inside the polygon that stands for it. */
function inFacets(u, v, step) {
  const q = u * u + v * v, c = Math.cos(step / 2);
  if (q <= c * c) return true;
  if (q > 1 + 1e-6) return false;
  const mid = (Math.floor(Math.atan2(v, u) / step + 1e-9) + 0.5) * step;
  return u * Math.cos(mid) + v * Math.sin(mid) <= c + 1e-8;
}
/** Position beyond the start of a rounded corner, [0, 0] anywhere else. */
const inCorner = ([x, y]) => { const r = AREA.corner || 0, u = Math.max(AREA.x0 + r - x, x - AREA.x1 + r), v = Math.max(AREA.y0 + r - y, y - AREA.y1 + r); return r && u > 0 && v > 0 ? [u, v] : [0, 0]; };
export function inArea(p) {
  const [x, y] = p;
  if (!(x >= AREA.x0 - 1e-6 && x <= AREA.x1 + 1e-6 && y >= AREA.y0 - 1e-6 && y <= AREA.y1 + 1e-6)) return false;
  if (AREA.shape !== 'rect') return inFacets((x - CX) / W * 2, (y - CY) / H * 2, TAU / FACETS);
  const [u, v] = inCorner(p);
  return !u || inFacets(u / AREA.corner, v / AREA.corner, 90 * DEG / QUARTER);
}

/** Walk along a ring from distance a to distance b, the shorter way. Excludes the start, includes the end. */
function walker(ring) {
  const cum = [0];
  for (let i = 0; i < ring.length; i++) cum.push(cum[i] + dist(ring[i], ring[(i + 1) % ring.length]));
  const total = cum[ring.length];
  return (a, b) => {
    const out = [], fwd = (b - a + total) % total, back = total - fwd;
    if (fwd <= back) {
      const hit = [];
      for (let i = 0; i < ring.length; i++) { const d = (cum[i] - a + total) % total; if (d > 1e-6 && d < fwd - 1e-6) hit.push([d, ring[i]]); }
      hit.sort((p, q) => p[0] - q[0]).forEach(h => out.push(h[1]));
    } else {
      const hit = [];
      for (let i = 0; i < ring.length; i++) { const d = (a - cum[i] + total) % total; if (d > 1e-6 && d < back - 1e-6) hit.push([d, ring[i]]); }
      hit.sort((p, q) => p[0] - q[0]).forEach(h => out.push(h[1]));
    }
    return out;
  };
}

/**
 * Keep the part of a polyline that is inside (or outside) a ring. Where the line would cross
 * the forbidden side, it follows the ring instead, so the result is still one line.
 */
export function clipToRing(pts, ring, keepInside, test) {
  if (!pts.length || ring.length < 3) return keepInside ? [] : pts;
  const rb = bbox([ring]), pb = bbox([pts]);
  const apart = pb.x0 > rb.x1 || pb.x1 < rb.x0 || pb.y0 > rb.y1 || pb.y1 < rb.y0;
  if (apart) return keepInside ? [] : pts;
  const inside = test || (p => inRing(p, ring));
  const ok = p => inside(p) === keepInside;
  const closed = pts.length > 2 && same(pts[0], pts[pts.length - 1], 1e-4);
  if (closed && !ok(pts[0])) {                     // start a closed line somewhere that stays
    const i = pts.findIndex(ok);
    if (i > 0) pts = pts.slice(i, -1).concat(pts.slice(0, i + 1));
  }
  const cum = [0], n = ring.length;
  for (let i = 0; i < n; i++) cum.push(cum[i] + dist(ring[i], ring[(i + 1) % n]));
  const walk = walker(ring);
  const out = [];
  let good = ok(pts[0]), left = null;
  if (good) out.push(pts[0]);
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], dx = bx - ax, dy = by - ay;
    const cuts = [];
    if (!(Math.min(ax, bx) > rb.x1 || Math.max(ax, bx) < rb.x0 || Math.min(ay, by) > rb.y1 || Math.max(ay, by) < rb.y0)) {
      for (let k = 0; k < n; k++) {
        const p = ring[k], q = ring[(k + 1) % n], ex = q[0] - p[0], ey = q[1] - p[1];
        const den = dx * ey - dy * ex;
        if (Math.abs(den) < 1e-12) continue;
        const t = ((p[0] - ax) * ey - (p[1] - ay) * ex) / den, u = ((p[0] - ax) * dy - (p[1] - ay) * dx) / den;
        if (t >= 0 && t <= 1 && u >= 0 && u <= 1) cuts.push([t, cum[k] + u * (cum[k + 1] - cum[k])]);
      }
    }
    if (!cuts.length) { if (good) out.push(pts[i]); continue; }
    cuts.sort((p, q) => p[0] - q[0]);
    cuts.push([1, null]);
    let t0 = 0, at = null;
    for (const [t, s] of cuts) {
      if (t - t0 > 1e-9) {
        const m = (t0 + t) / 2, now = ok([ax + dx * m, ay + dy * m]);
        if (now !== good && at !== null) {
          const p = [ax + dx * t0, ay + dy * t0];
          if (now) { if (left !== null) out.push(...walk(left, at)); out.push(p); }
          else { out.push(p); left = at; }
          good = now;
        } else if (now !== good) good = now;       // started exactly on the ring
      }
      t0 = t; if (s !== null) at = s;
    }
    if (good) out.push(pts[i]);
  }
  return out.length > 1 ? out.filter((p, i) => !i || !same(p, out[i - 1], 1e-7)) : [];
}

export const clipToTable = pts => (pts.every(inArea) ? pts : clipToRing(pts, RING, true, inArea));

/** Nearest point on the rim, and how far along the rim it is. */
function onRim(p) {
  const n = RING.length;
  let best = Infinity, at = null, s = 0, from = 0, to = n;
  if (AREA.shape === 'round') { from = Math.floor(Math.atan2(p[1] - CY, p[0] - CX) / TAU * n) + n; to = from + 1; }
  for (let k = from; k < to; k++) {
    const i = k % n, a = RING[i], b = RING[(i + 1) % n], dx = b[0] - a[0], dy = b[1] - a[1];
    const u = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy), 0, 1), q = [a[0] + u * dx, a[1] + u * dy], d = dist(p, q);
    if (d < best - 1e-9) { best = d; at = q; s = wallCum[i] + u * (wallCum[i + 1] - wallCum[i]); }
  }
  return [at, s];
}
/** Nearest point on the wall. */
export function toWall(p) {
  if (AREA.shape !== 'rect' || AREA.corner) return onRim(p)[0];
  const [x, y] = p, d = [y - AREA.y0, AREA.x1 - x, AREA.y1 - y, x - AREA.x0], i = d.indexOf(Math.min(...d));
  return [[x, AREA.y0], [AREA.x1, y], [x, AREA.y1], [AREA.x0, y]][i];
}
/** Distance to the wall from inside. Quick; for an oval it is a little too small. */
export function wallGap(p) {
  if (AREA.shape !== 'rect') return (1 - Math.hypot((p[0] - CX) / W * 2, (p[1] - CY) / H * 2)) * Math.min(W, H) / 2;
  const [u, v] = inCorner(p);
  return u ? AREA.corner - Math.hypot(u, v) : Math.min(p[0] - AREA.x0, AREA.x1 - p[0], p[1] - AREA.y0, AREA.y1 - p[1]);
}
/** A point in the machine's coordinates, upright as the viewer sees it. The same as to_view in tables.py. */
export function fromMachine([x, y]) {
  const left = TABLE.home[1] === 'l', bottom = TABLE.home[0] === 'b', a = AREA.x0 + AREA.x1, b = AREA.y0 + AREA.y1;
  if (TABLE.swap) [x, y] = [y, x];
  return [left ? x : a - x, bottom ? y : b - y];
}
export const onWall = (p, e = 0.5) => wallGap(p) < e;
/** Points along the whole wall. */
export const wallPoints = step => RING.flatMap((a, i) => { const b = RING[(i + 1) % RING.length], n = Math.ceil(dist(a, b) / step); return Array.from({ length: n }, (_, k) => [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n]); });
const wallAt = p => onRim(p)[1] % wallCum[RING.length];
/** Along the walls from one wall point to another, end included. */
export const alongWall = (a, b) => wallWalk(wallAt(a), wallAt(b)).concat([b]);

/** Catmull-Rom curve through the points. */
export function smooth(pts, closed, step = 4) {
  const n = pts.length;
  if (n < 3) return pts.slice();
  const at = i => (closed ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)]);
  const out = [pts[0]];
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)], m = Math.max(1, Math.ceil(dist(b, c) / step));
    for (let k = 1; k <= m; k++) {
      const t = k / m, t2 = t * t, t3 = t2 * t;
      out.push([0, 1].map(j => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t2 + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t3)));
    }
  }
  return out;
}

useTable(FIRST);
