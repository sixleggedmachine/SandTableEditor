// Starting points, each showing something the editor can do.
import { AREA, CX, CY, H, SIZE, UNIT, W, fitScale, nice } from './geom.js';
import { BLANK, make } from './state.js';

const doc = (...objects) => ({ ...BLANK(), objects });
const solid = (more = {}) => ({ fill: 'hatch', pitch: nice(8 * UNIT), angle: 45, ...more });
// Placed on an 840 by 1450 mm table, then fitted to this one, or its middle part to a round one: `at` for a position, `k` for a size.
const K = AREA.shape === 'rect' ? fitScale(840, 1450) : fitScale(700, 1190), k = v => nice(v * K), at = (x, y) => ({ x: CX + (x - 430) * K, y: CY + (y - 765) * K });
const ground = y => make('path', { name: 'Ground line', x: CX, y, params: { points: [[-W / 2, 0], [W / 2, 0]] } });
const edge = more => make('border', { name: 'Border', params: { w: W, h: H, ...more } });

export const TEMPLATES = [
  { name: 'Blank', note: 'An empty table', make: () => doc() },
  { name: 'Framed', note: 'A scalloped border to draw inside', make: () => doc(edge()) },
  { name: 'Big number', note: 'Solid text under stars', make: () => {
    const year = String(new Date().getFullYear() + (new Date().getMonth() > 5 ? 1 : 0));
    const star = (x, y, r) => make('star', { ...at(x, y), params: { r: k(r), n: 5 }, style: solid() });
    return doc(edge({ style: 'loops', size: nice(34 * SIZE), gap: nice(60 * SIZE) }), star(220, 1250, 85), star(430, 1130, 120), star(640, 1250, 85),
      make('text', { name: 'Year', ...at(430, 700), params: { text: year, size: k(330), font: 'Impact, "Arial Narrow", sans-serif' }, style: solid() }),
      make('wave', { name: 'Ribbon', ...at(430, 330), params: { w: k(640), amp: k(34), n: 4 }, style: solid({ bold: k(34) }) }));
  } },
  { name: 'Stones and ripples', note: 'Raked sand that flows around stones', make: () => {
    const stone = (x, y, w, h, rot) => make('ellipse', { name: 'Stone', ...at(x, y), rot, params: { w: k(w), h: k(h) }, style: { fill: 'contour', pitch: nice(12 * UNIT), mask: true, margin: k(26) } });
    return doc(make('rake', { name: 'Raked sand', params: { gap: nice(18 * UNIT), amp: k(16), len: k(620), drift: 12 }, locked: true }), stone(300, 1080, 230, 170, 18), stone(610, 640, 170, 130, -24), stone(500, 545, 90, 74, 10));
  } },
  { name: 'Mandala', note: 'One shape repeated around the centre', make: () => doc(
    make('guilloche', { name: 'Rosette', params: { r0: nice(250 * SIZE), r1: nice(405 * SIZE), waves: 11, laps: 7 } }),
    make('leaf', { name: 'Petals', params: { len: nice(190 * SIZE), w: nice(74 * SIZE) }, repeat: { mode: 'ring', count: 12, radius: nice(140 * SIZE), turn: true }, style: solid({ mask: true }) }),
    make('flower', { name: 'Centre', params: { r: nice(62 * SIZE), n: 8, depth: 30 }, style: solid({ mask: true, margin: 6 }) })) },
  { name: 'Name plate', note: 'A word between two rules', make: () => doc(ground(at(430, 575).y), make('text', { name: 'Name', params: { text: 'Name', size: k(260) }, style: solid() }), make('spiral', { name: 'Upper swirl', ...at(430, 1180), params: { turns: 9, r1: k(190) } }), make('spiral', { name: 'Lower swirl', ...at(430, 340), params: { turns: 9, r1: k(190) } })) },
];
