import assert from 'node:assert/strict';
import test from 'node:test';
import { AREA, TAU, clipToRing, clipToTable, closeRing, dist, groupRings, inRing, length, ringArea, simplify } from '../web/js/geom.js';
import { contourFill, hatch } from '../web/js/fill.js';
import { offsetRings, thicken, trace } from '../web/js/raster.js';
import { Trails } from '../web/js/graph.js';

const circle = (cx, cy, r, n = 120) => Array.from({ length: n }, (_, i) => [cx + r * Math.cos(TAU * i / n), cy + r * Math.sin(TAU * i / n)]);
const maxGap = pts => Math.max(...pts.slice(1).map((p, i) => dist(p, pts[i])));

test('a line through a mask follows the outline instead', () => {
  const ring = circle(400, 700, 100), out = clipToRing([[100, 700], [800, 700]], ring, false);
  assert.deepEqual(out[0], [100, 700]); assert.deepEqual(out.at(-1), [800, 700]);
  for (const p of out) assert.ok(dist(p, [400, 700]) > 99, 'point inside the mask');
  assert.ok(Math.abs(length(out) - (500 + Math.PI * 100)) < 3);
});

test('a line inside a mask disappears, one outside is untouched', () => {
  const ring = circle(400, 700, 100), far = [[10, 40], [60, 40]];
  assert.deepEqual(clipToRing([[390, 700], [410, 700]], ring, false), []);
  assert.equal(clipToRing(far, ring, false), far);
});

test('a closed line stays closed when a mask cuts it', () => {
  const out = clipToRing(closeRing(circle(480, 700, 100)), circle(400, 700, 100), false);
  assert.ok(dist(out[0], out.at(-1)) < 1e-6);
  for (const p of out) assert.ok(dist(p, [400, 700]) > 98.9);
});

test('shapes over the edge run along the wall', () => {
  const out = clipToTable(closeRing(circle(AREA.x0, 700, 100)));
  for (const [x, y] of out) assert.ok(x >= AREA.x0 - 1e-6 && y > 599);
  assert.ok(out.length > 40);
  assert.deepEqual(clipToTable([[10, 40], [850, 40]]), [[10, 40], [850, 40]]);
});

test('tracing a disc gives one ring of the right size', () => {
  const w = 60, h = 60, v = Array.from({ length: w * h }, (_, i) => 20 - Math.hypot(i % w - 30, Math.floor(i / w) - 30));
  const rings = trace(v, w, h, 0);
  assert.equal(rings.length, 1);
  assert.ok(Math.abs(ringArea(rings[0]) - Math.PI * 400) < 5, 'area ' + ringArea(rings[0]));
});

test('tracing closes shapes that touch the border and handles diagonals', () => {
  assert.equal(trace([1, 1, 1, 1], 2, 2, 0.5).length, 1);
  for (const v of [[1, 0, 0, 1], [0, 1, 1, 0]]) for (const r of trace(v, 2, 2, 0.5)) assert.ok(r.length > 2);
});

test('growing and thickening', () => {
  const [r] = offsetRings([circle(400, 700, 60)], 10);
  assert.ok(Math.abs(Math.abs(ringArea(r)) - Math.PI * 4900) < 200, String(ringArea(r)));
  const band = thicken([[[100, 100], [300, 100]]], 20);
  assert.equal(band.length, 1);
  assert.ok(Math.abs(Math.abs(ringArea(band[0])) - (4000 + Math.PI * 100)) < 200, String(ringArea(band[0])));
});

test('rings are grouped with their holes', () => {
  const g = groupRings([circle(400, 700, 20), circle(400, 700, 100), circle(400, 700, 60), circle(700, 700, 50)]);
  assert.equal(g.length, 3);
  assert.equal(g.find(q => Math.abs(ringArea(q.outer)) > 30000).holes.length, 1);
});

for (const angle of [0, 45, 90]) test('hatch covers a ring at ' + angle + ' degrees and never enters the hole', () => {
  const outer = circle(400, 700, 120), hole = circle(420, 700, 50), { core, loop } = hatch({ outer, holes: [hole] }, 8, angle);
  assert.ok(dist(core[0], outer[0]) < 1e-6); assert.ok(dist(core.at(-1), outer[0]) < 1e-6);
  assert.equal(loop.length, outer.length + 1);
  for (let i = 1; i < core.length; i++) for (const t of [0.25, 0.5, 0.75]) {
    const p = [core[i - 1][0] + (core[i][0] - core[i - 1][0]) * t, core[i - 1][1] + (core[i][1] - core[i - 1][1]) * t];
    assert.ok(dist(p, [400, 700]) < 120.5, 'left the shape'); assert.ok(dist(p, [420, 700]) > 48.5, 'entered the hole at ' + p);
  }
  const area = Math.PI * (120 ** 2 - 50 ** 2), L = length(core);
  assert.ok(L > area / 8 * 0.95 && L < area / 8 * 2.2, 'length ' + L + ' for ' + area / 8);
});

test('hatch copes with a comb shape that splits into many blocks', () => {
  const outer = [[0, 0], [200, 0]];
  for (let i = 9; i >= 0; i--) outer.push([i * 20 + 15, 100], [i * 20 + 5, 100], [i * 20 + 3, 20]);
  const { core } = hatch({ outer, holes: [] }, 6, 0);
  assert.ok(dist(core[0], core.at(-1)) < 1e-6);
  for (let i = 0; i < 10; i++) assert.ok(core.some(p => Math.abs(p[0] - (i * 20 + 10)) < 7 && p[1] > 85), 'tooth ' + i);
});

test('contour fill returns to the outline', () => {
  const { core } = contourFill({ outer: circle(400, 700, 90), holes: [] }, 9);
  assert.ok(dist(core[0], core.at(-1)) < 1e-6); assert.ok(maxGap(core) < 25, 'gap ' + maxGap(core));
});

test('travel goes back along drawn lines rather than over open sand', () => {
  const g = new Trails();
  const first = g.route([[430, 700]]);
  assert.ok(first.pts[0][0] === 10 || first.pts[0][0] === 850, 'starts on a wall');
  g.addPath(first.pts);
  g.addPath([[430, 700], [430, 1100]]);
  const r = g.route([[440, 705]]);
  assert.ok(r.open < 12, 'open ' + r.open); assert.ok(length(r.pts) > 380);
  g.addPath(r.pts);
  const wall = g.route([[10, 700], [850, 700]]);
  assert.ok(wall.open < 1, 'back to the wall over the lead-in, open ' + wall.open);
});

test('simplify keeps the ends and the shape', () => {
  const pts = Array.from({ length: 5000 }, (_, i) => [i / 10, 50 * Math.sin(i / 200)]), out = simplify(pts, 0.05);
  assert.deepEqual(out[0], pts[0]); assert.deepEqual(out.at(-1), pts.at(-1));
  assert.ok(out.length < 400); assert.ok(Math.abs(length(out) - length(pts)) < 1);
});
