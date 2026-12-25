"""Generate the sand-table patterns.

usage: python make_patterns.py            (all patterns)
       python make_patterns.py ZenGarden  (just the named ones)
"""
import math
import random
import sys

from sandlib import (CX, CY, H, W, XMAX, XMIN, YMAX, YMIN, adaptive, finish, orient)

TAU = 2 * math.pi


def frame_lead_in():
    """One lap of the border from the home corner, finishing at the middle of the home end.
    Used by patterns that do not cover the corners, so the lead-in reads as a frame."""
    return [(XMIN, YMIN), (XMAX, YMIN), (XMAX, YMAX), (XMIN, YMAX), (XMIN, YMIN), (CX, YMIN)]


def balanced_order(count):
    """Line order for a raster: out on the even lines, back on the odd ones.
    A raster that only ever advances one way slowly ploughs the sand toward the far side;
    going out and back cancels that."""
    return list(range(0, count, 2)) + list(range(count - 1 if count % 2 == 0 else count - 2, 0, -2))


# ---------------------------------------------------------------- SquircleBloom
def rounded_rect(hw, hh, rc, u):
    """Point and outward normal on a rounded rectangle centred on the origin.
    u in [0,1) is the fraction of the perimeter, starting mid right side, counter-clockwise."""
    rc = max(0.0, min(rc, hw, hh))
    sv, sh = hh - rc, hw - rc
    arc = math.pi * rc / 2
    parts = [sv, arc, 2 * sh, arc, 2 * sv, arc, 2 * sh, arc, sv]
    s = (u % 1.0) * sum(parts)
    for i, L in enumerate(parts):
        if s <= L or i == len(parts) - 1:
            break
        s -= L
    a = s / rc if rc > 0 else 0.0
    if i == 0:
        return hw, s, 1, 0
    if i == 1:
        return sh + rc * math.cos(a), sv + rc * math.sin(a), math.cos(a), math.sin(a)
    if i == 2:
        return sh - s, hh, 0, 1
    if i == 3:
        a += math.pi / 2
        return -sh + rc * math.cos(a), sv + rc * math.sin(a), math.cos(a), math.sin(a)
    if i == 4:
        return -hw, sv - s, -1, 0
    if i == 5:
        a += math.pi
        return -sh + rc * math.cos(a), -sv + rc * math.sin(a), math.cos(a), math.sin(a)
    if i == 6:
        return -sh + s, -hh, 0, -1
    if i == 7:
        a += 1.5 * math.pi
        return sh + rc * math.cos(a), -sv + rc * math.sin(a), math.cos(a), math.sin(a)
    return hw, -sv + s, 1, 0


def squircle_bloom():
    """A spiral that grows from a line in the centre into the full rectangle,
    with a scalloped ripple that twists slowly from lap to lap."""
    D = W / 2
    core = (H - W) / 2
    laps = 26
    d0 = 6.0
    lobes = 16
    twist = 0.26  # radians of ripple phase shift per lap

    def f(tau):
        d = d0 + (D - d0) * min(tau, laps) / laps
        frac = d / D
        rc = d * (1 - 0.93 * frac * frac)
        x, y, nx, ny = rounded_rect(d, d + core, rc, tau)
        amp = 19.0 * min(1.0, max(0.0, (d - 24) / 90)) * min(1.0, max(0.0, (laps - 1.2 - tau) / 2.5))
        off = amp * math.sin(TAU * lobes * tau + twist * tau)
        return CX + x + nx * off, CY + y + ny * off

    pts = adaptive(f, 0.0, laps + 1.0, int((laps + 1) * 720))
    return finish("SquircleBloom", orient(pts), [
        "Spiral from a centre line out to the full rectangle with a twisting scalloped ripple",
        "Starts at the centre, ends on a long edge after a clean border lap"])


# -------------------------------------------------------------------- ZenGarden
ROCKS = [
    (250, 1150, 85), (352, 1035, 45), (170, 1005, 34),   # group of three
    (612, 615, 100), (498, 492, 50),                     # pair
    (292, 318, 60),                                      # solitary
    (700, 1262, 40),                                     # solitary
]


def rock_warp(x, y):
    for cx, cy, R in ROCKS:
        dx, dy = x - cx, y - cy
        r = math.hypot(dx, dy)
        if r < 1e-6:
            dx, dy, r = 1e-6, 0.0, 1e-6
        k = (r + R * math.exp(-r / (2.6 * R))) / r
        x, y = cx + dx * k, cy + dy * k
    return x, y


def zen_garden():
    """Raked lines along the table that part and flow around seven 'rocks'."""
    spacing = 15.0
    n = int(W / spacing)
    pts = []
    for s, i in enumerate(balanced_order(n + 1)):
        x0 = XMIN + i * spacing

        def f(y, x0=x0):
            sway = 13.0 * math.sin(TAU * y / 870 + x0 / 260)
            return rock_warp(x0 + sway, y)

        a, b = (YMIN, YMAX) if s % 2 == 0 else (YMAX, YMIN)
        pts += adaptive(f, a, b, 725)
    return finish("ZenGarden", orient(pts), [
        "Raked lines flowing around seven rocks (karesansui style), spacing 15 mm",
        "Lines are drawn out on every other line and back on the rest, so sand is not carried to one side"])


# ------------------------------------------------------------------ Harmonograph
def harmonograph():
    """A slowly decaying 3:2 Lissajous figure, detuned so the weave sweeps across the
    whole table before it settles into the centre."""
    T = 205.0
    decay = 0.0118
    detune = 2.0115

    def f(t):
        e = math.exp(-decay * t)
        x = math.sin(3.0 * t) + 0.06 * math.sin(7.0 * t) * math.exp(-0.02 * t)
        y = -math.cos(detune * t)
        return CX + (W / 2) * e * x / 1.06, CY + (H / 2) * e * y

    pts = frame_lead_in() + adaptive(f, 0.0, T, int(T * 60))
    return finish("Harmonograph", orient(pts), [
        "Border frame, then a decaying 3:2 harmonograph weave that sweeps the whole table",
        "Starts at the home corner, ends near the centre"])


# ------------------------------------------------------------------- PondRipples
SOURCES = [
    # x, y, amplitude, wavelength, reach
    (300, 1105, 20.0, 215, 800),
    (625, 525, 18.0, 240, 900),
    (185, 300, 9.0, 150, 450),
]


def pond_warp(x, y):
    oy = 0.0
    for cx, cy, A, lam, reach in SOURCES:
        r = math.hypot(x - cx, y - cy)
        oy += A * math.cos(TAU * r / lam) * math.exp(-r / reach)
    return x, y + oy


def pond_ripples():
    """Cross-table lines bunched and spread by three sets of interfering circular ripples."""
    n = 100
    pts = []
    for s, j in enumerate(balanced_order(n + 1)):
        y0 = YMIN + H * j / n

        def f(x, y0=y0):
            return pond_warp(x, y0)

        a, b = (XMIN, XMAX) if s % 2 == 0 else (XMAX, XMIN)
        pts += adaptive(f, a, b, 420)
    return finish("PondRipples", orient(pts), [
        "Straight rake lines distorted by three interfering ripple sources, spacing 14.5 mm",
        "Lines are drawn out on every other line and back on the rest, so sand is not carried to one end"])


# --------------------------------------------------------------------- Guilloche
def guilloche():
    """Banknote-style oval rosette: six braided bands of interleaved sine waves."""
    A, B = W / 2, H / 2
    bands = [  # centre radius, half width, lobes, strands
        (0.110, 0.075, 4, 3),
        (0.270, 0.060, 7, 4),
        (0.420, 0.065, 10, 3),
        (0.570, 0.060, 14, 4),
        (0.720, 0.065, 18, 3),
        (0.870, 0.060, 24, 4),
    ]

    def xy(rho, th):
        return CX + A * rho * math.cos(th), CY + B * rho * math.sin(th)

    # Built from the centre outward, then reversed so it is drawn from the frame inward.
    pts = []
    prev = 0.0
    th = 0.1 * TAU
    for rc, w, lobes, strands in bands:
        pts += adaptive(lambda t: xy(prev + (rc - prev) * t, th + TAU * 0.25 * t), 0, 1, 60)
        th += TAU * 0.25
        pts += adaptive(lambda a: xy(rc + w * math.sin((lobes + 1 / strands) * (a - th)), a),
                        th, th + TAU * strands, 720 * strands)
        prev = rc
    # scalloped pearl edge, then a plain oval that touches the frame at the home end
    pts += adaptive(lambda t: xy(prev + (0.965 - prev) * t, th + TAU * 0.1 * t), 0, 1, 60)
    th += TAU * 0.1
    pts += adaptive(lambda a: xy(0.965 - 0.028 * abs(math.sin(20 * (a - th))), a), th, th + TAU, 2000)
    pts += adaptive(lambda t: xy(0.965 + 0.035 * t, th + TAU * 0.05 * t), 0, 1, 40)
    th += TAU * 0.05
    pts += adaptive(lambda a: xy(1.0, a), th, th + TAU, 1500)
    pts = frame_lead_in() + pts[::-1]
    return finish("Guilloche", orient(pts), [
        "Border frame, then an oval guilloche rosette: oval, scalloped edge and six braided bands",
        "Starts at the home corner, ends at the centre"])


# --------------------------------------------------------------------- Labyrinth
def labyrinth_named(name, seed):
    return labyrinth(seed, name)


def labyrinth(seed=1585, name="Labyrinth"):
    """One continuous line that traces around a random maze, filling the whole table."""
    rng = random.Random(seed)
    cw, ch = 26, 45                       # maze cells; the path grid is twice this
    dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    visited = [[False] * ch for _ in range(cw)]
    links = set()
    stack = [(0, 0, 1)]
    visited[0][0] = True
    while stack:
        i, j, last = stack[-1]
        options = [k for k, (dx, dy) in enumerate(dirs)
                   if 0 <= i + dx < cw and 0 <= j + dy < ch and not visited[i + dx][j + dy]]
        if not options:
            stack.pop()
            continue
        k = last if (last in options and rng.random() < 0.62) else rng.choice(options)
        ni, nj = i + dirs[k][0], j + dirs[k][1]
        visited[ni][nj] = True
        links.add(((i, j), (ni, nj)))
        links.add(((ni, nj), (i, j)))
        stack.append((ni, nj, k))

    # Trace around the maze's spanning tree: every path-grid node gets exactly two neighbours.
    nbr = {}

    def join(a, b):
        nbr.setdefault(a, []).append(b)
        nbr.setdefault(b, []).append(a)

    for i in range(cw):
        for j in range(ch):
            x, y = 2 * i, 2 * j
            if ((i, j), (i + 1, j)) in links:
                join((x + 1, y), (x + 2, y))
                join((x + 1, y + 1), (x + 2, y + 1))
            else:
                join((x + 1, y), (x + 1, y + 1))
            if ((i, j), (i, j + 1)) in links:
                join((x, y + 1), (x, y + 2))
                join((x + 1, y + 1), (x + 1, y + 2))
            else:
                join((x, y + 1), (x + 1, y + 1))
            if i == 0 or ((i, j), (i - 1, j)) not in links:
                join((x, y), (x, y + 1))
            if j == 0 or ((i, j), (i, j - 1)) not in links:
                join((x, y), (x + 1, y))
    assert all(len(v) == 2 for v in nbr.values()) and len(nbr) == 4 * cw * ch
    loop = [(0, 0)]
    prev, cur = None, (0, 0)
    while True:
        a, b = nbr[cur]
        nxt = b if a == prev else a
        if nxt == (0, 0):
            break
        loop.append(nxt)
        prev, cur = cur, nxt
    assert len(loop) == 4 * cw * ch, "maze trace is not a single loop"

    gx, gy = W / (2 * cw - 1), H / (2 * ch - 1)
    pts = [(XMIN + i * gx, YMIN + j * gy) for i, j in loop]
    # round the corners (two rounds of corner cutting), keeping the open ends
    for _ in range(2):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        out.append(pts[-1])
        pts = out
    if name is None:
        return pts
    return finish(name, orient(pts), [
        f"Single line tracing a random {cw}x{ch} maze (seed {seed}), corridor spacing about 16.4 mm",
        "Covers the whole table"])


PATTERNS = {
    "SquircleBloom": squircle_bloom,
    "ZenGarden": zen_garden,
    "Harmonograph": harmonograph,
    "PondRipples": pond_ripples,
    "Guilloche": guilloche,
    "Labyrinth": labyrinth,
}

if __name__ == "__main__":
    for name in (sys.argv[1:] or PATTERNS):
        PATTERNS[name]()
