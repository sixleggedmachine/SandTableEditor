// The ball's way between letters: around them on their outlines, never through their hatch.
import assert from 'node:assert/strict';
import test from 'node:test';
import { dist, groupRings, inRing } from '../web/js/geom.js';
import { bakeKey, defaults } from '../web/js/types.js';
import { onWall } from '../web/js/graph.js';
import { check } from '../web/js/check.js';
import { compose } from '../web/js/compose.js';
import { contourFill, hatch } from '../web/js/fill.js';
import { Trails, solid, toLine } from '../web/js/graph.js';

const round = (cx, cy, rx, ry, n = 48) => Array.from({ length: n }, (_, i) => [cx + rx * Math.cos(i / n * 2 * Math.PI), cy + ry * Math.sin(i / n * 2 * Math.PI)]);
const box = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
// about 130 mm high, drawn from the lower left corner
const LETTERS = {
  E: { w: 90, rings: [[[0, 0], [90, 0], [90, 26], [30, 26], [30, 52], [76, 52], [76, 78], [30, 78], [30, 104], [90, 104], [90, 130], [0, 130]]] },
  o: { w: 92, rings: [round(46, 45, 46, 45), round(46, 45, 18, 20)] },
  i: { w: 26, rings: [box(0, 0, 26, 88), round(13, 114, 14, 14)] },
  T: { w: 100, rings: [[[36, 0], [64, 0], [64, 104], [100, 104], [100, 130], [0, 130], [0, 104], [36, 104]]] },
  B: { w: 90, rings: [[[0, 0], [70, 0], [90, 20], [90, 52], [78, 65], [90, 78], [90, 110], [70, 130], [0, 130]], box(28, 24, 36, 28), box(28, 78, 36, 28)] },
};
const write = (rows, x0 = 130, top = 1100) => rows.flatMap((row, r) => {
  let x = x0;
  return [...row].flatMap(c => { const l = LETTERS[c], at = x; x += l.w + 16; return l.rings.map(ring => ring.map(p => [p[0] + at, p[1] + top - r * 190])); });
});
const text = (rings, style) => ({ id: 'word', type: 'import', x: 0, y: 0, rot: 0, sx: 1, sy: 1, params: { ...defaults('import'), paths: rings.map(r => ({ pts: [...r, r[0]], closed: true })) }, style });
const deepIn = (p, groups, mm) => groups.some(g => inRing(p, g.outer) && !g.holes.some(h => inRing(p, h)) && [g.outer, ...g.holes].every(r => r.every((a, i) => toLine(p, a, r[(i + 1) % r.length]) > mm)));
/** mm of a line that satisfy `test`, looked at every mm or so. */
const measure = (pts, a, b, test) => {
  let mm = 0;
  for (let i = a + 1; i <= b; i++) { const p = pts[i - 1], q = pts[i], L = dist(p, q), n = Math.ceil(L); for (let k = 0; k < n; k++) { const t = (k + 0.5) / n; if (test([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t])) mm += L / n; } }
  return mm;
};
const ROWS = ['EoiB', 'ToEi', 'BioT'];

for (const fill of ['hatch', 'cross', 'contour']) for (const angle of [45, 0, 110]) test(`${fill} at ${angle}: moves between letters stay out of them`, () => {
  const rings = write(ROWS), groups = groupRings(rings), r = compose({ objects: [text(rings, { fill, angle, pitch: 8, edge: true })] });
  const through = r.spans.filter(s => s.kind !== 'draw').reduce((mm, s) => mm + measure(r.pts, s.a, s.b, p => deepIn(p, groups, 2.5)), 0);
  assert.ok(through < 1, `${through} mm through letters`);
  const stray = r.spans.filter(s => s.kind === 'draw').reduce((mm, s) => mm + measure(r.pts, s.a, s.b, p => !groups.some(g => inRing(p, g.outer) && !g.holes.some(h => inRing(p, h))) && groups.every(g => [g.outer, ...g.holes].every(q => q.every((a, i) => toLine(p, a, q[(i + 1) % q.length]) > 2)))), 0);
  assert.ok(stray < 1, `${stray} mm of the fill outside the letters`);
  const open = r.joins.slice(1).map(j => j.mm);        // the first one comes in from the wall
  assert.ok(Math.max(...open) < 62 && open.filter(mm => mm > 45).length === ROWS.length - 1, JSON.stringify(open));   // one long one for each new row
});

test('letters without a fill are crossed only to reach a closed inside', () => {
  const rings = write(ROWS), groups = groupRings(rings), params = { ...defaults('text'), text: ROWS.join('\n') };
  const r = compose({ objects: [{ ...text(rings, { fill: 'none' }), type: 'text', params: { ...params, baked: { key: bakeKey('text', params), rings } } }] });
  const through = list => r.spans.filter(s => s.kind !== 'draw').reduce((mm, s) => mm + measure(r.pts, s.a, s.b, p => deepIn(p, list, 2.5)), 0);
  const holes = groups.reduce((n, g) => n + g.holes.length, 0), solidOnes = through(groups.filter(g => !g.holes.length)), others = through(groups.filter(g => g.holes.length));
  assert.equal(holes, 7);
  assert.ok(solidOnes < 1, `${solidOnes} mm through letters without a closed inside`);
  assert.ok(others < holes * 2 * 25, `${others} mm for ${holes} closed insides`);          // in and out, across a stroke of 28 mm
});

test('a line under a letter is no longer a way to hide on', () => {
  const s = solid([box(100, 100, 100, 100)]), t = new Trails([s]);
  t.addPath([[0, 150], [300, 150]]);                 // drawn first, then the letter on top of it
  t.cover(s);
  t.addPath([[100, 150], [100, 100], [200, 100], [200, 200], [100, 200], [100, 150]]);
  t.addPath([[100, 150], [0, 150]]);
  const { pts, open } = t.route([[300, 150]]);
  assert.ok(open < 0.01, `${open} mm of new line next to the old one`);
  assert.ok(pts.every(p => !(p[0] > 103 && p[0] < 197 && p[1] > 103 && p[1] < 197)), JSON.stringify(pts));
});

test('how much of a move is inside a shape', () => {
  const t = new Trails([solid([box(0, 0, 100, 100), box(40, 40, 20, 20)])]), near = (a, b, mm) => assert.ok(Math.abs(t.crossing(a, b) - mm) < 1e-6, `${a} to ${b}: ${t.crossing(a, b)}`);
  near([-50, 20], [150, 20], 100); near([-50, 50], [150, 50], 80); near([50, 20], [150, 20], 50);
  near([-50, 150], [150, 150], 0); near([0, 0], [100, 100], Math.hypot(80, 80)); near([-50, 50], [50, -50], 0);     // the last one only touches a corner
  near([50, 50], [50, 150], 40);
});

test('a finished hatch line is not drawn again across its neighbours', () => {
  for (const [name, { rings }] of Object.entries(LETTERS)) for (const angle of [45, 0, 90, 110]) for (const g of groupRings(rings)) {
    const { core } = hatch(g, 8, angle), at = new Map();
    let mm = 0;
    core.forEach((p, i) => {
      if (!i || dist(p, core[i - 1]) < 8 || !deepIn([(p[0] + core[i - 1][0]) / 2, (p[1] + core[i - 1][1]) / 2], [g], 2)) return;
      const k = [p, core[i - 1]].map(q => q.map(v => v.toFixed(2)).join()).sort().join(' ');
      if (at.has(k) && i - at.get(k) > 2) mm += dist(p, core[i - 1]);
      at.set(k, i);
    });
    assert.ok(mm <= 60 * g.holes.length, `${name} at ${angle}: ${mm} mm again`);     // the way back from a closed inside takes one line
  }
});

test('contour rings of a branched letter are joined inside it', () => {
  for (const [name, { rings }] of Object.entries(LETTERS)) for (const g of groupRings(rings)) {
    const { core, loop } = contourFill(g, 7);
    assert.ok(dist(core[0], core.at(-1)) < 1e-6 && dist(core[0], loop[0]) < 1e-6, name);
    for (let i = 1; i < core.length; i++) { const L = dist(core[i], core[i - 1]); assert.ok(L < 2.3 * 7, `${name} jumps ${L} mm`); }
  }
});

// ---- travelling along the lines of the last cleaning pass
const sweep = (up, gap = 18) => {                    // from wall to wall and back, like the left/right and up/down passes
  const [lo, hi, a, b] = up ? [10, 850, 40, 1490] : [40, 1490, 10, 850], n = Math.round((hi - lo) / gap);
  return Array.from({ length: n + 1 }, (_, i) => { const c = lo + (hi - lo) * i / n, ends = i % 2 ? [b, a] : [a, b]; return ends.map(t => (up ? [c, t] : [t, c])); }).flat();
};
const offLine = (p, line) => { let d = Infinity; for (let i = 1; i < line.length; i++) d = Math.min(d, toLine(p, line[i - 1], line[i])); return d; };

for (const up of [false, true]) for (const fill of ['hatch', 'none']) test(`along ${up ? 'up/down' : 'left/right'} cleaning lines, ${fill}: nothing crosses open sand`, () => {
  const rings = write(ROWS), groups = groupRings(rings), swept = sweep(up), doc = { objects: [text(rings, { fill, angle: 45, pitch: 8, edge: true })] };
  const plain = compose(doc), r = compose(doc, swept);
  assert.ok(plain.joins.length > 8, 'the test needs a drawing with links');
  assert.equal(r.joins.length, 0, JSON.stringify(r.joins));
  assert.ok(onWall(r.pts[0]) && onWall(r.pts.at(-1)));
  // every bit of travel is on a cleaning line, on the wall, or on an outline
  const outlines = rings.map(q => [...q, q[0]]);
  let astray = 0;
  for (const s of r.spans) if (s.kind !== 'draw') for (let i = s.a + 1; i <= s.b; i++) {
    const m = [(r.pts[i][0] + r.pts[i - 1][0]) / 2, (r.pts[i][1] + r.pts[i - 1][1]) / 2];
    if (!onWall(m, 1) && offLine(m, swept) > 3 && outlines.every(q => offLine(m, q) > 3)) astray += dist(r.pts[i], r.pts[i - 1]);
  }
  assert.ok(astray < 5, `${astray} mm of travel on no line at all`);
  if (fill === 'hatch') {                            // under a letter that is still to come it may pass: that letter is drawn over it
    const ready = [];
    let through = 0;
    for (const q of r.spans) if (q.kind === 'draw') ready.push(...groups.filter(g => offLine(r.pts[q.b], [...g.outer, g.outer[0]]) < 0.5)); else through += measure(r.pts, q.a, q.b, p => deepIn(p, ready, 2.5));
    assert.equal(ready.length, groups.length);
    assert.ok(through < 1, `${through} mm through finished letters`);
  }
  const drawn = c => c.spans.filter(s => s.kind === 'draw').reduce((mm, s) => { for (let i = s.a + 1; i <= s.b; i++) mm += dist(c.pts[i], c.pts[i - 1]); return mm; }, 0);
  assert.ok(Math.abs(drawn(r) / drawn(plain) - 1) < 0.06, `${drawn(r)} mm drawn, ${drawn(plain)} without`);
  assert.ok(r.mm < plain.mm * 1.9, `${r.mm} mm, ${plain.mm} without`);
});

test('a line that ends between two cleaning lines is entered where it crosses one, and drawn whole', () => {
  const swept = sweep(false), y = swept[80][1] + 9, line = { ...text([], { fill: 'none' }), params: { ...defaults('import'), paths: [{ pts: [[300, y], [340, y + 90], [420, y + 72]], closed: false }] } };
  const r = compose({ objects: [line] }, swept);
  assert.equal(r.joins.length, 0, JSON.stringify(r.joins));
  for (const p of line.params.paths[0].pts) assert.ok(offLine(p, r.pts) < 0.01, `${p} is not drawn`);
  assert.ok(compose({ objects: [line] }).joins.length > 0);
});

test('with cleaning lines at hand the job page offers them, once', () => {
  const doc = { v: 1, objects: [text(write(['oi']), { fill: 'hatch', pitch: 8, angle: 45, edge: true })], prep: 'rotation', park: 'wall' }, prep = { minutes: 0, stripes: 0, background: [sweep(false)] };
  for (const o of doc.objects) o.name = 'Word';
  const offers = d => check(d, compose(d, d.ride ? prep.background[0] : null), prep).filter(i => i.set);
  assert.equal(offers(doc).length, 1); assert.deepEqual(offers(doc)[0].set[1], { ride: true });
  assert.equal(offers({ ...doc, ride: true }).length, 0);
});
