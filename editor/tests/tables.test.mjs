// Drawing for a round table. The table is chosen before the other modules load, as boot.js does.
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import * as G from '../web/js/geom.js';

const PYTHON = `
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/../server"]
import test_tables as T, tables
out = {}
for name in T.KINDS:
    t = T.table(name)
    x0, y0, x1, y1 = tables.box(t)
    pts = [(x0 + (x1 - x0) * u, y0 + (y1 - y0) * v) for u, v in ((0, 0), (.2, .7), (1, .4))]
    out[name] = {"table": tables.public(t), "ring": tables.ring(t), "machine": pts, "view": tables.to_view(t, pts), "unit": tables.unit(t)}
print(json.dumps(out))`;
let KINDS = null;
for (const py of ['python3', 'python']) if (!KINDS) try { KINDS = JSON.parse(execFileSync(py, ['-c', PYTHON, fileURLToPath(new URL('.', import.meta.url))], { stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 1e8 })); } catch { /* the next name */ }

const round = { ...G.FIRST, id: 'r', mech: 'polar', format: 'thr', home: 'bl', ball: 10, sand: 2, feed: 1000, hours: 2, card: false, area: { x0: -250, y0: -250, x1: 250, y1: 250, shape: 'round', corner: 0 } };
G.useTable(round);
const { compose } = await import('../web/js/compose.js');
const { make, refit, areaOf, sameArea, upgrade } = await import('../web/js/state.js');
const { TEMPLATES } = await import('../web/js/templates.js');
const { TYPES, defaults } = await import('../web/js/types.js');
const { check } = await import('../web/js/check.js');
const { onCircle, readThr } = await import('../web/js/importers.js');
const { Sand } = await import('../web/js/sim.js');
const rOf = p => Math.hypot(p[0], p[1]);

test('the page and the server agree on every table', () => {
  assert.ok(KINDS, 'Python is needed for this test');
  for (const [name, k] of Object.entries(KINDS)) {
    G.useTable(k.table);
    assert.equal(G.RING.length, k.ring.length, name);
    G.RING.forEach((p, i) => assert.ok(G.dist(p, k.ring[i]) < 1e-9, name));
    k.machine.forEach((p, i) => assert.ok(G.dist(G.fromMachine(p), k.view[i]) < 1e-9, name));
    assert.ok(Math.abs(G.UNIT - k.unit) < 1e-12, name);
    for (const p of G.RING) { assert.ok(G.inArea(p), name); assert.ok(Math.abs(G.wallGap(p)) < 0.02 * G.W, name); }
  }
  G.useTable(round);
});

test('walls of every shape', () => {
  for (const area of [round.area, { ...round.area, shape: 'oval', y1: 100 }, { ...round.area, shape: 'rect', corner: 60 }, { ...round.area, shape: 'rect', corner: 0 }]) {
    G.useTable({ ...round, area });
    const far = [[-400, 30], [390, -20], [G.CX, 900], [G.CX + 10, -900], [240, G.AREA.y1 - 5]];
    for (const p of far) {
      const q = G.toWall(p); assert.ok(G.inArea(q)); assert.ok(G.onWall(q, 0.6));
      const line = G.clipToTable([[G.CX, G.CY], p]);
      assert.ok(line.every(G.inArea), JSON.stringify([area, line.filter(a => !G.inArea(a))]));
    }
    const way = [G.toWall(far[0]), ...G.alongWall(G.toWall(far[0]), G.toWall(far[2]))];
    assert.ok(way.every(p => G.inArea(p) && G.onWall(p, 0.6)));
    assert.ok(G.length(way) < (G.W + G.H) * 1.01);
  }
  G.useTable(round);
});

test('every shape and template fits a round table', () => {
  for (const [type, t] of Object.entries(TYPES)) {
    if (type === 'text' || t.hidden) continue;                 // text needs a browser to trace letters
    for (const s of t.set) if (s.kind === 'num') assert.ok(s.min <= s.def && s.def <= s.max, `${type}.${s.k}: ${s.min} <= ${s.def} <= ${s.max}`);
    const c = compose({ v: 1, area: G.AREA, objects: [make(type)], park: 'wall' });
    assert.ok(c.pts.length > 1, type);
    for (const p of c.pts) assert.ok(rOf(p) <= 250 + 1e-6, `${type} ${p}`);
    assert.ok(G.onWall(c.pts.at(-1), 1), type + ' parks at the rim');
  }
  for (const t of TEMPLATES) {
    let d; try { d = t.make(); } catch { continue; }                                          // with text: tried in the browser
    for (const p of compose(d).pts) assert.ok(rOf(p) <= 250 + 1e-6, t.name);
  }
});

test('a border on a round table runs around the rim', () => {
  const c = compose({ v: 1, area: G.AREA, objects: [make('border', { params: { w: 500, h: 500, style: 'plain' } })], park: 'stay' });
  assert.ok(c.pts.every(p => rOf(p) > 249.8));
  assert.equal(c.cut.size, 0);
  assert.equal(compose({ v: 1, area: G.AREA, objects: [make('star', { x: 240 })], park: 'stay' }).cut.size, 1);
  assert.equal(defaults('border').shape, 'round');
});

test('a design from the first table is fitted, or kept at its size', () => {
  const old = { v: 1, objects: [{ id: 'a', type: 'border', params: { w: 840, h: 1450, style: 'scallop' }, x: 430, y: 765 }, { id: 'b', type: 'star', params: { r: 100, n: 5 }, x: 640, y: 765 }], prep: 'none' };
  assert.ok(sameArea(areaOf(old), G.FIRST.area));
  assert.equal(upgrade(old).objects[0].params.shape, 'rect');
  const fit = refit(old), k = G.fitScale(840, 1450);
  assert.ok(sameArea(fit.area, G.AREA));
  assert.deepEqual([fit.objects[0].params.w, fit.objects[0].params.h, fit.objects[0].params.shape], [500, 500, 'round']);
  assert.ok(Math.abs(fit.objects[1].x - 210 * k) < 1e-9 && Math.abs(fit.objects[1].sx - k) < 1e-9);
  const keep = refit(old, false);
  assert.deepEqual([keep.objects[1].x, keep.objects[1].sx, keep.objects[0].params.w], [210, 1, 840]);
  assert.equal(fit.prep, 'none');
});

test('theta-rho goes from rim to rim', () => {
  const [l] = onCircle(readThr('0 1\n1.5707963 1\n3.1415926 0.5').lines);
  assert.ok(G.dist(l.pts[0], [0, 250]) < 1e-3 && G.dist(l.pts.at(-1), [0, -125]) < 1e-3 && l.pts.some(p => G.dist(p, [250, 0]) < 1e-3));
});

test('checks use this table\'s numbers', () => {
  const doc = { v: 1, area: G.AREA, objects: [make('ripples', { params: { n: 20, gap: 12 } })], prep: 'none', park: 'wall' };
  const c = compose(doc), long = check(doc, { ...c, mm: 1000 * 121 }, { minutes: 0, stripes: null });
  assert.ok(long.some(i => i.text.includes('Your limit is 2.')), JSON.stringify(long.map(i => i.text)));
  assert.ok(!check(doc, { ...c, mm: 1000 * 119 }, { minutes: 0, stripes: null }).some(i => i.text.includes('Your limit')));
});

test('the simulated sand suits the ball', () => {
  globalThis.ImageData ??= class { constructor(w, h) { this.data = new Uint8ClampedArray(w * h * 4); } };        // only browsers have it
  const s = new Sand(), f = s.frame;
  assert.ok(f.w >= 500 && f.h >= 500 && s.margin < 10, JSON.stringify([f, s.margin]));       // 10 mm ball
  assert.ok(new Sand(1, 99));                                                                // more sand than ball
});
