// The right-hand side: what is in the drawing, the job, the table, and GitHub.
import { AREA, CX, CY, FIRST, H, TABLE, UNIT, W, bbox, fitScale, nice } from './geom.js';
import { GROUPS, TYPES } from './types.js';
import { boxOf, tidy } from './compose.js';
import { check } from './check.js';
import { S, addObject, align, areaOf, byId, dirty, duplicate, emit, make, on, openDoc, patch, patchIn, recompose, refit, removeSelected, reorder, sameArea, select, selected, setDoc, settle, toPoints } from './state.js';
import { choice, newId, number, section, small, toggle } from './form.js';
import { addTable, describe, editTable, sizeOf, useOther } from './tables.js';
import { lookAt, setBackground, setTool, thumbnail } from './view.js';
import { api, attempt, confirm, dialog, h, icon, metres, minutes, toast, when } from './util.js';

const $ = id => document.getElementById(id);

// ------------------------------------------------------------------ layers and settings
let synced = [];
function layers() {
  const list = h('ul.layers', { 'aria-label': 'Objects, last drawn on top' });
  [...S.doc.objects].reverse().forEach(o => {
    const name = h('button.name', { onclick: e => select(o.id, e.shiftKey || e.ctrlKey || e.metaKey), ondblclick: () => rename(o) }, o.name);
    const row = h('li' + (S.sel.has(o.id) ? '.on' : '') + (o.visible === false ? '.off' : ''), { draggable: true,
      ondragstart: e => { e.dataTransfer.setData('text/x-layer', o.id); e.dataTransfer.effectAllowed = 'move'; }, ondragover: e => { e.preventDefault(); row.classList.toggle('above', e.offsetY < row.offsetHeight / 2); row.classList.toggle('below', e.offsetY >= row.offsetHeight / 2); },
      ondragleave: () => row.classList.remove('above', 'below'),
      ondrop: e => { e.preventDefault(); const id = e.dataTransfer.getData('text/x-layer'); if (!id || id === o.id) return drawDesign(); const rest = S.doc.objects.filter(q => q.id !== id), i = rest.findIndex(q => q.id === o.id); reorder(id, { index: row.classList.contains('above') ? i + 1 : i }); } },
    name, small(o.visible === false ? 'eyeoff' : 'eye', o.visible === false ? 'Show' : 'Hide', () => patch(o.id, { visible: o.visible === false })), small(o.locked ? 'lock' : 'unlock', o.locked ? 'Unlock' : 'Lock in place', () => patch(o.id, { locked: !o.locked }), o.locked));
    list.append(row);
  });
  return list;
}
async function rename(o) {
  const box = h('input', { type: 'text', value: o.name, maxLength: 60, onkeydown: e => { if (e.key === 'Enter') box.dialog?.finish(true); } });
  setTimeout(() => box.select?.(), 30);
  if (await dialog('Rename', box, [{ label: 'Rename', value: true, kind: 'primary' }]) && box.value.trim()) patch(o.id, { name: box.value.trim() });
}

function settings(o) {
  const out = [], add = (...e) => { out.push(...e); return e; }, cur = () => byId(o.id) || o, t = TYPES[o.type], own = 'w' in o.params && 'h' in o.params;
  const field = s => {
    const get = () => cur().params[s.k], set = v => patchIn(o.id, 'params', { [s.k]: v }, o.id + s.k);
    if (s.kind === 'num') return number({ ...s, unit: s.unit || '' }, get, set);
    if (s.kind === 'pick') return choice(s, get, set);
    if (s.kind === 'yes') return toggle(s, get, set);
    const id = newId(), box = h('textarea', { id, rows: 2, value: get(), oninput: () => set(box.value), 'data-text': 'yes' }), row = h('div.field.tall', h('label', { htmlFor: id }, s.label), box);
    row.sync = () => { if (document.activeElement !== box) box.value = get(); }; return row;
  };
  const hide = k => o.type === 'picture' && (o.params.mode === 'waves' ? ['level', 'detail'].includes(k) : ['gap', 'amp', 'len'].includes(k));
  const fields = t.set.filter(s => !hide(s.k)).map(field);
  if (o.type === 'path' && o.params.points.length < 3) fields.shift();
  if (o.type === 'path') fields.push(h('p.note', `${o.params.points.length} points. `, h('button.link', { onclick: () => setTool('points') }, 'Edit points')));
  else if (toPoints(o) && !['text', 'picture'].includes(o.type)) fields.push(h('p.note', h('button.link', { onclick: () => setTool('points') }, 'Turn into points'), ' to reshape it by hand.'));
  if (fields.length) add(section(t.label, fields));

  const pos = (k, label) => number({ label, min: -12000, max: 12000, slider: false }, () => cur()[k], v => patch(o.id, { [k]: v }, o.id + k));
  const size = (axis, side, label) => number({ label, min: 1, max: 12000, slider: false }, () => boxAt0(cur())?.[side] || 0, v => patch(o.id, q => { const b = boxAt0(q); return b?.[side] ? { [axis]: q[axis] * v / b[side] } : {}; }, o.id + axis));
  add(section('Place', h('div.pairs', pos('x', 'Across'), pos('y', 'Up'), !own && size('sx', 'w', 'Width'), !own && size('sy', 'h', 'Height')),
    number({ label: 'Turn', min: -180, max: 180, unit: '°' }, () => cur().rot, v => patch(o.id, { rot: v }, o.id + 'rot')),
    h('div.row', alignButtons(), h('span.gap'), small('fliph', 'Flip left to right', () => patch(o.id, q => ({ sx: -q.sx }))), small('flipv', 'Flip top to bottom', () => patch(o.id, q => ({ sy: -q.sy }))))));

  const st = o.style, style = (k, v) => patchIn(o.id, 'style', { [k]: v }, o.id + 'st' + k), sget = k => () => cur().style[k];
  const canFill = t.area || st.bold > 0 || (o.type === 'path' && o.params.closed), rows = [];
  if (o.type !== 'picture' || o.params.mode === 'shape') rows.push(number({ label: 'Bold line', min: 0, max: WIDE, unit: 'mm', hint: 'Turns every line into a band this wide. Fill it so it stands out from the striped background.' }, sget('bold'), v => (v > 0) !== (cur().style.bold > 0) ? patchIn(o.id, 'style', { bold: v, fill: v > 0 && cur().style.fill === 'none' ? 'hatch' : cur().style.fill }, o.id + 'stbold') : style('bold', v)));
  if (canFill) {
    rows.push(choice({ label: 'Fill', options: [['none', 'Outline only'], ['hatch', 'Hatch'], ['cross', 'Cross-hatch'], ['contour', 'Follow the outline']] }, sget('fill'), v => style('fill', v)));
    if (st.fill !== 'none') rows.push(number({ label: 'Line spacing', min: nice(5 * UNIT), max: nice(40 * UNIT), step: 0.5, unit: 'mm', hint: `About ${nice(8 * UNIT)} mm reads as solid. ${nice(14 * UNIT)} mm and more leaves stripes.` }, sget('pitch'), v => style('pitch', v)));
    if (st.fill === 'hatch' || st.fill === 'cross') rows.push(number({ label: 'Hatch angle', min: 0, max: 179, unit: '°' }, sget('angle'), v => style('angle', v)), toggle({ label: 'Draw the outline' }, sget('edge'), v => style('edge', v)));
    rows.push(toggle({ label: 'Earlier lines go around it', hint: 'Lines drawn before this one follow its outline instead of running through it.' }, sget('mask'), v => style('mask', v)));
    if (st.mask) rows.push(number({ label: 'Distance', min: 0, max: WIDE, unit: 'mm' }, sget('margin'), v => style('margin', v)));
  }
  if (rows.length) add(section('In the sand', rows));

  const r = o.repeat, rep = k => v => patchIn(o.id, 'repeat', { [k]: v }, o.id + 'rp' + k), rget = k => () => cur().repeat[k], more = [];
  more.push(choice({ label: 'Repeat', options: [['none', 'Once'], ['ring', 'In a circle'], ['grid', 'In rows'], ['mirror', 'Mirrored pair']] }, rget('mode'), rep('mode')));
  if (r.mode === 'ring') more.push(number({ label: 'Copies', min: 2, max: 48 }, rget('count'), rep('count')), number({ label: 'Radius', min: 0, max: Math.round(Math.max(W, H) * 0.483), unit: 'mm' }, rget('radius'), rep('radius')), toggle({ label: 'Turn each copy' }, rget('turn'), rep('turn')));
  if (r.mode === 'grid') more.push(number({ label: 'Across', min: 1, max: 20 }, rget('cols'), rep('cols')), number({ label: 'Down', min: 1, max: 20 }, rget('rows'), rep('rows')), number({ label: 'Step across', min: 5, max: Math.round(W * 0.952), unit: 'mm' }, rget('dx'), rep('dx')), number({ label: 'Step down', min: 5, max: Math.round(H * 0.9655), unit: 'mm' }, rget('dy'), rep('dy')));
  if (r.mode === 'mirror') more.push(number({ label: 'Distance', min: 0, max: Math.round(W / 2), unit: 'mm' }, rget('radius'), rep('radius')));
  more.push(choice({ label: 'Ball arrives', hint: 'The ball never lifts. This decides how it gets here from the object before.', options: [['auto', 'Out of sight, over drawn lines'], ['wall', 'Along the wall'], ['straight', 'Straight across']] }, () => cur().join, v => patch(o.id, { join: v })));
  add(section('Repeat and arrival', more));
  synced = out.flatMap(e => [...e.querySelectorAll('.field')]).filter(e => e.sync);
  return out;
}
const boxAt0 = o => boxOf({ ...o, rot: 0 }), WIDE = Math.max(20, Math.round(80 * UNIT));
const alignButtons = () => [['left', 'Left'], ['center', 'Centre across'], ['right', 'Right'], ['top', 'Top'], ['middle', 'Centre up and down'], ['bottom', 'Bottom']].map(([k, label]) => h('button.ghost.small.align.' + k, { title: label, 'aria-label': 'Align: ' + label, onclick: () => align(k) }, h('i'), h('b')));

export function drawDesign() {
  const box = $('tab-design'), top = box.scrollTop, sel = selected(), kids = [];
  const tools = h('div.row', h('span.count', S.doc.objects.length > 1 ? 'Last drawn on top' : ''), h('span.gap'),
    sel.length ? [small('up', 'Draw later', () => sel.length === 1 && reorder(sel[0].id, 1)), small('down', 'Draw earlier', () => sel.length === 1 && reorder(sel[0].id, -1)), small('copy', 'Duplicate', duplicate), small('trash', 'Delete', removeSelected)] : null);
  kids.push(section('Objects', tools, S.doc.objects.length ? layers() : h('p.empty', 'Nothing drawn yet. Pick a shape on the left, draw with the pencil, or start from a template under Designs.')));
  if (sel.length === 1) kids.push(...settings(sel[0]));
  else if (sel.length > 1) kids.push(section(`${sel.length} selected`, h('div.row', alignButtons()), h('p.note', 'Aligns to each other. One object on its own aligns to the table.')));
  box.replaceChildren(...kids); box.scrollTop = top;
}
let shape = '';
function refreshDesign() {                          // rebuild only when the set of fields could be different
  const sel = selected(), key = JSON.stringify([S.doc.objects.map(o => [o.id, o.name, o.visible, o.locked]), sel.map(o => [o.id, o.type, o.style.fill, o.style.mask, o.style.bold > 0, o.repeat.mode, o.params.closed, o.params.mode, o.params.points?.length])]);
  if (key === shape) return synced.forEach(e => e.sync());
  shape = key; drawDesign();
}
on('sel', () => { shape = ''; refreshDesign(); });
on('doc', refreshDesign);
on('edittext', () => { show('design'); const t = $('tab-design').querySelector('[data-text]'); t?.focus(); t?.select(); });

// ------------------------------------------------------------------ job
let prepKey = '', prepLoad = null;
/** The cleaning passes for this design and day. Resolves to true once `S.prep` holds them. */
export const loadPrep = () => {
  const key = S.doc.prep + '|' + (S.doc.date || today());
  if (key !== prepKey) { prepKey = key; prepLoad = fetchPrep(key); }
  return prepLoad;
};
const fetchPrep = attempt(async key => {
  const [prep, date] = key.split('|');
  let p;
  try { p = await api('GET', `prep?table=${TABLE.id}&prep=${prep}&date=${date}`); } catch (e) { if (key === prepKey) prepKey = ''; throw e; }
  if (key !== prepKey) return false;                // the choice changed while this was on its way
  S.prep = p; setBackground(); if (S.doc.ride) recompose();
  drawJob(); return true;
});
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
export const jobName = () => { const s = S.name.normalize('NFKD').replace(/[^A-Za-z0-9]+/g, ' ').trim().split(' ').map(w => w[0]?.toUpperCase() + w.slice(1)).join('').slice(0, 28); return /^[A-Za-z][A-Za-z0-9_]{1,}$/.test(s) ? s : ('Sand' + s).slice(0, 28); };
let typedName = null;
on('open', () => { typedName = null; });

export function drawJob() {
  const box = $('tab-job'), p = S.prep, c = S.comp, issues = check(S.doc, c, p), warn = issues.filter(i => i.level === 'warn').length;
  $('job-count').textContent = warn || ''; $('job-count').hidden = !warn;
  if (box.hidden) return;
  const active = document.activeElement, back = box.contains(active) && active.type === 'checkbox';
  if (box.contains(active) && active.tagName === 'INPUT' && !back) return;
  const draw = c.mm / TABLE.feed, total = draw + (p?.minutes || 0);
  const date = h('input', { id: 'job-date', type: 'date', value: S.doc.date || today(), onchange: () => { setDoc({ date: date.value && date.value !== today() ? date.value : null }); date.blur(); loadPrep(); } });
  const name = h('input', { id: 'job-name', type: 'text', value: typedName ?? jobName(), maxLength: 28, spellcheck: false, oninput: () => { typedName = name.value; } });
  const prep = choice({ label: 'Cleaning', options: [['rotation', 'Full clean and level'], ['hilbert', TABLE.quick], ['none', 'None']] }, () => S.doc.prep, v => { setDoc({ prep: v }); loadPrep(); });
  const ride = toggle({ label: 'Travel along the cleaning lines', hint: 'Between objects the ball follows the lines the last cleaning pass leaves, so no joining lines show. The drawing can take a little longer.' }, () => S.doc.ride && S.doc.prep !== 'none', v => setDoc({ ride: v }));
  ride.firstChild.disabled = S.doc.prep === 'none';
  const park = choice({ label: 'At the end', options: [['wall', 'Park at the wall'], ['stay', 'Stay where the line ends']] }, () => S.doc.park, v => setDoc({ park: v }));
  box.replaceChildren(
    section('Before you build', issues.length ? h('ul.issues', issues.map(i => h('li.' + i.level, h('span', i.text), h('span.acts', i.at && h('button.link', { onclick: () => lookAt(i.at) }, 'Show'), i.id && byId(i.id) && h('button.link', { onclick: () => { select(i.id); show('design'); } }, 'Select'), i.fix && h('button.link', { onclick: () => patchIn(i.id, 'style', i.fix[1]) }, i.fix[0]), i.set && h('button.link', { onclick: () => setDoc(i.set[1]) }, i.set[0]))))) : h('p.good', c.pts.length ? 'No problems found.' : 'Draw something first.')),
    section('Job', h('div.field', h('label', { htmlFor: 'job-name' }, TABLE.set ? 'Name on the card' : 'File name'), name), h('div.field', h('label', { htmlFor: 'job-date' }, 'Runs on'), date), prep, ride, park,
      p?.passes.length ? h('ol.passes', p.passes.map(q => h('li', h('span', q.words[0].toUpperCase() + q.words.slice(1)), h('span.num', minutes(q.minutes)))), h('li.pic', h('span', 'Your picture'), h('span.num', minutes(draw)))) : null,
      p?.step !== null && p ? h('p.note', `Step ${p.step + 1} of ${p.steps} in the levelling rotation, with lines ${p.pitch} mm apart. The date picks the step.`) : null),
    h('div.total', h('div', h('strong', minutes(total)), ' in all'), h('div', metres(c.mm), ' of drawing')),
    h('button.primary.wide', { disabled: !c.pts.length, onclick: () => build(name.value.trim()) }, 'Build job'),
  );
  if (back) ride.firstChild.focus();
}
const build = attempt(async name => {
  if (S.doc.ride) { if (!await loadPrep()) return; recompose(); }      // the lines it follows are those of the pass this job runs
  const body = { name, table: TABLE.id, title: S.name, project: S.id, prep: S.doc.prep, date: S.doc.date || today(), points: tidy(S.comp.pts), thumb: thumbnail(200) };
  let job;
  try { job = await api('POST', 'jobs', body); } catch (e) {
    if (e.status === 409) await loadJobs();         // to say what would be replaced
    if (e.status !== 409 || !await confirm('Replace the job?', jobs.some(j => j.name === name && j.table !== TABLE.id) ? `A job called ${name} is already here, for another table. Building replaces it.` : `A job called ${name} is already here. Building again replaces it${TABLE.set ? ', and it will have to be sent to the table again' : ''}.`, 'Replace')) { if (e.status !== 409) throw e; return; }
    job = await api('POST', 'jobs', { ...body, overwrite: true });
  }
  toast(`${job.name} is built and passed the checks. It takes ${minutes(job.minutes)}.`, 'good');
  await loadJobs(); show('table');
});
let jobTimer; on('comp', () => { clearTimeout(jobTimer); jobTimer = setTimeout(drawJob, 120); });
on('doc open', () => loadPrep());

// ------------------------------------------------------------------ table
let jobs = [], card = null, seenTask;
const AT = '?table=' + TABLE.id;
export const loadJobs = attempt(async () => { jobs = await api('GET', 'jobs'); drawTable(); });
const states = { Idle: 'Ready', Run: 'Drawing', Hold: 'Paused', Alarm: 'Alarm', Home: 'Homing', Check: 'Dry run', Offline: 'Not answering', Jog: 'Moving', Unknown: 'No answer yet', ConfigAlarm: 'Safe mode', Stopping: 'Stopping' };

export async function pollTable() {
  if (!TABLE.set) return chip();
  if (document.hidden) return;
  try {
    const r = await api('GET', (S.task?.running ? 'table/task' : 'table/status') + AT);
    if (r.status) { S.status = r.status; S.task = r.task; } else {
      S.task = r;
      if (!r.running) S.status = (await api('GET', 'table/status' + AT)).status;   // just ended: show what the table does now, not what it did before
    }
    if (seenTask === undefined) seenTask = S.task?.running ? null : S.task?.id;   // finished before this page opened: not news
    if (S.task?.id && !S.task.running && seenTask !== S.task.id) { seenTask = S.task.id; if (S.task.name) { toast(S.task.log.at(-1) || 'Done', S.task.ok ? 'good' : 'bad'); await loadJobs(); } card = null; }
  } catch (e) { S.status = { state: 'Offline', message: e.message }; }
  chip(); drawTable();
}
function chip() {
  const el = $('chip'), t = S.status, st = !TABLE.set ? 'none' : t?.state || 'Unknown';
  el.className = 'chip ' + st.toLowerCase();
  const says = (S.config.tables.length > 1 ? TABLE.name : 'Table') + ': ' + (!TABLE.set ? (TABLE.control === 'none' ? 'files only' : 'no address') : S.task?.running ? 'working' : (states[st] || st)) + (st === 'Run' && t.percent !== undefined ? ` ${Math.round(t.percent)} %` : '');
  el.replaceChildren(h('i'), h('span', says)); el.title = says;
}
const act = attempt(async (kind, name) => { S.task = await api('POST', 'table/' + kind, { name, table: TABLE.id }); seenTask = null; drawTable(); chip(); schedule(1000); });
let timer;
export function schedule(ms) { clearTimeout(timer); timer = setTimeout(async () => { await pollTable(); schedule(S.task?.running ? 1500 : S.status?.state === 'Run' ? 30000 : 15000); }, ms); }

export function drawTable() {
  const box = $('tab-table');
  if (box.hidden) return;
  const set = TABLE.set, all = S.config.tables, t = S.status || { state: 'Unknown' }, task = S.task, busy = !!task?.running, idle = t.state === 'Idle' && !busy, kids = [], top = box.scrollTop;
  kids.push(section('Table',
    all.length > 1 ? h('select', { 'aria-label': 'Table to draw for', onchange: e => useOther(e.target.value) }, all.map(q => h('option', { value: q.id, selected: q.id === TABLE.id }, q.name))) : h('strong', TABLE.name),
    h('p.note', describe(TABLE) + '.'),
    h('div.row.pick', h('button', { onclick: attempt(async () => { const r = await editTable(TABLE); if (r) useOther(r.id); }) }, 'Settings'), h('button', { onclick: attempt(async () => { const r = await addTable(); if (r) useOther(r.id); }) }, 'Add a table'))));
  if (!set) kids.push(section('Status', h('p.note', TABLE.control === 'none' ? 'Jobs for this table are files to download. Put them on the table the way you usually do.' : 'No address is set. Add the controller\'s address under Settings. You can still build and download jobs.')));
  else kids.push(section('Status', h('div.status', h('strong', busy ? 'Working' : states[t.state] || t.state), h('span', t.file && t.state === 'Run' ? `${t.file}${t.percent !== undefined ? `, ${t.percent.toFixed(0)} % of this file` : ''}` : t.message || TABLE.address)),
    task?.log?.length && !(task.kind === 'run' && task.ok && t.state !== 'Run') ? h('ol.log', { 'aria-live': 'polite' }, task.log.map(l => h('li', l))) : null,
    h('div.row', h('button', { onclick: attempt(async () => { await pollTable(); }) }, 'Check now'), h('span.gap'), h('button.danger', { onclick: attempt(async () => { if (await confirm('Stop the table?', 'The ball stops where it is and the job cannot be continued. The table keeps its position.', 'Stop now', 'danger')) { S.status = await api('POST', 'table/stop', { table: TABLE.id }); drawTable(); chip(); schedule(1500); } }) }, 'Stop'))));
  const own = jobs.filter(j => j.table === TABLE.id);
  kids.push(section('Jobs', own.length ? own.map(j => jobCard(j, set, idle)) : h('p.empty', 'No jobs yet. Build one on the Job tab.')));
  if (set) kids.push(section('On the card', card ? cardFiles(idle) : h('p.note', 'The card is only read when you ask, and never while the table is drawing. '), h('button', { disabled: !idle, onclick: attempt(async () => { card = await api('GET', 'table/card' + AT); drawTable(); }) }, card ? 'Read again' : 'List files')));
  box.replaceChildren(...kids); box.scrollTop = top;
}
/** The editor's own folder first, then the root of the card, where the shared files are. */
function cardFiles(idle) {
  const inRoot = (...kinds) => card.files.filter(f => f.dir === '/' && kinds.includes(f.kind)), mine = card.files.filter(f => f.dir === card.folder), old = inRoot('old');
  const clear = f => Object.assign(small('trash', `Delete ${f.name} from the card`, attempt(async () => { if (await confirm(`Delete ${f.name} from the card?`, 'The editor has no job of that name any more.', 'Delete', 'danger')) act('delete', f.name.replace(/\.gcode$/, '')); })), { disabled: !idle });
  const tag = { left: 'job is gone', old: 'from before' };
  const list = (title, rows, note) => [h('p.sub', title), rows.length ? h('ul.files', rows.map(f => h('li', h('span', f.name, tag[f.kind] && h('em', tag[f.kind])), f.kind === 'left' && clear(f), h('span.num', Math.max(1, Math.round(f.size / 1024)) + ' kB')))) : null, note && h('p.note', note)];
  return [
    list(`Jobs, in ${card.folder} (${mine.length} of ${card.max})`, mine, !card.made ? 'The folder is made when the first job is sent.' : mine.length >= card.max ? 'The folder is full. Delete jobs from the card before you send another.' : !mine.length && 'Nothing yet.'),
    list('Cleaning files, in the root', inRoot('shared'), !inRoot('shared').length && 'None. A job that needs them brings them along.'),
    inRoot('old', 'other').length ? list('Other files in the root', inRoot('old', 'other'), old.length && 'A job from before the editor had its folder still runs from the root. It moves into the folder when it is sent again. To send one that has not changed, delete it from the card first.') : null,
  ];
}
function jobCard(j, set, idle) {
  if (!j.fits) set = false;                         // built for another size or mechanism: only good for looking back
  const up = j.uploaded?.sha === j.sha && j.sha, dry = up && j.dryrun?.sha === j.sha, done = new Date(Date.now() + j.minutes * 60000);
  const run = attempt(async () => { if (await confirm(`Draw ${j.name} now?`, `The table starts moving straight away and wipes what is on it. It would finish at about ${done.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}.`, 'Start drawing')) act('run', j.name); });
  return h('article.job', j.thumb ? h('img', { src: j.thumb, alt: '' }) : h('span.noimg'), h('div', h('strong', j.name), h('p.note', `${j.minutes ? minutes(j.minutes) + ', ' : ''}built ${when(j.built)}`),
    !j.fits ? h('p.steps', h('span.old', 'Built before the table\'s settings changed. Build it again.')) : TABLE.set && h('p.steps', h('span.ok', 'Built'), h('span' + (up ? '.ok' : ''), up ? 'On the card' : 'Not on the card'), h('span' + (dry ? '.ok' : ''), dry ? 'Dry run passed' : 'No dry run')),
    h('div.row', set && !dry && h('button.primary', { disabled: !idle, title: 'Uploads the file, reads it back to compare, then runs it without moving the table', onclick: () => act(up ? 'dryrun' : 'send', j.name) }, up ? 'Dry run' : 'Send to table'), set && dry && h('button.primary', { disabled: !idle, onclick: run }, 'Draw now'),
      h('a.button', { href: `/api/jobs/${j.name}.${j.ext}`, download: `${j.name}.${j.ext}` }, 'Download'), h('span.gap'),
      small('trash', 'Delete', attempt(async () => {
        const v = await dialog('Delete ' + j.name, h('p', up ? 'It is also on the table\'s card.' : 'The job file is removed from this editor. The design stays.'), [{ label: 'Cancel', value: null }, up && idle && { label: 'From the card only', value: 'card' }, { label: 'From the editor', value: 'here', kind: 'danger' }].filter(Boolean));
        if (v === 'card') act('delete', j.name); if (v === 'here') { await api('DELETE', 'jobs/' + j.name); await loadJobs(); }
      })))));
}

// ------------------------------------------------------------------ GitHub
let gh = { rows: null, designs: null };
on('open', () => { gh = { rows: null, designs: null }; });
export async function drawGithub() {
  const box = $('tab-github');
  if (box.hidden) return;
  if (box.contains(document.activeElement) && document.activeElement.tagName === 'INPUT') return;
  const g = S.github;
  if (!g.connected) return box.replaceChildren(connectForm());
  if (gh.rows === null && S.id) { gh.rows = []; api('GET', 'github/history/' + S.id).then(r => { gh.rows = r; drawGithub(); }).catch(e => toast(e.message, 'bad')); }
  const msg = h('input', { type: 'text', placeholder: 'What changed (optional)', maxLength: 200, 'aria-label': 'What changed' });
  box.replaceChildren(
    section('Connected', h('p', 'Signed in as ', h('strong', g.login), '. Designs go to ', h('a', { href: g.url, target: '_blank', rel: 'noreferrer' }, g.repo), ` (${g.private ? 'private' : 'public'}), folder ${g.folder}, branch ${g.branch}.`)),
    section('Save this design', msg, h('button.primary.wide', { disabled: !S.doc.objects.length, onclick: attempt(async e => { const b = e.target; b.disabled = true; try { if (dirty() || !S.id) await saveNow(); if (dirty()) return; const r = await api('POST', 'github/push/' + S.id, { message: msg.value }); toast(r.changed ? `Saved to GitHub as version ${r.commit}.` : 'GitHub already has this version.', 'good'); gh.rows = null; msg.value = ''; } finally { b.disabled = false; msg.blur(); drawGithub(); } }) }, 'Save to GitHub'), h('p.note', 'Adds the drawing, its sand preview and any jobs built from it, as one commit.')),
    section('Versions', gh.rows?.length ? h('ul.versions', gh.rows.map(r => h('li', h('span', h('strong', r.message), h('small', new Date(r.date).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }))), h('button.link', { onclick: attempt(() => openVersion(S.id, r.sha)) }, 'Open')))) : h('p.empty', S.id ? 'No versions on GitHub yet.' : 'Save the design to see its versions.')),
    section('Designs on GitHub', gh.designs ? (gh.designs.length ? h('ul.versions', gh.designs.map(d => h('li', h('span', d.id, d.here ? null : h('small', 'not on this server')), h('button.link', { onclick: attempt(() => openVersion(d.id)) }, 'Open')))) : h('p.empty', 'The folder is empty.')) : h('button', { onclick: attempt(async () => { gh.designs = await api('GET', 'github/designs'); drawGithub(); }) }, 'List designs')),
    h('button.wide', { onclick: attempt(async () => { if (await confirm('Disconnect GitHub?', 'The token is erased from this server. Everything already saved on GitHub stays there.', 'Disconnect', 'danger')) { S.github = await api('POST', 'github/disconnect'); drawGithub(); } }) }, 'Disconnect'),
  );
}
const openVersion = async (id, ref) => {
  const d = await api('GET', `github/designs/${id}${ref ? '?ref=' + ref : ''}`), here = id === S.id;
  let rev = here ? S.rev : 0; if (!here) try { rev = (await api('GET', 'projects/' + id)).rev; } catch (e) { if (e.status !== 404) throw e; }
  if (await openFor({ doc: d.doc, name: d.name, id, rev, clean: false })) toast(ref ? 'Opened the older version. Save to keep it.' : 'Opened from GitHub. Save to keep a copy on this server.');
};
function connectForm() {
  const repo = h('input', { id: 'gh-repo', type: 'text', placeholder: 'owner/name', spellcheck: false, autocomplete: 'off' }), token = h('input', { id: 'gh-token', type: 'password', autocomplete: 'off', spellcheck: false }), folder = h('input', { id: 'gh-folder', type: 'text', value: 'designs' });
  const go = h('button.primary.wide', { onclick: attempt(async () => { go.disabled = true; try { S.github = await api('POST', 'github/connect', { repo: repo.value, token: token.value, folder: folder.value }); token.value = ''; go.focus(); toast(`Connected to ${S.github.repo} as ${S.github.login}.`, 'good'); } finally { go.disabled = false; } go.blur(); drawGithub(); }) }, 'Connect');
  return h('div', section('Connect GitHub', h('p', 'Keep every version of your designs in a repository you own.'),
    h('ol.how', h('li', 'Create a repository on GitHub, or pick one you have. Private is fine.'), h('li', h('a', { href: 'https://github.com/settings/personal-access-tokens/new', target: '_blank', rel: 'noreferrer' }, 'Create a fine-grained token'), '. Under Repository access choose only that repository, and under Permissions set Contents to Read and write.'), h('li', 'Paste both here.')),
    h('div.field.tall', h('label', { htmlFor: 'gh-repo' }, 'Repository'), repo), h('div.field.tall', h('label', { htmlFor: 'gh-token' }, 'Token'), token), h('div.field.tall', h('label', { htmlFor: 'gh-folder' }, 'Folder'), folder), go,
    h('p.note', 'The token is kept on this server only, in its data folder. It is never shown again.')));
}

// ------------------------------------------------------------------ designs
export const saveNow = attempt(async (asNew = false) => {
  if (!S.doc.objects.length) return toast('There is nothing to save yet.');
  const doc = S.doc, body = { name: S.name, doc, thumb: thumbnail(), rev: S.rev };
  let r;
  try { r = S.id && !asNew ? await api('PUT', 'projects/' + S.id, body) : await api('POST', 'projects', body); } catch (e) {
    if (e.status !== 409) throw e;
    const v = await dialog('Changed somewhere else', h('p', e.message + ' Which one do you want to keep?'), [{ label: 'Save mine as a copy', value: 'copy' }, { label: 'Replace the other one', value: 'force', kind: 'danger' }]);
    if (!v) return;
    r = v === 'force' ? await api('PUT', 'projects/' + S.id, { ...body, force: true }) : await api('POST', 'projects', body);
  }
  S.id = r.id; S.rev = r.rev; S.saved = doc; emit('saved'); toast('Saved.', 'good');
});
export async function leave() {
  if (!dirty() || !S.doc.objects.length) return true;
  const v = await dialog('Save your changes?', h('p', `${S.name} has changes that are not saved.`), [{ label: 'Discard them', value: 'drop', kind: 'danger' }, { label: 'Save', value: 'save', kind: 'primary' }]);
  if (v === 'save') { await saveNow(); return !dirty(); }
  return v === 'drop';
}
/** Open a design, whatever table it was made for. False when the person decides not to. */
export async function openFor(d) {
  const area = areaOf(d.doc);
  if (sameArea(area, AREA)) { if (!await leave()) return false; openDoc(d); return true; }
  const home = S.config.tables.find(t => sameArea(t.area, area));
  const v = await dialog('Made for another table', h('p', `${d.name} was drawn for a ${sizeOf(area)}. This one is a ${sizeOf(AREA)}. The original stays as it is.`), [home && { label: 'Switch to ' + home.name, value: 'go' }, { label: 'Keep its size', value: 'keep' }, { label: 'Fit it to this table', value: 'fit', kind: 'primary' }].filter(Boolean));
  if (!v) return false;
  if (v === 'go') { try { sessionStorage.sandOpen = JSON.stringify(d); } catch { /* it can be opened again over there */ } useOther(home.id); return false; }
  if (!await leave()) return false;
  openDoc({ doc: refit(d.doc, v === 'fit'), name: d.name, clean: false });      // without its id: saving makes a copy
  return true;
}
export const openDesigns = attempt(async templates => {
  const [mine, lib] = await Promise.all([api('GET', 'projects'), api('GET', 'library')]);
  const same = sameArea(AREA, FIRST.area), k = fitScale(840, 1450);
  const body = h('div.designs'), tile = (img, title, note, fn, extra) => h('div.tile', h('button', { onclick: fn }, img ? h('img', { src: img, alt: '' }) : h('span.noimg'), h('strong', title), h('small', note)), extra);
  const grid = (title, tiles, empty) => h('section', h('h3', title), tiles.length ? h('div.tiles', tiles) : h('p.empty', empty));
  body.append(
    grid('Start from', templates.map(t => tile(null, t.name, t.note, attempt(async () => { if (!await leave()) return; body.dialog.finish(); openDoc({ doc: t.make(), name: t.name === 'Blank' ? 'Untitled' : t.name }); })))),
    grid('Your designs', mine.map(p => tile(p.thumb, p.name, p.damaged ? 'This file cannot be read' : when(p.modified), attempt(async () => { const d = await api('GET', 'projects/' + p.id); if (await openFor(d)) body.dialog.finish(); }),
      small('trash', 'Delete ' + p.name, attempt(async e => { const el = e.target.closest('.tile'); if (await confirm('Delete the design?', `${p.name} moves to the trash folder in the editor's data.`, 'Delete', 'danger')) { await api('DELETE', 'projects/' + p.id); el.remove(); if (S.id === p.id) { S.id = null; S.rev = 0; S.saved = null; emit('saved'); } } })))), 'Nothing saved yet.'),
    grid(same ? 'Already made for this table' : 'Ready-made patterns, fitted to this table', lib.map(p => tile(null, p.name.replace(/_/g, ' '), p.note, attempt(async () => { const d = await api('GET', 'library/' + p.name); body.dialog.finish(); addLines([{ pts: same ? d.points : d.points.map(([x, y]) => [CX + (x - 430) * k, CY + (y - 765) * k]), closed: false }], p.name); }))), 'No patterns were found.'));
  await dialog('Designs', body);
});
export function addLines(lines, name) {
  const b = bbox(lines.map(l => l.pts));
  addObject(make('import', { name, x: b.cx, y: b.cy, params: { paths: lines.map(l => ({ closed: l.closed, pts: l.pts.map(p => [+(p[0] - b.cx).toFixed(2), +(p[1] - b.cy).toFixed(2)]) })) } }));
  toast(name + ' was added to the drawing.');
}

// ------------------------------------------------------------------ shape gallery
export function shapeGallery(pickOne) {
  const preview = type => {
    const lines = TYPES[type].gen(Object.fromEntries(TYPES[type].set.map(s => [s.k, s.def]))), b = bbox(lines.map(l => l.pts)), m = Math.max(b.w, b.h) || 1, s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS(s.namespaceURI, 'path');
    s.setAttribute('viewBox', '0 0 44 44'); s.setAttribute('aria-hidden', 'true');
    p.setAttribute('d', lines.map(l => 'M' + l.pts.map(q => ((q[0] - b.cx) / m * 38 + 22).toFixed(1) + ' ' + (22 - (q[1] - b.cy) / m * 38).toFixed(1)).join('L')).join('')); s.append(p); return s;
  };
  return h('div.gallery', GROUPS.filter(g => g !== 'Other').map(g => h('section', h('h3', g === 'Fields' ? 'Fields and fills' : g), h('div.shapes', Object.entries(TYPES).filter(([, t]) => t.group === g && !t.hidden).map(([k, t]) => h('button', { onclick: () => pickOne(k) }, preview(k), h('span', t.label)))))));
}

// ------------------------------------------------------------------ tabs
export function show(name) {
  for (const b of document.querySelectorAll('[role=tab]')) { const on_ = b.dataset.tab === name; b.setAttribute('aria-selected', on_); b.tabIndex = on_ ? 0 : -1; $('tab-' + b.dataset.tab).hidden = !on_; }
  ({ design: () => { shape = ''; refreshDesign(); }, job: () => { loadPrep(); drawJob(); }, table: () => { loadJobs(); schedule(0); }, github: drawGithub })[name]();
}
