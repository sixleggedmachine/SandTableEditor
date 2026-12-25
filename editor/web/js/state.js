// The design being edited: objects, selection, undo, the composed line and what depends on it.
import { AREA, CX, CY, FIRST, H, W, bbox, fitScale, nice } from './geom.js';
import { TYPES, bakeKey, defaults, tracePicture, traceText } from './types.js';
import { REPEAT, STYLE, boxOf, compose, ownLines } from './compose.js';

export const BLANK = () => ({ v: 1, area: AREA, objects: [], prep: 'rotation', ride: false, date: null, park: 'wall' });
export const uid = () => 'o' + Math.random().toString(36).slice(2, 9);

export const S = {
  doc: BLANK(), name: 'Untitled', id: null, rev: 0, saved: null,
  sel: new Set(), tool: 'select', mode: 'lines', play: 1, playing: false,
  comp: compose(BLANK()), prep: null, config: null, status: null, task: null, github: { connected: false }, ms: 0,
};
const past = [], future = [];
let coalesce = null, at = 0;

const subs = {};
export const on = (what, fn) => what.split(' ').forEach(w => (subs[w] ||= []).push(fn));
export const emit = (what, data) => (subs[what] || []).forEach(f => f(data));

/** Replace the design. Changes with the same key in quick succession are one undo step. */
export function commit(doc, key = null) {
  const now = performance.now();
  if (!(key && key === coalesce && now - at < 900)) { past.push(S.doc); if (past.length > 200) past.shift(); }
  coalesce = key; at = now; future.length = 0;
  S.doc = doc; changed();
}
export const settle = () => { coalesce = null; };

let pending = 0;
function changed() {
  for (const id of S.sel) if (!S.doc.objects.some(o => o.id === id)) S.sel.delete(id);
  emit('doc');
  if (S.ms < 30) return recompose();
  clearTimeout(pending); pending = setTimeout(recompose, Math.min(400, S.ms * 1.5));
}
export function recompose() {
  clearTimeout(pending);
  const t = performance.now();
  S.comp = compose(S.doc, S.doc.ride ? S.prep?.background.at(-1) : null); S.ms = performance.now() - t; S.play = S.playing ? S.play : 1;
  emit('comp');
}
export const isStale = () => S.ms >= 30;

export function undo() { if (past.length) { future.push(S.doc); S.doc = past.pop(); coalesce = null; changed(); emit('sel'); } }
export function redo() { if (future.length) { past.push(S.doc); S.doc = future.pop(); coalesce = null; changed(); emit('sel'); } }
export const canUndo = () => past.length > 0, canRedo = () => future.length > 0;

export function openDoc({ doc, name, id = null, rev = 0, clean = true }) {
  S.doc = upgrade(doc); S.name = name; S.id = id; S.rev = rev; S.saved = clean ? S.doc : null;
  S.sel.clear(); past.length = future.length = 0; coalesce = null; S.play = 1; S.playing = false; S.ms = 0;
  emit('open'); changed(); emit('sel');
}
/** Fill in anything an older or hand-edited file does not have, and drop what cannot be drawn. */
export function upgrade(doc) {
  const seen = new Set(), n = (v, d) => (Number.isFinite(v) ? v : d), early = doc.area ? {} : { shape: 'rect' };   // borders had no choice of shape
  const objects = (doc.objects || []).filter(o => o && TYPES[o.type] && o.params).map(o => {
    const id = o.id && !seen.has(o.id) ? o.id : uid(); seen.add(id);
    return { name: TYPES[o.type].label, visible: true, locked: false, join: 'auto', ...o, id, x: n(o.x, CX), y: n(o.y, CY), rot: n(o.rot, 0), sx: n(o.sx, 1) || 1, sy: n(o.sy, 1) || 1,
      params: { ...defaults(o.type), ...(o.type === 'border' ? early : null), ...o.params }, style: { ...STYLE, ...o.style }, repeat: { ...REPEAT, ...o.repeat } };
  });
  return { ...BLANK(), ...doc, area: areaOf(doc), objects };
}

/** The drawing area a design was made for. */
export const areaOf = doc => doc.area || FIRST.area;
export const sameArea = (a, b) => ['x0', 'y0', 'x1', 'y1', 'corner'].every(k => Math.abs((a[k] || 0) - (b[k] || 0)) < 0.01) && a.shape === b.shape;
/** A design from another table, for this one: fitted to it, or at its own size in the middle. */
export function refit(doc, fit = true) {
  const old = upgrade(doc), a = old.area, w = a.x1 - a.x0, h = a.y1 - a.y0, k = fit ? fitScale(w, h) : 1;
  // A round picture goes on a round table edge to edge, not into the rectangle around it.
  const f = fit && a.shape !== 'rect' ? Math.min(W / w, H / h) : k, cx = (a.x0 + a.x1) / 2, cy = (a.y0 + a.y1) / 2;
  const objects = old.objects.map(o => {
    const place = { x: CX + (o.x - cx) * f, y: CY + (o.y - cy) * f }, p = o.params, r = o.repeat;
    if (fit && 'w' in p && 'h' in p && Math.abs(p.w - w) < 1 && Math.abs(p.h - h) < 1 && !o.rot && r.mode === 'none')     // covers the whole table: keep it so
      return { ...o, ...place, params: { ...p, w: W, h: H, ...(o.type === 'border' ? { shape: AREA.shape === 'rect' ? 'rect' : 'round' } : null) } };
    return absorbScale({ ...o, ...place, sx: o.sx * f, sy: o.sy * f, style: { ...o.style, bold: nice(o.style.bold * f) }, repeat: { ...r, radius: r.radius * f, dx: r.dx * f, dy: r.dy * f } });
  });
  return { ...old, area: AREA, objects };
}
export const dirty = () => S.saved !== S.doc;

// ---------------------------------------------------------------- objects
export const byId = id => S.doc.objects.find(o => o.id === id);
export const selected = () => S.doc.objects.filter(o => S.sel.has(o.id));
export function select(ids, add = false) { if (!add) S.sel.clear(); for (const i of [].concat(ids)) S.sel.has(i) && add ? S.sel.delete(i) : S.sel.add(i); emit('sel'); }

export function make(type, more = {}) {
  const { params, style, repeat, ...rest } = more;
  return bake({ id: uid(), type, name: TYPES[type].label, x: CX, y: CY, rot: 0, sx: 1, sy: 1, visible: true, locked: false, join: 'auto', ...rest,
    params: { ...defaults(type), ...params }, style: { ...STYLE, ...style }, repeat: { ...REPEAT, ...repeat } });
}
/** Keep the traced outlines of text and pictures with the object. */
export function bake(o) {
  if (o.type !== 'text' && !(o.type === 'picture' && o.params.mode === 'shape')) return o;
  const key = bakeKey(o.type, o.params);
  if (o.params.baked?.key === key) return o;
  return { ...o, params: { ...o.params, baked: { key, rings: o.type === 'text' ? traceText(o.params) : tracePicture(o.params) } } };
}
export function addObject(o, key = null) { commit({ ...S.doc, objects: [...S.doc.objects, o] }, key); select(o.id); return o; }
export function patch(ids, change, key) {
  const set = new Set([].concat(ids));
  commit({ ...S.doc, objects: S.doc.objects.map(o => (set.has(o.id) ? bake({ ...o, ...(typeof change === 'function' ? change(o) : change) }) : o)) }, key);
}
export const patchIn = (ids, part, change, key) => patch(ids, o => ({ [part]: { ...o[part], ...change } }), key);
export const setDoc = (change, key) => commit({ ...S.doc, ...change }, key);

export function removeSelected() { const ids = new Set(selected().filter(o => !o.locked).map(o => o.id)); if (ids.size) commit({ ...S.doc, objects: S.doc.objects.filter(o => !ids.has(o.id)) }); emit('sel'); }
let board = [];
export function copy() { board = selected(); return board.length; }
export function paste(shift = 25) {
  if (!board.length) return;
  const add = board.map(o => ({ ...o, id: uid(), x: o.x + shift, y: o.y - shift, locked: false }));
  board = add; commit({ ...S.doc, objects: [...S.doc.objects, ...add] }); select(add.map(o => o.id));
}
export function duplicate() { const keep = board; if (copy()) paste(); board = keep; }

/** Move in the drawing order: 'first', 'last', +1 or -1, or to an index. */
export function reorder(id, to) {
  const list = S.doc.objects.slice(), i = list.findIndex(o => o.id === id), [o] = list.splice(i, 1);
  list.splice(to === 'first' ? 0 : to === 'last' ? list.length : Math.max(0, Math.min(list.length, typeof to === 'object' ? to.index : i + to)), 0, o);
  commit({ ...S.doc, objects: list });
}

export function align(how) {
  const objs = selected().filter(o => !o.locked), boxes = new Map(objs.map(o => [o.id, boxOf(o)]).filter(e => e[1]));
  if (!boxes.size) return;
  const table = { ...AREA, cx: CX, cy: CY }, B = boxes.size > 1 ? bbox([...boxes.values()].map(b => [[b.x0, b.y0], [b.x1, b.y1]])) : table;
  const f = { left: b => [B.x0 - b.x0, 0], center: b => [B.cx - b.cx, 0], right: b => [B.x1 - b.x1, 0], top: b => [0, B.y1 - b.y1], middle: b => [0, B.cy - b.cy], bottom: b => [0, B.y0 - b.y0] }[how];
  patch([...boxes.keys()], o => { const [dx, dy] = f(boxes.get(o.id)); return { x: o.x + dx, y: o.y + dy }; });
}

/** After a resize, shapes that have their own width and height take the new size, so scale stays 1. */
export function absorbScale(o) {
  if (!('w' in o.params && 'h' in o.params) || o.repeat.mode !== 'none' || o.type === 'picture') return o;
  const ax = Math.abs(o.sx), ay = Math.abs(o.sy);
  if (ax === 1 && ay === 1) return o;
  const p = { ...o.params, w: +(o.params.w * ax).toFixed(1), h: +(o.params.h * ay).toFixed(1) };
  if ('r' in p) p.r = +(p.r * Math.min(ax, ay)).toFixed(1);
  return { ...o, params: p, sx: Math.sign(o.sx), sy: Math.sign(o.sy) };
}

/** Turn any object into plain points that can be edited one by one. */
export function toPoints(o) {
  const lines = ownLines(o);
  if (lines.length !== 1) return null;
  const { pts, closed } = lines[0], points = (closed ? pts.slice(0, -1) : pts).map(p => [+p[0].toFixed(2), +p[1].toFixed(2)]);
  return points.length > 600 ? null : { ...o, type: 'path', params: { points, closed, smooth: false } };
}
