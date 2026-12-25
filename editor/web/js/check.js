// What tends to go wrong in the sand, found before the job is built. The limits are the working
// rules from the sand-picture notes for a 15.85 mm ball: 25 mm features, 18 mm background stripes.
// They grow and shrink with the ball.
import { AREA, DEG, SIZE, TABLE, UNIT, dist } from './geom.js';
import { TYPES } from './types.js';
import { boxOf } from './compose.js';
import { onWall } from './graph.js';

const apart = (a, b) => { const d = Math.abs(((a - b) % 180 + 180) % 180); return Math.min(d, 180 - d); };

export function check(doc, comp, prep) {
  const out = [], name = id => doc.objects.find(o => o.id === id)?.name || 'Object';
  if (!comp.pts.length) return out;
  const stripes = prep?.stripes ?? null, way = { 0: 'left to right', 90: 'up and down', 45: 'diagonally', 135: 'diagonally' }[stripes];

  const seen = 14 * UNIT, plain = 60 * UNIT, fine = Math.round(25 * UNIT);
  const joins = comp.joins.filter(j => j.mm > seen).sort((a, b) => b.mm - a.mm);
  if (joins.length && !doc.ride && prep?.background?.length) out.push({ level: 'info', text: 'The ball can follow the cleaning lines between objects instead, so no joining lines show.', set: ['Turn it on', { ride: true }] });
  for (const j of joins.slice(0, 6)) out.push({ level: j.mm > plain ? 'warn' : 'info', id: j.id === 'park' ? j.from : j.id, at: j.at, text: j.id === 'park' ? `The ball crosses ${Math.round(j.mm)} mm of open sand on its way to the wall at the end.`
    : `The ball crosses ${Math.round(j.mm)} mm of open sand to reach ${name(j.id)}${j.from ? '' : ' from the wall'}. It will show as a line.` });
  if (joins.length > 6) out.push({ level: 'info', text: `${joins.length - 6} more short crossings of open sand.` });

  const lost = new Map(), all = new Map();
  for (const s of comp.spans) if (s.kind === 'draw') for (let i = s.a + 1; i <= s.b; i++) {
    const a = comp.pts[i - 1], b = comp.pts[i], L = dist(a, b);
    all.set(s.id, (all.get(s.id) || 0) + L);
    if (stripes !== null && L > 40 * UNIT && !(onWall(a, 12 * UNIT) && onWall(b, 12 * UNIT)) && apart(Math.atan2(b[1] - a[1], b[0] - a[0]) / DEG, stripes) < 7) lost.set(s.id, (lost.get(s.id) || 0) + L);
  }
  for (const o of doc.objects) {
    if (o.visible === false) continue;
    const st = o.style, solid = st.fill !== 'none';
    if (comp.empty.includes(o.id)) { out.push({ level: 'warn', id: o.id, text: `${o.name} draws nothing: it is off the table, under a mask, or empty.` }); continue; }
    if (comp.cut.has(o.id)) out.push({ level: 'info', id: o.id, text: `${o.name} reaches over the edge. The part outside follows the wall.` });
    if (stripes !== null && solid && st.fill === 'hatch' && apart(st.angle, stripes) < 12) out.push({ level: 'warn', id: o.id, text: `The hatch in ${o.name} runs the same way as the background stripes (${way}), so it will blend in.`, fix: ['Turn it to 45°', { angle: 45 }] });
    else if (!solid && (lost.get(o.id) || 0) > plain && lost.get(o.id) > 0.2 * all.get(o.id)) out.push({ level: 'warn', id: o.id, text: `${o.name} has straight lines along the background stripes (${way}). They will vanish. Make them bold and filled, or tilt them.`, fix: ['Make it bold', { bold: Math.round(18 * UNIT), fill: 'hatch', angle: 45 }] });
    const b = boxOf(o);
    if (TYPES[o.type].area && b && Math.min(b.w, b.h) < fine) out.push({ level: 'info', id: o.id, text: `${o.name} is only ${Math.round(Math.min(b.w, b.h))} mm across. Details under about ${fine} mm are hard to see.` });
    if (o.type === 'rake' && !o.params.balance && Math.min(b?.w || 0, b?.h || 0) > 500 * SIZE) out.push({ level: 'warn', id: o.id, text: `${o.name} steps across the table one way only, which carries sand to one side. Turn on "Out and back".` });
  }
  const end = comp.pts[comp.pts.length - 1];
  if (doc.park === 'stay' && !onWall(end, 3) && end[1] < AREA.y1) out.push({ level: 'info', at: end, text: 'The ball stops in the middle of the picture and stays there.' });
  const total = comp.mm / TABLE.feed + (prep?.minutes || 0);
  if (total > 60 * TABLE.hours) out.push({ level: 'warn', text: `The whole job would take ${(total / 60).toFixed(1)} hours. Your limit is ${TABLE.hours}.` });
  const rank = { warn: 0, info: 1 };
  return out.sort((a, b) => rank[a.level] - rank[b.level]);
}
