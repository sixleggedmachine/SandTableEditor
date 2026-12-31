"""A week of ornate layered pictures, one per day, each built up in five layers.

    Mon  Carpet      medallion carpet (pic_carpet.py)
    Tue  Cathedral   rose window over three lancet windows, on diamond glazing
    Wed  Paisley     rows of paisleys growing on stems
    Thu  Tiles       star-and-cross tiling, every second star filled
    Fri  Tree        tree of life with scrolled branches, blossoms and a meadow
    Sat  Peacock     a fan of eyed feathers from the bottom of the table
    Sun  Lace        oval engine-turned lace with corner rosettes

Every picture follows the same rules as the Carpet (see pic_carpet.py for the sand-shift
reasoning): a fine ground over the whole table first, symmetric layers, sweeps paired with
an opposite one, areas cleared with 8 mm lines, bold lines on top. Each layer starts where
the one before stopped. Drawn upright around the table centre (u right, v up) and turned
for the table at the end. Build the jobs with tools/make_week.py.
"""
import functools
import math

import make_scenes as S
import pic_carpet as C
from make_advent import petal
from pic_carpet import (HH, HW, TAU, arch, bez, lap, line, mirror, out_and_back, polar, rect, ribbon, ride, spiral,
                        tri, volute, waved_lap, wavy, zig)

PI = math.pi
FINE = S.FINE


# ------------------------------------------------------------------ shared pieces
def mv(pts, c):
    return [(u + c[0], v + c[1]) for u, v in pts]


def scale_about(pts, c, k):
    return [(c[0] + (u - c[0]) * k, c[1] + (v - c[1]) * k) for u, v in pts]


def circ(c, r, a0, ccw=True):
    return polar(lambda a: r, a0, a0 + (TAU if ccw else -TAU), c)


def rows(pitch, fn):
    """Fine lines across the table, even ones on the way down and the odd ones on the way
    back. fn(u, v0, i) is the line's ripple. Starts at the top left corner."""
    n = int(round(2 * HH / pitch))
    us = [-HW + 2 * HW * k / 280 for k in range(281)]
    pts = []
    for j, i in enumerate(out_and_back(n + 1)):
        v0 = HH - 2 * HH * i / n
        lim = HH - abs(v0)
        row = [(-HW, v0)] + [(u, v0 + max(-lim, min(lim, fn(u, v0, i)))) for u in us] + [(HW, v0)]
        pts += row if j % 2 == 0 else row[::-1]
    return pts


def cols(pitch, fn):
    """The same with upright lines, from the top left corner. fn(v, u0, i)."""
    n = int(round(2 * HW / pitch))
    vs = [HH - 2 * HH * k / 480 for k in range(481)]
    pts = []
    for j, i in enumerate(out_and_back(n + 1)):
        u0 = -HW + 2 * HW * i / n
        lim = HW - abs(u0)
        col = [(u0, HH)] + [(u0 + max(-lim, min(lim, fn(v, u0, i))), v) for v in vs] + [(u0, -HH)]
        pts += col if j % 2 == 0 else col[::-1]
    return pts


def linked(runs, here):
    """Draw the runs in order, each from whichever end is nearer, travelling along the wall."""
    pts = [here]
    for run in runs:
        if math.dist(pts[-1], run[-1]) < math.dist(pts[-1], run[0]):
            run = run[::-1]
        pts += ride(0.0, pts[-1], run[0])[1:] + list(run)
    return pts


def diagonals(pitch, sign, here):
    """Straight lines at 45 degrees, wall to wall, out on every second and back on the rest."""
    step = pitch * math.sqrt(2)
    span = HW + HH
    n = int(2 * span / step)
    first = -(n - 1) * step / 2
    runs = []
    for k in range(n):
        c = first + k * step                               # the line u + sign * v = c
        ends = []
        for u in (-HW, HW):
            v = sign * (c - u)
            if -HH <= v <= HH:
                ends.append((u, v))
        for v in (-HH, HH):
            u = c - sign * v
            if -HW < u < HW:
                ends.append((u, v))
        if len(ends) >= 2:
            ends.sort()
            runs.append([ends[0], ends[-1]])
    return linked([runs[i] for i in out_and_back(len(runs))], here)


def sweep(d0, d1):
    """Clears the band between two insets: laps inward, strokes straight across, and a
    mitre line in each corner. Starts and ends at the top left corner of the outer line."""
    pts = []
    d = d0
    while d <= d1 - 4.0:
        pts += lap(d)
        d += 8.0
    w = d1 - d0
    a, b, c, e = rect(d0)
    pts += [(a[0], a[1] - w)]
    pts += zig((a[0], a[1] - w), (b[0], b[1] - w), (0, w))
    pts += zig((b[0], b[1] - w), (c[0], c[1] + w), (-w, 0))
    pts += zig((c[0], c[1] + w), (e[0], e[1] + w), (0, -w))
    pts += zig((e[0], e[1] + w), (a[0], a[1] - w), (w, 0))
    outer, inner = rect(d0), rect(d1)
    for k in range(4):
        pts += [outer[k], inner[k], outer[k]]
    return pts + [outer[0]]


def scallop(x):
    return abs(math.sin(x / 2))


def frame(start, spec):
    """Border lines and bands from a point on the wall inward. Items:
    ("rope", inset, amp, period)  two strands, one each way round
    ("line", inset)               a plain lap (alternating direction)
    ("sweep", inset, inset)       a cleared band
    ("wave", inset, amp, period, shape, sign)
    Ends at the top left corner of the last item."""
    pts = ride(0.0, start, rect(0.0)[0])
    turn = True
    for item in spec:
        kind, d = item[0], item[1]
        pts += [rect(d)[0]]
        if kind == "line":
            pts += lap(d, cw=turn)
            turn = not turn
        elif kind == "sweep":
            pts += sweep(d, item[2])
        else:
            amp, period = item[2], item[3]
            tw, sw = max(1, round(2 * (HW - d) / period)), max(1, round(2 * (HH - d) / period))
            if kind == "rope":
                pts += waved_lap(d, amp, tw, sw, 1.0, cw=True) + waved_lap(d, amp, tw, sw, -1.0, cw=False)
            else:
                pts += waved_lap(d, amp, tw, sw, item[5], cw=item[5] > 0, shape=item[4])
    return pts


def boss(c, n, L, w, exit_deg):
    """n petals with midribs round c; the line leaves by the tip of the one at exit_deg."""
    pts = [c]
    for k in range(1, n + 1):
        a = exit_deg + 360.0 * k / n
        tip = (c[0] + L * math.cos(math.radians(a)), c[1] + L * math.sin(math.radians(a)))
        pts += mv(petal(a, L, w), c) + line(c, tip)
        if k < n:
            pts += line(tip, c)
    return pts


def last_frame(d, here, corner=0):
    """Along the frame at inset d to a corner, once round it, crisp, ending at that corner."""
    return ride(d, here, rect(d)[corner]) + lap(d, corner)


# ================================================================== Tue: Cathedral
T_F = 86.0
T_FW, T_FH = HW - T_F, HH - T_F                       # 334, 639
T_C, T_R = (0.0, 285.0), 300.0
T_E = (T_FW, T_C[1])


@functools.lru_cache(None)
def t_ground():
    g = cols(12.0, lambda v, u0, i: 6.0 * math.sin(TAU * v / 190.0 + 1.8 * math.sin(TAU * u0 / 420.0)))
    g = g + diagonals(70.0, 1, g[-1])[1:]
    return g + diagonals(70.0, -1, g[-1])[1:]


def t_frame():
    return frame(t_ground()[-1], [("rope", 13.0, 7.0, 29.0), ("line", 26.0), ("sweep", 26.0, 74.0),
                                  ("wave", 62.0, 24.0, 62.0, scallop, 1.0), ("line", 74.0), ("line", T_F)])


def t_rose():
    c = T_C
    pts = ride(T_F, rect(T_F)[0], T_E)
    pts += [(c[0] + T_R, c[1])]
    pts += mv(spiral(T_R, 3.0, 0.0, 8.0, cw=True), c) + [c]
    pts += boss(c, 6, 44.0, 30.0, 0.0)
    pts += circ(c, 52.0, 0.0)
    lancet = lambda a: 58.0 + 150.0 * arch(6 * a)
    inner = lambda a: 58.0 + 104.0 * arch(6 * a)
    b = PI / 12
    pts += polar(lambda a: 52.0, 0.0, b, c)
    pts += polar(lancet, b, b + TAU, c) + polar(inner, b, b - TAU, c) + polar(lancet, b, 0.0, c)
    pts += circ(c, 214.0, 0.0)
    for k in range(24):                                   # round again: a petal at every tip, an eye between
        a = TAU * k / 24
        if k:
            pts += polar(lambda x: 214.0, TAU * (k - 1) / 24, a, c)
        base = (c[0] + 214.0 * math.cos(a), c[1] + 214.0 * math.sin(a))
        if k % 2 == 0:
            tip = (c[0] + 280.0 * math.cos(a), c[1] + 280.0 * math.sin(a))
            pts += mv(petal(math.degrees(a), 66.0, 26.0), base) + line(base, tip) + line(tip, base)
        else:
            eye = (c[0] + 250.0 * math.cos(a), c[1] + 250.0 * math.sin(a))
            pts += circ(eye, 30.0, a + PI) + [base]
    pts += polar(lambda x: 214.0, TAU * 23 / 24, TAU, c)
    pts += line((c[0] + 214.0, c[1]), (c[0] + 280.0, c[1]))
    pts += circ(c, 286.0, 0.0, ccw=False)
    pts += polar(lambda a: T_R, 0.0, PI, c)
    pts += [(-T_FW, c[1]), (c[0] - T_R, c[1])]             # tie bar to the frame on the left
    pts += polar(lambda a: T_R, PI, TAU, c)
    return pts + [T_E]                                     # and on the right


def lancet(cx, half, spring, base):
    """Pointed window outline, clockwise from its bottom right corner."""
    r = 2 * half
    pts = [(cx + half, base), (cx + half, spring)]
    top = math.acos(half / r)                              # 60 degrees
    pts += polar(lambda a: r, 0.0, top, (cx - half, spring))[1:]
    pts += polar(lambda a: r, PI - top, PI, (cx + half, spring))[1:]
    return pts + [(cx - half, base), (cx + half, base)]


def t_lancets():
    base = -T_FH
    pts = ride(T_F, T_E, rect(T_F)[2])
    for cx, spring, ang in ((222.0, -136.0, 45), (0.0, -211.0, 90), (-222.0, -136.0, 135)):
        outline = lancet(cx, 90.0, spring, base)
        foot = (cx, base)
        echoes = [scale_about(outline, foot, 0.70), scale_about(outline, foot, 0.40)]
        pts += line(pts[-1], outline[0])
        pts += S.filled(outline, inside=echoes, pitch=FINE, angle=ang)
    return pts + line(pts[-1], rect(T_F)[3])


def t_lights():
    pts = [rect(T_F)[3]]
    for sx in (-1, 1):
        top = (sx * 262.0, T_FH)
        c = (sx * 262.0, 572.0)
        pts += ride(T_F, pts[-1], top)
        pts += [(c[0], c[1] + 50.0)]
        pts += mv(spiral(50.0, 3.0, PI / 2, 8.0, cw=sx > 0), c) + [c]
        pts += boss(c, 4, 34.0, 26.0, 90.0)
        pts += circ(c, 42.0, PI / 2) + circ(c, 50.0, PI / 2, ccw=False)
        pts += [top]
    return pts + last_frame(T_F, pts[-1], 1)


# ================================================================== Wed: Paisley
W_F = 108.0
W_FW, W_FH = HW - W_F, HH - W_F                       # 312, 617
W_STEMS = [-595.0 + 240.0 * k for k in range(5)]


@functools.lru_cache(None)
def w_ground():
    return rows(12.0, lambda u, v0, i: 7.0 * math.sin(TAU * u / 150.0 + 3.0 * math.sin(TAU * v0 / 310.0)))


def w_frame():
    return frame(w_ground()[-1], [("rope", 13.0, 7.0, 29.0), ("line", 26.0), ("sweep", 26.0, 96.0),
                                  ("wave", 61.0, 21.0, 118.0, math.sin, 1.0), ("wave", 61.0, 21.0, 118.0, math.sin, -1.0),
                                  ("line", 96.0), ("line", W_F)])


def boteh(curl, R=56.0, reach=205.0):
    """Paisley outline standing on (0, 0), its tip curling toward +u (curl 1) or -u."""
    n = 80
    ds = reach / n
    x, y = 0.0, R
    left, right = [], []
    for k in range(n + 1):
        s = k / n
        th = PI / 2 - curl * 3.5 * s ** 1.8
        w = R * (1 - s) ** 0.95 + 1.5
        left.append((x - math.sin(th) * w, y + math.cos(th) * w))
        right.append((x + math.sin(th) * w, y - math.cos(th) * w))
        x += math.cos(th) * ds
        y += math.sin(th) * ds
    cap_l = polar(lambda a: R, -PI / 2, -PI, (0.0, R))
    cap_r = polar(lambda a: R, 0.0, -PI / 2, (0.0, R))
    return cap_l + left[1:] + right[::-1][1:] + cap_r[1:]


def paisley(p, curl):
    out = boteh(curl)
    body = (0.0, 58.0)
    echo = scale_about(out, body, 0.60)
    eye = circ(body, 15.0, PI / 2)
    return mv(S.filled(out, inside=[echo, eye], pitch=FINE, angle=90) + out, p)    # hatched along its length; outline again, crisp


def w_stations(k):
    return (-200.0, 0.0, 200.0) if k % 2 == 0 else (-100.0, 100.0)


def w_sprigs(k):
    return (-100.0, 100.0) if k % 2 == 0 else (-200.0, 0.0, 200.0)


def w_stem(k, to_right, sprigs=False, paisleys=False):
    """One stem from frame to frame, with its sprigs or its paisleys hung on."""
    v0 = W_STEMS[k]
    n = 312
    base = [(-W_FW + 2 * W_FW * i / n, v0 + 8.0 * math.sin(TAU * 6 * i / n)) for i in range(n + 1)]
    marks = {}
    if sprigs:
        for u in w_sprigs(k):
            marks[round((u + W_FW) / (2 * W_FW) * n)] = "sprig"
    if paisleys:
        for u in w_stations(k):
            marks[round((u + W_FW) / (2 * W_FW) * n)] = "paisley"
    pts = []
    for i in (range(n + 1) if to_right else range(n, -1, -1)):
        p = base[i]
        pts.append(p)
        if marks.get(i) == "sprig":
            for a, L in ((130, 36.0), (50, 36.0), (270, 30.0)):
                pts += mv(petal(a, L, 17.0), p)
        elif marks.get(i) == "paisley":
            pts += paisley(p, 1 if k % 2 == 0 else -1)
    return pts


def w_run(start, order, **what):
    pts = [start]
    for k, to_right in order:
        a = (-W_FW if to_right else W_FW, W_STEMS[k])
        pts += ride(W_F, pts[-1], a)[1:] + w_stem(k, to_right, **what)
    return pts


def w_stems():
    return w_run(rect(W_F)[0], [(4, True), (3, False), (2, True), (1, False), (0, True)], sprigs=True)


def w_big():
    return w_run((W_FW, W_STEMS[0]), [(0, False), (2, True), (4, False)], paisleys=True)


def w_small():
    pts = w_run((-W_FW, W_STEMS[4]), [(3, True), (1, False)], paisleys=True)
    return pts + last_frame(W_F, pts[-1], 0)


# ================================================================== Thu: Tiles
H_F = 65.0
H_FW, H_FH = HW - H_F, HH - H_F                       # 355, 660
H_NX, H_NY = 5, 9
H_PX, H_PY = 2 * H_FW / H_NX, 2 * H_FH / H_NY         # 142, 146.7
H_NOTCH = 0.55


def h_centre(i, j):
    return (-H_FW + H_PX * (i + 0.5), H_FH - H_PY * (j + 0.5))


def h_pt(i, j, k, f=1.0):
    """Point number k (0..15, clockwise from the left tip) of star (i, j)."""
    c = h_centre(i, j)
    a = PI - k * PI / 8
    r = f * (1.0 if k % 2 == 0 else H_NOTCH)
    return (c[0] + r * H_PX / 2 * math.cos(a), c[1] + r * H_PY / 2 * math.sin(a))


def h_star(i, j, first=0, f=1.0):
    return [h_pt(i, j, (first + k) % 16, f) for k in range(17)]


@functools.lru_cache(None)
def h_ground():
    return rows(12.0, lambda u, v0, i: 9.0 * tri(TAU * u / 140.0))


def h_frame():
    return frame(h_ground()[-1], [("rope", 13.0, 7.0, 29.0), ("line", 26.0),
                                  ("wave", 45.0, 9.0, 36.0, tri, 1.0), ("line", H_F)])


def h_lattice():
    """Every star's outline, as two zigzag chains per row; a pellet in each gap between four stars."""
    pts = [rect(H_F)[0]]
    for j in range(H_NY):
        pts += ride(H_F, pts[-1], h_pt(0, j, 0))[1:]
        for i in range(H_NX):                              # over the top, left to right
            for k in range(1, 9):
                pts.append(h_pt(i, j, k))
        for i in range(H_NX - 1, -1, -1):                  # underneath, right to left
            for k in range(9, 17):
                p = h_pt(i, j, k % 16)
                pts.append(p)
                if k == 14 and i > 0 and j < H_NY - 1:     # lower left tip: the gap below and to the left
                    g = (h_centre(i, j)[0] - H_PX / 2, h_centre(i, j)[1] - H_PY / 2)
                    a = math.atan2(p[1] - g[1], p[0] - g[0])
                    pts += circ(g, 11.0, a) + [p]
    return pts


def h_row(j, to_right, fill):
    pts = []
    for i in (range(H_NX) if to_right else range(H_NX - 1, -1, -1)):
        first = 0 if to_right else 8
        star = h_star(i, j, first)
        if fill and (i + j) % 2 == 0:
            small = h_star(i, j, first, 0.42)
            pts += S.filled(star, inside=[small], pitch=FINE, angle=45 if (i + j) % 4 == 0 else 135)
        if not fill and (i + j) % 2 == 1:
            notch = star[1]
            c = h_centre(i, j)
            a0 = math.atan2(notch[1] - c[1], notch[0] - c[0])
            rose = polar(lambda a: 22.0 + 10.0 * math.cos(8 * (a - a0)), a0, a0 + TAU, c)
            pts += [star[0], notch] + rose + [notch]
            pts += star[1:9]
        else:
            pts += star[:9]                                # along the top (or bottom) to the far tip
    return pts


def h_stars():
    pts = [h_pt(0, H_NY - 1, 0)]
    for n, j in enumerate(range(H_NY - 1, -1, -1)):
        to_right = n % 2 == 0
        pts += ride(H_F, pts[-1], h_pt(0 if to_right else H_NX - 1, j, 0 if to_right else 8))[1:]
        pts += h_row(j, to_right, True)
    return pts


def h_roses():
    pts = [h_pt(H_NX - 1, 0, 8)]
    for j in range(H_NY):
        to_right = j % 2 == 1
        pts += ride(H_F, pts[-1], h_pt(0 if to_right else H_NX - 1, j, 0 if to_right else 8))[1:]
        pts += h_row(j, to_right, False)
    return pts + last_frame(H_F, pts[-1], 0)


# ================================================================== Fri: Tree
F_F = 92.0
F_FW, F_FH = HW - F_F, HH - F_F                       # 328, 633
F_TOP = 440.0
F_TRUNK = 24.0                                        # half the trunk's width at its foot
F_LEVELS = [(-420.0, 185.0, 92.0), (-190.0, 180.0, 84.0), (40.0, 170.0, 74.0), (250.0, 150.0, 58.0)]


@functools.lru_cache(None)
def f_ground():
    return rows(13.0, lambda u, v0, i: 10.0 * abs(math.sin(PI * u / 44.0 + (i % 2) * PI / 2)) - 5.0)


def f_frame():
    return frame(f_ground()[-1], [("rope", 13.0, 7.0, 29.0), ("line", 26.0), ("sweep", 26.0, 80.0),
                                  ("wave", 44.0, 9.0, 36.0, tri, 1.0), ("wave", 62.0, 9.0, 36.0, tri, -1.0),
                                  ("line", 80.0), ("line", F_F)])


def f_leaf(edge, mid, fwd):
    out = math.atan2(edge[1] - mid[1], edge[0] - mid[0])
    turn = (fwd - out + PI) % TAU - PI
    return mv(petal(math.degrees(out + 0.45 * turn), 42.0, 22.0), edge)


def f_branch(edge, reach, r0, dress):
    """Scrolled branch to the right of the trunk from `edge`; out and back."""
    eu, ev = edge
    vc = ev + 0.35 * r0
    uc = eu + reach
    entry = (uc, vc - r0)
    stem = bez(edge, (eu + 0.35 * reach, ev - 0.6 * r0), (uc - 0.6 * r0, vc - r0), entry)
    centre = stem + volute(entry, 0.0, r0, 36.0, 1.3, cw=False)
    left, right = [], []
    if dress:
        def bloom(tip, mid, fwd):
            a0 = math.atan2(tip[1] - vc, tip[0] - uc)
            return [tip] + polar(lambda a: 19.0 + 9.0 * math.cos(6 * (a - a0)), a0, a0 + TAU, (uc, vc)) + [tip]
        def fruit(e, mid, fwd):                            # hangs under the branch
            top = (e[0], e[1] - 22.0)
            return [e, top] + circ((e[0], e[1] - 42.0), 20.0, PI / 2) + mv(petal(270, 24.0, 15.0), top) + [e]

        def curl(e, mid, fwd):                             # small scroll above it, near the trunk
            b = bez(e, (e[0] + 4, e[1] + 30), (e[0] + 38, e[1] + 22), (e[0] + 40, e[1] + 48))
            return ribbon(b + volute(b[-1], PI / 2, 22.0, 7.0, 1.2, cw=False), 3.5) + [e]

        left = [(0.03, curl), (1.0, bloom)]
        right = [(0.12, fruit), (0.36, f_leaf), (0.48, f_leaf), (0.60, f_leaf), (0.72, f_leaf)]
    return ribbon(centre, 6.0, left_twigs=left, right_twigs=right) + [edge]


def f_tree(dress):
    """The tree, from the left foot of the trunk to its right foot."""
    trunk = line((0.0, -F_FH), (0.0, F_TOP), 3.0)
    span = F_TOP + F_FH
    left, right = [], []
    for v, reach, r0 in F_LEVELS:
        frac = (v + F_FH) / span
        right.append((frac, lambda e, m, f, reach=reach, r0=r0: f_branch(e, reach, r0, dress)))
        left.append((frac, lambda e, m, f, reach=reach, r0=r0: mirror(f_branch((-e[0], e[1]), reach, r0, dress), -1, 1)))
    if dress:
        def crown(tip, mid, fwd):
            out = []
            for a, L in ((18, 84.0), (42, 108.0), (66, 132.0), (114, 132.0), (138, 108.0), (162, 84.0), (90, 152.0)):
                out += mv(petal(a, L, 44.0), tip)
            return out
        left.append((1.0, crown))
    return ribbon(trunk, F_TRUNK, left_twigs=left, right_twigs=right)


def f_structure():
    return ride(F_F, rect(F_F)[0], (-F_TRUNK, -F_FH)) + f_tree(False)[1:]


def f_blossom():
    return [(F_TRUNK, -F_FH)] + f_tree(True)


def f_flower(u, h):
    """A flower on the bottom frame line: stalk, two leaves, five petals; out and back."""
    foot, head = (u, -F_FH), (u, -F_FH + h)
    stalk = wavy(foot, head, 5.0, 1)
    mid = stalk[len(stalk) // 2]
    pts = stalk[:len(stalk) // 2 + 1] + mv(petal(150, 30.0, 15.0), mid) + mv(petal(30, 30.0, 15.0), mid)
    pts += stalk[len(stalk) // 2:]
    for a in (162, 126, 90, 54, 18):
        pts += mv(petal(a, 40.0, 21.0), head)
    return pts + stalk[::-1]


def f_meadow():
    pts = [(F_TRUNK, -F_FH)]
    for u, h in ((90.0, 70.0), (170.0, 95.0), (250.0, 72.0), (-90.0, 70.0), (-170.0, 95.0), (-250.0, 72.0)):
        pts += line(pts[-1], (u, -F_FH)) + f_flower(u, h)
    return pts + last_frame(F_F, pts[-1], 3)


# ================================================================== Sat: Peacock
P_O = (0.0, -HH)
P_BODY = 150.0
P_TIERS = [(310.0, 15.0, 165.0, 7), (530.0, 53.5, 126.5, 6), (750.0, 63.6, 116.4, 5),
           (970.0, 70.0, 110.0, 6), (1190.0, 73.7, 106.3, 5), (1335.0, 75.5, 104.5, 6)]


def p_at(r, a):
    return (P_O[0] + r * math.cos(a), P_O[1] + r * math.sin(a))


def p_eyes(tiers):
    """(angle, radius of the eye's foot) of every eye in the given tiers."""
    out = []
    for t in tiers:
        r, a0, a1, n = P_TIERS[t]
        out += [(math.radians(a0 + (a1 - a0) * k / (n - 1)), r - 80.0) for k in range(n)]
    return out


@functools.lru_cache(None)
def p_ground():
    """Fine arcs round the foot of the fan, 12 mm apart, wall to wall."""
    runs = []
    rmax = math.hypot(HW, 2 * HH)
    n = int(rmax / 12.0)
    for k in range(1, n + 1):
        r = 12.0 * k
        steps = max(8, int(PI * r / 3.0))
        run = []
        for s in range(steps + 1):
            p = p_at(r, PI * s / steps)
            inside = abs(p[0]) <= HW and p[1] <= HH
            if inside:
                run.append(p)
            if (not inside or s == steps) and run:
                if len(run) > 3:
                    run[0], run[-1] = C_wall(run[0]), C_wall(run[-1])
                    runs.append(run)
                run = []
    order = []
    for i in out_and_back(n):
        order += [run for run in runs if abs(math.dist(run[len(run) // 2], P_O) - 12.0 * (i + 1)) < 0.5]
    return linked(order, (12.0, -HH))


def C_wall(p):
    """The nearest point on the wall."""
    u, v = max(-HW, min(HW, p[0])), max(-HH, min(HH, p[1]))
    gaps = [(HW - abs(u), 0), (HH - abs(v), 1)]
    if min(gaps)[1] == 0:
        return (math.copysign(HW, u), v)
    return (u, math.copysign(HH, v))


def p_rim(a_from, a_to):
    return polar(lambda a: P_BODY, a_from, a_to, P_O)


P_A0 = math.asin(26.0 / P_BODY)                      # where the body's rim meets the frame line


def p_fan(start_left, eyes, draw_eye):
    """Along the body's rim, out along each quill and back; with the eye at its end if asked."""
    order = sorted(eyes, reverse=start_left)
    a = PI - P_A0 if start_left else P_A0
    pts = [p_at(P_BODY, a)]
    for ang, foot in order:
        pts += p_rim(a, ang)[1:]
        quill = line(p_at(P_BODY, ang), p_at(foot, ang), 6.0)
        pts += quill[1:]
        if draw_eye:
            pts += p_eye(ang, foot)
        pts += quill[::-1][1:]
        a = ang
    return pts + p_rim(a, P_A0 if start_left else PI - P_A0)[1:]


def p_eye(ang, foot):
    n = 60
    top = [(150.0 * k / n, 50.0 * math.sin(PI * (k / n) ** 1.4)) for k in range(n + 1)]
    out = top + [(x, -y) for x, y in top[::-1][1:]]
    e1 = scale_about(out, (96.0, 0.0), 0.66)
    e2 = scale_about(out, (99.0, 0.0), 0.34)
    path = S.filled(out, inside=[e1, e2], pitch=FINE, angle=90)
    ca, sa = math.cos(ang), math.sin(ang)
    base = p_at(foot, ang)
    return [(base[0] + x * ca - y * sa, base[1] + x * sa + y * ca) for x, y in path]


def p_frame():
    pts = frame(p_ground()[-1], [("rope", 13.0, 7.0, 29.0), ("line", 26.0)])
    pts += ride(26.0, pts[-1], p_at(P_BODY, PI - P_A0))
    return pts + p_fan(True, p_eyes(range(6)), False)[1:]


def p_outer():
    return p_fan(False, p_eyes((3, 4, 5)), True)


def p_inner():
    return p_fan(True, p_eyes((0, 1, 2)), True)


def p_body():
    pts = p_rim(P_A0, 0.0)
    radii = [P_BODY - 8.0 * k for k in range(19)]          # 150 .. 6
    for k, r in enumerate(radii):
        arc = polar(lambda a: r, 0.0, PI, P_O)
        pts += arc if k % 2 == 0 else arc[::-1]
    pts += [P_O]
    for a in (30, 60, 90, 120, 150):
        pts += mv(petal(a, 52.0, 26.0), P_O)
    rings = [lambda a: 60.0, lambda a: 68.0 + 40.0 * arch(8 * a - PI / 2), lambda a: 116.0,
             lambda a: 124.0 + 16.0 * abs(math.sin(10 * a)) ** 0.7, lambda a: P_BODY]
    for k, fn in enumerate(rings):
        arc = polar(fn, 0.0, PI, P_O)
        arc = arc if k % 2 == 0 else arc[::-1]
        pts += [arc[0]] + arc
    wall = rect(0.0)
    pts += ride(0.0, pts[-1], wall[3]) + [rect(26.0)[3]] + lap(26.0, 3)
    return pts


# ================================================================== Sun: Lace
L_A, L_B = 372.0, 677.0
L_IN = (394.0, 0.0)


def ell(fn, a0, a1):
    n = max(24, int(abs(a1 - a0) * L_B / 2.5))
    out = []
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        r = fn(a)
        out.append((L_A * r * math.cos(a), L_B * r * math.sin(a)))
    return out


@functools.lru_cache(None)
def l_ground():
    return rows(12.0, lambda u, v0, i: 6.5 * math.sin(TAU * u / 96.0 + v0 / 38.0))


def l_rosette(sx, sy):
    """Corner rosette, reached along the corner's diagonal and left the same way."""
    corner = (sx * 394.0, sy * 699.0)
    K = (sx * 308.0, sy * 613.0)
    a0 = math.atan2(corner[1] - K[1], corner[0] - K[0])
    pts = [corner, (K[0] + 72.0 * math.cos(a0), K[1] + 72.0 * math.sin(a0))]
    pts += mv(spiral(72.0, 3.0, a0, 8.0, cw=sx * sy > 0), K) + [K]
    pts += boss(K, 6, 30.0, 22.0, math.degrees(a0))
    pts += circ(K, 36.0, a0)
    ring = lambda a: 41.0 + 25.0 * arch(4 * (a - a0) - PI / 2)
    pts += polar(ring, a0, a0 + TAU, K)
    pts += polar(ring, a0, a0 + PI / 8, K)
    pts += circ(K, 72.0, a0 + PI / 8, ccw=False) + polar(lambda a: 72.0, a0 + PI / 8, a0, K)
    return pts + [corner]


def l_frame():
    pts = frame(l_ground()[-1], [("rope", 13.0, 7.0, 29.0), ("line", 26.0)])
    for sx, sy in ((-1, 1), (-1, -1), (1, -1), (1, 1)):
        pts += ride(26.0, pts[-1], (sx * 394.0, sy * 699.0))[1:] + l_rosette(sx, sy)[1:]
    return pts + ride(26.0, pts[-1], L_IN)[1:]


def l_laps(start, fns):
    """Laps of the oval from angle 0, alternately anticlockwise and clockwise."""
    pts = [start]
    for k, fn in enumerate(fns):
        pts += ell(fn, 0.0, TAU if k % 2 == 0 else -TAU)
    return pts


def l_angle(p):
    return math.atan2(p[1] / L_B, p[0] / L_A)


@functools.lru_cache(None)
def l_outer():
    """Six interlaced strands between two oval lines. Each strand starts where it crosses the
    one before, so nothing joins them but the strands themselves."""
    n, K, c, A = 30, 6, 0.90, 0.085
    strand = lambda k: (lambda a: c + A * math.sin(n * a + TAU * k / K))
    s = PI / 2 / n                                         # a crest of the first strand
    pts = [L_IN] + ell(lambda a: 1.0, 0.0, TAU) + ell(lambda a: 1.0, 0.0, s)
    for k in range(K):
        pts += ell(strand(k), s, s + TAU)
        if k < K - 1:
            nxt = (PI / 2 - PI / K - TAU * k / K) / n      # where it crosses the next strand
            while nxt < s:
                nxt += TAU / n
            pts += ell(strand(k), s, nxt)
            s = nxt
    low = (1.5 * PI - TAU * (K - 1) / K) / n               # a trough of the last strand
    while low < s:
        low += TAU / n
    pts += ell(strand(K - 1), s, low)
    return pts + ell(lambda a: 0.80, low, low + TAU)


@functools.lru_cache(None)
def l_middle():
    """A chain of ten great eyes, each with a smaller eye and a waist inside."""
    big = lambda sg: (lambda a: 0.62 + sg * 0.14 * math.sin(10 * a))
    small = lambda sg: (lambda a: 0.62 + sg * 0.065 * math.sin(10 * a))
    t0 = l_angle(l_outer()[-1])
    a1 = PI / 20
    while a1 < t0:
        a1 += PI / 5                                       # the next crest of the first strand
    x = a1 + PI / 20                                       # where every strand crosses
    pts = ell(lambda a: 0.80, t0, a1)
    pts += ell(big(1), a1, a1 + TAU) + ell(big(1), a1, x)
    pts += ell(big(-1), x, x - TAU) + ell(small(1), x, x + TAU) + ell(small(-1), x, x - TAU)
    pts += ell(lambda a: 0.62 + 0.14 * math.cos(20 * a) * math.sin(10 * a), x, x + TAU)
    low = a1 + PI / 10                                     # a trough of the first strand
    pts += ell(big(1), x, low)
    return pts + ell(lambda a: 0.46, low, low - TAU)


def l_centre():
    e = l_angle(l_middle()[-1])
    turns = 0.44 * L_B / 8.0
    n = int(turns * 240)
    pts = [(L_A * 0.46 * math.cos(e), L_B * 0.46 * math.sin(e))]
    for k in range(n + 1):
        f = k / n
        r, a = 0.44 * (1 - f) + 0.004, e - TAU * turns * f
        pts.append((L_A * r * math.cos(a), L_B * r * math.sin(a)))
    pts += [(0.0, 0.0)]
    pts += boss((0.0, 0.0), 8, 46.0, 28.0, 0.0)
    twelve = lambda sg: (lambda a: 0.29 + sg * 0.11 * math.cos(12 * a))
    six = lambda sg: (lambda a: 0.29 + sg * 0.11 * math.cos(6 * a))
    pts += ell(lambda a: 0.15, 0.0, TAU)
    pts += ell(twelve(-1), 0.0, TAU) + ell(twelve(-1), 0.0, PI / 24)       # to where the twelve-lobed strands cross
    pts += ell(twelve(1), PI / 24, PI / 24 - TAU) + ell(twelve(1), PI / 24, 0.0)
    pts += ell(six(1), 0.0, TAU) + ell(six(1), 0.0, PI / 12)               # six lobes, the same way
    pts += ell(six(-1), PI / 12, PI / 12 - TAU) + ell(six(-1), PI / 12, PI / 6)
    return pts + ell(lambda a: 0.43, PI / 6, PI / 6 + TAU)


# ================================================================== the week
WEEK = [
    ("Mon", "Carpet", C.ACTS),
    ("Tue", "Cathedral", [("Glazing", t_ground), ("Frame", t_frame), ("Rose window", t_rose),
                          ("Lancets", t_lancets), ("Lights", t_lights)]),
    ("Wed", "Paisley", [("Ground", w_ground), ("Borders", w_frame), ("Stems", w_stems),
                        ("Great paisleys", w_big), ("Small paisleys", w_small)]),
    ("Thu", "Tiles", [("Ground", h_ground), ("Frame", h_frame), ("Lattice", h_lattice),
                      ("Filled stars", h_stars), ("Rosettes", h_roses)]),
    ("Fri", "Tree", [("Ground", f_ground), ("Borders", f_frame), ("Trunk and branches", f_structure),
                     ("Leaves and blossom", f_blossom), ("Meadow", f_meadow)]),
    ("Sat", "Peacock", [("Ground", p_ground), ("Frame and quills", p_frame), ("Far feathers", p_outer),
                        ("Near feathers", p_inner), ("Body", p_body)]),
    ("Sun", "Lace", [("Ground", l_ground), ("Frame and corners", l_frame), ("Outer lace", l_outer),
                     ("Chain", l_middle), ("Centre", l_centre)]),
]
DAYS = [d for d, _, _ in WEEK]


def acts(day):
    return next(a for d, _, a in WEEK if d == day)


def title(day):
    return next(t for d, t, _ in WEEK if d == day)


def whole(day):
    pts = []
    for _, fn in acts(day):
        pts += fn()
    return C.to_table(pts, lead_in=True)


def picture_mon():
    """Monday, the Carpet: all five layers in one line (for a draft of the finished picture)."""
    return whole("Mon")


def picture_tue():
    """Tuesday, the Cathedral: rose window over three lancet windows, on diamond glazing."""
    return whole("Tue")


def picture_wed():
    """Wednesday, Paisley: rows of paisleys growing on stems inside a cable border."""
    return whole("Wed")


def picture_thu():
    """Thursday, Tiles: star-and-cross tiling with every second star filled."""
    return whole("Thu")


def picture_fri():
    """Friday, the Tree: tree of life with scrolled branches, blossoms and a meadow."""
    return whole("Fri")


def picture_sat():
    """Saturday, the Peacock: a fan of eyed feathers from the bottom of the table."""
    return whole("Sat")


def picture_sun():
    """Sunday, Lace: oval engine-turned lace with corner rosettes."""
    return whole("Sun")


PICTURES = [picture_mon, picture_tue, picture_wed, picture_thu, picture_fri, picture_sat, picture_sun]
