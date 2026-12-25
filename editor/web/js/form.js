// The pieces forms are made of.
import { settle } from './state.js';
import { h, icon } from './util.js';

let fid = 0;
export const newId = () => 'f' + ++fid;
/** A number: slider and box together. `get` keeps it current while something else changes the value. */
export function number({ label, min, max, step = 1, unit = '', hint, slider = true, done = settle }, get, set) {
  const id = newId(), digits = step < 1 ? String(step).split('.')[1].length : 0, show = v => (v === null ? '' : String(+(+v).toFixed(digits || (Number.isInteger(+v) ? 0 : 1))));
  const box = h('input', { id, type: 'number', min, max, step: 'any', value: show(get()), onchange: () => { const v = parseFloat(box.value); if (Number.isFinite(v)) set(Math.min(max, Math.max(min, v))); done(); sync(); }, onkeydown: e => { if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); set(Math.min(max, Math.max(min, get() + (e.key === 'ArrowUp' ? 1 : -1) * step * (e.shiftKey ? 10 : 1)))); sync(); } } });
  const bar = slider && h('input', { type: 'range', min, max, step, value: get(), tabIndex: -1, 'aria-hidden': 'true', oninput: () => { set(+bar.value); box.value = show(+bar.value); }, onchange: done });
  const sync = () => { if (document.activeElement !== box) box.value = show(get()); if (bar && document.activeElement !== bar) bar.value = get(); };
  const el = h('div.field.num' + (slider ? '' : '.short'), { title: hint || '' }, h('label', { htmlFor: id }, label), bar, h('span.unit', { 'data-unit': unit }, box));
  el.sync = sync; return el;
}
/** A line of text. */
export function words({ label, hint, ...more }, get, set) {
  const id = newId(), box = h('input', { id, type: 'text', value: get(), spellcheck: false, autocomplete: 'off', oninput: () => set(box.value), ...more });
  return h('div.field', { title: hint || '' }, h('label', { htmlFor: id }, label), box);
}
export function choice({ label, options, hint }, get, set) {
  const id = newId(), el = h('select', { id, onchange: () => set(el.value) }, options.map(([v, t]) => h('option', { value: v, selected: v === get() }, t)));
  const row = h('div.field', { title: hint || '' }, h('label', { htmlFor: id }, label), el); row.sync = () => { el.value = get(); }; return row;
}
export function toggle({ label, hint }, get, set) {
  const box = h('input', { type: 'checkbox', checked: get(), onchange: () => set(box.checked) }), row = h('label.field.check', { title: hint || '' }, box, h('span', label));
  row.sync = () => { box.checked = get(); }; return row;
}
export const small = (name, label, fn, on_) => h('button.ghost.small' + (on_ ? '.on' : ''), { title: label, 'aria-label': label, onclick: fn }, icon(name));
export const section = (title, ...kids) => h('section', h('h3', title), kids);
