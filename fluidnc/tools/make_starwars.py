"""Space picture for the sand table (the file name StarWars is kept from the first version).

Original, generic space-adventure line art: ringed planet, comet, wheel station, two kinds of
fighter, saucer, capital ship in a tractor beam, asteroids, a city and a cratered moon on the
horizon, two robots, a dish antenna and a three-legged walker. No film design is copied.

usage (from tools/):   python make_starwars.py                  full job
                       python make_starwars.py --picture DIR    picture only, PNG written to DIR
                       python make_starwars.py --elements DIR   new elements alone, large, to DIR

Writes patterns/StarWars.gcode, previews/StarWars.png and previews/StarWars_report.txt. The job
calls Setup, Clean_Hilbert and Comb_Horizontal on the card, then draws the picture at the speed
set in Setup.gcode.

The whole picture is ONE connected planar line drawing of art edges and wall edges. The route is
an Euler walk of it; an edge needed a second time is walked exactly over itself ("retrace"). So
the ball never crosses open background.
"""
import heapq
import math
import os
import re
import subprocess
import sys
from collections import defaultdict

import make_backgrounds as bg
from sandlib import (FEED, XMIN, XMAX, YMIN, YMAX, HERE, OUT_GCODE, OUT_PNG, orient, dist, finish,
                     render_values, save_grey)

NAME = "StarWars"
GCODE = os.path.join(OUT_GCODE, NAME + ".gcode")
PNG = os.path.join(OUT_PNG, NAME + ".png")
REPORT = os.path.join(OUT_PNG, NAME + "_report.txt")
ANALYZE = os.path.join(HERE, "analyze.py")
DEG = math.pi / 180.0


# ================================================================== geometry

def polar(c, r, a):
    return (c[0] + r * math.cos(a * DEG), c[1] + r * math.sin(a * DEG))


def arc(c, r, a0, a1, n):
    return [polar(c, r, a0 + (a1 - a0) * k / n) for k in range(n + 1)]


def ell(c, rx, ry, a0, a1, n):
    out = []
    for k in range(n + 1):
        a = (a0 + (a1 - a0) * k / n) * DEG
        out.append((c[0] + rx * math.cos(a), c[1] + ry * math.sin(a)))
    return out


def place(pts, rot=0.0, s=1.0, c=(0.0, 0.0)):
    ca, sa = math.cos(rot * DEG), math.sin(rot * DEG)
    return [(c[0] + s * (x * ca - y * sa), c[1] + s * (x * sa + y * ca)) for x, y in pts]


def mirror(pts):
    return [(-x, y) for x, y in pts]


def dens(pts, step=2.5):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        L = dist(a, b)
        n = max(1, int(math.ceil(L / step)))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


def clip(pts, keep, step=2.0):
    """Parts of a polyline where keep(p) is true; the cut ends sit on the boundary."""
    pts = dens(pts, step)
    out, cur = [], []
    prev, pk = None, None
    for p in pts:
        k = keep(p)
        if prev is not None and k != pk:
            a, b = prev, p
            for _ in range(40):
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if keep(m) == pk:
                    a = m
                else:
                    b = m
            bd = a if pk else b          # the point on the keep side
            if pk:
                cur.append(bd)
                out.append(cur)
                cur = []
            else:
                cur = [bd]
        if k:
            cur.append(p)
        prev, pk = p, k
    if len(cur) > 1:
        out.append(cur)
    return [o for o in out if len(o) > 1 and path_len(o) > 0.5]


def path_len(pts):
    return sum(dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def ray_hits(o, d, poly):
    """Distances t >= 0 along the ray o + t d where it meets the polyline."""
    out = []
    for a, b in zip(poly, poly[1:]):
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        wx, wy = a[0] - o[0], a[1] - o[1]
        t = (wx * ey - wy * ex) / den
        u = (wx * d[1] - wy * d[0]) / den
        if t >= 0 and -1e-9 <= u <= 1 + 1e-9:
            out.append(t)
    return sorted(out)


def ray_to_frame(o, d):
    ts = []
    for lim, k in ((XMIN, 0), (XMAX, 0), (YMIN, 1), (YMAX, 1)):
        if abs(d[k]) > 1e-12:
            t = (lim - o[k]) / d[k]
            if t > 1e-9:
                ts.append(t)
    t = min(ts)
    return (o[0] + d[0] * t, o[1] + d[1] * t)


def unit(a, b):
    L = dist(a, b)
    return ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


# ============================================================ picture elements
class Art:
    def __init__(self):
        self.polys = []          # (points, tag)

    def add(self, pts, tag="art"):
        pts = [tuple(p) for p in pts]
        assert len(pts) >= 2
        self.polys.append((pts, tag))

    def add_all(self, many, tag="art"):
        for p in many:
            self.add(p, tag)


def in_frame(p):
    return XMIN <= p[0] <= XMAX and YMIN <= p[1] <= YMAX


def planet(A, c=(430.0, 1335.0), R=122.0):
    rxo, ryo, rxi, ryi = 480.0, 92.0, 440.0, 66.0

    def fo(p):
        return ((p[0] - c[0]) / rxo) ** 2 + ((p[1] - c[1]) / ryo) ** 2

    def fi(p):
        return ((p[0] - c[0]) / rxi) ** 2 + ((p[1] - c[1]) / ryi) ** 2

    def out_planet(p):
        return dist(p, c) >= R

    for rx, ry in ((rxo, ryo), (rxi, ryi)):
        back = ell(c, rx, ry, 0, 180, 400)           # upper half: behind the planet
        front = ell(c, rx, ry, 180, 360, 400)        # lower half: in front of it
        for part in clip(back, lambda p: in_frame(p) and out_planet(p)):
            A.add(part)
        # the two ends of the back arc that meet the planet continue over the planet's outline
        for part in clip(front, in_frame):
            A.add(part)
    # planet outline, hidden where the front ring passes over it
    circle = arc(c, R, 0, 360, 360)
    hidden = lambda p: p[1] < c[1] and fo(p) <= 1.0 and fi(p) >= 1.0
    for part in clip(circle, lambda p: not hidden(p)):
        A.add(part)
    # cloud bands on the upper half
    for off, sag in ((58.0, 16.0), (98.0, 12.0)):
        hw = math.sqrt(R * R - off * off)
        pts = []
        for k in range(61):
            dx = -hw + 2 * hw * k / 60
            pts.append((c[0] + dx, c[1] + off - sag * (1 - (dx / hw) ** 2)))
        # snap the ends onto the outline
        pts[0] = polar(c, R, math.degrees(math.atan2(pts[0][1] - c[1], pts[0][0] - c[0])))
        pts[-1] = polar(c, R, math.degrees(math.atan2(pts[-1][1] - c[1], pts[-1][0] - c[0])))
        A.add(pts)


def fighter(A, c, heading, s):
    """Swept-wing fighter: spindle fuselage, canopy, delta wings with a stripe and a long gun
    barrel at each tip, twin exhaust lines. Returns the local-to-world transform."""
    H = [(0, 170), (14, 140), (26, 105), (32, 60), (34, 10), (165, -75), (165, -110), (34, -95), (34, -125)]
    rot = heading - 90.0

    def T(pts):
        return place(pts, rot, s, c)

    A.add(T(H + mirror(list(reversed(H)))[0:] + [H[0]]))
    A.add(T(ell((0, 92), 11, 34, 0, 360, 36)))             # canopy
    A.add(T([(0, 126), (0, 170)]))                         # nose line
    A.add(T([(0, 58), (0, -125)]))                         # spine
    for sgn in (1, -1):
        A.add(T([(sgn * 34, -18), (sgn * 165, -93)]))      # wing stripe
        A.add(T([(sgn * 165, -75), (sgn * 165, -18)]))     # gun barrel
    return T


def saucer(A, c):
    """Flying saucer in side view: lens hull with an inner ring, glass dome with a window arc.
    Returns the outlines (hull, dome) and the lower ring point function for the beam."""
    rx, ry = 150.0, 44.0
    lens = ell((0, 0), rx, ry, 0, 360, 150)

    def T(pts):
        return place(pts, 0.0, 1.0, c)
    A.add(T(lens))
    A.add(T(ell((0, 0), 105.0, 24.0, 0, 360, 100)))
    ytop = lambda x: ry * math.sqrt(1 - (x / rx) ** 2)
    dome_out = ell((0, ytop(62)), 62, 58, 0, 180, 60)
    dome_out[0], dome_out[-1] = (62, ytop(62)), (-62, ytop(62))
    A.add(T(dome_out))
    win = ell((0, ytop(34)), 34, 32, 0, 180, 36)
    win[0], win[-1] = (34, ytop(34)), (-34, ytop(34))
    A.add(T(win))
    return T(lens), T(dome_out), T


def carrier(A, c, s=1.0):
    """Capital ship, nose to the left: wedge hull, spine, panel rungs, bridge dome, three engines."""
    top = [(-285, 0), (-220, 38), (-100, 66), (100, 88), (265, 88)]
    hull = top + [(265, -88)] + [(x, -y) for x, y in reversed(top)][:-1] + [(-285, 0)]
    hull = [(x, y) for x, y in hull]

    def T(pts):
        return place(pts, 0.0, s, c)

    A.add(T(hull))

    def hy(x):
        for (x0, y0), (x1, y1) in zip(top, top[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        raise ValueError(x)

    A.add(T([(-285, 0), (124, 0)]))
    A.add(T([(176, 0), (265, 0)]))
    A.add(T(ell((150, 0), 26, 26, 0, 360, 40)))
    for x in (-190, -110, -30, 50, 215):
        A.add(T([(x, -hy(x)), (x, hy(x))]))
    for yc in (-52, 0, 52):
        A.add(T([(265, yc + 16), (300, yc + 16), (300, yc - 16), (265, yc - 16)]))
    # bridge tower with a mast on the back, a keel fin underneath
    A.add(T([(150, 88), (150, 120), (238, 120), (238, 88)]))
    A.add(T([(172, 120), (172, 150), (216, 150), (216, 120)]))
    A.add(T([(194, 150), (194, 182)]))
    A.add(T([(60, -hy(60)), (110, -128), (215, -128), (240, -88)]))
    A.add(T([(110, -128), (110, -hy(110))]))
    return T, T(hull), hy


def wheel_station(A, c, R=56.0):
    """Wheel space station: rim, hub, four spokes, and a docking boom out to the right wall."""
    A.add(arc(c, R, 0, 360, 120))
    A.add(arc(c, 17.0, 0, 360, 40))
    for a in (45, 135, 225, 315):
        A.add([polar(c, 17.0, a), polar(c, R, a)])
    A.add([(c[0] + R, c[1]), (XMAX, c[1])])


def star5(c, R=27.0, r=11.5, rot=90.0):
    pts = []
    for k in range(10):
        pts.append(polar(c, R if k % 2 == 0 else r, rot + 36 * k))
    return pts + [pts[0]]


def constellation(A, stars):
    """Stars (54 mm across) joined in a chain by straight lines that run centre to centre and are
    cut at the star outlines. A star whose tip rests on the frame needs no other tie."""
    polys = [star5(c, R, 0.43 * R, rot) for c, R, rot in stars]
    for p in polys:
        A.add(p)
    cs = [c for c, _, _ in stars]
    for i in range(len(cs) - 1):
        d = unit(cs[i], cs[i + 1])
        t0 = max(ray_hits(cs[i], d, polys[i]))
        d2 = (-d[0], -d[1])
        t1 = max(ray_hits(cs[i + 1], d2, polys[i + 1]))
        A.add([(cs[i][0] + d[0] * t0, cs[i][1] + d[1] * t0),
               (cs[i + 1][0] + d2[0] * t1, cs[i + 1][1] + d2[1] * t1)])


def ry_inner(x):
    return 24.0 * math.sqrt(1 - (x / 105.0) ** 2)


def inside(p, poly):
    """Point in closed polygon."""
    x, y = p
    r = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            r = not r
    return r


def comet(A, c, R=32.0):
    """Round head, three tail lines fanning out to the left wall."""
    A.add(arc(c, R, 0, 360, 60))
    for a, drop in ((115, 18.0), (180, 2.0), (245, -10.0)):
        p = polar(c, R, a)
        A.add([p, (XMIN, p[1] + drop)])


def dart(A, c, heading, s=1.0):
    """Small interceptor: kite body, forward-swept wings. Returns local-to-world."""
    def T(pts):
        return place(pts, heading - 90.0, s, c)
    A.add(T([(0, 62), (22, 8), (22, -34), (0, -50), (-22, -34), (-22, 8), (0, 62)]))
    for g in (1, -1):
        A.add(T([(g * 22, 2), (g * 62, 40), (g * 62, -10), (g * 22, -34)]))
    return T


ROCKS = [(1.0, 0.86, 1.02, 0.9, 1.0, 0.8, 0.98, 0.92, 1.04), (0.92, 1.05, 0.84, 1.0, 0.95, 1.06, 0.82, 1.0),
         (1.04, 0.9, 1.0, 0.8, 1.02, 0.94, 1.0, 0.86, 0.96, 1.02)]


def asteroids(A, rocks):
    """Lumpy rocks drifting in from the left wall (cut off by it), each with one crater scooped
    from its edge. A rock clear of the wall trails two dust streaks to the rock before it."""
    last = None
    for k, (c, R, rot, crater) in enumerate(rocks):
        f = ROCKS[k % len(ROCKS)]
        P = [polar(c, R * f[i], rot + 360.0 * i / len(f)) for i in range(len(f))]
        for part in clip(P + [P[0]], in_frame):
            A.add(part)
        cc = polar(c, R * 0.98, crater)
        for part in clip(arc(cc, R * 0.48, 0, 360, 40), lambda p: inside(p, P) and in_frame(p)):
            A.add(part)
        if c[0] - 1.1 * R > XMIN:
            for dy in (-12.0, 12.0):
                o = (c[0], c[1] + dy)
                a = max(ray_hits(o, (-1.0, 0.0), P + [P[0]]))
                b = min(t for t in ray_hits(o, (-1.0, 0.0), last) if t > a + 1)
                A.add([(o[0] - a, o[1]), (o[0] - b, o[1])])
        last = P + [P[0]]


def tin_robot(A, x, y):
    """Toy-style tin robot on two stout legs: box head with mouth grille, chest dial, one claw up."""
    def T(pts):
        return place(pts, 0.0, 1.0, (x, y))
    for g in (-1, 1):
        A.add(T([(g * 14, 0), (g * 14, 20), (g * 22, 20), (g * 22, 62)]))
        A.add(T([(g * 62, 0), (g * 62, 20), (g * 44, 20), (g * 44, 62)]))
        A.add(T([(g * 22, 20), (g * 44, 20)]))
    A.add(T([(-54, 62), (-54, 144), (54, 144), (54, 62), (-54, 62)]))
    A.add(T([(-54, 90), (54, 90)]))
    A.add(T(arc((0, 90), 30, 0, 180, 24)))
    A.add(T([(0, 90), (12, 117.5)]))
    A.add(T([(0, 144), (0, 158)]))
    A.add(T([(-56, 158), (56, 158), (56, 228), (-56, 228), (-56, 158)]))
    for g in (-1, 1):
        A.add(T([(g * 13, 228), (g * 13, 200), (g * 39, 200), (g * 39, 228)]))
        A.add(T([(g * 56, 200), (g * 70, 200)]))
    A.add(T([(-56, 178), (56, 178)]))
    A.add(T([(54, 126), (84, 110), (84, 80)]))
    A.add(T([(70, 58), (70, 70), (84, 80), (98, 70), (98, 58)]))
    A.add(T([(-54, 126), (-94, 136), (-94, 166)]))
    A.add(T([(-110, 192), (-110, 180), (-94, 166), (-78, 180), (-78, 186)]))


def wheel_robot(A, x, y):
    """Slim robot balancing on one spoked wheel: egg body, one-eyed lozenge head."""
    def T(pts):
        return place(pts, 0.0, 1.0, (x, y))
    A.add(T(arc((0, 38), 38, 0, 360, 60)))
    for a in (45, 135):
        A.add(T([polar((0, 38), 38, a), polar((0, 38), 38, a + 180)]))
    A.add(T([(0, 76), (0, 88)]))
    A.add(T(ell((0, 122), 34, 34, 0, 360, 60)))
    A.add(T([(-34, 122), (34, 122)]))
    A.add(T([(0, 156), (0, 168)]))
    A.add(T([(0, 168), (54, 201), (0, 234), (-54, 201), (0, 168)]))
    A.add(T(arc((0, 201), 15, 0, 360, 30)))
    for g in (-1, 1):
        A.add(T([(g * 15, 201), (g * 54, 201)]))
        A.add(T([(g * 34, 122), (g * 58, 100), (g * 54, 70)]))


def dish(A, x, y):
    """Ground antenna: splayed legs, mast, tilted bowl with a feed horn."""
    def T(pts):
        return place(pts, 0.0, 1.0, (x, y))
    A.add(T([(-44, 0), (0, 80), (44, 0)]))
    A.add(T([(-22, 40), (22, 40)]))
    A.add(T([(0, 80), (0, 112)]))

    def B(pts):
        return place(pts, 28.0, 1.0, (x, y + 112))
    bowl = [(t, 46.0 * (t / 68.0) ** 2) for t in range(-68, 69, 4)]
    A.add(B(bowl + [(-68, 46)]))
    A.add(B([(-68, 46), (0, 92), (68, 46)]))
    A.add(B([(0, 92), (0, 116)]))


def strip(pts, w):
    """Closed outline of a bent limb of width w along pts."""
    L, Rr = [], []
    for i, p in enumerate(pts):
        ds = []
        if i:
            ds.append(unit(pts[i - 1], p))
        if i < len(pts) - 1:
            ds.append(unit(p, pts[i + 1]))
        nx, ny = -sum(d[1] for d in ds), sum(d[0] for d in ds)
        m = math.hypot(nx, ny)
        nx, ny = nx / m, ny / m
        k = w / 2 / (nx * -ds[0][1] + ny * ds[0][0])
        L.append((p[0] + nx * k, p[1] + ny * k))
        Rr.append((p[0] - nx * k, p[1] - ny * k))
    return L + Rr[::-1]


def walker(A, x, y, s=1.0):
    """Three-legged walking machine: domed pod on long bent legs. Returns its silhouettes."""
    def T(pts):
        return place(pts, 0.0, s, (x, y))
    pod = ell((0, 258), 104, 66, 0, 180, 60) + ell((0, 258), 104, 34, 180, 360, 60)[1:-1]
    legs = [strip(q, 19.0) for q in ([(-66, 246), (-132, 168), (-108, 16)], [(66, 246), (132, 168), (108, 16)],
                                     [(0, 236), (24, 128), (0, 16)])]
    feet = [[(fx - 34, 0), (fx - 20, 18), (fx + 20, 18), (fx + 34, 0)] for fx in (-108, 108, 0)]
    for lg in legs:
        for part in clip(lg + [lg[0]], lambda p: not inside(p, pod) and not any(inside(p, f) for f in feet)):
            A.add(T(part))
    for f in feet:
        A.add(T(f))
    A.add(T(pod + [pod[0]]))
    A.add(T([(-104, 258), (104, 258)]))
    win = ell((0, 258), 62, 40, 0, 180, 40)
    A.add(T(win))
    A.add(T([(0, 258), (0, 298)]))
    A.add(T([(0, 324), (0, 352)]))
    A.add(T(arc((0, 366), 14, -90, 270, 30)))
    return [T(pod)] + [T(lg) for lg in legs]


def moon(A, c, R, ground):
    """Cratered moon half risen behind the horizon."""
    above = lambda p: p[1] > ground(p[0])
    disc = lambda p: dist(p, c) < R
    for part in clip(arc(c, R, -60, 240, 200), above):
        A.add(part)
    big = polar(c, R * 0.78, 128)
    for part in clip(arc(big, 33.0, 0, 360, 60), lambda p: disc(p) and above(p)):
        A.add(part)
    small = (big[0] + 34.0, big[1] - 36.0)               # overlaps the big crater's rim
    for part in clip(arc(small, 23.0, 0, 360, 50), lambda p: dist(p, big) > 33.0):
        A.add(part)
    for part in clip(arc(polar(c, R, 176), 24.0, 0, 360, 50), lambda p: disc(p) and above(p)):
        A.add(part)
    shade = ell(c, 0.52 * R, R, 90, -60, 100)            # edge of the shadow side
    for part in clip(shade, above):
        A.add(part)


def city(A, ground):
    """Skyline on the horizon: one stepped outline with a spire, a dome and a needle."""
    g = lambda x: (x, ground(x))
    A.add([g(34), (34, 436), (78, 436), g(78)])
    A.add([(34, 436), (56, 474), (78, 436)])
    A.add([g(98), (98, 470), (112, 490), (112, 530), (112, 490), (126, 470), (126, 350), g(126)])
    A.add([(98, 440), (126, 440)])
    A.add([g(146), (146, 412)] + arc((181, 412), 35, 180, 0, 30)[1:] + [g(216)])
    A.add([(146, 412), (216, 412)])
    A.add([(181, 447), (181, 480)])
    A.add([g(236), (236, 452), (270, 478), (270, 400), g(270)])


CONSTELLATIONS = [
    # chains of (centre, outer radius, rotation); one tip of the first star rests on the frame
    [((40.0, 1085.0), 30.0, 180.0)],
    [((820.0, 575.0), 30.0, 0.0), ((745.0, 520.0), 30.0, 90.0)],
]


def horizon(x):
    return 352 + 5 * math.sin(2 * math.pi * x / 390 + 0.6) + 3 * math.sin(2 * math.pi * x / 170)


def ground(x):
    return 92 + 5 * math.sin(2 * math.pi * x / 520 + 1.0)


def build_picture():
    """Returns Art in design coordinates (viewer upright)."""
    A = Art()
    A.add([(XMAX, YMAX), (XMIN, YMAX), (XMIN, YMIN), (XMAX, YMIN), (XMAX, YMAX)], "wall")

    # ------------- sky
    planet(A)
    comet(A, (268.0, 1196.0))
    wheel_station(A, (776.0, 1186.0))

    # ------------- dogfight: a fighter fires on the saucer, an interceptor joins in
    FC, FH, FS = (270.0, 985.0), 8.0, 0.95
    T = fighter(A, FC, FH, FS)
    SC = (655.0, 1035.0)
    lens, dome, ST = saucer(A, SC)
    for loc, tgt in (((165, -18), (SC[0] - 70, SC[1] + 30)), ((-165, -18), (SC[0] - 70, SC[1] - 15))):
        tip = T([loc])[0]
        d = unit(tip, tgt)
        t = min(ray_hits(tip, d, lens) + ray_hits(tip, d, dome))
        A.add([tip, (tip[0] + d[0] * t, tip[1] + d[1] * t)])
    back = (-math.cos(FH * DEG), -math.sin(FH * DEG))
    for loc in ((20, -125), (-20, -125)):
        o = T([loc])[0]
        A.add([o, ray_to_frame(o, back)])
    DH = 158.0                                           # the interceptor comes in from the right wall
    DT = dart(A, (768.0, 878.0), DH)
    for loc in ((22, -34), (-22, -34)):
        o = DT([loc])[0]
        A.add([o, ray_to_frame(o, (-math.cos(DH * DEG), -math.sin(DH * DEG)))])

    # ------------- capital ship, held in the saucer's tractor beam
    CT, chull, hy = carrier(A, (430.0, 690.0))
    for xs, xl in ((-34.0, 115), (34.0, 255)):
        A.add([ST([(xs, -ry_inner(xs))])[0], CT([(xl, hy(xl))])[0]])
    for yc in (-52, 0, 52):
        o = CT([(300, yc)])[0]
        A.add([o, (XMAX, o[1])])

    mx = CT([(-30, hy(-30))])[0]                         # forward sensor mast
    A.add([mx, (mx[0], mx[1] + 44)])
    A.add(arc((mx[0], mx[1] + 62), 18.0, -90, 270, 40))
    asteroids(A, [((36.0, 826.0), 56.0, 180.0, 30.0), ((28.0, 706.0), 48.0, 10.0, 20.0),
                  ((48.0, 572.0), 58.0, 40.0, 60.0), ((218.0, 574.0), 42.0, 80.0, 60.0)])
    for spec in CONSTELLATIONS:
        constellation(A, spec)

    # ------------- ground scene
    n = 210
    xs = [XMIN + (XMAX - XMIN) * k / n for k in range(n + 1)]
    A.add([(x, ground(x)) for x in xs])
    tin_robot(A, 142.0, ground(142.0))
    wheel_robot(A, 312.0, ground(312.0))
    dish(A, 450.0, ground(450.0))
    sil = walker(A, 682.0, ground(682.0))
    for part in clip([(x, horizon(x)) for x in xs], lambda p: not any(inside(p, q) for q in sil)):
        A.add(part)
    moon(A, (415.0, 400.0), 112.0, horizon)
    city(A, horizon)
    return A


# ================================================================ planar graph
def snap_endpoints(polys, tol=0.9):
    cell = 20.0
    grid = defaultdict(list)
    for pid, (pts, _) in enumerate(polys):
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            for cx in range(int(min(a[0], b[0]) // cell) - 1, int(max(a[0], b[0]) // cell) + 2):
                for cy in range(int(min(a[1], b[1]) // cell) - 1, int(max(a[1], b[1]) // cell) + 2):
                    grid[(cx, cy)].append((pid, a, b))
    out = []
    for pid, (pts, tag) in enumerate(polys):
        pts = list(pts)
        for idx in (0, -1):
            p = pts[idx]
            best = None
            for qid, a, b in grid[(int(p[0] // cell), int(p[1] // cell))]:
                if qid == pid:
                    continue
                ex, ey = b[0] - a[0], b[1] - a[1]
                L2 = ex * ex + ey * ey
                if L2 < 1e-12:
                    continue
                t = max(0.0, min(1.0, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / L2))
                q = (a[0] + ex * t, a[1] + ey * t)
                d = dist(p, q)
                if d < tol and (best is None or d < best[0]):
                    best = (d, q)
            if best:
                pts[idx] = best[1]
        out.append((pts, tag))
    return out


def planarize(polys):
    """Cut every polyline at every crossing/touch; returns vertex coordinates and edges."""
    polys = snap_endpoints(polys)
    segs = []
    for pts, tag in polys:
        for a, b in zip(pts, pts[1:]):
            if dist(a, b) > 1e-6:
                segs.append([a, b, tag, []])
    cell = 10.0
    grid = defaultdict(list)
    for i, (a, b, _, _) in enumerate(segs):
        for cx in range(int(min(a[0], b[0]) // cell), int(max(a[0], b[0]) // cell) + 1):
            for cy in range(int(min(a[1], b[1]) // cell), int(max(a[1], b[1]) // cell) + 1):
                grid[(cx, cy)].append(i)
    seen = set()
    for cellsegs in grid.values():
        for ii in range(len(cellsegs)):
            for jj in range(ii + 1, len(cellsegs)):
                i, j = cellsegs[ii], cellsegs[jj]
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                a, b, _, _ = segs[i]
                c, d, _, _ = segs[j]
                rx, ry = b[0] - a[0], b[1] - a[1]
                sx, sy = d[0] - c[0], d[1] - c[1]
                den = rx * sy - ry * sx
                if abs(den) < 1e-12:
                    continue
                qx, qy = c[0] - a[0], c[1] - a[1]
                t = (qx * sy - qy * sx) / den
                u = (qx * ry - qy * rx) / den
                et = 0.05 / math.hypot(rx, ry)
                eu = 0.05 / math.hypot(sx, sy)
                if -et <= t <= 1 + et and -eu <= u <= 1 + eu:
                    if 1e-9 < t < 1 - 1e-9:
                        segs[i][3].append(t)
                    if 1e-9 < u < 1 - 1e-9:
                        segs[j][3].append(u)
    verts, vgrid = [], {}

    def vid(p):
        kx, ky = int(round(p[0] / 0.25)), int(round(p[1] / 0.25))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for v in vgrid.get((kx + dx, ky + dy), ()):
                    if dist(verts[v], p) < 0.2:
                        return v
        verts.append(p)
        vgrid.setdefault((kx, ky), []).append(len(verts) - 1)
        return len(verts) - 1

    edges = {}
    for a, b, tag, ts in segs:
        ts = sorted(set(ts))
        pts = [a] + [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in ts] + [b]
        ids = [vid(p) for p in pts]
        for u, v in zip(ids, ids[1:]):
            if u == v:
                continue
            key = (min(u, v), max(u, v))
            if key not in edges or tag == "wall":
                edges[key] = tag
    return verts, [(u, v, tag) for (u, v), tag in edges.items()]


def components(n, edges):
    par = list(range(n))

    def f(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for u, v, _ in edges:
        par[f(u)] = f(v)
    comp = defaultdict(list)
    for v in range(n):
        comp[f(v)].append(v)
    return list(comp.values())


def euler_route(verts, edges, start):
    """Closed walk from start over every edge; edges walked a second time are exact retraces.
    Returns [(point, tag)] aligned with the route's moves: list of (a, b, tag)."""
    n = len(verts)
    base = [(u, v) for u, v, _ in edges]
    tags = [t for _, _, t in edges]
    lens = [dist(verts[u], verts[v]) for u, v in base]
    adj = defaultdict(list)
    for e, (u, v) in enumerate(base):
        adj[u].append((e, v))
        adj[v].append((e, u))
    odd = [v for v in range(n) if len(adj[v]) % 2 == 1]

    def dijkstra(src):
        D = {src: 0.0}
        pred = {}
        h = [(0.0, src)]
        while h:
            d, v = heapq.heappop(h)
            if d > D.get(v, 1e18):
                continue
            for e, w in adj[v]:
                nd = d + lens[e]
                if nd < D.get(w, 1e18):
                    D[w] = nd
                    pred[w] = (v, e)
                    heapq.heappush(h, (nd, w))
        return D, pred
    info = {v: dijkstra(v) for v in odd}
    # greedy pairing, then pair-swap improvement
    left = list(odd)
    pairs = []
    while left:
        a = left.pop(0)
        b = min(left, key=lambda x: info[a][0][x])
        left.remove(b)
        pairs.append([a, b])
    improved = True
    while improved:
        improved = False
        for i in range(len(pairs)):
            for j in range(i + 1, len(pairs)):
                a, b = pairs[i]
                c, d = pairs[j]
                cur = info[a][0][b] + info[c][0][d]
                for p, q in (((a, c), (b, d)), ((a, d), (b, c))):
                    new = info[p[0]][0][p[1]] + info[q[0]][0][q[1]]
                    if new < cur - 1e-9:
                        pairs[i], pairs[j] = list(p), list(q)
                        improved = True
                        break
    allv = list(base)
    owner = list(range(len(base)))
    dup_len = 0.0
    for a, b in pairs:
        pred = info[a][1]
        v = b
        while v != a:
            pv, e = pred[v]
            allv.append(base[e])
            owner.append(e)
            dup_len += lens[e]
            v = pv
    adj2 = defaultdict(list)
    for e, (u, v) in enumerate(allv):
        adj2[u].append((e, v))
        adj2[v].append((e, u))
    used = [False] * len(allv)
    ptr = defaultdict(int)
    stack = [(start, None)]
    circuit = []
    while stack:
        v, e = stack[-1]
        lst = adj2[v]
        while ptr[v] < len(lst) and used[lst[ptr[v]][0]]:
            ptr[v] += 1
        if ptr[v] == len(lst):
            circuit.append((v, e))
            stack.pop()
        else:
            e2, w = lst[ptr[v]]
            used[e2] = True
            stack.append((w, e2))
    circuit.reverse()
    walked = set()
    moves = []
    for (v0, _), (v1, e) in zip(circuit, circuit[1:]):
        b = owner[e]
        tag = "retrace" if b in walked else tags[b]
        walked.add(b)
        moves.append((verts[v0], verts[v1], tag))
    assert len(walked) == len(base), "route misses edges"
    return moves, dup_len


def picture_route():
    A = build_picture()
    verts, edges = planarize(A.polys)
    comps = components(len(verts), edges)
    if len(comps) != 1:
        for c in comps:
            xs = [verts[v][0] for v in c]
            ys = [verts[v][1] for v in c]
            print(f"  component {len(c)} vertices  x {min(xs):.0f}..{max(xs):.0f} y {min(ys):.0f}..{max(ys):.0f}")
        raise SystemExit("picture is not one connected line drawing")
    corner = (XMAX, YMIN)          # after orient() this is (XMIN, YMAX), where the comb ends
    start = min(range(len(verts)), key=lambda v: dist(verts[v], corner))
    assert dist(verts[start], corner) < 0.3
    moves, dup = euler_route(verts, edges, start)
    return verts, edges, moves, dup


def route_points(moves):
    pts = [moves[0][0]]
    for a, b, t in moves:
        assert dist(pts[-1], a) < 1e-9
        pts.append(b)
    return pts


# ============================================================== reading back
STEP = re.compile(r"^G1 X(-?\d+\.\d+) Y(-?\d+\.\d+)$")


def read_job():
    """Blocks of the written job in order: ("call", name) or ("moves", points)."""
    blocks = []
    with open(GCODE) as fh:
        for line in fh.read().splitlines():
            if line.startswith(";"):
                continue
            if line.startswith("$SD/Run=/"):
                blocks.append(("call", line[9:]))
                continue
            m = STEP.match(line)               # refuses F words, G0 and anything else
            if not m:
                raise SystemExit(f"unexpected line in {GCODE}: {line}")
            if not blocks or blocks[-1][0] != "moves":
                blocks.append(("moves", []))
            blocks[-1][1].append((float(m.group(1)), float(m.group(2))))
    return blocks


def on_wall(a, b, tol=0.01):
    return any(abs(a[k] - w) < tol and abs(b[k] - w) < tol
               for k, w in ((0, XMIN), (0, XMAX), (1, YMIN), (1, YMAX)))


def stray_check(pts, verts, edges):
    """Every sampled point of the picture as written, turned back to design coordinates, must lie
    on an art or wall edge of the line drawing."""
    cell = 10.0
    grid = defaultdict(list)
    for u, v, _ in edges:
        a, b = verts[u], verts[v]
        for cx in range(int(min(a[0], b[0]) // cell) - 1, int(max(a[0], b[0]) // cell) + 2):
            for cy in range(int(min(a[1], b[1]) // cell) - 1, int(max(a[1], b[1]) // cell) + 2):
                grid[(cx, cy)].append((a, b))

    def near(p):
        best = 1e9
        for a, b in grid.get((int(p[0] // cell), int(p[1] // cell)), ()):
            ex, ey = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / (ex * ex + ey * ey)))
            best = min(best, math.hypot(p[0] - a[0] - ex * t, p[1] - a[1] - ey * t))
        return best
    worst, checked, bad = 0.0, 0, 0
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(dist(a, b)))
        for k in range(n + 1):
            d = near((XMIN + XMAX - a[0] - (b[0] - a[0]) * k / n, YMIN + YMAX - a[1] - (b[1] - a[1]) * k / n))
            worst = max(worst, d)
            checked += 1
            bad += d > 0.5
    return worst, checked, bad


def report(verts, edges, art_moves):
    blocks = read_job()
    calls = [w for k, w in blocks if k == "call"]
    path, links, pos = [], [], None
    for i, (kind, what) in enumerate(blocks):
        pts = bg.from_gcode(os.path.join(OUT_GCODE, what)) if kind == "call" else what
        if not pts:
            continue                                  # Setup.gcode has no moves
        if pos is not None:
            links.append((pos, pts[0]))
        if kind == "moves" and i < len(blocks) - 1:
            links += list(zip(pts, pts[1:]))
        path += pts
        pos = pts[-1]
    picture = blocks[-1][1]
    off_links = sum(1 for a, b in links if dist(a, b) > 1e-6 and not on_wall(a, b))
    length = path_len(path)
    out = sum(1 for x, y in path if not (XMIN - 1e-3 <= x <= XMAX + 1e-3 and YMIN - 1e-3 <= y <= YMAX + 1e-3))
    worst, checked, bad = stray_check(picture, verts, edges)
    by = defaultdict(float)
    for a, b, t in art_moves:
        by[t] += dist(a, b)
    proc = subprocess.run([sys.executable, ANALYZE, GCODE], capture_output=True, text=True)
    lines = [
        "StarWars.gcode - report (read back from patterns/StarWars.gcode and the files it calls)", "",
        f"calls: {', '.join(calls)}",
        f"moves: {len(path)} in all, {len(picture)} of them the picture",
        f"path length: {length/1000:.1f} m in all, picture {path_len(picture)/1000:.1f} m",
        f"estimated time at F{FEED}: {length/FEED:.0f} min = {length/FEED/60:.2f} h, picture {path_len(picture)/FEED:.0f} min",
        f"points outside X {XMIN:g}..{XMAX:g} Y {YMIN:g}..{YMAX:g}: {out}",
        "F words, G0 or other commands in the job file: 0 (the reader stops on any)",
        f"links between parts: {len(links)} moves, off the walls: {off_links}",
        "picture by kind: " + ", ".join(f"{k} {by[k]/1000:.2f} m" for k in ("art", "wall", "retrace"))
        + f"; kinds present: {sorted(by)}",
        f"stray check: {checked} picture points, farther than 0.5 mm from any art/wall line: {bad}, worst {worst:.3f} mm",
        "", f"analyze.py exit code {proc.returncode}", (proc.stdout + proc.stderr).rstrip()]
    with open(REPORT, "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def picture_only(folder):
    _, _, moves, dup = picture_route()
    pic = orient(route_points(moves))
    save_grey(os.path.join(folder, "pic.png"), *render_values(pic, 1.0, pic[0]))
    print(f"route {path_len(pic)/1000:.1f} m, retrace {dup/1000:.1f} m")


def elements_only(folder):
    """The ground-scene and small elements drawn alone, spread out at double size."""
    A = Art()
    flat = lambda x: 0.0
    for draw, c in ((lambda B: tin_robot(B, 0, 0), (220, 60)), (lambda B: wheel_robot(B, 0, 0), (600, 60)),
                    (lambda B: dish(B, 0, 0), (190, 600)), (lambda B: walker(B, 0, 0, 0.72), (600, 600)),
                    (lambda B: dart(B, (0, 0), 90), (200, 1250)),
                    (lambda B: moon(B, (0, 0), 100, lambda x: -35.0), (600, 1260))):
        B = Art()
        draw(B)
        for pts, _ in B.polys:
            A.add([(c[0] + 1.9 * x, c[1] + 1.9 * y) for x, y in pts])
    from PIL import Image, ImageDraw
    im = Image.new("L", (860, 1500), 150)
    g = ImageDraw.Draw(im)
    for pts, _ in A.polys:
        g.line([(x, 1495 - y) for x, y in pts], fill=40, width=14)
    im.save(os.path.join(folder, "elements.png"))


def main():
    for flag, run in (("--picture", picture_only), ("--elements", elements_only)):
        if flag in sys.argv:
            return run(sys.argv[sys.argv.index(flag) + 1])
    verts, edges, art_moves, _ = picture_route()
    picture = orient(route_points(art_moves))
    parts = [(bg.hilbert(), "Clean_Hilbert"), (bg.comb_horizontal(), "Comb_Horizontal"), (picture, None)]
    full, segs = bg.assemble(parts)
    finish(NAME, full, [
        "Generic space-adventure picture: ringed planet, comet, wheel station, two fighters, saucer,",
        "capital ship, asteroids, stars, city and cratered moon on the horizon, two robots, dish, walker.",
        "Calls Clean_Hilbert, Comb_Horizontal on the card, then draws the picture. One job."], segments=segs)
    report(verts, edges, art_moves)


if __name__ == "__main__":
    sys.exit(main())
