// Runs first: signs in if there is a password, picks the table, then loads the editor for it.
import { useTable } from './geom.js';
import { api, h } from './util.js';

/** Which table this browser works with. The rest of the page asks for it by id. */
const chosen = () => { try { return localStorage.sandTable; } catch { return null; } };

async function boot() {
  const config = await api('GET', 'config');       // shows the sign-in screen when it is needed
  useTable(config.tables.find(t => t.id === chosen()) || config.tables[0]);
  const { S } = await import('./state.js');
  S.config = config; S.github = config.github;
  await import('./main.js');
  document.body.classList.remove('starting');
}

boot().catch(e => {
  console.error(e);
  document.body.append(h('div.cover', { role: 'alert' }, h('div.card', h('h1', 'Sand table editor'), h('p', e.message), h('button.primary.wide', { onclick: () => location.reload() }, 'Try again'))));
});
