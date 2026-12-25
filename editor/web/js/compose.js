// From a list of objects to the one line the ball follows.
import { DEG, SIZE, UNIT, bbox, clipToRing, closeRing, clipToTable, dist, groupRings, length, mapper, nice, openRing, same, simplify, wallGap, wallPoints } from './geom.js';
import { TYPES } from './types.js';
import { offsetRings, thicken } from './raster.js';
import { contourFill, hatch } from './fill.js';
import { COST, Trails, onWall, solid, toLine } from './graph.js';

export const STYLE = { fill: 'none', pitch: nice(8 * UNIT), angle: 45, edge: true, bold: 0, mask: false, margin: 0 };
const SEEN = 6 * UNIT;                              // mm of open sand the ball can cross without it being called a line
export const REPEAT = { mode: 'none', count: 6, radius: nice(150 * SIZE), turn: true, cols: 3, rows: 3, dx: nice(200 * SIZE), dy: nice(200 * SIZE) };

const LINES = new WeakMap(), SHAPES = new WeakMap(), MASKS = new WeakMap();
const memo = (map, ref, key, make) => {            // results belong to the settings object, so they die with it
  let m = map.get(ref);
  if (!m) map.set(ref, m = new Map());
  if (!m.has(key)) { if (m.size > 9) m.delete(m.keys().next().value); m.set(key, make()); }
  return m.get(key);
};

/** The object's lines around its own centre, before it is placed. */
export function ownLines(o) {
  return memo(LINES, o.params, o.type, () => {
    const out = [];
    for (const { pts, closed } of TYPES[o.type].gen(o.params) || []) if (pts.length > 1 && pts.every(p => Number.isFinite(p[0]) && Number.isFinite(p[1]))) out.push({ pts, closed });
    return out;
  });
}

function repeated(lines, r) {
  if (!r || r.mode === 'none') return lines;
  const out = [], add = f => { for (const l of lines) out.push({ pts: l.pts.map(f), closed: l.closed }); };
  if (r.mode === 'ring') for (let i = 0; i < r.count; i++) {
    const a = 360 * i / r.count, c = Math.cos(a * DEG), s = Math.sin(a * DEG);
    add(([x, y]) => (r.turn ? [x * c - (y + r.radius) * s, x * s + (y + r.radius) * c] : [x - r.radius * s, y + r.radius * c]));
  } else if (r.mode === 'grid') for (let j = 0; j < r.rows; j++) for (let i = 0; i < r.cols; i++) {
    const k = j % 2 ? r.cols - 1 - i : i, dx = (k - (r.cols - 1) / 2) * r.dx, dy = ((r.rows - 1) / 2 - j) * r.dy;
    add(([x, y]) => [x + dx, y + dy]);
  } else if (r.mode === 'mirror') { add(([x, y]) => [x - r.radius, y]); add(([x, y]) => [-x + r.radius, y]); }
  return out;
}

const keyOf = o => JSON.stringify([o.sx, o.sy, o.rot, o.repeat]);

/** Lines after scaling, turning and repeating, still around the object's centre. */
export function shaped(o) {
  return memo(SHAPES, o.params, 'lines' + keyOf(o), () => {
    const m = mapper({ rot: o.rot, sx: o.sx, sy: o.sy });
    return repeated(ownLines(o), o.repeat).map(l => ({ pts: l.pts.map(m), closed: l.closed }));
  });
}

/** What the ball draws for the object, around its centre: lines {pts, closed} and filled shapes {core, loop}. `rings` marks a shape to stay out of. */
function strokes(o) {
  const st = { ...STYLE, ...o.style };
  return memo(SHAPES, o.params, 'strokes' + keyOf(o) + JSON.stringify([st.fill, st.pitch, st.angle, st.edge, st.bold]), () => {
    let lines = shaped(o);
    if (st.bold > 0) lines = thicken(lines.map(l => l.pts), st.bold).map(r => ({ pts: r.concat([r[0]]), closed: true }));
    const open = lines.filter(l => !l.closed), closed = lines.filter(l => l.closed), letters = o.type === 'text' || st.bold > 0;
    const out = (st.fill === 'none' && !letters ? lines : open).map(l => ({ pts: l.pts, closed: l.closed }));
    if (st.fill === 'none' && !letters) return out;
    for (const g of groupRings(closed.map(l => openRing(l.pts)))) {
      const rings = [g.outer, ...g.holes];
      if (st.fill === 'none') { rings.forEach((r, i) => out.push({ pts: closeRing(r), closed: true, rings: i ? null : rings })); continue; }
      const parts = st.fill === 'contour' ? [contourFill(g, st.pitch)] : [hatch(g, st.pitch, st.angle, st.edge)];
      if (st.fill === 'cross') parts.unshift(hatch(g, st.pitch, st.angle + 90, false));
      out.push({ core: parts.flatMap(p => p.core), loop: st.edge || st.fill === 'contour' ? parts[0].loop : null, closed: true, rings });
    }
    return out;
  });
}

const move = (pts, o) => pts.map(p => [p[0] + o.x, p[1] + o.y]);

/** Outlines that lines drawn earlier have to go around, on the table. */
function maskRings(o) {
  const st = { ...STYLE, ...o.style };
  if (!st.mask) return [];
  return memo(MASKS, o.params, keyOf(o) + st.margin + '/' + st.bold, () => {
    const lines = shaped(o), rings = st.bold > 0 ? thicken(lines.map(l => l.pts), st.bold) : lines.filter(l => l.closed).map(l => openRing(l.pts));
    const outer = groupRings(rings).map(g => g.outer);
    return st.margin > 0 && outer.length ? groupRings(offsetRings(outer, st.margin)).map(g => g.outer) : outer;
  }).map(r => move(r, o));
}

/** Outline of the object on the table, for selecting and for the handles. */
export function placed(o) { return shaped(o).map(l => ({ pts: move(l.pts, o), closed: l.closed })); }

/** Bounds of the object before scaling and turning, for its handles. */
export function localBox(o) { return memo(SHAPES, o.params, 'box' + JSON.stringify(o.repeat), () => bbox(repeated(ownLines(o), o.repeat).map(l => l.pts))); }

export function boxOf(o) {
  const b = memo(SHAPES, o.params, 'bounds' + keyOf(o), () => bbox(shaped(o).map(l => l.pts)));
  return b && { x0: b.x0 + o.x, x1: b.x1 + o.x, y0: b.y0 + o.y, y1: b.y1 + o.y, w: b.w, h: b.h, cx: b.cx + o.x, cy: b.cy + o.y };
}

/** A filled shape entered at vertex i of its outline: to the corner, hatch, outline, back to i. */
function enter({ core, loop }, i) {
  if (!loop) return core;
  const n = loop.length - 1, head = i <= n - i ? loop.slice(0, i + 1).reverse() : loop.slice(i);
  return head.concat(core.slice(1), loop.slice(1), i <= n - i ? loop.slice(1, i + 1) : loop.slice(i, n).reverse());
}

/** All of an open line, from its point i: to the nearer end first, and back over that part. */
const through = (l, i) => (i <= (l.length - 1) / 2 ? l.slice(1, i + 1).reverse().concat(l) : l.slice(i).concat(l.slice(0, -1).reverse()));

/** The same line with points close enough together to get on and off a cleaning line anywhere. */
const dense = l => l.flatMap((b, i) => { if (!i) return [b]; const a = l[i - 1], n = Math.max(1, Math.ceil(dist(a, b) / (3 * UNIT))); return Array.from({ length: n }, (_, k) => (k === n - 1 ? b : [a[0] + (b[0] - a[0]) * (k + 1) / n, a[1] + (b[1] - a[1]) * (k + 1) / n])); });

/**
 * The whole drawing. `swept` is the line of the last cleaning pass: with it, the ball travels along
 * that line between shapes instead of across open sand. Returns
 *   pts    every point, in drawing order
 *   spans  [{a, b, id, kind}] stretches of pts; kind is draw, hidden, wall or open
 *   joins  the moves that cross open sand: {id, from, mm, at, a, b}
 *   cut    ids of objects that reached over the edge of the table
 */
export function compose(doc, swept = null) {
  const objs = doc.objects.filter(o => o.visible !== false);
  const pts = [], spans = [], joins = [], cut = new Set(), empty = [], done = [];
  const plans = objs.map(o => strokes(o).map(s => (s.rings ? { ...s, solid: solid(s.rings.map(r => move(r, o))) } : s)));
  const trails = new Trails(plans.flat().filter(s => s.solid).map(s => s.solid), swept);
  const push = (list, id, kind) => {
    const a = Math.max(0, pts.length - 1);
    for (const p of list) if (!pts.length || !same(pts[pts.length - 1], p, 1e-6)) pts.push(p);
    if (pts.length - 1 > a) spans.push({ a, b: pts.length - 1, id, kind });
  };
  const travel = (r, id, from) => {
    const tail = r.pts.length - 2, last = r.pts[r.pts.length - 1];
    if (r.pts.length > 2 || (tail >= 0 && r.open <= SEEN)) push(r.open > SEEN ? r.pts.slice(0, -1) : r.pts, id, r.pts.every(p => onWall(p)) ? 'wall' : 'hidden');
    if (r.open > SEEN) { push([r.pts[tail]], id, 'open'); const a = pts.length - 1; push([last], id, 'open'); joins.push({ id, from, mm: r.open, at: [(r.pts[tail][0] + last[0]) / 2, (r.pts[tail][1] + last[1]) / 2], a, b: pts.length - 1 }); }
    if (r.whole) trails.addPath(r.pts); else if (r.open > 0.01) trails.addPath(r.pts.slice(-2));
    if (r.open > 0.01) note([r.pts.slice(-2)]);
  };
  // Of the parts still to draw, the next one is the closest to anything that is there already, not just
  // to the ball: getting back over drawn lines is free, open sand is not.
  let todo = [];
  const gap = (a, b) => Math.hypot(Math.max(0, a.x0 - b.x1, b.x0 - a.x1), Math.max(0, a.y0 - b.y1, b.y0 - a.y1));
  const few = t => (t.few ||= t.cands.filter((_, i) => i % Math.max(1, Math.floor(t.cands.length / 40)) === 0));
  const closer = (t, { box, line }) => {
    if (gap(t.box ||= bbox([t.cands]), box) >= t.near) return;
    for (const p of few(t)) for (let i = 1; i < line.length; i++) { const d = toLine(p, line[i - 1], line[i]); if (d < t.near) t.near = d; }
  };
  const note = lines => { if (!swept) for (const line of lines) { const l = { line, box: bbox([line]) }; done.push(l); if (todo.length > 1) for (const t of todo) closer(t, l); } };
  const masks = objs.map(maskRings);
  let before = null;
  objs.forEach((o, oi) => {
    const later = masks.slice(oi + 1).flat();
    const trim = list => {
      let p = list;
      for (const r of later) { if (p.length < 2) return []; p = clipToRing(p, r, false); }
      if (p.length < 2) return [];
      const q = clipToTable(p);
      if (q !== p && p.some(a => wallGap(a) < -0.2)) cut.add(o.id);          // a round rim is a polygon here: a hair outside it is not over the edge
      return q;
    };
    todo = [];
    for (const s of plans[oi]) {
      if (s.core) {
        const core = trim(move(s.core, o)), loop = s.loop ? trim(move(s.loop, o)) : null;
        const whole = l => l && l.length > 2 && same(l[0], l[l.length - 1], 1e-4);
        if (whole(core) && whole(loop) && same(core[0], loop[0], 1e-4)) { loop[loop.length - 1] = loop[0]; const l = swept ? dense(loop) : loop; todo.push({ core, loop: l, solid: s.solid, filled: true, cands: l.slice(0, -1) }); }
        else for (const l of [core, loop]) if (l && l.length > 1) todo.push({ pts: l, solid: s.solid, filled: true, kind: l === core ? 'inside' : 'drawn', ...(whole(l) ? { closed: true, cands: l.slice(0, -1) } : { cands: [l[0], l[l.length - 1]] }) });
      } else {
        let p = trim(move(s.pts, o));
        if (p.length < 2 || length(p) < 0.5) continue;
        if (swept) p = dense(p);
        const closed = s.closed && same(p[0], p[p.length - 1], 1e-3);
        todo.push({ pts: p, closed, solid: s.solid, cands: closed ? p.slice(0, -1) : [p[0], p[p.length - 1]] });
      }
    }
    if (todo.length > 1) for (const t of todo) { t.near = swept ? 0 : Infinity; for (let i = done.length - 1; i >= 0 && t.near > 0; i--) closer(t, done[i]); }
    if (!todo.length) empty.push(o.id);
    let first = true;
    while (todo.length) {
      const here = pts[pts.length - 1];
      let bi = 0, bd = Infinity;
      if (todo.length > 1) todo.forEach((t, i) => {
        if (here && t.near >= bd) return;
        for (const p of few(t)) { const d = here ? t.near + COST.drawn * dist(p, here) : wallGap(p); if (d < bd) { bd = d; bi = i; } }
      });
      const t = todo.splice(bi, 1)[0], mode = first ? o.join || 'auto' : 'auto';
      let r, on = null;
      if (swept && !t.closed && !t.core) {           // a line that ends between two cleaning lines is entered where it crosses one
        const n = t.pts.length - 1, meets = k => trails.touches(t.pts[k]);
        let a = 0, b = n;
        while (a < n && !meets(a)) a++;
        while (b > 0 && !meets(b)) b--;
        on = [0, n, ...(a < n ? [a, b] : [])]; t.cands = on.map(k => t.pts[k]);
      }
      if (here && mode === 'straight') { let k = 0; t.cands.forEach((c, i) => { if (dist(c, here) < dist(t.cands[k], here)) k = i; }); r = { pts: [here, t.cands[k]], open: dist(here, t.cands[k]), at: k }; }
      else if (mode === 'wall') r = trails.byWall(here, t.cands);
      else r = trails.route(t.cands);
      travel(r, o.id, before);
      const list = t.core ? enter(t, r.at) : t.closed ? t.pts.slice(r.at, -1).concat(t.pts.slice(0, r.at + 1)) : through(t.pts, on ? on[r.at] : r.at && t.pts.length - 1);
      push(list, o.id, 'draw');
      if (t.solid && (t.filled || !swept)) trails.cover(t.solid);
      if (t.core) { trails.addPath(t.core, 'inside'); trails.addPath(t.loop.slice(r.at, -1).concat(t.loop.slice(0, r.at + 1))); }
      else trails.addPath(list, t.kind);
      note([t.loop || list]);
      before = o.id; first = false;
    }
  });
  if (pts.length && doc.park !== 'stay' && !onWall(pts[pts.length - 1])) {
    // the lead-in from the wall is usually already there; go back over it
    const r = trails.route([pts[0], ...wallPoints(10)]);
    travel(r, 'park', before);
  }
  return { pts, spans, joins, cut, empty, mm: length(pts) };
}

export const tidy = pts => simplify(pts, 0.03).map(p => [+p[0].toFixed(3), +p[1].toFixed(3)]);
