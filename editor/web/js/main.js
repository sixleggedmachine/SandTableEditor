// Start-up, the top bar, the tool rail, playback, keys and files.
import { AREA, FIRST, TABLE, fromMachine, wallGap } from './geom.js';
import { S, addObject, canRedo, canUndo, copy, dirty, duplicate, emit, make, on, openDoc, patch, paste, redo, refit, removeSelected, reorder, sameArea, select, selected, areaOf, undo } from './state.js';
import { dropDraft, endDraft, fit, paint, prefs, removeVertex, setTool, space, zoom } from './view.js';
import { addLines, drawGithub, leave, loadPrep, openDesigns, openFor, saveNow, schedule, shapeGallery, show } from './panels.js';
import { TEMPLATES } from './templates.js';
import { onCircle, placeLines, readGcode, readPicture, readSvg, readThr } from './importers.js';
import { attempt, dialog, h, icon, metres, minutes, toast } from './util.js';

const $ = id => document.getElementById(id);

// ------------------------------------------------------------------ files
const readFile = attempt(async file => {
  const ext = file.name.split('.').pop().toLowerCase(), name = file.name.replace(/\.[^.]*$/, '').slice(0, 60);
  if (S.tool !== 'select') setTool('select');
  if (file.size > 30e6) throw new Error(file.name + ' is larger than 30 MB.');
  if (/^image\/(?!svg)/.test(file.type) || ['png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp'].includes(ext)) {
    let p; try { p = await readPicture(file); } catch { throw new Error(file.name + ' is not a picture this browser can read.'); }
    return void addObject(make('picture', { name, params: p, style: { fill: 'hatch' } }));
  }
  if (ext === 'json') { const d = JSON.parse(await file.text()), doc = d.doc || d; if (!Array.isArray(doc.objects)) throw new Error(file.name + ' is not a sand table design.'); return openFor({ doc, name: d.name || name, clean: false }); }
  const reader = { svg: readSvg, gcode: readGcode, nc: readGcode, g: readGcode, thr: readThr }[ext];
  if (!reader) throw new Error('This editor reads SVG, G-code, .thr, pictures and its own .json designs, not .' + ext + '.');
  const { lines, note } = reader(await file.text());
  // A G-code file that fits the table was made for it: keep its place, turned the way the viewer stands.
  // A .thr file is made for a round table: there it goes from rim to rim.
  let mine = null;
  if (reader === readGcode && TABLE.format === 'xy') { const own = lines.map(l => ({ ...l, pts: l.pts.map(fromMachine) })); if (own.every(l => l.pts.every(p => wallGap(p) > -1))) mine = own; }
  if (reader === readThr && AREA.shape !== 'rect') mine = onCircle(lines);
  if (mine) addLines(mine, name); else { const { type, ...rest } = placeLines(lines, { name }); addObject(make(type, rest)); }
  if (note) toast(note);
});
function askFile() { const i = h('input', { type: 'file', multiple: true, accept: '.svg,.gcode,.nc,.g,.thr,.json,image/*', onchange: async () => { for (const f of i.files) await readFile(f); } }); i.click(); }
addEventListener('dragover', e => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); document.body.classList.add('dropping'); } });
addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('dropping'); });
addEventListener('drop', async e => { document.body.classList.remove('dropping'); if (!e.dataTransfer.files.length) return; e.preventDefault(); for (const f of [...e.dataTransfer.files]) await readFile(f); });
function download() { const a = h('a', { href: URL.createObjectURL(new Blob([JSON.stringify({ name: S.name, doc: S.doc })], { type: 'application/json' })), download: S.name.replace(/[^\w -]+/g, '') + '.json' }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }

// ------------------------------------------------------------------ rail
const TOOLS = [['select', 'Select and move', 'V'], ['points', 'Edit points', 'A'], null, ['pencil', 'Draw freehand', 'P'], ['pen', 'Draw point by point', 'L'], ['rect', 'Rectangle', 'R'], ['ellipse', 'Ellipse', 'E'], ['text', 'Text', 'T']];
const rail = $('rail'), toolBtn = {};
for (const t of TOOLS) rail.append(t ? (toolBtn[t[0]] = h('button', { title: `${t[1]} (${t[2]})`, 'aria-label': t[1], onclick: () => setTool(t[0]) }, icon(t[0]))) : h('hr'));
const flyout = $('flyout'), more = h('button', { title: 'Shapes and patterns (S)', 'aria-label': 'Shapes and patterns', 'aria-expanded': 'false', onclick: () => fly() }, icon('shapes'));
rail.append(more, h('hr'), h('button', { title: 'Add a file: SVG, G-code, .thr or a picture (I)', 'aria-label': 'Add a file', onclick: askFile }, icon('file')));
flyout.append(shapeGallery(type => { fly(false); const area = selected().length === 0 && ['rake', 'hilbert'].includes(type); addObject(make(type)); if (area) reorder(selected()[0].id, 'first'); show('design'); }));
function fly(v = flyout.hidden) { flyout.hidden = !v; more.setAttribute('aria-expanded', v); if (v) flyout.querySelector('button').focus({ preventScroll: true }); }
document.addEventListener('pointerdown', e => { if (!flyout.hidden && !flyout.contains(e.target) && !more.contains(e.target)) fly(false); });
on('tool', () => { for (const [k, b] of Object.entries(toolBtn)) b.setAttribute('aria-pressed', S.tool === k); $('hint').textContent = { pen: 'Click to add points. Click the first point to close the shape, or press Enter to finish.', points: 'Drag a point. Double-click the line to add one, Delete removes the chosen one.', pencil: 'Draw on the sand. End near the start to close the shape.', rect: 'Drag out a rectangle. Shift keeps it square.', ellipse: 'Drag out an ellipse. Shift keeps it round.', text: 'Click where the text should go.' }[S.tool] || ''; });

// ------------------------------------------------------------------ top bar
$('designs').append(icon('menu'), 'Designs'); $('designs').onclick = () => openDesigns(TEMPLATES);
$('undo').append(icon('undo')); $('undo').onclick = undo; $('redo').append(icon('redo')); $('redo').onclick = redo;
$('save').onclick = () => saveNow(); $('fit').append(icon('fit')); $('fit').onclick = fit; $('in').append(icon('plus')); $('in').onclick = () => zoom(1.25); $('out').textContent = '−'; $('out').onclick = () => zoom(0.8);
$('name').oninput = e => { S.name = e.target.value || 'Untitled'; S.saved = null; bar(); emit('named'); keep(); }; $('name').onkeydown = e => { if (e.key === 'Enter') e.target.blur(); };
$('chip').onclick = () => show('table');
$('more').append(icon('eye')); $('more').onclick = () => dialog('View and keys', viewOptions());
for (const m of ['lines', 'sand']) $('mode-' + m).onclick = () => setMode(m);
function setMode(m) { S.mode = m; for (const k of ['lines', 'sand']) $('mode-' + k).setAttribute('aria-pressed', k === m); emit('mode'); }
function bar() { $('undo').disabled = !canUndo(); $('redo').disabled = !canRedo(); const d = dirty() && S.doc.objects.length; $('save').classList.toggle('primary', !!d); $('saved').textContent = d ? 'Not saved' : S.id ? 'Saved' : ''; document.title = (d ? '• ' : '') + S.name + ' · Sand table editor'; if (document.activeElement !== $('name')) $('name').value = S.name; }
on('doc open saved', bar);
function viewOptions() {
  const t = (k, label) => { const b = h('input', { type: 'checkbox', checked: prefs[k], onchange: () => { prefs[k] = b.checked; try { localStorage.sandPrefs = JSON.stringify(prefs); } catch { /* private window */ } emit('mode'); } }); return h('label.field.check', b, h('span', label)); };
  return h('div', t('grid', 'Show the 100 mm grid'), t('stripes', 'Show the stripes the cleaning leaves'), t('snap', 'Snap to the table and to other objects'), h('p.note', 'Hold Alt while dragging to switch snapping off for a moment.'),
    h('h3', 'Keys'), h('dl.keys', [['Space + drag', 'Move the view'], ['Wheel, pinch', 'Zoom'], ['0', 'Show the whole table'], ['Tab', 'Switch between lines and sand'], ['Ctrl Z, Ctrl Y', 'Undo, redo'], ['Ctrl C, V, D', 'Copy, paste, duplicate'], ['Arrows', 'Move 1 mm, with Shift 10 mm'], ['[ and ]', 'Draw earlier or later'], ['Shift while resizing', 'Stretch freely'], ['Alt while resizing', 'Resize from the middle'], ['Ctrl S', 'Save']].map(([k, v]) => [h('dt', k), h('dd', v)])),
    h('div.row', h('button', { onclick: download }, 'Download this design'), h('span.gap'), S.config?.password && h('button', { onclick: attempt(async () => { keepNow(); await (await import('./login.js')).signOut(); }) }, 'Sign out')), h('p.note', 'Version ' + (S.config?.version || '')));
}

// ------------------------------------------------------------------ playback
const seek = $('seek'), playBtn = $('play');
function bottom() { const m = S.comp.mm / TABLE.feed; seek.value = S.play; seek.disabled = playBtn.disabled = !S.comp.pts.length; playBtn.replaceChildren(icon(S.playing ? 'pause' : 'play')); playBtn.setAttribute('aria-label', S.playing ? 'Pause' : 'Play the drawing'); $('time').textContent = !S.comp.pts.length ? '' : S.play < 1 ? `${minutes(m * S.play)} of ${minutes(m)}` : `${minutes(m)}, ${metres(S.comp.mm)}`; }
seek.oninput = () => { S.playing = false; S.play = Math.min(1, +seek.value); emit('play'); };
let lastT = 0;
function step(t) { if (!S.playing) return; const dt = Math.min(100, t - lastT || 16); lastT = t; S.play = Math.min(1, S.play + dt / 1000 / Math.min(60, Math.max(8, S.comp.mm / 5000))); if (S.play >= 1) S.playing = false; emit('play'); requestAnimationFrame(step); }
playBtn.onclick = () => { S.playing = !S.playing; if (S.playing) { if (S.play >= 1) S.play = 0; lastT = performance.now(); requestAnimationFrame(step); } emit('play'); };
on('play comp mode', bottom);
on('cursor', p => { $('at').textContent = p ? `${Math.round(p[0])}, ${Math.round(p[1])} mm` : ''; });

// ------------------------------------------------------------------ keys
addEventListener('keydown', e => {
  const typing = e.target.matches?.('input:not([type=range]):not([type=checkbox]), textarea, select'), mod = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
  if (mod && k === 's') { e.preventDefault(); e.target.blur?.(); return saveNow(); }
  if (typing || document.querySelector('dialog[open]')) return;
  const go = f => { e.preventDefault(); f(); };
  if (mod) { if (k === 'z') go(e.shiftKey ? redo : undo); else if (k === 'y') go(redo); else if (k === 'c') copy(); else if (k === 'x') go(() => { copy(); removeSelected(); }); else if (k === 'v') go(() => paste()); else if (k === 'd') go(duplicate); else if (k === 'a') go(() => select(S.doc.objects.filter(o => !o.locked && o.visible !== false).map(o => o.id))); return; }
  if (e.key === ' ') { if (e.target.matches?.('button, a')) return; return go(() => space(true)); }
  if (e.key === 'Escape') return void (!flyout.hidden ? fly(false) : dropDraft() || (S.tool !== 'select' ? setTool('select') : select([])));
  if (e.key === 'Enter' && !e.target.matches?.('button, a')) return void endDraft();
  if (e.key === 'Delete' || e.key === 'Backspace') return go(() => removeVertex() || removeSelected());
  if (e.key === 'Tab' && document.activeElement === document.body) return go(() => setMode(S.mode === 'sand' ? 'lines' : 'sand'));
  const d = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, 1], arrowdown: [0, -1] }[k];
  if (d) { if (e.target.matches?.('input, [role=tab]')) return; const ids = selected().filter(o => !o.locked).map(o => o.id), m = e.shiftKey ? 10 : 1; if (ids.length) go(() => patch(ids, o => ({ x: o.x + d[0] * m, y: o.y + d[1] * m }), 'nudge')); return; }
  if (k === '0') return fit(); if (k === '+' || k === '=') return zoom(1.25); if (k === '-') return zoom(0.8);
  if (k === ']' || k === '[') { const o = selected(); if (o.length === 1) reorder(o[0].id, k === ']' ? 1 : -1); return; }
  if (k === 's') return fly(); if (k === 'i') return askFile();
  const t = TOOLS.find(q => q && q[2].toLowerCase() === k); if (t) setTool(t[0]);
});
addEventListener('keyup', e => { if (e.key === ' ') space(false); });

// ------------------------------------------------------------------ tabs, draft, start
const tabs = [...document.querySelectorAll('[role=tab]')];
tabs.forEach((b, i) => { b.onclick = () => show(b.dataset.tab); b.onkeydown = e => { const n = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (n) { const q = tabs[(i + n + tabs.length) % tabs.length]; q.focus(); show(q.dataset.tab); } }; });

// Every table has its own drawing in progress, kept in this browser.
const DRAFT = TABLE.id === FIRST.id ? 'sandDraft' : 'sandDraft.' + TABLE.id;
let keepTimer = 0;
function keepNow() { if (!keepTimer) return; clearTimeout(keepTimer); keepTimer = 0; try { localStorage[DRAFT] = JSON.stringify({ doc: S.doc, name: S.name, id: S.id, rev: S.rev, clean: !dirty() }); } catch { /* full or blocked: saving still works */ } }
function keep() { clearTimeout(keepTimer); keepTimer = setTimeout(keepNow, 700); }
on('doc saved open', keep); on('leaving', keepNow); addEventListener('pagehide', keepNow);

function start() {
  try { Object.assign(prefs, JSON.parse(localStorage.sandPrefs || '{}')); } catch { /* use the defaults */ }
  let d = null; try { d = JSON.parse(localStorage[DRAFT] || 'null'); } catch { /* start fresh */ }
  if (d?.doc?.objects?.length) {
    if (sameArea(areaOf(d.doc), AREA)) openDoc(d);
    else { openDoc({ ...d, doc: refit(d.doc), clean: false }); toast('The table has another size now, so the drawing was fitted to it.'); }
  } else openDoc({ doc: TEMPLATES[0].make(), name: 'Untitled' });
  emit('tool'); setMode('lines'); show('design'); bar(); fit(); paint();
}
start();
loadPrep(); drawGithub(); schedule(0);
// A design that was opened from another table, where the person chose to come here for it.
attempt(async () => { let d = null; try { d = JSON.parse(sessionStorage.sandOpen || 'null'); delete sessionStorage.sandOpen; } catch { /* nothing waits */ } if (d && await leave()) openDoc(d); })();
