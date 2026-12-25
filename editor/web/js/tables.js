// The table's settings, adding another one, and switching between them.
import { TABLE, track, unitOf } from './geom.js';
import { choice, number, section, toggle, words } from './form.js';
import { S, emit } from './state.js';
import { api, attempt, confirm, dialog, h, toast } from './util.js';

const SHAPES = { rect: 'Rectangle', round: 'Round', oval: 'Oval' }, MECHS = { corexy: 'CoreXY', cartesian: 'Cartesian', polar: 'polar arm' };
const mm = v => String(+(+v).toFixed(2));
/** "840 × 1450 mm rectangle" */
export const sizeOf = a => { const w = mm(a.w ?? a.x1 - a.x0), t = mm(a.h ?? a.y1 - a.y0); return a.shape === 'round' ? `${w} mm round table` : `${w} × ${t} mm ${a.shape === 'oval' ? 'oval' : 'rectangular'} table`; };
export const describe = t => `${sizeOf(t)[0].toUpperCase() + sizeOf(t).slice(1)}, ${MECHS[t.mech]}, ${mm(t.ball)} mm ball, ${mm(t.sand)} mm of sand`;

/** Load the page again, for a table. Its drawing in progress comes back with it. */
export function useOther(id) { emit('leaving'); try { localStorage.sandTable = id; } catch { /* private window: the first table is used */ } location.reload(); }

/** The table from above as its viewer sees it, with the machine's corner and axes, or the arm. */
function sketch(t) {
  const ns = 'http://www.w3.org/2000/svg', el = (tag, a, text) => { const e = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); if (text) e.textContent = text; return e; };
  const k = 150 / Math.max(t.w, t.h), w = t.w * k, q = t.h * k, x = 95 - w / 2, y = 95 - q / 2, svg = el('svg', { viewBox: '0 0 190 190', class: 'sketch', role: 'img', 'aria-label': 'The table as you look at it' });
  const line = (a, b, c, d, cls) => svg.append(el('line', { x1: a, y1: b, x2: c, y2: d, class: cls }));
  svg.append(t.shape === 'rect' ? el('rect', { x, y, width: w, height: q, rx: Math.min(t.corner, t.w / 2, t.h / 2) * k, class: 'bed' }) : el('ellipse', { cx: 95, cy: 95, rx: w / 2, ry: q / 2, class: 'bed' }));
  const arrow = (a, b, dx, dy, name) => { const e = [a + dx * 34, b + dy * 34]; line(a, b, ...e, 'axis'); svg.append(el('path', { d: `M${e[0] + dx * 6} ${e[1] + dy * 6}L${e[0] - dy * 4} ${e[1] + dx * 4}L${e[0] + dy * 4} ${e[1] - dx * 4}Z`, class: 'tip' }), el('text', { x: e[0] + dx * 14, y: e[1] + dy * 14 + 4, 'text-anchor': 'middle' }, name)); };
  if (t.mech === 'polar' && t.format !== 'xy') {
    const a = { right: 0, top: -90, left: 180, bottom: 90 }[t.zero] * Math.PI / 180, way = t.cw ? 1 : -1, r = w / 2, p = v => [95 + r * 0.55 * Math.cos(a + way * v), 95 + r * 0.55 * Math.sin(a + way * v)], [m, n] = p(0), [u, v] = p(1.1), h1 = a + way * 1.1 + way * Math.PI / 2;
    line(95, 95, 95 + r * Math.cos(a), 95 + r * Math.sin(a), 'axis'); svg.append(el('path', { d: `M${m} ${n}A${r * 0.55} ${r * 0.55} 0 0 ${t.cw ? 1 : 0} ${u} ${v}`, class: 'arc' }));
    svg.append(el('path', { d: `M${u + 7 * Math.cos(h1)} ${v + 7 * Math.sin(h1)}L${u - 4 * Math.sin(h1)} ${v + 4 * Math.cos(h1)}L${u + 4 * Math.sin(h1)} ${v - 4 * Math.cos(h1)}Z`, class: 'tip' }), el('circle', { cx: 95, cy: 95, r: 3, class: 'tip' }));
  } else {
    const l = t.home[1] === 'l', b = t.home[0] === 'b', cx = l ? x : x + w, cy = b ? y + q : y, across = [l ? 1 : -1, 0], along = [0, b ? -1 : 1], [i, j] = [cx + (l ? 10 : -10), cy + (b ? -10 : 10)];
    svg.append(el('circle', { cx: i, cy: j, r: 3.5, class: 'tip' })); arrow(i, j, ...(t.swap ? along : across), 'X'); arrow(i, j, ...(t.swap ? across : along), 'Y');
  }
  return svg;
}

const START = {                                    // what a new table begins with
  rect: { name: '', shape: 'rect', mech: 'corexy', w: 600, h: 400, x0: 0, y0: 0, home: 'bl', swap: false, ball: 12.7, feed: 2000 },
  polar: { name: '', shape: 'round', mech: 'polar', format: 'thr', w: 500, h: 500, x0: -250, y0: -250, home: 'bl', swap: false, ball: 12.7, feed: 1500, control: 'none' },
};

/** The settings of one table. `t` without an id is a new one. */
export async function editTable(t) {
  const v = { ...t }, isNew = !t.id, body = h('div.settings');
  const num = (label, k, min, max, step = 1, unit = 'mm', more = {}) => number({ label, min, max, step, unit, slider: false, done() {}, ...more }, () => v[k], n => { v[k] = n; notes(); });
  const pick = (label, k, options, hint, redraw = true) => choice({ label, options, hint }, () => v[k], n => { v[k] = n; if (redraw) draw(); else notes(); });
  let picture, says, held;
  const off = (row, when) => { if (when) for (const e of row.querySelectorAll('input, select')) e.disabled = true; return row; };
  const fixed = () => !!v.card && !!v.toolmade && v.shape === 'rect' && !v.corner && ['w', 'h', 'x0', 'y0', 'home', 'swap'].every(k => v[k] === t[k]);
  function notes() {
    const out = [`The ball leaves a groove about ${Math.round(track(v.ball, v.sand))} mm wide. Cleaning lines run ${mm(fixed() ? 18 : v.spacing || (18 * unitOf(v.ball, v.sand)).toFixed(1))} mm apart.`];
    if (v.sand > v.ball * 0.45) out.push('That is deep for this ball: it may come off its magnet or push up high ridges. A quarter to a third of the ball is usual.');
    else if (v.sand < v.ball * 0.12) out.push('That is thin for this ball: the lines will be narrow and the table may show through.');
    says.textContent = out.join(' ');
    const s = sketch(v); picture.replaceWith(s); picture = s;
    if (held !== fixed()) draw();
  }
  function draw() {
    const polar = v.mech === 'polar';
    if (polar) v.shape = 'round'; else v.format = 'xy';
    if (v.shape === 'round') v.h = v.w;
    if (v.format === 'thr') v.control = 'none';
    held = fixed();
    picture = sketch(v); says = h('p.note', { 'aria-live': 'polite' });
    const ownAxes = polar && v.format !== 'xy';
    body.replaceChildren(
      words({ label: 'Name', maxLength: 40 }, () => v.name, s => { v.name = s; }),
      section('Size', h('div.beside', h('div',
        polar ? null : pick('Shape', 'shape', Object.entries(SHAPES)),
        v.shape === 'round' ? number({ label: 'Diameter', min: 50, max: 6000, unit: 'mm', slider: false, done() {} }, () => v.w, n => { const middle = v.x0 === -v.w / 2 && v.y0 === -v.w / 2; v.w = v.h = n; if (middle) { v.x0 = v.y0 = -n / 2; draw(); } else notes(); }) : [num('Width', 'w', 50, 6000), num('Height', 'h', 50, 6000)],
        v.shape === 'rect' && num('Corner radius', 'corner', 0, 3000, 1, 'mm', { hint: 'How round the corners of the drawing area are. 0 for square corners.' })), picture),
        h('p.note', 'As you look at the table. Measure where the middle of the ball can go, not the glass: usually one ball less than the inside of the frame.')),
      section('Ball and sand', num('Ball diameter', 'ball', 2, 100, 0.05), num('Sand depth', 'sand', 0.5, 60, 0.1), says),
      section('Movement',
        pick('Moved by', 'mech', [['corexy', 'CoreXY'], ['cartesian', 'Cartesian (X and Y rails)'], ['polar', 'Polar (a turning arm)']]),
        polar && pick('Its files are', 'format', [['thr', 'Theta-rho (.thr)'], ['polar', 'G-code for angle and arm'], ['xy', 'G-code in X and Y']], 'What the table\'s controller reads'),
        ownAxes ? [pick('Angle 0 points', 'zero', [['top', 'Away from you'], ['right', 'To your right'], ['bottom', 'Toward you'], ['left', 'To your left']]), choice({ label: 'It turns', options: [['cw', 'Clockwise'], ['ccw', 'Counter-clockwise']] }, () => (v.cw ? 'cw' : 'ccw'), n => { v.cw = n === 'cw'; notes(); })]
          : [pick('Counts from', 'home', [['bl', 'Bottom left'], ['br', 'Bottom right'], ['tl', 'Top left'], ['tr', 'Top right']], 'The corner where X and Y are lowest, as you look at the table', false), choice({ label: 'X runs', options: [['no', 'Left and right'], ['yes', 'Up and down']] }, () => (v.swap ? 'yes' : 'no'), n => { v.swap = n === 'yes'; notes(); }),
            num('Area starts at X', 'x0', -6000, 6000, 1, 'mm', { hint: 'The lowest X the ball may go to' }), num('Area starts at Y', 'y0', -6000, 6000, 1, 'mm', { hint: 'The lowest Y the ball may go to' })],
        polar && v.format === 'polar' && [
          h('div.pairs', choice({ label: 'Turning axis', options: [...'XYZABC'].map(c => [c, c]) }, () => v.ang_axis, n => { v.ang_axis = n; }), choice({ label: 'Arm axis', options: [...'XYZABC'].map(c => [c, c]) }, () => v.rad_axis, n => { v.rad_axis = n; })),
          num('One turn is', 'ang_turn', 0.01, 1e6, 0.001, 'units'), num('Centre to rim is', 'rad_rim', 0.01, 1e6, 0.001, 'units'),
          num('Arm shift per turn', 'couple', -1e6, 1e6, 0.001, 'units', { hint: 'On many tables turning also moves the arm. This many arm units are added for every full turn to make up for it. 0 when the axes do not affect each other.' }), num('Fastest turn', 'spin', 0.05, 200, 0.1, '/min')]),
      section('Drawing',
        v.toolmade && [toggle({ label: 'Use the cleaning files on the card' }, () => v.card, n => { v.card = n; draw(); }),        // only a table like the first one can
          h('p.note', held ? 'Setup, Clean_ and Level_ on the card. Their speed and spacing are fixed. Turn this off to set your own.' : v.card ? 'The files on the card are for the old settings, so each job will carry its own passes.' : 'Each job carries its own cleaning passes.')],
        off(num('Speed', 'feed', 50, 30000, 10, 'mm/min'), held), num('Longest job', 'hours', 0.25, 48, 0.25, 'h', { hint: 'Longer jobs get a warning' }),
        off(choice({ label: 'Cleaning lines', options: [['auto', 'Spaced for this ball'], ['own', 'Spacing of my own']] }, () => (v.spacing ? 'own' : 'auto'), n => { v.spacing = n === 'own' ? Math.max(3, Math.round(18 * unitOf(v.ball, v.sand))) : null; draw(); }), held),
        v.spacing ? num('Spacing', 'spacing', 3, 100, 0.5) : null),
      v.format === 'thr' ? section('Controller', h('p.note', 'Jobs for this table are .thr files to download. Put them on the table with its own app.')) : section('Controller',
        pick('Kind', 'control', [['fluidnc', 'FluidNC, on the network'], ['none', 'None: I move the files myself']]),
        v.control === 'fluidnc' && [words({ label: 'Address', placeholder: t.inherited ? t.address : '192.168.1.50' }, () => v.host, s => { v.host = s; }), t.inherited && h('p.note', `Leave it empty to use ${t.address}, the address set in the container.`), h('div.pairs', num('Web port', 'http', 1, 65535, 1, ''), num('Telnet port', 'telnet', 1, 65535, 1, ''))]),
    );
    notes();
  }
  draw();
  const send = attempt(async () => {
    const r = isNew ? await api('POST', 'tables', v) : await api('PUT', 'tables/' + t.id, v);
    body.dialog.finish(r);
  });
  const foot = h('footer', !isNew && S.config.tables.length > 1 ? h('button.danger', { onclick: attempt(async () => {
    if (!await confirm(`Remove ${t.name}?`, 'Its settings and the jobs built for it move to the trash folder in the editor\'s data. Designs stay.', 'Remove', 'danger')) return;
    await api('DELETE', 'tables/' + t.id); body.dialog.finish({ id: S.config.tables.find(q => q.id !== t.id).id });
  }) }, 'Remove table') : null, h('span.gap'), h('button', { onclick: () => body.dialog.close() }, 'Cancel'), h('button.primary', { onclick: send }, isNew ? 'Add table' : 'Save'));
  return dialog(isNew ? 'Add a table' : 'Table settings', body, foot);
}

/** Ask what kind, then for its settings. Resolves to the new table. */
export async function addTable() {
  const kind = await dialog('Add a table', h('p', 'What moves the ball?'), [{ label: 'X and Y rails or belts', value: 'rect', kind: 'primary' }, { label: 'A turning arm', value: 'polar', kind: 'primary' }]);
  if (!kind) return null;
  const { id, name, host, card, toolmade, address, inherited, area, pitch, spacing, ...rest } = TABLE; void [id, name, host, card, toolmade, address, inherited, area, pitch, spacing];
  const t = await editTable({ ...rest, corner: 0, card: false, spacing: null, host: '', http: 80, telnet: 23, format: 'xy', control: 'fluidnc', ...START[kind] });
  if (t) toast(`${t.name} was added.`, 'good');
  return t;
}
