"""Christmas countdown: one self-contained job per day, 6-25 December.

Each file  patterns/Advent_MMDD.gcode  is  cleaning pass -> optional comb -> picture.
The picture is a Christmas motif above a shelf line with the days-left numeral below it.

usage: python make_advent.py            build all 20 jobs + previews + contact sheets
       python make_advent.py --draft    pictures only (no backgrounds), contact sheets only
       python make_advent.py 1206 1212  build just these days
"""
import math
import os
import sys

import make_backgrounds as bg
import make_christmas as xmas
import make_patterns as mp
from sandlib import (CX, H, HERE, OUT_PNG, W, XMAX, XMIN, YMAX, YMIN, _png, dist, finish, orient,
                     render_values, save_grey)

TAU = 2 * math.pi
SHELF = 520.0
DEG = math.pi / 180


# ----------------------------------------------------------------- geometry
def tf(pts, dx=0.0, dy=0.0, s=1.0, a=0.0, mirror=False):
    """Mirror (x -> -x), scale, rotate by a (radians), then translate."""
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for x, y in pts:
        if mirror:
            x = -x
        x, y = x * s, y * s
        out.append((dx + x * ca - y * sa, dy + x * sa + y * ca))
    return out


def arc(cx, cy, r, a0, a1, n=None):
    """Arc in degrees from a0 to a1 (either direction), both ends included."""
    if n is None:
        n = max(4, int(abs(a1 - a0) * DEG * r / 8))
    return [(cx + r * math.cos((a0 + (a1 - a0) * k / n) * DEG),
             cy + r * math.sin((a0 + (a1 - a0) * k / n) * DEG)) for k in range(n + 1)]


def polar(c, fn, a0, a1, n=360):
    """Closed/open polar curve r = fn(angle in radians) around c, angles in degrees."""
    out = []
    for k in range(n + 1):
        a = (a0 + (a1 - a0) * k / n) * DEG
        r = fn(a)
        out.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return out


def smooth(pts, rounds=2):
    """Corner-cutting that keeps the two end points."""
    for _ in range(rounds):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        out.append(pts[-1])
        pts = out
    return pts


def bezier(p0, p1, p2, n=30):
    """Quadratic curve from p0 to p2, pulled toward p1."""
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in (k / n for k in range(n + 1))]


def petal(angle_deg, L, w, n=40):
    """Teardrop loop from the origin and back, pointing along angle."""
    local = [(L * math.sin(math.pi * k / n), w / 2 * math.sin(TAU * k / n)) for k in range(n + 1)]
    return tf(local, a=angle_deg * DEG)


def at(pts, p):
    """Move a path by the vector p."""
    return [(x + p[0], y + p[1]) for x, y in pts]


def offset(pts, d):
    """Parallel curve at distance d to the left of an open polyline."""
    def nrm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1e-9
        return (-dy / L, dx / L)

    out = []
    for i, p in enumerate(pts):
        n1 = nrm(pts[i - 1], p) if i > 0 else None
        n2 = nrm(p, pts[i + 1]) if i < len(pts) - 1 else None
        n1 = n1 or n2
        n2 = n2 or n1
        cross = n1[0] * n2[1] - n1[1] * n2[0]
        if n1[0] * n2[0] + n1[1] * n2[1] < 0.2 and cross * d <= 0:
            # outside of a sharp turn: square it off
            out.append((p[0] + d * n1[0], p[1] + d * n1[1]))
            out.append((p[0] + d * n2[0], p[1] + d * n2[1]))
        elif n1[0] * n2[0] + n1[1] * n2[1] < 0.2:
            # inside of a sharp turn: one mitre point, kept from running away
            bx, by = n1[0] + n2[0], n1[1] + n2[1]
            L = math.hypot(bx, by) or 1e-9
            m = min(2 * abs(d) / L, 3 * abs(d)) * (1 if d > 0 else -1)
            out.append((p[0] + bx / L * m, p[1] + by / L * m))
        else:
            bx, by = n1[0] + n2[0], n1[1] + n2[1]
            k = d / ((bx * bx + by * by) / 2)
            out.append((p[0] + bx * k, p[1] + by * k))
    return out


def band(stroke, d):
    """Outline of a stroke thickened to 2*d: a closed loop."""
    fwd = offset(stroke, d)
    return fwd + offset(stroke, -d)[::-1] + [fwd[0]]


def rotate_loop(loop, idx):
    """The same closed loop, started (and ended) at point number idx."""
    body = loop[:-1]
    body = body[idx:] + body[:idx]
    return body + [body[0]]


def scallop_circle(c, r, bump, count, start_deg):
    """Closed circle with scallops; starts and ends at start_deg on a cusp."""
    return polar(c, lambda a: r + bump * abs(math.sin(count / 2 * (a - start_deg * DEG))),
                 start_deg, start_deg + 360, 360)


def flake_arm(c, ang, r, barbs):
    """One snowflake arm from the centre c to its tip; barbs = ((fraction along, length), ...)."""
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [c]
    for frac, bl in barbs:
        p = (c[0] + r * frac * ca, c[1] + r * frac * sa)
        pts.append(p)
        for s in (1, -1):
            a = ang + s * 55 * DEG
            pts += [(p[0] + r * bl * math.cos(a), p[1] + r * bl * math.sin(a)), p]
    pts.append((c[0] + r * ca, c[1] + r * sa))
    return pts


BARBS3 = ((0.30, 0.26), (0.52, 0.34), (0.76, 0.22))
BARBS2 = ((0.45, 0.36), (0.72, 0.26))


def flake(c, r, barbs=BARBS2, start_deg=90, inner=0.0):
    """Six-armed snowflake that starts and ends at the tip of the arm at start_deg."""
    s = start_deg * DEG
    first = flake_arm(c, s, r, barbs)
    pts = first[::-1]
    for k in range(1, 6):
        pts += flake_arm(c, s + k * TAU / 6, r, barbs) + [c]
    if inner:
        for k in range(6):
            a = s + TAU / 12 + k * TAU / 6
            pts += [(c[0] + inner * math.cos(a), c[1] + inner * math.sin(a)), c]
    pts.append(first[-1])
    return pts


def star_loop(c, R, ratio=0.42, rays=0.0, small_rays=0.0, skip_top_ray=True):
    """Five-point star outline from its top point and back, optionally with rays."""
    pts = []
    for k in range(11):
        a = (90 + 36 * k) * DEG
        rad = R if k % 2 == 0 else R * ratio
        p = (c[0] + rad * math.cos(a), c[1] + rad * math.sin(a))
        pts.append(p)
        ray = rays if k % 2 == 0 else small_rays
        if ray and not (skip_top_ray and k in (0, 10)):
            pts += [(c[0] + (rad + ray) * math.cos(a), c[1] + (rad + ray) * math.sin(a)), p]
    return pts


# ------------------------------------------------------------------ numerals
def _uarc(cx, cy, r, a0, a1):
    return arc(cx, cy, r, a0, a1, n=28)


def _six():
    return bezier((0.85, 1.6), (0.15, 1.5), (0.06, 0.48), 16) + _uarc(0.5, 0.48, 0.44, 180, 540)[1:]


DIGITS = {
    "0": [(0.5 + 0.42 * math.cos((90 + 9 * k) * DEG), 0.8 + 0.8 * math.sin((90 + 9 * k) * DEG)) for k in range(41)],
    "1": [(0.22, 1.22), (0.55, 1.6), (0.55, 0.0)],
    "2": _uarc(0.5, 1.15, 0.45, 165, -45) + [(0.05, 0.0), (0.95, 0.0)],
    "3": _uarc(0.47, 1.2, 0.4, 150, -90) + _uarc(0.47, 0.4, 0.4, 90, -150)[1:],
    "4": [(0.78, 0.0), (0.78, 1.6), (0.03, 0.5), (1.0, 0.5)],
    "5": [(0.9, 1.6), (0.18, 1.6), (0.14, 0.95)] + _uarc(0.45, 0.5, 0.5, 115, -140),
    "6": _six(),
    "7": [(0.05, 1.6), (0.95, 1.6), (0.38, 0.0)],
    "8": _uarc(0.5, 1.2, 0.38, 270, 630) + _uarc(0.5, 0.42, 0.40, 90, -270)[1:],
    "9": [(1 - x, 1.6 - y) for x, y in _six()],
}


def digit_loop(ch, cx, y_top, unit=235.0, half=16.0):
    """Bold outlined digit as a closed loop starting at its highest point."""
    stroke = [(cx - unit / 2 + ux * unit, y_top - half - 1.6 * unit + uy * unit) for ux, uy in DIGITS[ch]]
    loop = band(stroke, half)
    top = max(range(len(loop) - 1), key=lambda i: loop[i][1])
    return rotate_loop(loop, top)


def numeral(text):
    """[(x on the shelf, loop)] for each digit, hanging 35 mm below the shelf."""
    centres = [CX] if len(text) == 1 else [CX - 145, CX + 145]
    out = []
    for ch, cx in zip(text, centres):
        loop = digit_loop(ch, cx, SHELF - 35)
        out.append((loop[0][0], loop))
    return out


# ------------------------------------------------------------------- framing
def compose(number, hang=(), stand=()):
    """Frame, hanging motifs from the top edge, standing motifs on the shelf, numeral below it."""
    pts = [(XMIN, YMIN), (XMIN, YMAX)]
    for x, path in sorted(hang, key=lambda h: h[0]):
        pts += [(x, YMAX)] + path + [(x, YMAX)]
    pts += [(XMAX, YMAX), (XMAX, YMIN), (XMIN, YMIN), (XMIN, SHELF)]
    for path in sorted(stand, key=lambda p: p[0][0]):
        pts += path
    pts += [(XMAX, SHELF)]
    for x, loop in sorted(numeral(str(number)), reverse=True):
        pts += [(x, SHELF)] + loop + [(x, SHELF)]
    pts += [(XMIN, SHELF)]
    return orient(pts)


# -------------------------------------------------------------------- motifs
def m_snowflake(n):
    return compose(n, hang=[(CX, flake((CX, 1005), 325, BARBS3, inner=120))])


def m_candy_canes(n):
    def cane(base_x, lean_deg, mirror):
        stroke = [(0, 0), (0, 200), (0, 400), (0, 600), (0, 700)] + arc(100, 700, 100, 180, 0)[1:] + [(200, 640)]
        fwd, back = offset(stroke, 26), offset(stroke, -26)
        loop = list(fwd)
        for i in range(len(back) - 1, -1, -1):          # come back down the other side, adding stripes
            loop.append(back[i])
            if i % 4 == 2 and i + 3 < len(fwd):
                loop += [fwd[i + 3], back[i]]
        loop.append(fwd[0])
        return tf(loop, dx=base_x, dy=SHELF, a=lean_deg * DEG, mirror=mirror)
    # finer sampling on the straight part so the stripes are evenly spread
    return compose(n, stand=[cane(CX - 150, -20, False), cane(CX + 150, 20, True)])


def m_holly(n):
    J = (CX, 955.0)

    def leaf(angle_deg, L=335.0, Wd=175.0):
        local = []
        for k in range(161):
            t = math.pi + TAU * k / 160
            m = 1 - 0.3 * abs(math.sin(4 * t))
            local.append((L / 2 * math.cos(t) + L / 2, Wd / 2 * math.sin(t) * m))
        return tf(local, dx=J[0], dy=J[1], a=angle_deg * DEG)

    def tip(angle_deg, L=335.0):
        return (J[0] + L * math.cos(angle_deg * DEG), J[1] + L * math.sin(angle_deg * DEG))

    pts = [tip(90), J] + leaf(90)
    for a in (205, 335):
        pts += leaf(a) + [tip(a), J]
    for b in (270, 150, 30):
        c = (J[0] + 36 * math.cos(b * DEG), J[1] + 36 * math.sin(b * DEG))
        pts += arc(c[0], c[1], 36, b + 180, b + 540)
    pts += [tip(90)]
    return compose(n, hang=[(CX, pts)])


def m_bell(n):
    A = (CX, 1290.0)

    def profile(scale):
        right = []
        for k in range(41):
            s = k / 40
            hw = 190 * math.sin(s * math.pi / 2) ** 0.6 + 75 * s ** 6
            right.append((hw * scale, -420 * s * scale))
        return right

    right = profile(1.0)
    left = [(-x, y) for x, y in right[::-1]]
    clapper = arc(0, -420 - 46, 46, 90, 450)
    outer = right + [(0, -420)] + clapper + left
    inner_r = profile(0.78)
    inner = [(0, -55)] + [(x, y - 55) for x, y in inner_r[1:]] + [(-x, y - 55) for x, y in inner_r[::-1][:-1]] + [(0, -55)]
    bow = petal(150, 160, 120) + petal(30, 160, 120)
    pts = [(0, 0)] + bow + outer + inner + [(0, 0)]
    return compose(n, hang=[(CX, at(pts, A))])


def m_stocking(n):
    foot = smooth([(95, -95), (95, -330), (250, -400), (300, -470), (290, -540), (230, -580), (60, -580),
                   (-60, -570), (-110, -520), (-95, -430), (-95, -95)])
    cuff = [(110, -95)]
    for x in (55, 0, -55):
        cuff += [(x, -95), (x, 0), (x, -95)]
    cuff += [(-110, -95), (110, -95)]
    local = [(0, 0), (110, 0)] + cuff + foot + [(-110, -95), (-110, 0), (0, 0)]
    return compose(n, hang=[(310, tf(local, dx=310, dy=1385, s=1.3))])


def m_candle(n):
    halo_c = (0.0, 598.0)
    halo = polar(halo_c, lambda a: 118 + 12 * math.cos(14 * (a + math.pi / 2) + math.pi), -90, 270, 360)
    flame = []
    for k in range(61):
        t = TAU * k / 60
        flame.append((62 * math.sin(t) * (0.35 + 0.65 * (1 + math.cos(t)) / 2), 520 + 170 * (1 - math.cos(t)) / 2))
    right = [(60, 480)]
    for y in (400, 300, 200, 100):
        right += [(60, y), (-60, y + 60), (60, y)]
    local = ([(-180, 0), (-180, 40), (-60, 60), (-60, 480), (0, 480)] + halo + [(0, 480)] + flame + [(0, 480)]
             + right + [(60, 60), (180, 40), (180, 0)])
    return compose(n, stand=[tf(local, dx=CX, dy=SHELF, s=1.12)])


def m_gift(n):
    bow = petal(150, 235, 175) + petal(30, 235, 175) + petal(250, 120, 70) + petal(290, 120, 70)
    local = ([(-260, 0), (-260, 420), (-285, 420), (-285, 515), (-35, 515), (-35, 0), (35, 0), (35, 515), (0, 515)]
             + at(bow, (0, 515))
             + [(35, 515), (285, 515), (285, 420), (-260, 420), (260, 420), (260, 0)])
    return compose(n, stand=[at(local, (CX, SHELF))])


def m_bauble(n):
    c, r = (CX, 1030.0), 250.0

    def P(deg):
        return (c[0] + r * math.cos(deg * DEG), c[1] + r * math.sin(deg * DEG))

    wave = []
    (xl, y1), (xr, _) = P(160), P(20)
    for k in range(81):
        u = k / 80
        wave.append((xl + (xr - xl) * u, y1 + 20 * math.sin(8 * math.pi * u)))
    zig = []
    (xr2, y2), (xl2, _) = P(-20), P(200)
    for k in range(19):
        u = k / 18
        zig.append((xr2 + (xl2 - xr2) * u, y2 + (0 if k in (0, 18) else (24 if k % 2 else -24))))
    cap = [(CX, 1325), (CX + 35, 1325), (CX + 35, 1282), (CX - 35, 1282), (CX - 35, 1325), (CX, 1325), (CX, 1280)]
    pts = (cap + arc(c[0], c[1], r, 90, 160) + wave + arc(c[0], c[1], r, 20, -20) + zig
           + arc(c[0], c[1], r, 200, 340) + arc(c[0], c[1], r, -20, 90) + [(CX, 1325)])
    return compose(n, hang=[(CX, pts)])


def m_mittens(n):
    hand = smooth([(80, -70), (95, -200), (90, -300), (40, -360), (-40, -360), (-90, -300), (-95, -200),
                   (-150, -190), (-185, -130), (-150, -85), (-95, -110), (-80, -70)])
    cuff = [(70, -70)]
    for x in (35, 0, -35):
        cuff += [(x, -70), (x, 0), (x, -70)]
    cuff += [(-70, -70), (70, -70)]
    local = [(0, 0), (70, 0)] + cuff + hand + [(-70, -70), (-70, 0), (0, 0)]
    a = tf(local, dx=195, dy=1340, s=1.3, mirror=True)
    b = tf(local, dx=665, dy=1215, s=1.3)
    return compose(n, hang=[(195, a), (665, b)])


def m_snowman(n):
    c1, r1, c2, r2, c3, r3 = (0, 165), 165, (0, 455), 125, (0, 670), 90

    def P(c, r, deg):
        return (c[0] + r * math.cos(deg * DEG), c[1] + r * math.sin(deg * DEG))

    def arm(deg, sx):
        p = P(c2, r2, deg)
        e = (p[0] + sx * 150, p[1] + 75)
        return [p, e, (e[0] + sx * 40, e[1] + 45), e, (e[0] + sx * 50, e[1] - 8), e, p]

    nose = [P(c3, r3, 0), (P(c3, r3, 0)[0] + 70, P(c3, r3, 0)[1] - 8), P(c3, r3, 0)]
    hat = [(0, 760), (-115, 760), (-75, 760), (-75, 870), (75, 870), (75, 760), (115, 760), (0, 760)]
    local = (arc(*c1, r1, -90, 90) + arc(*c2, r2, -90, 20) + arm(20, 1) + arc(*c2, r2, 20, 90)
             + arc(*c3, r3, -90, 0) + nose + arc(*c3, r3, 0, 90) + hat + arc(*c3, r3, 90, 270)
             + arc(*c2, r2, 90, 160) + arm(160, -1) + arc(*c2, r2, 160, 270) + arc(*c1, r1, 90, 270))
    return compose(n, stand=[at(local, (CX, SHELF))])


def m_gingerbread(n):
    half = [(-170, 0), (-195, 70), (-125, 300), (-135, 360), (-265, 405), (-305, 455), (-285, 505), (-235, 515),
            (-110, 480), (-70, 515)]
    left = smooth(half)
    right = [(-x, y) for x, y in left[::-1]]
    head = arc(0, 640, 135, 241, -61)
    legs = smooth([(170, 0), (55, 0), (0, 235), (-55, 0), (-170, 0)], 1)
    local = left + head[1:-1] + right + legs[1:]
    return compose(n, stand=[tf(local, dx=CX, dy=SHELF, s=1.1)])


def m_wreath(n):
    c = (CX, 985.0)
    outer = scallop_circle(c, 300, 22, 18, 90)
    lobes, strands = 11, 3
    braid = polar(c, lambda a: 235 + 38 * math.sin((lobes + 1 / strands) * (a - math.pi / 2)), 90, 90 + 360 * strands, 1100)
    inner = polar(c, lambda a: 168 - 18 * abs(math.sin(7 * (a - math.pi / 2))), 90, 450, 360)
    top = (c[0], c[1] + 300)
    bow = at(petal(205, 185, 125) + petal(335, 185, 125) + petal(255, 150, 60) + petal(285, 150, 60), top)
    return compose(n, hang=[(CX, outer + braid + inner + [top] + bow)])


def m_lights(n):
    def swag(x0, x1, y0, sag=120.0, bulbs=6):
        marks = sorted([k / 60 for k in range(61)] + [(k + 0.5) / bulbs for k in range(bulbs)])
        bulb_at = {(k + 0.5) / bulbs for k in range(bulbs)}
        out = []
        for u in marks:
            p = (x0 + (x1 - x0) * u, y0 - sag * 4 * u * (1 - u))
            out.append(p)
            if u in bulb_at:
                q = (p[0], p[1] - 18)
                out += [q] + at(petal(-90, 105, 82), q) + [p]
        return out

    pts = [(XMIN, YMIN), (XMAX, YMIN), (XMAX, YMAX), (XMIN, YMAX), (XMIN, 1380)]
    pts += swag(XMIN, XMAX, 1380) + [(XMAX, 1090)] + swag(XMAX, XMIN, 1090) + [(XMIN, 800)] + swag(XMIN, XMAX, 800)
    pts += [(XMAX, SHELF)]
    for x, loop in sorted(numeral(str(n)), reverse=True):
        pts += [(x, SHELF)] + loop + [(x, SHELF)]
    pts += [(XMIN, SHELF)]
    return orient(pts)


def m_angel(n):
    def wing(deg):
        return petal(deg, 330, 240) + petal(deg, 225, 150)

    halo = [(0, 580), (0, 600)] + [(85 * math.cos((-90 + 9 * k) * DEG), 625 + 25 * math.sin((-90 + 9 * k) * DEG)) for k in range(41)] + [(0, 580)]
    local = ([(-190, 0), (-25, 430)] + at(wing(155), (-25, 430)) + [(0, 430)] + arc(0, 505, 75, 270, 90) + halo
             + arc(0, 505, 75, 90, -90) + [(25, 430)] + at(wing(25), (25, 430)) + [(190, 0)])
    return compose(n, stand=[tf(local, dx=CX, dy=SHELF, s=1.2)])


def m_star(n):
    c = (CX, 1000.0)
    pts = star_loop(c, 290, rays=95, small_rays=55)
    for k in (0.68, 0.38):
        pts += star_loop(c, 290 * k)
    pts += [(c[0], c[1] + 290)]
    return compose(n, hang=[(CX, pts)])


def m_reindeer(n):
    def P(deg):
        a = deg * DEG
        return (125 * (1 + 0.22 * math.sin(a)) * math.cos(a), 300 + 185 * math.sin(a))

    def run(a0, a1):
        k = max(2, int(abs(a1 - a0) / 4))
        return [P(a0 + (a1 - a0) * i / k) for i in range(k + 1)]

    def antler(deg, sx):
        p = P(deg)
        b1, b2, b3 = (p[0] + sx * 60, p[1] + 120), (p[0] + sx * 150, p[1] + 230), (p[0] + sx * 190, p[1] + 330)
        return [p, b1, (b1[0] - sx * 10, b1[1] + 100), b1, b2, (b2[0] + sx * 90, b2[1] + 40), b2,
                (b2[0] - sx * 20, b2[1] + 90), b2, b3, b2, b1, p]

    nose = arc(0, 300 - 185 + 48, 48, -90, 270)
    local = ([(-80, 0)] + run(240, 270) + nose + run(270, 390) + at(petal(20, 135, 80), P(30)) + run(390, 430)
             + antler(70, 1) + run(430, 470) + antler(110, -1) + run(470, 510) + at(petal(160, 135, 80), P(150))
             + run(510, 600) + run(240, 300) + [(80, 0)])
    return compose(n, stand=[tf(local, dx=CX, dy=SHELF, s=1.05)])


def m_forest(n):
    def tree(xc, w, h, tiers=3, star_r=0.0):
        th = 0.12 * h
        step = (h - th) / tiers
        left = [(-22, 0), (-22, th)]
        for i in range(tiers):
            wi = w / 2 * (1 - 0.22 * i)
            left.append((-wi, th + i * step))
            if i < tiers - 1:
                left.append((-0.45 * w / 2 * (1 - 0.22 * (i + 1)), th + (i + 1) * step))
        apex = (0.0, h)
        top = [apex]
        if star_r:
            notch = (0.0, h)
            top = [apex] + xmas.star(notch, star_r, star_r * 0.4) + [apex]
        right = [(-x, y) for x, y in left[::-1]]
        return at(left + top + right, (xc, SHELF))

    return compose(n, stand=[tree(150, 250, 540), tree(CX, 360, 790, star_r=58), tree(710, 250, 540)])


def m_santa_hat(n):
    pom_c = (205.0, 455.0)
    a0 = math.degrees(math.atan2(480 - pom_c[1], 150 - pom_c[0]))
    pom = polar(pom_c, lambda a: 62 + 9 * math.cos(10 * (a - a0 * DEG)), a0, a0 + 360, 200)
    fur = [(190 - 360 * k / 40, 100 - 22 * abs(math.sin(math.pi * 5 * k / 40))) for k in range(41)]
    local = ([(-240, 0), (-250, 50), (-240, 100), (-170, 100)] + bezier((-170, 100), (-150, 520), (150, 480))
             + [pom[0]] + pom + [(150, 480)] + bezier((150, 480), (110, 330), (190, 100)) + fur + fur[::-1]
             + [(240, 100), (250, 50), (240, 0)])
    return compose(n, stand=[tf(local, dx=CX, dy=SHELF, s=1.4)])


def m_tree_eve(n):
    """The Christmas tree scene, with the numeral hanging among the snowflakes."""
    saved_flakes, saved_fn = xmas.FLAKES, xmas.snowflake

    def hung(cx, cy, r):
        if r > 0:
            return saved_fn(cx, cy, r)
        loop = digit_loop(str(n), cx, cy, unit=190.0, half=15.0)
        dx, dy = cx - loop[0][0], cy - loop[0][1]
        loop = [(x + dx, y + dy) for x, y in loop]
        low = min(range(len(loop) - 1), key=lambda i: loop[i][1])
        lx, ly = loop[low]
        return loop[:low + 1] + saved_fn(lx, ly - 60 - 50, 50) + loop[low:]

    xmas.FLAKES = [(120, 1392, -1), (295, 1210, 50), (565, 1262, 45), (680, 1120, 55), (790, 860, 50)]
    xmas.snowflake = hung
    try:
        return xmas.christmas()
    finally:
        xmas.FLAKES, xmas.snowflake = saved_flakes, saved_fn


def m_showpiece(_n=None):
    """Christmas Day: a full six-fold snowflake mandala with small snowflakes above and below."""
    c = (CX, (YMIN + YMAX) / 2)
    s0 = math.pi                                           # every ring starts on the left, toward the wall

    def ring(fn, laps=1, n=720):
        return polar(c, lambda a: fn(a - s0), 180, 180 + 360 * laps, n * laps)

    rings = [
        ring(lambda p: 405 - 22 * abs(math.sin(12 * p))),
        ring(lambda p: 255 + 120 * abs(math.cos(3 * p)) ** 1.5),
        ring(lambda p: 250 + 62 * abs(math.sin(3 * p)) ** 1.5),
        ring(lambda p: 200 + 30 * math.sin((12 + 1 / 3) * p), laps=3),
        ring(lambda p: 120 + 36 * abs(math.cos(6 * p))),
        ring(lambda p: 45 + 42 * abs(math.cos(3 * p))),
    ]
    pts = [(XMIN, YMIN), (XMIN, YMAX)]
    for x in (170, 430, 690):
        pts += [(x, YMAX)] + flake((x, 1330), 88) + [(x, YMAX)]
    pts += [(XMAX, YMAX), (XMAX, YMIN)]
    for x in (690, 430, 170):
        pts += [(x, YMIN)] + flake((x, 200), 88, start_deg=-90) + [(x, YMIN)]
    pts += [(XMIN, YMIN), (XMIN, c[1])]
    for r in rings:
        pts += r
    pts.append(c)
    for k in range(6):
        pts += flake_arm(c, s0 + k * TAU / 6, 238, ((0.42, 0.2), (0.7, 0.24))) + [c]
    return orient(pts)


def doubled(picture, shift=(9.0, 9.0)):
    """Draw the picture, then come back along a slightly shifted copy, so every line is a
    double stroke. Used on uncombed days, where a single groove would be lost in the texture."""
    back = [(min(XMAX, max(XMIN, x + shift[0])), min(YMAX, max(YMIN, y + shift[1]))) for x, y in picture[::-1]]
    return list(picture) + back


# ------------------------------------------------------------------ schedule
# day of December: (motif, cleaning pass, comb)
PLAN = {
    6: (m_snowflake, "hilbert", "vertical"),
    7: (m_candy_canes, "maze", None),
    8: (m_holly, "gosper", "diagonal"),
    9: (m_bell, "maze", None),
    10: (m_stocking, "hilbert", "horizontal"),
    11: (m_candle, "gosper", None),
    12: (m_gift, "maze", "vertical"),
    13: (m_bauble, "hilbert", None),
    14: (m_mittens, "gosper", "diagonal"),
    15: (m_snowman, "maze", "horizontal"),
    16: (m_gingerbread, "hilbert", None),
    17: (m_wreath, "gosper", None),
    18: (m_lights, "maze", "vertical"),
    19: (m_angel, "hilbert", "diagonal"),
    20: (m_star, "maze", None),
    21: (m_reindeer, "gosper", "horizontal"),
    22: (m_forest, "maze", None),
    23: (m_santa_hat, "hilbert", "vertical"),
    24: (m_tree_eve, "gosper", "diagonal"),
    25: (m_showpiece, "maze", None),
}


# Days whose cleaning pass is replaced by Push_Left (one-way raster that carries sand to
# the viewer's left), asked for on 2026-12-14 to even out the bed.
PUSH_DAYS = {15, 16, 17}
# From 18 December the only cleaning pass is Push_Graded (wall-to-wall raster with spacing
# graded for sand depth, see make_push_graded.py), run once, with no comb. Asked for by the
# user on 2026-12-17 to see what the sand depth looks like after a few days.
GRADED_DAYS = set(range(18, 26))

# What actually ran on 18-25 December 2026: a frozen copy of make_level.SCHEDULE as it was
# then, so that changing the rotation later does not change these jobs when they are rebuilt.
COUNTDOWN_ROTATION = [
    (("SP", "A"), ("UD", "C")), (("DG", "B"), ("LR", "A")), (("SP", "B"), ("UD", "C")), (("DG", "C"), ("LR", "B")),
    (("SP", "C"), ("UD", "B")), (("DG", "D"), ("LR", "C")), (("SP", "D"), ("UD", "B")), (("DG", "A"), ("LR", "B")),
]

MAZES = {"A": 2026, "B": 1225, "C": 1503, "D": 1877}     # shared Clean_Maze_X files and their seeds


def cleaning(kind, day):
    """Parts [(points, shared file name or None)] for the day's cleaning pass. The files
    are the shared ones on the card; maze days rotate through the four mazes."""
    if day in GRADED_DAYS:
        # Since 2026-12-18 (user's request): Hilbert, levelling pass, Hilbert, levelling
        # pass, in the rotation defined in make_level.py. Replaces the single Push_Graded.
        import make_level
        first, second = COUNTDOWN_ROTATION[day - min(GRADED_DAYS)]
        hil = bg.hilbert()
        return [(hil, "Clean_Hilbert"), (make_level.points(*first), make_level.name(*first)),
                (hil, "Clean_Hilbert"), (make_level.points(*second), make_level.name(*second))]
    if day in PUSH_DAYS:
        import make_push
        return [(make_push.push(15.0), "Push_Left")]
    if kind == "hilbert":
        return [(bg.hilbert(), "Clean_Hilbert")]
    if kind == "gosper":
        gosper = bg.from_gcode(os.path.join(HERE, "..", "sd_backup", "SpaceFiller_Gosper.gcode"))
        return [([(XMIN, YMIN)], None), (gosper, "SpaceFiller_Gosper")]
    maze_days = sorted(d for d, p in PLAN.items() if p[1] == "maze")
    letter = "ABCD"[maze_days.index(day) % 4]
    return [(mp.labyrinth(MAZES[letter], None), "Clean_Maze_" + letter)]


def comb(kind):
    fn = {"vertical": bg.comb_vertical, "horizontal": bg.comb_horizontal, "diagonal": bg.comb_diagonal}[kind]
    return [(fn(), "Comb_" + kind.capitalize())]


def trim_lead_in(last, part):
    """Drop a picture's lead-in from the home corner when we are already on it."""
    if len(part) > 2 and part[0] == (XMIN, YMIN):
        if dist(last, part[2]) < 20:
            return part[2:]
        if dist(last, part[1]) < 120:
            return part[1:]
    return part


def join(parts):
    """Chain the parts along the walls, trimming a picture's lead-in when we are already on it."""
    out = list(parts[0])
    home = (XMIN, YMIN)
    for part in parts[1:]:
        part = list(part)
        if len(part) > 2 and part[0] == home:
            if dist(out[-1], part[2]) < 20:
                part = part[2:]
            elif dist(out[-1], part[1]) < 120:
                part = part[1:]
        out += bg.wall_route(out[-1], part[0]) + part
    return out


def contact_sheet(name, tiles, cols=5):
    """tiles: [(w, h, grey values)] -> one PNG, each tile halved in size."""
    tw, th = tiles[0][0] // 2, tiles[0][1] // 2
    rows = (len(tiles) + cols - 1) // cols
    gap = 8
    Wd, Ht = cols * tw + (cols + 1) * gap, rows * th + (rows + 1) * gap
    grey = bytearray([40]) * (Wd * Ht)
    for i, (w, h, val) in enumerate(tiles):
        ox, oy = gap + (i % cols) * (tw + gap), gap + (i // cols) * (th + gap)
        for y in range(th):
            row = val[2 * y * w: 2 * y * w + 2 * tw: 2]
            grey[(oy + y) * Wd + ox:(oy + y) * Wd + ox + tw] = row
    save_grey(os.path.join(OUT_PNG, name + ".png"), Wd, Ht, grey)


if __name__ == "__main__":
    import make_scenes
    PLAN.update(make_scenes.PLAN)
    args = sys.argv[1:]
    draft = "--draft" in args
    days = [int(a[2:]) for a in args if a.isdigit()] or sorted(PLAN)
    tiles = []
    for day in days:
        motif, clean_kind, comb_kind = PLAN[day]
        left = 25 - day
        picture = motif(left)
        if comb_kind is None and day != 24 and not getattr(motif, 'rich', False):
            picture = doubled(picture)
        name = f"Advent_12{day:02d}"
        if draft:
            pts = picture
        else:
            parts = cleaning(clean_kind, day) + (comb(comb_kind) if comb_kind and day not in GRADED_DAYS else []) + [(picture, None)]
            full, segs = bg.assemble(parts, trim_lead_in)
            called = ", ".join(w for k, w in segs if k == "call")
            label = "Christmas Day showpiece" if day == 25 else f"{left} day{'s' if left != 1 else ''} to go"
            pts = finish(name, full, [f"{day} December: {label} ({motif.__name__[2:]})",
                                      f"Calls {called} on the card, then draws the picture. One job."],
                         preview=False, segments=segs)
        w, h, val = render_values(pts)
        if not draft:
            save_grey(os.path.join(OUT_PNG, name + ".png"), w, h, val)
        tiles.append((w, h, val))
    if len(tiles) > 1:
        tag = "draft" if draft else "sheet"
        for part, chunk in enumerate([tiles[i:i + 10] for i in range(0, len(tiles), 10)], 1):
            contact_sheet(f"Advent_{tag}_{part}", chunk)
    elif draft:
        save_grey(os.path.join(OUT_PNG, f"Advent_draft_12{days[0]:02d}.png"), *tiles[0])
