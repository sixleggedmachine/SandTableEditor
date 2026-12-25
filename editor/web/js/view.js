// The table on screen: drawing it, and everything the pointer does on it.
import { AREA, BALL, CX, CY, H, W, bbox, clamp, dist, inRing, mapper, openRing, simplify, unmapper } from './geom.js';
import { TYPES } from './types.js';
import { boxOf, localBox, placed, shaped } from './compose.js';
import { Sand } from './sim.js';
import { S, absorbScale, addObject, byId, commit, emit, make, on, patch, select, selected, settle, toPoints } from './state.js';
import { toast } from './util.js';

const cv = document.getElementById('table'), g = cv.getContext('2d'), sandCv = document.createElement('canvas');
const V = { k: 0.5, ox: 0, oy: 0, w: 0, h: 0, dpr: 1 };
const sand = new Sand();
let paths = null, drawn = null, guides = [], drag = null, draft = null, hover = null, spaceDown = false, flash = null, colors = {};
export const prefs = { grid: true, snap: true, stripes: true };

const sx = x => V.ox + x * V.k, sy = y => V.oy - y * V.k;
const toMm = e => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left - V.ox) / V.k, (V.oy - (e.clientY - r.top)) / V.k]; };
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
function readColors() { for (const n of ['bed', 'rim', 'ink', 'accent', 'bad', 'grid', 'muted', 'stripe', 'panel']) colors[n] = css('--' + n); }

export function fit() {
  const m = 12, foot = 46, rim = 42 + 2 * sand.margin, k = Math.min((V.w - 2 * m) / (W + rim), (V.h - 2 * m - foot) / (H + rim));   // foot: the playback bar
  V.k = Math.max(0.05, k); V.ox = V.w / 2 - CX * V.k; V.oy = (V.h - foot) / 2 + CY * V.k; fitted = true; paint();
}
export function zoom(f, px = V.w / 2, py = V.h / 2) {
  const k = clamp(V.k * f, 0.15, 8), r = k / V.k;
  V.ox = px - (px - V.ox) * r; V.oy = py - (py - V.oy) * r; V.k = k; fitted = false; paint();
}
export function lookAt([x, y]) { V.k = Math.max(V.k, 1.1); V.ox = V.w / 2 - x * V.k; V.oy = V.h / 2 + y * V.k; fitted = false; flash = { at: [x, y], t: performance.now() }; paint(); }

// ------------------------------------------------------------------ painting
let queued = false, fitted = true;                 // fitted: the whole table is shown, so keep it that way when the window changes
export function paint() { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; draw(); }); } }

function build() {                                  // one Path2D per kind of line, in millimetres
  const p = { draw: new Path2D(), sel: new Path2D(), hidden: new Path2D(), open: new Path2D() }, { pts, spans } = S.comp;
  const stop = S.play < 1 ? S.play * S.comp.mm : Infinity;
  let d = 0, head = pts[0];
  outer: for (const s of spans) {
    const q = s.kind === 'draw' ? (S.sel.has(s.id) ? p.sel : p.draw) : s.kind === 'open' ? p.open : p.hidden;
    q.moveTo(...pts[s.a]);
    for (let i = s.a + 1; i <= s.b; i++) {
      const L = dist(pts[i - 1], pts[i]);
      if (d + L > stop) { const t = (stop - d) / (L || 1); head = [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * t, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * t]; q.lineTo(...head); break outer; }
      d += L; q.lineTo(...pts[i]); head = pts[i];
    }
  }
  p.head = head;
  if (prefs.stripes && S.prep?.background.length) { p.back = new Path2D(); S.prep.background.at(-1).forEach((q, i) => (i ? p.back.lineTo(...q) : p.back.moveTo(...q))); }
  return p;
}

function sandNow() {
  const to = S.play * S.comp.mm;
  if (!drawn || drawn.comp !== S.comp || drawn.to > to + 1e-6 || drawn.base !== sand.base) { sand.reset(); drawn = { comp: S.comp, to: 0, base: sand.base }; sand.fresh = true; }
  if (to > drawn.to || sand.fresh) { sand.draw(S.comp.pts, drawn.to, to); drawn.to = to; sand.fresh = false; sand.shade(sandCv); }
}

/** The table's outline on screen, `grow` pixels outside the drawing area. */
function outside(grow, round = 0) {
  const p = new Path2D(), x = sx(AREA.x0) - grow, y = sy(AREA.y1) - grow, w = W * V.k + 2 * grow, h = H * V.k + 2 * grow;
  if (AREA.shape !== 'rect') p.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, 7); else p.roundRect(x, y, w, h, AREA.corner ? AREA.corner * V.k + grow : round);
  return p;
}

function draw() {
  g.setTransform(V.dpr, 0, 0, V.dpr, 0, 0); g.clearRect(0, 0, V.w, V.h);
  const pad = sand.margin * V.k, rim = clamp(18 * V.k, 6, 60), bed = outside(pad);
  g.fillStyle = colors.rim; g.fill(outside(pad + rim, rim * 0.7));
  g.fillStyle = colors.bed; g.fill(bed);
  paths ||= build();
  const p = paths, mm = () => g.setTransform(V.dpr * V.k, 0, 0, -V.dpr * V.k, V.dpr * V.ox, V.dpr * V.oy), px = v => v / V.k;
  const stroke = (path, color, width, dash = []) => { g.strokeStyle = color; g.lineWidth = px(width); g.setLineDash(dash.map(px)); g.stroke(path); g.setLineDash([]); };
  g.lineJoin = g.lineCap = 'round';
  if (S.mode === 'sand') {
    sandNow();
    const f = sand.frame; g.imageSmoothingQuality = 'high';
    g.save(); g.clip(bed); g.drawImage(sandCv, sx(f.x), sy(f.y), f.w * V.k, f.h * V.k); g.restore();
    mm();
  } else {
    g.save(); g.clip(outside(0.5)); mm();
    if (p.back) stroke(p.back, colors.stripe, 1);
    if (prefs.grid) {
      const q = new Path2D(), step = V.k > 1.2 ? 50 : 100;
      for (let a = Math.ceil((AREA.x0 - CX) / step) * step + CX; a <= AREA.x1; a += step) { q.moveTo(a, AREA.y0); q.lineTo(a, AREA.y1); }
      for (let a = Math.ceil((AREA.y0 - CY) / step) * step + CY; a <= AREA.y1; a += step) { q.moveTo(AREA.x0, a); q.lineTo(AREA.x1, a); }
      stroke(q, colors.grid, 1);
    }
    g.restore(); mm();
    stroke(p.hidden, colors.muted, 1, [1, 4]);
    stroke(p.draw, colors.ink, clamp(V.k * 2.2, 1.1, 3));
    stroke(p.sel, colors.accent, clamp(V.k * 2.6, 1.4, 3.4));
  }
  if (S.play === 1 && S.mode === 'lines') stroke(p.open, colors.bad, 2.4, [7, 5]);
  if (p.head && (S.play < 1 || S.mode === 'lines')) {
    const [hx, hy] = p.head, r = BALL / 2, shine = g.createRadialGradient(hx - r * 0.3, hy + r * 0.38, r * 0.06, hx, hy, r);
    shine.addColorStop(0, '#fff'); shine.addColorStop(0.35, '#b9c0c6'); shine.addColorStop(1, '#4c555c');
    g.fillStyle = shine; g.beginPath(); g.arc(hx, hy, r, 0, 7); g.fill();
  }
  overlay(stroke, px);
  g.setTransform(V.dpr, 0, 0, V.dpr, 0, 0);
  if (flash) {
    const t = (performance.now() - flash.t) / 1400;
    if (t < 1) { g.strokeStyle = colors.bad; g.lineWidth = 3; g.globalAlpha = 1 - t; g.beginPath(); g.arc(sx(flash.at[0]), sy(flash.at[1]), 14 + 40 * t, 0, 7); g.stroke(); g.globalAlpha = 1; paint(); } else flash = null;
  }
}

function outline(o) { const q = new Path2D(); for (const l of placed(o)) l.pts.forEach((p, i) => (i ? q.lineTo(...p) : q.moveTo(...p))); return q; }

/** Corners, sides and the turning handle of an object, in table millimetres. */
function handles(o) {
  const b = localBox(o);
  if (!b) return null;
  const m = mapper(o), pt = (x, y) => m([x, y]), c = [pt(b.x0, b.y0), pt(b.x1, b.y0), pt(b.x1, b.y1), pt(b.x0, b.y1)];
  const list = []; for (const [i, fx] of [[0, 0], [1, 0.5], [2, 1]]) for (const [j, fy] of [[0, 0], [1, 0.5], [2, 1]]) if (i !== 1 || j !== 1) list.push({ kind: 'size', i, j, at: pt(b.x0 + b.w * fx, b.y0 + b.h * fy) });
  const top = pt(b.cx, b.y1), mid = pt(b.cx, b.cy), L = dist(top, mid) || 1, far = 26 / V.k, up = [top[0] + (top[0] - mid[0]) / L * far, top[1] + (top[1] - mid[1]) / L * far];
  list.push({ kind: 'turn', at: up, from: top });
  return { c, list, b };
}

function overlay(stroke, px) {
  const line = (pts, close) => { const q = new Path2D(); pts.forEach((p, i) => (i ? q.lineTo(...p) : q.moveTo(...p))); if (close) q.closePath(); return q; };
  const knob = (p, r, round, fill = colors.panel) => { g.fillStyle = fill; g.strokeStyle = colors.accent; g.lineWidth = px(1.6); g.beginPath(); round ? g.arc(...p, px(r), 0, 7) : g.rect(p[0] - px(r), p[1] - px(r), px(2 * r), px(2 * r)); g.fill(); g.stroke(); };
  if (S.play < 1) return;
  if (hover && !S.sel.has(hover) && byId(hover)) stroke(outline(byId(hover)), colors.accent, 1.2);
  const sel = selected();
  if (S.mode === 'sand' || drag?.live) for (const o of sel) stroke(outline(o), colors.accent, 1.2);
  if (S.tool === 'points' && sel.length === 1 && sel[0].type === 'path') { const m = mapper(sel[0]); sel[0].params.points.forEach((p, i) => knob(m(p), 5, true, vertex === i ? colors.accent : colors.panel)); }
  else if (sel.length === 1 && S.tool === 'select') {
    const o = sel[0], hs = handles(o);
    if (hs) { stroke(line(hs.c, true), colors.accent, 1, o.locked ? [3, 4] : []); if (!o.locked) { const t = hs.list.find(q => q.kind === 'turn'); stroke(line([t.from, t.at]), colors.accent, 1); for (const q of hs.list) knob(q.at, q.kind === 'turn' ? 6 : 4.5, q.kind === 'turn'); } }
  } else if (sel.length > 1) for (const o of sel) { const b = boxOf(o); if (b) stroke(line([[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]], true), colors.accent, 1, [4, 3]); }
  for (const [axis, v] of guides) stroke(axis === 'x' ? line([[v, AREA.y0 - 20], [v, AREA.y1 + 20]]) : line([[AREA.x0 - 20, v], [AREA.x1 + 20, v]]), colors.bad, 1);
  if (drag?.kind === 'box') { const [a, b] = [drag.start, drag.now]; g.fillStyle = colors.accent + '22'; g.fillRect(a[0], a[1], b[0] - a[0], b[1] - a[1]); stroke(line([a, [b[0], a[1]], b, [a[0], b[1]]], true), colors.accent, 1); }
  if (draft) { stroke(line(draft.cursor ? [...draft.pts, draft.cursor] : draft.pts), colors.accent, 2); if (draft.kind === 'pen') draft.pts.forEach((p, i) => knob(p, i ? 4 : 6, true)); }
}

// ------------------------------------------------------------------ finding things
function hit(at) {
  const r = 7 / V.k;
  for (const o of [...S.doc.objects].reverse()) {
    if (o.locked || o.visible === false) continue;
    const b = boxOf(o), e = r + (o.style.bold || 0) / 2;
    if (!b || at[0] < b.x0 - e || at[0] > b.x1 + e || at[1] < b.y0 - e || at[1] > b.y1 + e) continue;
    const lines = shaped(o), p = [at[0] - o.x, at[1] - o.y];
    let inside = false;
    for (const l of lines) {
      if (l.closed && TYPES[o.type].area && inRing(p, openRing(l.pts))) inside = !inside;
      for (let i = 1; i < l.pts.length; i++) {
        const a = l.pts[i - 1], q = l.pts[i], dx = q[0] - a[0], dy = q[1] - a[1], t = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
        if (Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy) < e) return o;
      }
    }
    if (inside) return o;
  }
  return null;
}

/** Nudge a moving box onto the table's edges and centre, and other objects' edges and centres. */
function snapBox(b, skip) {
  guides = [];
  if (!prefs.snap) return [0, 0];
  const xs = [AREA.x0, CX, AREA.x1], ys = [AREA.y0, CY, AREA.y1], tol = 7 / V.k;
  for (const o of S.doc.objects) if (!skip.has(o.id) && o.visible !== false) { const q = boxOf(o); if (q) { xs.push(q.x0, q.cx, q.x1); ys.push(q.y0, q.cy, q.y1); } }
  const near = (mine, theirs) => { let d = tol, at = null; for (const m of mine) for (const t of theirs) if (Math.abs(t - m) < Math.abs(d)) { d = t - m; at = t; } return at === null ? [0, null] : [d, at]; };
  const [dx, gx] = near([b.cx, b.x0, b.x1], xs), [dy, gy] = near([b.cy, b.y0, b.y1], ys);
  if (gx !== null) guides.push(['x', gx]); if (gy !== null) guides.push(['y', gy]);
  return [dx, dy];
}

// ------------------------------------------------------------------ pointer
const touches = new Map();
let vertex = -1, pinch = null, lastClick = { t: -1e9, x: 0, y: 0 };
export const activeVertex = () => vertex;

export function setTool(t) {
  finishDraft(true); vertex = -1; S.tool = t; hover = null;
  if (t === 'points') {
    const o = selected()[0];
    if (!o || selected().length !== 1) { toast('Select one shape first, then edit its points.'); S.tool = 'select'; }
    else if (o.type !== 'path') { const p = toPoints(o); if (p) { patch(o.id, () => p); toast(o.name + ' is now a drawn line. Its shape settings are gone; undo brings them back.'); } else { toast(o.name + ' has too many lines to edit point by point.'); S.tool = 'select'; } }
  }
  cv.style.cursor = { select: 'default', points: 'default' }[S.tool] || 'crosshair';
  emit('tool'); paint();
}

function finishDraft(quiet) {
  const d = draft; draft = null;
  if (!d || d.pts.length < 2) return;
  let pts = d.kind === 'pencil' ? simplify(d.pts, Math.max(0.8, 1.2 / V.k)) : d.pts, closed = !!d.closed;
  if (d.kind === 'pencil' && pts.length > 3 && dist(pts[0], pts.at(-1)) < 16 / V.k) { closed = true; pts = pts.slice(0, -1); }
  const b = bbox([pts]);
  addObject(make('path', { name: closed ? 'Drawn shape' : 'Drawn line', x: b.cx, y: b.cy, params: { points: pts.map(p => [+(p[0] - b.cx).toFixed(2), +(p[1] - b.cy).toFixed(2)]), closed, smooth: d.kind === 'pencil' } }));
  if (!quiet && d.kind === 'pen') setTool('select');
}
export const endDraft = () => { if (draft) finishDraft(); else return false; paint(); return true; };
export const dropDraft = () => { const had = !!draft || !!drag; draft = drag = null; guides = []; paint(); return had; };

cv.addEventListener('pointerdown', e => {
  cv.setPointerCapture(e.pointerId); touches.set(e.pointerId, e); document.activeElement?.blur?.();
  if (touches.size === 2) { const [a, b] = [...touches.values()]; pinch = { d: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY), x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 }; if (drag?.before) commitBack(); drag = null; draft = null; return; }
  if (e.button === 1 || e.button === 2 || spaceDown) { drag = { kind: 'pan', x: e.clientX, y: e.clientY }; cv.style.cursor = 'grabbing'; return; }
  if (S.play < 1) { S.play = 1; S.playing = false; emit('play'); }
  const p = toMm(e), now = performance.now(), dbl = now - lastClick.t < 350 && Math.hypot(e.clientX - lastClick.x, e.clientY - lastClick.y) < 8; lastClick = { t: now, x: e.clientX, y: e.clientY };
  const sel = selected(), one = sel.length === 1 ? sel[0] : null;
  if (S.tool === 'pencil') { draft = { kind: 'pencil', pts: [p] }; return; }
  if (S.tool === 'pen') {
    if (draft && dbl) return void finishDraft();
    if (draft?.pts.length > 2 && dist(p, draft.pts[0]) < 10 / V.k) { draft.closed = true; return void finishDraft(); }
    const q = e.shiftKey && draft ? straight(draft.pts.at(-1), p) : p;
    draft ||= { kind: 'pen', pts: [] }; draft.pts.push(q); return paint();
  }
  if (S.tool === 'rect' || S.tool === 'ellipse') { drag = { kind: 'new', type: S.tool, start: p, id: null }; return; }
  if (S.tool === 'text') { addObject(make('text', { x: p[0], y: p[1], style: { fill: 'hatch' } })); setTool('select'); return emit('edittext'); }
  if (S.tool === 'points' && one?.type === 'path') {
    const m = mapper(one), pts = one.params.points, i = pts.findIndex(q => dist(m(q), p) < 9 / V.k);
    if (i >= 0) { vertex = i; settle(); drag = { kind: 'vertex', vertex: i, id: one.id }; return paint(); }
    if (dbl) {                                      // a new point on the nearest piece of the line
      const w = pts.map(m), n = w.length; let best = null;
      for (let k = 0; k < (one.params.closed ? n : n - 1); k++) { const a = w[k], b = w[(k + 1) % n], dx = b[0] - a[0], dy = b[1] - a[1], t = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1), d = Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy); if (!best || d < best.d) best = { d, k }; }
      if (best.d < 14 / V.k) { const q = pts.slice(); q.splice(best.k + 1, 0, unmapper(one)(p)); vertex = best.k + 1; patch(one.id, o => ({ params: { ...o.params, points: q } })); }
      return;
    }
    vertex = -1; const o = hit(p); if (!o || o.id !== one.id) { setTool('select'); select(o ? o.id : []); } return paint();
  }
  if (one && !one.locked) {
    const q = handles(one)?.list.find(k => dist(k.at, p) < (e.pointerType === 'touch' ? 18 : 9) / V.k);
    if (q) { drag = { ...q, start: p, o: one, before: S.doc, box: localBox(one), ang: Math.atan2(p[1] - one.y, p[0] - one.x) }; settle(); return; }
  }
  const o = hit(p);
  if (o && dbl && S.sel.has(o.id)) { if (o.type === 'text') return emit('edittext'); if (o.type === 'path') return setTool('points'); }
  if (o) { if (e.shiftKey || !S.sel.has(o.id)) select(o.id, e.shiftKey); if (S.sel.has(o.id)) { settle(); drag = { kind: 'move', start: p, before: S.doc, objs: selected().filter(k => !k.locked), box: bbox(selected().map(boxOf).filter(Boolean).map(b => [[b.x0, b.y0], [b.x1, b.y1]])) }; } }
  else { if (!e.shiftKey) select([]); drag = { kind: 'box', start: p, now: p }; }
  paint();
});

const straight = (a, b) => { const an = Math.round(Math.atan2(b[1] - a[1], b[0] - a[0]) / (Math.PI / 12)) * (Math.PI / 12), d = dist(a, b); return [a[0] + d * Math.cos(an), a[1] + d * Math.sin(an)]; };
function commitBack() { if (S.doc !== drag.before) commit(drag.before, 'drag'); }

cv.addEventListener('pointermove', e => {
  if (touches.has(e.pointerId)) touches.set(e.pointerId, e);
  if (pinch && touches.size === 2) {
    const [a, b] = [...touches.values()], d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY), x = (a.clientX + b.clientX) / 2, y = (a.clientY + b.clientY) / 2, r = cv.getBoundingClientRect();
    V.ox += x - pinch.x; V.oy += y - pinch.y; zoom(d / pinch.d, x - r.left, y - r.top); pinch = { d, x, y }; return;
  }
  const p = toMm(e); emit('cursor', p);
  if (draft) { if (draft.kind === 'pencil' && e.buttons) { for (const c of e.getCoalescedEvents?.() || [e]) { const q = toMm(c); if (dist(q, draft.pts.at(-1)) > 1.5 / V.k) draft.pts.push(q); } } else draft.cursor = e.shiftKey && draft.pts.length ? straight(draft.pts.at(-1), p) : p; return paint(); }
  if (!drag) {
    if (S.tool === 'select' && e.pointerType !== 'touch') { const o = hit(p)?.id || null; if (o !== hover) { hover = o; paint(); } const one = selected().length === 1 && selected()[0], q = one && !one.locked && handles(one)?.list.find(k => dist(k.at, p) < 9 / V.k); cv.style.cursor = q ? (q.kind === 'turn' ? 'grab' : 'nwse-resize') : o ? 'move' : 'default'; }
    return;
  }
  if (drag.kind === 'pan') { fitted = false; V.ox += e.clientX - drag.x; V.oy += e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; return paint(); }
  if (drag.kind === 'box') { drag.now = p; return paint(); }
  if (dist(p, drag.start || p) * V.k < 3 && !drag.live && drag.kind !== 'vertex') return;
  drag.live = true;
  if (drag.kind === 'move') {
    let dx = p[0] - drag.start[0], dy = p[1] - drag.start[1];
    if (e.shiftKey) Math.abs(dx) > Math.abs(dy) ? dy = 0 : dx = 0;
    if (drag.box && !e.altKey) { const b = drag.box, s = snapBox({ x0: b.x0 + dx, x1: b.x1 + dx, cx: b.cx + dx, y0: b.y0 + dy, y1: b.y1 + dy, cy: b.cy + dy }, new Set(drag.objs.map(o => o.id))); dx += s[0]; dy += s[1]; }
    const from = new Map(drag.objs.map(o => [o.id, o]));
    patch([...from.keys()], o => ({ x: from.get(o.id).x + dx, y: from.get(o.id).y + dy }), 'drag');
  } else if (drag.kind === 'turn') {
    const o = drag.o; let a = o.rot + (Math.atan2(p[1] - o.y, p[0] - o.x) - drag.ang) * 180 / Math.PI;
    a = e.shiftKey ? Math.round(a / 15) * 15 : Math.abs(a - Math.round(a / 45) * 45) < 2.5 ? Math.round(a / 45) * 45 : Math.round(a);
    patch(o.id, { rot: ((a + 180) % 360 + 360) % 360 - 180 }, 'drag');
  } else if (drag.kind === 'size') {
    const { o, box: b, i, j } = drag, q = unmapper({ ...o, sx: 1, sy: 1 })(p), fixX = i === 0 ? b.x1 : b.x0, fixY = j === 0 ? b.y1 : b.y0, movX = i === 0 ? b.x0 : b.x1, movY = j === 0 ? b.y0 : b.y1;
    const mid = e.altKey, ax = mid ? 0 : fixX * o.sx, ay = mid ? 0 : fixY * o.sy;
    let nx = i === 1 ? o.sx : (q[0] - ax) / ((mid ? movX : movX - fixX) || 1), ny = j === 1 ? o.sy : (q[1] - ay) / ((mid ? movY : movY - fixY) || 1);
    if (i !== 1 && j !== 1 && !e.shiftKey) { const f = Math.max(Math.abs(nx / o.sx), Math.abs(ny / o.sy)); nx = o.sx * f * Math.sign(nx / o.sx || 1); ny = o.sy * f * Math.sign(ny / o.sy || 1); }
    const lim = v => (Math.abs(v) < 0.02 ? 0.02 * (v < 0 ? -1 : 1) : v); nx = lim(nx); ny = lim(ny);
    const m = mapper({ x: o.x, y: o.y, rot: o.rot }), c = mid ? [o.x, o.y] : m([ax - fixX * nx, ay - fixY * ny]);
    patch(o.id, { sx: nx, sy: ny, x: c[0], y: c[1] }, 'drag');
  } else if (drag.kind === 'new') {
    let w = p[0] - drag.start[0], h = p[1] - drag.start[1]; if (e.shiftKey) { const s = Math.max(Math.abs(w), Math.abs(h)); w = s * Math.sign(w || 1); h = s * Math.sign(h || 1); }
    const at = { x: drag.start[0] + w / 2, y: drag.start[1] + h / 2 }, size = { w: Math.max(5, Math.round(Math.abs(w))), h: Math.max(5, Math.round(Math.abs(h))) };
    if (!drag.id) drag.id = addObject(make(drag.type, { ...at, params: size }), 'drag').id; else patch(drag.id, o => ({ ...at, params: { ...o.params, ...size } }), 'drag');
  } else if (drag.kind === 'vertex') {
    const o = byId(drag.id); if (!o) return;
    patch(o.id, () => ({ params: { ...o.params, points: o.params.points.map((q, i) => (i === drag.vertex ? unmapper(o)(p).map(v => +v.toFixed(2)) : q)) } }), 'drag');
  }
});

function up(e) {
  touches.delete(e.pointerId); if (touches.size < 2) pinch = null;
  const d = drag; drag = null; guides = [];
  if (draft?.kind === 'pencil') finishDraft();
  if (!d) return paint();
  if (d.kind === 'pan') cv.style.cursor = S.tool === 'select' ? 'default' : 'crosshair';
  if (d.kind === 'box') { const [a, b] = [d.start, d.now], x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
    if ((x1 - x0) * V.k > 4) select(S.doc.objects.filter(o => { const q = !o.locked && o.visible !== false && boxOf(o); return q && q.x0 >= x0 && q.x1 <= x1 && q.y0 >= y0 && q.y1 <= y1; }).map(o => o.id), e.shiftKey); }
  if (d.kind === 'size' && d.live) patch(d.o.id, o => absorbScale(o), 'drag');
  if (d.kind === 'new') { if (!d.id) addObject(make(d.type, { x: d.start[0], y: d.start[1] })); setTool('select'); }
  if (d.live) { settle(); emit('sel'); }
  paint();
}
cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
cv.addEventListener('contextmenu', e => e.preventDefault());
cv.addEventListener('pointerleave', () => { emit('cursor', null); if (hover) { hover = null; paint(); } });
cv.addEventListener('wheel', e => { e.preventDefault(); const r = cv.getBoundingClientRect(); if (e.ctrlKey || !e.shiftKey) zoom(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), e.clientX - r.left, e.clientY - r.top); else { V.ox -= e.deltaY; paint(); } }, { passive: false });

export function removeVertex() {
  const o = selected()[0];
  if (S.tool !== 'points' || vertex < 0 || o?.type !== 'path' || o.params.points.length < 3) return false;
  const i = vertex; vertex = -1; patch(o.id, q => ({ params: { ...q.params, points: q.params.points.filter((_, k) => k !== i) } })); return true;
}
export const space = v => { spaceDown = v; if (!drag) cv.style.cursor = v ? 'grab' : S.tool === 'select' || S.tool === 'points' ? 'default' : 'crosshair'; };

/** A small picture of the finished sand, for lists, saved files and GitHub. */
export function thumbnail(width = 300) {
  const keep = S.play; S.play = 1; sandNow(); S.play = keep;
  const c = document.createElement('canvas'), f = sand.frame; c.width = width; c.height = Math.round(width * f.h / f.w);
  const q = c.getContext('2d'); q.imageSmoothingQuality = 'high';
  if (AREA.shape !== 'rect') { q.ellipse(c.width / 2, c.height / 2, c.width / 2, c.height / 2, 0, 0, 7); q.clip(); }
  q.drawImage(sandCv, 0, 0, c.width, c.height);
  return c.toDataURL('image/png');
}

export function setBackground() { sand.background(S.prep?.background || []); drawn = null; paths = null; paint(); }
on('comp sel play mode', () => { paths = null; paint(); });
on('doc tool', paint);
new ResizeObserver(() => { const r = cv.parentElement.getBoundingClientRect(), first = !V.w, keep = [V.w, V.h]; V.w = r.width; V.h = r.height; V.dpr = devicePixelRatio || 1; cv.width = Math.round(V.w * V.dpr); cv.height = Math.round(V.h * V.dpr); if (first || fitted) { fit(); draw(); } else { V.ox += (V.w - keep[0]) / 2; V.oy += (V.h - keep[1]) / 2; draw(); } }).observe(cv.parentElement);
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { readColors(); paint(); });
readColors();
