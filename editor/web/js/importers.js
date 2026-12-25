// Reads drawings from other programs: SVG, G-code, theta-rho (.thr) and pictures.
import { AREA, CX, CY, DEG, H, TAU, W, bbox, fitScale, simplify } from './geom.js';

const nums = s => (s || '').match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi)?.map(Number) || [];

/** An SVG path as polylines. Curves are cut into short straight pieces. */
export function flattenPath(d, seg = 24) {
  const out = [], tok = d.match(/[a-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi) || [];
  let i = 0, cmd = '', x = 0, y = 0, sx = 0, sy = 0, cur = null, lx = 0, ly = 0, prev = '';
  const n = () => Number(tok[i++]);
  const flag = () => {                              // arc flags may be written without a space: "a1 1 0 01.5.5"
    const t = tok[i]; if (t.length > 1 && /^[01]/.test(t)) { tok[i] = t.slice(1); return +t[0]; } i++; return +t;
  };
  const open = () => { if (!cur) out.push(cur = { pts: [[x, y]], closed: false }); };
  const to = (nx, ny) => { open(); cur.pts.push([nx, ny]); x = nx; y = ny; };
  const cubic = (a, b, c, e, f, g) => { open(); const x0 = x, y0 = y; for (let k = 1; k <= seg; k++) { const t = k / seg, m = 1 - t; cur.pts.push([m ** 3 * x0 + 3 * m * m * t * a + 3 * m * t * t * c + t ** 3 * f, m ** 3 * y0 + 3 * m * m * t * b + 3 * m * t * t * e + t ** 3 * g]); } x = f; y = g; };
  const quad = (a, b, c, e) => cubic(x + 2 / 3 * (a - x), y + 2 / 3 * (b - y), c + 2 / 3 * (a - c), e + 2 / 3 * (b - e), c, e);
  while (i < tok.length) {
    if (/[a-z]/i.test(tok[i]) && !/^[-+.\d]/.test(tok[i])) cmd = tok[i++];
    else if (cmd === 'M') cmd = 'L'; else if (cmd === 'm') cmd = 'l';
    const rel = cmd === cmd.toLowerCase(), C = cmd.toUpperCase(), ox = rel ? x : 0, oy = rel ? y : 0;
    if (C !== 'Z' && i >= tok.length) break;
    if (C === 'M') { x = ox + n(); y = oy + n(); sx = x; sy = y; cur = null; }
    else if (C === 'L') to(ox + n(), oy + n());
    else if (C === 'H') to(ox + n(), y);
    else if (C === 'V') to(x, oy + n());
    else if (C === 'C') { const a = ox + n(), b = oy + n(); lx = ox + n(); ly = oy + n(); cubic(a, b, lx, ly, ox + n(), oy + n()); }
    else if (C === 'S') { const a = /[CS]/.test(prev) ? 2 * x - lx : x, b = /[CS]/.test(prev) ? 2 * y - ly : y; lx = ox + n(); ly = oy + n(); cubic(a, b, lx, ly, ox + n(), oy + n()); }
    else if (C === 'Q') { lx = ox + n(); ly = oy + n(); quad(lx, ly, ox + n(), oy + n()); }
    else if (C === 'T') { lx = /[QT]/.test(prev) ? 2 * x - lx : x; ly = /[QT]/.test(prev) ? 2 * y - ly : y; quad(lx, ly, ox + n(), oy + n()); }
    else if (C === 'A') {
      let rx = Math.abs(n()), ry = Math.abs(n()); const phi = n() * DEG, large = flag(), sweep = flag(), ex = ox + n(), ey = oy + n();
      if (!rx || !ry) { to(ex, ey); prev = C; continue; }
      const c = Math.cos(phi), s = Math.sin(phi), dx = (x - ex) / 2, dy = (y - ey) / 2, u = c * dx + s * dy, v = -s * dx + c * dy;
      const l = u * u / (rx * rx) + v * v / (ry * ry); if (l > 1) { rx *= Math.sqrt(l); ry *= Math.sqrt(l); }
      const q = (large === sweep ? -1 : 1) * Math.sqrt(Math.max(0, (rx * rx * ry * ry - rx * rx * v * v - ry * ry * u * u) / (rx * rx * v * v + ry * ry * u * u || 1)));
      const a = q * rx * v / ry, b = -q * ry * u / rx, mx = c * a - s * b + (x + ex) / 2, my = s * a + c * b + (y + ey) / 2;
      const t0 = Math.atan2((v - b) / ry, (u - a) / rx); let dt = Math.atan2((-v - b) / ry, (-u - a) / rx) - t0;
      if (sweep && dt < 0) dt += TAU; if (!sweep && dt > 0) dt -= TAU;
      open(); const m = Math.max(2, Math.ceil(Math.abs(dt) / TAU * seg * 3));
      for (let k = 1; k <= m; k++) { const t = t0 + dt * k / m, p = rx * Math.cos(t), r = ry * Math.sin(t); cur.pts.push([c * p - s * r + mx, s * p + c * r + my]); }
      x = ex; y = ey;
    } else if (C === 'Z') { if (cur) { cur.closed = true; const a = cur.pts[0]; cur.pts.push([a[0], a[1]]); } x = sx; y = sy; cur = null; }
    else throw new Error('The drawing uses a path command this editor does not know: ' + cmd);
    prev = C;
  }
  return out.filter(l => l.pts.length > 1 && l.pts.every(p => Number.isFinite(p[0] + p[1])));
}

const I = [1, 0, 0, 1, 0, 0];
const mul = (m, n) => [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3], m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]];
export function parseTransform(s) {
  let m = I;
  for (const [, f, a] of (s || '').matchAll(/(\w+)\s*\(([^)]*)\)/g)) {
    const v = nums(a), c = Math.cos((v[0] || 0) * DEG), k = Math.sin((v[0] || 0) * DEG);
    if (f === 'matrix' && v.length === 6) m = mul(m, v);
    else if (f === 'translate') m = mul(m, [1, 0, 0, 1, v[0] || 0, v[1] || 0]);
    else if (f === 'scale') m = mul(m, [v[0], 0, 0, v[1] ?? v[0], 0, 0]);
    else if (f === 'rotate') m = mul(mul(mul(m, [1, 0, 0, 1, v[1] || 0, v[2] || 0]), [c, k, -k, c, 0, 0]), [1, 0, 0, 1, -(v[1] || 0), -(v[2] || 0)]);
    else if (f === 'skewX') m = mul(m, [1, 0, Math.tan(v[0] * DEG), 1, 0, 0]);
    else if (f === 'skewY') m = mul(m, [1, Math.tan(v[0] * DEG), 0, 1, 0, 0]);
  }
  return m;
}

/** The lines of an SVG file. The file is only read as text and never placed in the page. */
export function readSvg(text) {
  const doc = new DOMParser().parseFromString(text, 'image/svg+xml'), out = [];
  if (doc.querySelector('parsererror') || doc.documentElement.localName !== 'svg') throw new Error('This file is not a readable SVG.');
  const skip = new Set(['defs', 'clipPath', 'mask', 'symbol', 'marker', 'pattern', 'metadata', 'style', 'script', 'foreignObject', 'linearGradient', 'radialGradient', 'filter']);
  let texts = 0;
  const visit = (el, m, depth, used) => {
    const tag = el.localName, a = k => parseFloat(el.getAttribute(k)) || 0;
    if (depth > 60 || out.length > 20000 || (skip.has(tag) && !(used && tag === 'symbol')) || el.getAttribute('display') === 'none' || /display\s*:\s*none/.test(el.getAttribute('style') || '')) return;
    m = mul(m, parseTransform(el.getAttribute('transform')));
    let d = null;
    if (tag === 'path') d = el.getAttribute('d');
    else if (tag === 'line') d = `M${a('x1')} ${a('y1')}L${a('x2')} ${a('y2')}`;
    else if (tag === 'polyline' || tag === 'polygon') { const v = nums(el.getAttribute('points')); if (v.length > 3) d = 'M' + v.join(' ') + (tag === 'polygon' ? 'Z' : ''); }
    else if (tag === 'rect') { const w = a('width'), h = a('height'), r = Math.min(a('rx') || a('ry'), w / 2, h / 2), x = a('x'), y = a('y'); if (w && h) d = r ? `M${x + r} ${y}h${w - 2 * r}a${r} ${r} 0 0 1 ${r} ${r}v${h - 2 * r}a${r} ${r} 0 0 1 ${-r} ${r}h${2 * r - w}a${r} ${r} 0 0 1 ${-r} ${-r}v${2 * r - h}a${r} ${r} 0 0 1 ${r} ${-r}Z` : `M${x} ${y}h${w}v${h}h${-w}Z`; }
    else if (tag === 'circle' || tag === 'ellipse') { const rx = a('rx') || a('r'), ry = a('ry') || a('r'), x = a('cx'), y = a('cy'); if (rx && ry) d = `M${x - rx} ${y}a${rx} ${ry} 0 1 0 ${2 * rx} 0a${rx} ${ry} 0 1 0 ${-2 * rx} 0Z`; }
    else if (tag === 'text') texts++;
    else if (tag === 'use') {
      const id = (el.getAttribute('href') || el.getAttributeNS('http://www.w3.org/1999/xlink', 'href') || '').replace(/^#/, ''), ref = id && doc.getElementById(id);
      if (ref) visit(ref, mul(m, [1, 0, 0, 1, a('x'), a('y')]), depth + 6, true);
    }
    if (d) for (const l of flattenPath(d)) out.push({ closed: l.closed, pts: l.pts.map(([x, y]) => [m[0] * x + m[2] * y + m[4], -(m[1] * x + m[3] * y + m[5])]) });
    for (const c of el.children) visit(c, m, depth + 1, false);
  };
  visit(doc.documentElement, I, 0, false);
  if (!out.length) throw new Error(texts ? 'This SVG holds only text. Convert the text to outlines first, or use the Text tool here.' : 'This SVG has no lines that can be drawn.');
  return { lines: out, note: texts ? `${texts} text element${texts > 1 ? 's were' : ' was'} left out. Convert text to outlines to include it.` : '' };
}

/** The moves of a G-code file as one line, in the file's own coordinates. */
export function readGcode(text) {
  const pts = [];
  let x = 0, y = 0, abs = true, mode = 1, scale = 1, calls = 0;
  for (const raw of text.split(/\r?\n/)) {
    const s = raw.replace(/;.*$|\([^)]*\)/g, '').trim().toUpperCase();
    if (!s) continue;
    if (s[0] === '$') { if (s.startsWith('$SD/RUN')) calls++; continue; }
    const w = {};
    for (const [, k, v] of s.matchAll(/([A-Z])\s*([-+]?\d*\.?\d+)/g)) {
      if (k !== 'G') { w[k] = +v; continue; }
      if (+v <= 3) mode = +v; else if (+v === 90) abs = true; else if (+v === 91) abs = false; else if (+v === 20) scale = 25.4; else if (+v === 21) scale = 1;
    }
    if (w.X === undefined && w.Y === undefined) continue;
    if (/G92|G28|G53/.test(s)) continue;
    const nx = w.X === undefined ? x : abs ? w.X * scale : x + w.X * scale, ny = w.Y === undefined ? y : abs ? w.Y * scale : y + w.Y * scale;
    if (mode > 1 && (w.I !== undefined || w.J !== undefined)) {
      const cx = x + (w.I || 0) * scale, cy = y + (w.J || 0) * scale, r = Math.hypot(x - cx, y - cy), a0 = Math.atan2(y - cy, x - cx);
      let da = Math.atan2(ny - cy, nx - cx) - a0; if (mode === 2 && da >= -1e-9) da -= TAU; if (mode === 3 && da <= 1e-9) da += TAU;
      const m = Math.max(4, Math.ceil(Math.abs(da) * r / 3)); if (!pts.length) pts.push([x, y]);
      for (let k = 1; k <= m; k++) pts.push([cx + r * Math.cos(a0 + da * k / m), cy + r * Math.sin(a0 + da * k / m)]);
    } else pts.push([nx, ny]);
    x = nx; y = ny;
  }
  if (pts.length < 2) throw new Error('No moves were found in this G-code file.');
  return { lines: [{ pts, closed: false }], note: calls ? 'The cleaning passes this file calls were left out; the editor adds its own.' : '' };
}

export function readThr(text) {
  const pts = [];
  let last = null;
  for (const row of text.split(/\r?\n/)) {
    const v = row.trim().split(/\s+/).map(Number);
    if (row.trim()[0] === '#' || v.length < 2 || !Number.isFinite(v[0] + v[1])) continue;
    const m = last ? Math.max(1, Math.ceil(Math.abs(v[0] - last[0]) / 0.05)) : 1;
    for (let k = 1; k <= m; k++) { const t = last ? last[0] + (v[0] - last[0]) * k / m : v[0], r = last ? last[1] + (v[1] - last[1]) * k / m : v[1]; pts.push([r * Math.sin(t), r * Math.cos(t)]); }
    last = v;
  }
  if (pts.length < 2) throw new Error('No theta-rho lines were found in this file.');
  return { lines: [{ pts, closed: false }], note: '' };
}

/** Theta-rho lines the way they were meant: the unit circle is the largest circle on the table. */
export const onCircle = lines => lines.map(l => ({ ...l, pts: l.pts.map(([x, y]) => [CX + x * W / 2, CY + y * H / 2]) }));

/** Settings and position for lines that come from a file. Lines already in table size stay where they are. */
export function placeLines(lines, { keep = false, name = 'Imported lines' } = {}) {
  let b = bbox(lines.map(l => l.pts));
  const s = keep ? 1 : 0.8 * fitScale(b.w || 1, b.h || 1);
  const paths = lines.map(l => ({ closed: l.closed, pts: simplify(l.pts.map(([x, y]) => [(x - b.cx) * s, (y - b.cy) * s]), 0.06).map(p => [+p[0].toFixed(2), +p[1].toFixed(2)]) })).filter(l => l.pts.length > 1);
  return { type: 'import', name, x: keep ? b.cx : CX, y: keep ? b.cy : CY, params: { paths } };
}

/** A photo or drawing, reduced to a small grey picture the design can carry. */
export async function readPicture(file) {
  const bmp = await createImageBitmap(file), k = Math.min(1, 220 / Math.max(bmp.width, bmp.height)), w = Math.max(2, Math.round(bmp.width * k)), h = Math.max(2, Math.round(bmp.height * k));
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.imageSmoothingQuality = 'high'; g.drawImage(bmp, 0, 0, w, h);
  const px = g.getImageData(0, 0, w, h).data; let s = '';
  for (let i = 0; i < w * h; i++) s += String.fromCharCode(Math.round(px[i * 4] * 0.299 + px[i * 4 + 1] * 0.587 + px[i * 4 + 2] * 0.114));
  return { gray: btoa(s), gw: w, gh: h, w: Math.round(w * (AREA.shape === 'rect' ? Math.min(W * 0.762 / w, H * 0.69 / h) : 0.95 * fitScale(w, h))) };
}
