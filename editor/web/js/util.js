// Small helpers: building page elements, icons, talking to the server.

/** h('button.primary', {onclick}, 'Text') */
export function h(sel, props, ...kids) {
  const [tag, ...cls] = sel.split('.'), el = document.createElement(tag || 'div');
  if (cls.length) el.className = cls.join(' ');
  if (props && (typeof props !== 'object' || props instanceof Node || Array.isArray(props))) { kids.unshift(props); props = null; }
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k in el && !['list', 'form', 'type', 'width', 'height'].includes(k)) el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  const add = c => { if (Array.isArray(c)) c.forEach(add); else if (c !== null && c !== undefined && c !== false) el.append(c); };
  kids.forEach(add);
  return el;
}

const PATHS = {
  select: 'M5 3l14 8-6 1.5L10 19z', points: 'M5 19C5 9 19 15 19 5M3 17h4v4H3zM17 3h4v4h-4z', pencil: 'M4 20l1-5L16 4l4 4L9 19zM14 6l4 4',
  pen: 'M4 19l5-11 7 3 4-7M3 18h2v2H3zM8 7h2v2H8zM15 10h2v2h-2zM19 3h2v2h-2z', rect: 'M4 6h16v12H4z', ellipse: 'M12 5c5 0 9 3.100 9 7s-4 7-9 7-9-3.100-9-7 4-7 9-7z',
  text: 'M5 7V5h14v2M12 5v14M9 19h6', shapes: 'M12 3l4 7H8zM4 14h7v7H4zM17.500 14a3.500 3.500 0 1 1 0 7 3.500 3.500 0 0 1 0-7z', file: 'M12 15V4M8 8l4-4 4 4M5 14v6h14v-6',
  eye: 'M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12zM12 9.500a2.500 2.500 0 1 1 0 5 2.500 2.500 0 0 1 0-5z', eyeoff: 'M4 4l16 16M9 6.500A11 11 0 0 1 12 6c6 0 10 6 10 6a18 18 0 0 1-3 3.400M6 8a17 17 0 0 0-4 4s4 6 10 6a10 10 0 0 0 4-.8',
  lock: 'M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3', unlock: 'M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 6.800-1.200', undo: 'M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3', redo: 'M15 14l5-5-5-5M20 9H10a6 6 0 0 0 0 12h3',
  play: 'M7 4l13 8-13 8z', pause: 'M7 4h3v16H7zM14 4h3v16h-3z', copy: 'M8 8h12v12H8zM16 8V4H4v12h4', trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13', up: 'M12 19V5M6 11l6-6 6 6', down: 'M12 5v14M6 13l6 6 6-6',
  fliph: 'M12 3v18M9 7L3 17h6zM15 7l6 10h-6z', flipv: 'M3 12h18M7 9L17 3v6zM7 15l10 6v-6z', fit: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5', close: 'M5 5l14 14M19 5L5 19', menu: 'M4 6h16M4 12h16M4 18h16', plus: 'M12 5v14M5 12h14',
};
export function icon(name) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS(s.namespaceURI, 'path');
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'icon'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', PATHS[name]); s.append(p);
  return s;
}

let asking = null;                                 // one sign-in screen, however many requests wait for it
/** Ask the server. When the sign-in has run out, the person signs in and the request goes on. */
export async function api(method, path, body) {
  let r;
  try {
    r = await fetch('/api/' + path, { method, headers: { 'X-Sand-Editor': '1', ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
  } catch { throw new Error('The editor\'s server did not answer. Check that the container is running.'); }
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && data.signin) {
    asking ||= import('./login.js').then(m => m.signIn()).finally(() => { asking = null; });
    await asking;
    return api(method, path, body);
  }
  if (!r.ok) { const e = new Error(data.error || 'The server answered with an error (' + r.status + ').'); e.status = r.status; throw e; }
  return data;
}

export function toast(text, kind = 'info') {
  const box = document.getElementById('toasts'), el = h('div.toast.' + kind, { role: kind === 'bad' ? 'alert' : 'status' }, h('span', text), h('button.ghost', { 'aria-label': 'Close this message', onclick: () => el.remove() }, icon('close')));
  box.append(el);
  while (box.children.length > 4) box.firstChild.remove();
  if (kind !== 'bad') setTimeout(() => el.remove(), 6000);
}
/** Run something that may fail, and say so if it does. */
export const attempt = fn => async (...a) => { try { return await fn(...a); } catch (e) { console.error(e); toast(e.message, 'bad'); } };

export function dialog(title, content, buttons = []) {
  return new Promise(done => {
    let result = null;
    const d = h('dialog.sheet', { 'aria-label': title }, h('header', h('h2', title), h('button.ghost', { 'aria-label': 'Close', onclick: () => d.close() }, icon('close'))), h('div.body', content),
      buttons instanceof Node ? buttons : buttons.length ? h('footer', buttons.map(b => h('button' + (b.kind ? '.' + b.kind : ''), { onclick: () => { result = b.value; d.close(); } }, b.label))) : null);
    d.addEventListener('close', () => { d.remove(); done(result); });
    d.addEventListener('click', e => { if (e.target === d) d.close(); });
    document.body.append(d); d.showModal(); d.finish = v => { result = v; d.close(); };
    if (content instanceof Node) content.dialog = d;
  });
}
export const confirm = (title, text, label, kind = 'primary') => dialog(title, h('p', text), [{ label: 'Cancel', value: false }, { label, value: true, kind }]);

export const minutes = m => (m < 1 ? '< 1 min' : m < 60 ? Math.round(m) + ' min' : Math.floor(Math.round(m) / 60) + ' h ' + String(Math.round(m) % 60).padStart(2, '0') + ' min');
export const metres = mm => (mm < 10000 ? (mm / 1000).toFixed(1) : Math.round(mm / 1000)) + ' m';
export const when = t => new Date(t * 1000).toLocaleString([], { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
