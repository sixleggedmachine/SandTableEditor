import assert from 'node:assert/strict';
import test from 'node:test';
import { bbox, dist } from '../web/js/geom.js';
import { flattenPath, parseTransform, placeLines, readGcode, readThr } from '../web/js/importers.js';

test('svg paths: relative, repeated, shorthand and closed', () => {
  const [a, b] = flattenPath('m10 10 20 0 0 20zM100,100 h10 v10 H90 V90');
  assert.ok(a.closed); assert.deepEqual(a.pts, [[10, 10], [30, 10], [30, 30], [10, 10]]);
  assert.deepEqual(b.pts, [[100, 100], [110, 100], [110, 110], [90, 110], [90, 90]]);
});
test('svg path: a new part after z starts from the closed point', () => {
  const p = flattenPath('M10 10h10v10zm5 5h1');
  assert.deepEqual(p[1].pts[0], [15, 15]);
  assert.deepEqual(flattenPath('M10 10h10v10zl5 5')[1].pts, [[10, 10], [15, 15]]);
});
test('svg arcs, also with squeezed flags', () => {
  for (const d of ['M0 0A50 50 0 1 1 100 0', 'M0 0a50 50 0 11100 0']) {
    const [l] = flattenPath(d);
    assert.ok(dist(l.pts.at(-1), [100, 0]) < 1e-6);
    for (const p of l.pts) assert.ok(Math.abs(dist(p, [50, 0]) - 50) < 1e-6);
  }
});
test('svg curves end where they should', () => {
  for (const d of ['M0 0C0 50 100 50 100 0S200 -50 200 0', 'M0 0Q50 80 100 0T200 0']) assert.ok(dist(flattenPath(d)[0].pts.at(-1), [200, 0]) < 1e-9);
});
test('svg transforms combine left to right', () => {
  const m = parseTransform('translate(10 20) scale(2) rotate(90)');
  assert.ok(Math.abs(m[0]) < 1e-9 && Math.abs(m[1] - 2) < 1e-9 && m[4] === 10 && m[5] === 20);
});
test('g-code: absolute, relative, arcs, comments and calls', () => {
  const { lines: [l], note } = readGcode('; hi\n$SD/Run=/Setup.gcode\nG90 G21\nG1 X10 Y40 F100\nX20\nG91\nG1 Y5 (up)\nG90 G2 X30 Y45 I5 J0');
  assert.deepEqual(l.pts.slice(0, 3), [[10, 40], [20, 40], [20, 45]]);
  assert.ok(dist(l.pts.at(-1), [30, 45]) < 1e-9); assert.ok(l.pts.some(p => p[1] > 49.9), 'clockwise goes over the top'); assert.match(note, /cleaning/);
  assert.throws(() => readGcode('G21'), /No moves/);
});
test('theta-rho', () => {
  const { lines: [l] } = readThr('# x\n0 0\n6.283185 1\n');
  assert.ok(dist(l.pts.at(-1), [0, 1]) < 1e-3); assert.ok(l.pts.length > 100);
});
test('imported lines are scaled to fit, or kept in place', () => {
  const lines = [{ pts: [[0, 0], [10, 5]], closed: false }], a = placeLines(lines), b = placeLines([{ pts: [[10, 40], [850, 1490]], closed: false }], { keep: true });
  assert.ok(Math.abs(bbox(a.params.paths.map(p => p.pts)).w - 672) < 1); assert.equal(b.x, 430); assert.equal(b.y, 765);
});
