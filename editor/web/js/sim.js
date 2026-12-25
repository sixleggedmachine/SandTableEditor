// What the sand will look like. The ball leaves a groove with a ridge on each side, and a later
// line ploughs through an earlier one. Same idea as sandlib.render_values, with light on top.
import { AREA, BALL, FIRST, H, SAND, UNIT, W, clamp, dist } from './geom.js';

const MARGIN = Math.round(BALL * 0.883);           // the ball and its ridge reach this far past the line it follows
/** Millimetres per pixel: finer for small balls, coarser for very large tables. */
const FINE = Math.max(1.25 * clamp(BALL / FIRST.ball, 0.45, 1), Math.sqrt(W * H / 2.5e6));

export class Sand {
  constructor(res = FINE, depth = SAND) {
    this.res = res;
    this.w = Math.ceil((W + 2 * MARGIN) / res); this.h = Math.ceil((H + 2 * MARGIN) / res);
    this.z = new Float32Array(this.w * this.h); this.base = null;
    this.mark = new Float32Array(this.w * this.h).fill(-1e9);
    this.grain = new Float32Array(this.w * this.h);
    let s = 7;
    for (let i = 0; i < this.grain.length; i++) { s = (s * 16807) % 2147483647; this.grain[i] = (s / 2147483647 - 0.5) * 0.085; }
    this.setDepth(depth); this.s = 0;
    this.image = new ImageData(this.w, this.h);
  }

  /** Deeper sand gives a wider groove: the width of the ball where it meets the surface. */
  setDepth(depth) {
    const r = BALL / 2; depth = Math.min(depth, r);
    const half = Math.sqrt(r * r - (r - depth) ** 2), rim = half * 1.62, k = this.res;
    this.groove = []; this.ridge = [];
    const R = Math.ceil(rim / k);
    for (let y = -R; y <= R; y++) for (let x = -R; x <= R; x++) {
      const d = Math.hypot(x, y) * k, at = y * this.w + x;
      if (d <= half) this.groove.push([at, x, -depth * Math.sqrt(1 - (d / half) ** 2 * 0.92) * 0.9]);
      else if (d <= rim) this.ridge.push([at, x, depth * 0.5 * Math.sin(Math.PI * (d - half) / (rim - half))]);
    }
  }

  px([x, y]) { return [(x - AREA.x0 + MARGIN) / this.res, (AREA.y1 + MARGIN - y) / this.res]; }

  reset() {
    if (this.base) this.z.set(this.base); else this.z.fill(0);
    this.mark.fill(-1e9); this.s = 0;
  }

  /** Draw the lines that are already on the table when the picture starts. */
  background(lists) {
    this.z.fill(0); this.mark.fill(-1e9); this.s = 0;
    for (const pts of lists) { this.draw(pts); this.s += 1000; }
    this.base = this.z.slice(); this.reset();
  }

  /** Move the ball along pts, from distance `from` to distance `to` along them. */
  draw(pts, from = 0, to = Infinity) {
    const { w, h, z, mark, res } = this, n = z.length, step = 2 * Math.min(1, UNIT), fresh = 40 * UNIT;
    let d = 0;
    for (let i = 1; i < pts.length && d < to; i++) {
      const a = pts[i - 1], b = pts[i], L = dist(a, b);
      if (d + L >= from && L > 0) {
        const m = Math.max(1, Math.ceil(L / step));
        for (let k = 1; k <= m; k++) {
          const at = d + L * k / m;
          if (at <= from) continue;
          if (at > to) break;
          const [fx, fy] = this.px([a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m]);
          const x = Math.round(fx), y = Math.round(fy), c = y * w + x, s = this.s + at;
          for (const [o, dx, v] of this.ridge) { const q = c + o; if (q >= 0 && q < n && x + dx >= 0 && x + dx < w && s - mark[q] > fresh) z[q] = v; }
          for (const [o, dx, v] of this.groove) { const q = c + o; if (q >= 0 && q < n && x + dx >= 0 && x + dx < w) { z[q] = v; mark[q] = s; } }
        }
      }
      d += L;
    }
    void res; void h;
    if (to === Infinity) this.s += d;
  }

  /** Light the surface from the upper left. */
  shade(canvas) {
    const { w, h, z, grain, image } = this, px = image.data, k = 0.2 / this.res;
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) {
      const l = x ? z[i - 1] : z[i], r = x < w - 1 ? z[i + 1] : z[i], u = y ? z[i - w] : z[i], d = y < h - 1 ? z[i + w] : z[i];
      let v = 0.86 + ((r - l) * 0.8 + (d - u) * 1.0) * k + z[i] * 0.035 + grain[i];
      v = v < 0.3 ? 0.3 : v > 1.16 ? 1.16 : v;
      px[i * 4] = 226 * v; px[i * 4 + 1] = 206 * v; px[i * 4 + 2] = 170 * v; px[i * 4 + 3] = 255;
    }
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    canvas.getContext('2d').putImageData(image, 0, 0);
  }

  get margin() { return MARGIN; }
  /** Where the simulated picture sits on the table, in mm. */
  get frame() { return { x: AREA.x0 - MARGIN, y: AREA.y1 + MARGIN, w: this.w * this.res, h: this.h * this.res }; }
}
