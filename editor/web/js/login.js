// The sign-in screen. It covers the editor, so a drawing in progress is still there afterwards.
import { api, h } from './util.js';

/** Raked sand that flows around the card, as in the garden the table imitates. */
function sand() {
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), W = 1200, H = 800;
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('preserveAspectRatio', 'xMidYMid slice'); svg.setAttribute('aria-hidden', 'true');
  for (let y0 = -160; y0 <= H + 160; y0 += 15) {
    let d = '';
    for (let x = 0; x <= W; x += 10) {
      const u = (x - W / 2) / 330, v = (y0 - H / 2) / 230, push = Math.exp(-(u * u) - v * v * 0.5) * 150 * Math.sign(v || 1) * Math.exp(-Math.abs(v) * 0.25);
      d += (d ? 'L' : 'M') + x + ' ' + (y0 + push + 5 * Math.sin(x / 95 + y0 / 60)).toFixed(1);
    }
    const p = document.createElementNS(ns, 'path'); p.setAttribute('d', d); svg.append(p);
  }
  return svg;
}

/** Ask until the password is right. Resolves when signed in. */
export function signIn() {
  return new Promise(done => {
    const box = h('input', { id: 'password', type: 'password', name: 'password', autocomplete: 'current-password', required: true });
    const keep = h('input', { type: 'checkbox', name: 'keep', checked: true }), says = h('p.wrong', { role: 'alert', id: 'wrong' }), go = h('button.primary.wide', { type: 'submit' }, 'Sign in');
    go.type = 'submit'; box.setAttribute('aria-describedby', 'wrong');
    const eye = h('button.ghost.reveal', { onclick: () => { const on = box.type === 'password'; box.type = on ? 'text' : 'password'; eye.textContent = on ? 'Hide' : 'Show'; box.focus(); } }, 'Show'); eye.type = 'button';
    const form = h('form.card', { onsubmit: async e => {
      e.preventDefault(); says.textContent = ''; go.disabled = true; go.textContent = 'Signing in';
      try {
        await api('POST', 'session', { password: box.value, keep: keep.checked });
        signedIn = true; cover.close(); done();
      } catch (err) { says.textContent = err.message; box.select(); box.focus(); } finally { go.disabled = false; go.textContent = 'Sign in'; }
    } },
      h('h1', 'Sand table editor'),
      h('input', { type: 'text', name: 'username', value: 'sand-table', autocomplete: 'username', hidden: true }),      // for password managers
      h('label', { htmlFor: 'password' }, 'Password'), h('div.with', box, eye), says,
      h('label.check', keep, h('span', 'Keep me signed in on this device')), go);
    let signedIn = false;
    const cover = h('dialog.cover', { id: 'signin', 'aria-label': 'Sign in', closedby: 'none' }, sand(), form);     // modal: above any other dialog
    cover.addEventListener('cancel', e => e.preventDefault());
    cover.addEventListener('close', () => { if (signedIn) cover.remove(); else cover.showModal(); });
    document.body.append(cover); cover.showModal(); box.focus();
  });
}
export async function signOut() { await api('DELETE', 'session'); location.reload(); }
