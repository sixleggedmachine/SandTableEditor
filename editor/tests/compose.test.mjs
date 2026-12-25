import assert from 'node:assert/strict';
import test from 'node:test';
import { AREA, bbox, dist, length } from '../web/js/geom.js';
import { TYPES, defaults } from '../web/js/types.js';
import { compose, tidy } from '../web/js/compose.js';
import { onWall } from '../web/js/graph.js';

let n = 0;
const obj = (type, params = {}, more = {}) => ({ id: 'o' + ++n, type, x: 430, y: 765, rot: 0, sx: 1, sy: 1, params: { ...defaults(type), ...params }, ...more });
const run = (...objects) => compose({ objects });
const contained = r => r.pts.every(([x, y]) => x >= AREA.x0 - 1e-6 && x <= AREA.x1 + 1e-6 && y >= AREA.y0 - 1e-6 && y <= AREA.y1 + 1e-6);
const unbroken = r => { for (let i = 1; i < r.spans.length; i++) assert.equal(r.spans[i].a, r.spans[i - 1].b); assert.equal(r.spans.at(-1).b, r.pts.length - 1); };

for (const type of Object.keys(TYPES).filter(t => !['text', 'picture', 'import', 'path'].includes(t))) test('type ' + type, () => {
  const lines = TYPES[type].gen(defaults(type)), b = bbox(lines.map(l => l.pts));
  assert.ok(b.w > 20 && b.h > 20, JSON.stringify(b));
  for (const l of lines) { for (const p of l.pts) assert.ok(Number.isFinite(p[0] + p[1])); if (l.closed) assert.ok(dist(l.pts[0], l.pts.at(-1)) < 1e-6); }
  assert.ok(Math.abs(b.cx) < b.w * 0.3 && Math.abs(b.cy) < b.h * 0.3, 'off centre ' + JSON.stringify(b));
  const r = run(obj(type));
  assert.ok(contained(r)); unbroken(r);
  for (const fill of TYPES[type].area ? ['hatch', 'cross', 'contour'] : []) {
    const f = run(obj(type, {}, { style: { fill, pitch: 10 } }));
    assert.ok(contained(f), fill); unbroken(f); assert.ok(f.mm > r.mm, fill + ' adds nothing'); assert.ok(onWall(f.pts.at(-1)));
  }
});

test('starts and ends on a wall, and comes back over its own lead-in', () => {
  const r = run(obj('ellipse', {}, { style: { fill: 'hatch' } }));
  assert.ok(onWall(r.pts[0])); assert.ok(onWall(r.pts.at(-1)));
  assert.equal(r.joins.length, 1, JSON.stringify(r.joins));
});

test('two shapes standing on a ground line need no visible join', () => {
  const ground = obj('path', { points: [[-420, 0], [420, 0]] }, { y: 300 });
  const box = x => obj('rect', { w: 100, h: 100 }, { x, y: 350, style: { fill: 'hatch' } });
  const r = run(ground, box(250), box(600));
  assert.deepEqual(r.joins, []); unbroken(r);
});

test('a mask keeps earlier lines out of the shape', () => {
  const rake = obj('rake'), rock = obj('ellipse', { w: 200, h: 200 }, { style: { mask: true, margin: 15 } });
  const r = run(rake, rock);
  for (const s of r.spans.filter(s => s.id === rake.id && s.kind === 'draw')) for (let i = s.a + 1; i < s.b; i++) assert.ok(dist(r.pts[i], [430, 765]) > 113, String(dist(r.pts[i], [430, 765])));
});

test('objects over the edge are cut and reported', () => {
  const o = obj('ellipse', { w: 300, h: 300 }, { x: 850, style: { fill: 'hatch' } }), r = run(o);
  assert.ok(contained(r)); assert.ok(r.cut.has(o.id));
  const gone = obj('ellipse', {}, { x: 3000 }), q = run(gone);
  assert.deepEqual(q.empty, [gone.id]);
});

test('repeats, flips and bold lines', () => {
  assert.ok(run(obj('heart', { size: 80 }, { sx: -1, repeat: { mode: 'ring', count: 6, radius: 200, turn: true } })).pts.length > 100);
  const bold = run(obj('wave', {}, { style: { bold: 24, fill: 'hatch' } }));
  assert.ok(bold.mm > 1500); unbroken(bold);
});

test('a busy drawing is quick and tidy enough to send', () => {
  const list = Array.from({ length: 40 }, (_, i) => obj('star', { r: 40 }, { x: 80 + (i % 8) * 100, y: 120 + Math.floor(i / 8) * 250, style: { fill: 'hatch' } }));
  const t = performance.now(), r = run(obj('rake'), ...list), ms = performance.now() - t;
  assert.ok(ms < 2500, ms + ' ms'); console.log('compose', Math.round(ms), 'ms', r.pts.length, 'points', Math.round(r.mm / 1000), 'm');
  const out = tidy(r.pts);
  assert.ok(Math.abs(length(out) - r.mm) / r.mm < 0.01);
});
