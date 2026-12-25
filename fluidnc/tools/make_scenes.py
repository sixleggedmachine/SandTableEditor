"""Richer Christmas countdown scenes (7-23 December), used by make_advent.py.

Every scene is one continuous line: frame, things hanging from the top edge, snow drifts,
and things standing on the snow. Shapes are hatch-filled so they read as solid in sand, and
the days-left numeral is part of the picture (on a bauble, a gift, a sign, as candles ...).
"""
import math

import make_christmas as xmas
from make_advent import (BARBS3, DEG, DIGITS, TAU, arc, at, band, bezier, flake, offset, petal, polar,
                         rotate_loop, scallop_circle, smooth, star_loop, tf)
from sandlib import CX, W, XMAX, XMIN, YMAX, YMIN, dist, orient

FINE, BOLD = 8.0, 14.0        # hatch pitch: fine wipes a textured background, bold reads on a combed one
HP, HA = BOLD, 0.0            # hatch pitch and angle for the scene being built
ROWS = 8                      # snow drift lines


def G(x):
    """Height of the top snow line at x."""
    return xmas.ground(ROWS - 1, x)[1]


# ------------------------------------------------------------------ toolkit
def closed(p):
    """The polygon with its first point repeated at the end."""
    p = list(p)
    return p if dist(p[0], p[-1]) < 1e-6 else p + [p[0]]


def _locate(poly, pt):
    best = None
    for i in range(len(poly) - 1):
        (ax, ay), (bx, by) = poly[i], poly[i + 1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / L2))
        q = (ax + dx * t, ay + dy * t)
        d = dist(q, pt)
        if best is None or d < best[0]:
            best = (d, i, t, q)
    return best[1:]


def _plen(p):
    return sum(dist(a, b) for a, b in zip(p, p[1:]))


def walk(poly, p, q):
    """Path from p to q along the polygon's outline, the shorter way round. The outline is
    closed here if it is not already."""
    poly = closed(poly)
    n = len(poly) - 1
    i, t, pp = _locate(poly, p)
    j, u, qq = _locate(poly, q)
    fwd = [pp]
    if not (i == j and u >= t):
        k = (i + 1) % n
        while True:
            fwd.append(poly[k])
            if k == j:
                break
            k = (k + 1) % n
    fwd.append(qq)
    back = [pp]
    if not (i == j and u <= t):
        k = i
        while True:
            back.append(poly[k])
            if k == (j + 1) % n:
                break
            k = (k - 1) % n
    back.append(qq)
    return fwd if _plen(fwd) <= _plen(back) else back


def hatch(poly, pitch, angle=0.0):
    """Zigzag sweeps that fill a closed polygon; each sweep starts and ends on the outline."""
    rot = angle * DEG
    rp = tf(poly, a=-rot)
    ys = [y for _, y in rp]
    y, row, regions = min(ys) + pitch * 0.5, 0, []
    while y < max(ys):
        xs = []
        for (x1, y1), (x2, y2) in zip(rp, rp[1:]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        claimed = set()
        for i in range(0, len(xs) - 1, 2):
            a0, b0 = xs[i], xs[i + 1]
            if b0 - a0 < 3:
                continue
            hit = None
            for idx, reg in enumerate(regions):
                if reg["last"] == row - 1 and idx not in claimed:
                    _, p0, p1 = reg["rows"][-1]
                    if min(b0, p1) - max(a0, p0) > 0:
                        hit = idx
                        break
            if hit is None:
                regions.append({"rows": [(y, a0, b0)], "last": row})
                claimed.add(len(regions) - 1)
            else:
                regions[hit]["rows"].append((y, a0, b0))
                regions[hit]["last"] = row
                claimed.add(hit)
        y += pitch
        row += 1
    sweeps = []
    for reg in regions:
        pts = []
        for k, (yy, a0, b0) in enumerate(reg["rows"]):
            pts += [(a0, yy), (b0, yy)] if k % 2 == 0 else [(b0, yy), (a0, yy)]
        sweeps.append(tf(pts, a=rot))
    return sweeps


def _entry(poly, p, angle):
    """Point on the outline reached from p along the hatch direction, so the hop hides in the hatch."""
    dx, dy = math.cos(angle * DEG), math.sin(angle * DEG)
    best = None
    for (ax, ay), (bx, by) in zip(poly, poly[1:]):
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        t = ((ax - p[0]) * ey - (ay - p[1]) * ex) / den
        u = ((ax - p[0]) * dy - (ay - p[1]) * dx) / den
        if 0 <= u <= 1 and (best is None or abs(t) < abs(best)):
            best = t
    return p if best is None else (p[0] + dx * best, p[1] + dy * best)


def filled(poly, inside=(), pitch=None, angle=None):
    """Outline, hatch fill, then the inside paths. Starts and ends at poly[0], so put the point
    the shape is attached by first. pitch None = the module's current pitch (HP), 0 = no hatch.
    Each inside path must end where it starts (otherwise a straight line back to its first
    point is added). It is reached from the outline along the hatch direction; an inside path
    whose first point lies on the outline is entered right there."""
    pitch = HP if pitch is None else pitch
    angle = HA if angle is None else angle
    poly = closed(poly)
    path, cur = list(poly), poly[0]
    sw = hatch(poly, pitch, angle) if pitch else []
    while sw:
        best = min(range(len(sw)), key=lambda i: min(dist(cur, sw[i][0]), dist(cur, sw[i][-1])))
        s = sw.pop(best)
        if dist(cur, s[-1]) < dist(cur, s[0]):
            s = s[::-1]
        path += walk(poly, cur, s[0]) + s
        cur = s[-1]
    for p in inside:
        w = walk(poly, cur, _entry(poly, p[0], angle) if pitch else p[0])
        path += w + list(p) + [p[0], w[-1]]
        cur = w[-1]
    return path + walk(poly, cur, poly[0])


def solid_digit(ch, cx, cy, unit, entry="top", half=None, at_top=None):
    """Fat digit made of nested outlines, centred on (cx, cy). Starts and ends at its top
    (or bottom) point. at_top: optional path added at the digit's highest point.
    Size: 1.6 * unit + 2 * half tall and up to unit + 2 * half wide, where half (half the
    stroke width) defaults to max(9, 0.12 * unit)."""
    half = half or max(9.0, unit * 0.12)
    stroke = [(cx + (ux - 0.5) * unit, cy + (uy - 0.8) * unit) for ux, uy in DIGITS[ch]]
    loops, d = [], half
    while d > 2.5:
        loops.append(band(stroke, d))
        d -= 7.0
    outer = loops[0]
    pick = max if entry == "top" else min
    outer = rotate_loop(outer, pick(range(len(outer) - 1), key=lambda i: outer[i][1]))
    path = list(outer)
    if at_top is not None:
        ti = max(range(len(outer) - 1), key=lambda i: outer[i][1])
        path = outer[:ti + 1] + list(at_top) + outer[ti:]
    if len(loops) > 1:
        w = walk(outer, outer[0], loops[1][0])
        path += w
        for lp in loops[1:]:
            path += lp
        path += w[::-1]
    return path


def number(text, cx, cy, unit, entry="top", half=None):
    """Solid digits of text side by side, centred on (cx, cy); a list with one path per digit.
    half = half the stroke width (default max(9, 0.12 * unit)); larger is bolder."""
    n = len(text)
    return [solid_digit(ch, cx + (i - (n - 1) / 2) * unit * 1.15, cy, unit, entry, half) for i, ch in enumerate(text)]


def resample(pts, step):
    """The same polyline with points every `step` mm."""
    out, carry = [pts[0]], 0.0
    for a, b in zip(pts, pts[1:]):
        L = dist(a, b)
        if L < 1e-9:
            continue
        d = step - carry
        while d <= L:
            out.append((a[0] + (b[0] - a[0]) * d / L, a[1] + (b[1] - a[1]) * d / L))
            d += step
        carry = L - (d - step)
    if dist(out[-1], pts[-1]) > step * 0.3:
        out.append(pts[-1])
    return out


def candy(stroke, half, block=6):
    """Thick ribbon along a smooth stroke with candy stripes. Starts and ends at the left of
    the stroke's first point."""
    p = resample(stroke, 7.0)
    n = len(p)
    L, R = [], []
    for i in range(n):
        a, b = p[max(i - 1, 0)], p[min(i + 1, n - 1)]
        d = dist(a, b) or 1e-9
        nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
        L.append((p[i][0] + nx * half, p[i][1] + ny * half))
        R.append((p[i][0] - nx * half, p[i][1] - ny * half))
    path = L + [R[-1]]
    for i in range(n - 2, -1, -1):
        path.append(R[i])
        if (i // block) % 2 == 0:
            path += [L[min(n - 1, i + 3)], R[i]]
    path.append(L[0])
    return path, R[0]


def twist(x, y_top, y_bot, amp=7.0, wave=56.0):
    """A string from (x, y_top) down to (x, y_bot) as two strands that cross like a twisted
    cord: returns (the way down, the way back up). A straight single line vanishes when the
    background stripes run the same way; this reads on any background."""
    n = max(2, int(round((y_top - y_bot) / (wave / 2))))            # half waves
    down = [(x + amp * math.sin(math.pi * k / 8), y_top + (y_bot - y_top) * k / (8 * n)) for k in range(8 * n + 1)]
    return down, [(2 * x - px, py) for px, py in down[::-1]]


def bow(p, size):
    """Ribbon bow of four loops, drawn from the knot p and back to it."""
    return at(petal(150, size, size * 0.75) + petal(30, size, size * 0.75)
              + petal(250, size * 0.6, size * 0.3) + petal(290, size * 0.6, size * 0.3), p)


def circle(c, r, start=90, n=None):
    """Closed circle from the angle `start` (degrees; 90 = top), clockwise."""
    return arc(c[0], c[1], r, start, start - 360, n or max(24, int(r * 0.8)))


def place(path, cx, s=1.0, dy=0.0):
    """Stand a local path (base at y = 0) on the snow at cx -> (x0, x1, path)."""
    wpts = tf(path, dx=cx, dy=G(cx) + dy, s=s)
    return (wpts[0][0], wpts[-1][0], wpts)


def scene(hang=(), stand=(), lines=()):
    """One continuous Christmas scene, already turned for the table: frame, garlands across (lines = [(y, sag, [(u 0..1, fn(point) -> path)])]), things hanging from the top edge (hang = [(x, path that starts and ends at its top point)]), eight wavy snow lines at the bottom, and things standing on the snow (stand = [place(...)])."""
    pts = [(XMIN, YMIN)]
    for y, sag, items in sorted(lines, key=lambda l: l[0]):
        marks = sorted([(k / 60, None) for k in range(61)] + [(u, fn) for u, fn in items], key=lambda m: m[0])
        plain = []
        for u, fn in marks:
            p = (XMIN + W * u, y - sag * 4 * u * (1 - u))
            pts.append(p)
            plain.append(p)
            if fn:
                pts += fn(p) + [p]
        pts += plain[::-1]
    pts.append((XMIN, YMAX))
    for x, path in sorted(hang, key=lambda h: h[0]):
        pts += [(x, YMAX)] + path + [(x, YMAX)]
    pts += [(XMAX, YMAX), (XMAX, YMIN)]
    for k in range(ROWS - 1):
        a, b = (XMAX, XMIN) if k % 2 == 0 else (XMIN, XMAX)
        pts += xmas.ground_row(k, a, b)
    top = ROWS - 1
    a, b = (XMAX, XMIN) if top % 2 == 0 else (XMIN, XMAX)
    cur = a
    for x0, x1, path in sorted(stand, key=lambda s: s[0], reverse=a > b):
        if a > b:
            x0, x1, path = x1, x0, path[::-1]
        pts += xmas.ground_row(top, cur, x0) + path
        cur = x1
    pts += xmas.ground_row(top, cur, b)
    return orient(pts)


def hflake(x, y, r, barbs=None):
    """Hanging snowflake with its top at (x, y): an entry for scene(hang=...). Double-stroked when the hatch is FINE."""
    p = flake((x, y), r, barbs) if barbs else flake((x, y), r)
    if HP == FINE:      # no comb today: double every stroke so it holds its own against the texture
        p = p + [(px + 7, py - 7) for px, py in p[::-1]] + [p[0]]
    return (x, p)


def hstar(x, y, R, rays=0.0):
    """Hanging filled star with its top at (x, y): an entry for scene(hang=...)."""
    R = max(R, 52.0)
    return (x, filled(star_loop((x, y - R), R, ratio=0.45), pitch=FINE))


# ------------------------------------------------------------------ objects
def tree_poly(w, h, tiers=3, star_r=0.0):
    """Outline of a tiered fir tree, base centred on (0, 0), from the left of the trunk round to the right."""
    th = 0.12 * h
    step = (h - th) / tiers
    left = [(-22, 0), (-22, th)]
    for i in range(tiers):
        wi = w / 2 * (1 - 0.22 * i)
        left.append((-wi, th + i * step))
        if i < tiers - 1:
            left.append((-0.45 * w / 2 * (1 - 0.22 * (i + 1)), th + (i + 1) * step))
    top = [(0.0, h)]
    if star_r:
        top = [(0.0, h)] + xmas.star((0.0, h), star_r, star_r * 0.4) + [(0.0, h)]
    return left + top + [(-x, y) for x, y in left[::-1]]


def tree(cx, w, h, tiers=3, star_r=0.0):
    """Filled fir tree standing on the snow at cx: an entry for scene(stand=...)."""
    return place(filled(tree_poly(w, h, tiers, star_r)) + [(22, 0)], cx)


def gift(cx, w, h, text="", unit=0.0, bow_size=None):
    """Filled gift box with lid and bow standing on the snow at cx, optional number on it: an entry for scene(stand=...)."""
    body = [(-w / 2, 0), (-w / 2, h), (w / 2, h), (w / 2, 0)]
    ins = number(text, 0, h * 0.46, unit) if text else []
    lid = [(-w / 2, h), (-w / 2 - 18, h), (-w / 2 - 18, h + 50), (0, h + 50)]
    lid += bow((0, h + 50), bow_size or w * 0.42)
    lid += [(w / 2 + 18, h + 50), (w / 2 + 18, h), (w / 2, h), (w / 2, 0)]
    return place(filled(body, ins) + lid, cx)


def bauble(cx, top_y, r, text="", unit=0.0):
    """Filled round ornament with a cap, hanging with its top at (cx, top_y), optional number on it: an entry for scene(hang=...)."""
    cap = [(cx, top_y), (cx + 28, top_y), (cx + 28, top_y - 38), (cx - 28, top_y - 38), (cx - 28, top_y),
           (cx, top_y), (cx, top_y - 38)]
    c = (cx, top_y - 38 - r)
    ins = number(text, cx, c[1], unit) if text else []
    return (cx, cap + filled(circle(c, r), ins) + [(cx, top_y)])


def flame_loop(base, h, w, n=60):
    """Candle-flame teardrop standing on `base`, h tall and w wide, from the base and back."""
    out = []
    for k in range(n + 1):
        t = TAU * k / n
        out.append((base[0] + w / 2 * math.sin(t) * (0.35 + 0.65 * (1 + math.cos(t)) / 2),
                    base[1] + h * (1 - math.cos(t)) / 2))
    return out


def holly_leaf(p, angle_deg, L, Wd):
    """Spiky leaf from p pointing along angle_deg, L long and Wd wide, with its midrib; starts and ends at p."""
    local = []
    for k in range(121):
        t = math.pi + TAU * k / 120
        m = 1 - 0.3 * abs(math.sin(4 * t))
        local.append((L / 2 * math.cos(t) + L / 2, Wd / 2 * math.sin(t) * m))
    tip = (L * 0.92, 0.0)
    return tf(local + [tip, (0.0, 0.0)], dx=p[0], dy=p[1], a=angle_deg * DEG)


def stocking(text, unit=95.0, mirror=False):
    """Filled stocking hanging from (0, 0) with a number on it; local coordinates, move it with tf or at."""
    m = -1 if mirror else 1
    foot = smooth([(95, -95), (95, -330), (250, -400), (300, -470), (290, -540), (230, -580), (60, -580),
                   (-60, -570), (-110, -520), (-95, -430), (-95, -95)])
    cuff = [(110, -95)]
    for x in (55, 0, -55):
        cuff += [(x, -95), (x, 0), (x, -95)]
    cuff += [(-110, -95), (110, -95), (95, -95)]
    fl = lambda pts: [(m * x, y) for x, y in pts]
    return (fl([(0, 0), (110, 0)] + cuff) + filled(fl(foot), number(text, 0, -250, unit))
            + fl([(-110, -95), (-110, 0), (0, 0)]))


def mitten(text, unit=85.0, mirror=False):
    """Filled mitten hanging from (0, 0) with a number on it; local coordinates, move it with tf or at."""
    m = -1 if mirror else 1
    fl = lambda pts: [(m * x, y) for x, y in pts]
    hand = smooth([(80, -70), (95, -200), (90, -300), (40, -360), (-40, -360), (-90, -300), (-95, -200),
                   (-150, -190), (-185, -130), (-150, -85), (-95, -110), (-80, -70)])
    cuff = [(70, -70)]
    for x in (35, 0, -35):
        cuff += [(x, -70), (x, 0), (x, -70)]
    cuff += [(-70, -70), (80, -70)]
    return (fl([(0, 0), (70, 0)] + cuff) + filled(fl(hand), number(text, 0, -215, unit))
            + fl([(-70, -70), (-70, 0), (0, 0)]))


# ------------------------------------------------------------------- scenes
def s_candy(n):
    """18: the 1 is a candy cane, the 8 a candy twist."""
    cane = [(0, 0), (0, 500)] + arc(-85, 500, 85, 0, 180)[1:] + [(-170, 455)]
    c1, e1 = candy(cane, 30)
    u = 350.0
    eight = (arc(0, 0.42 * u, 0.40 * u, -90, 90) + arc(0, 1.2 * u, 0.38 * u, -90, 270)[1:]
             + arc(0, 0.42 * u, 0.40 * u, 90, 270)[1:])
    c8, _ = candy(eight, 30)
    cane_path = [(-30, 0)] + c1 + [e1]
    eight_path = [(0, 0)] + at(c8, (0, 32)) + [(0, 0)]
    hang = [hflake(110, 1290, 70), hflake(300, 1120, 50), hflake(455, 1330, 60, BARBS3),
            hflake(640, 1160, 55), hflake(780, 1320, 65)]
    return scene(hang=hang, stand=[place(cane_path, 290), place(eight_path, 590)])


def s_holly(n):
    """17: numeral ornaments inside a holly wreath."""
    c, R = (CX, 800.0), 300.0
    T = (CX, c[1] + R)
    path = [T] + bow(T, 150)
    N = 12
    prev = 90.0
    for k in range(1, N):
        th = 90.0 - 360.0 * k / N
        path += arc(c[0], c[1], R, prev, th)[1:]
        q = path[-1]
        path += holly_leaf(q, th - 62, 150, 78) + holly_leaf(q, th - 122, 118, 62)
        if k % 3 == 0:
            for b in (0, 120, 240):
                bc = (q[0] + 20 * math.cos((th + b) * DEG), q[1] + 20 * math.sin((th + b) * DEG))
                path += arc(bc[0], bc[1], 20, th + b + 180, th + b + 540, 16) + [q]
        prev = th
    path += arc(c[0], c[1], R, prev, -270)[1:]
    Hp = (CX, c[1] + 172)
    path.append(Hp)
    for d in number(str(n), CX, c[1] - 10, 135):
        path += d + [Hp]
    path += [Hp, T]
    hang = [(CX, path), hflake(90, 1330, 60), hflake(770, 1330, 60)]
    return scene(hang=hang, stand=[gift(130, 170, 130, bow_size=90), gift(730, 170, 130, bow_size=90)])


def bell(apex, s, tilt, text, unit):
    """Filled bell hanging from `apex`, scaled by s and tilted by `tilt` degrees, with a number on it."""
    right = []
    for k in range(41):
        f = k / 40
        hw = 190 * math.sin(f * math.pi / 2) ** 0.6 + 75 * f ** 6
        right.append((hw, -420 * f))
    left = [(-x, y) for x, y in right[::-1]]
    local = [(0, 0)] + right[1:] + [(0, -420)] + arc(0, -466, 46, 90, 450) + left[:-1]
    poly = tf(local, dx=apex[0], dy=apex[1], s=s, a=tilt * DEG)
    dc = tf([(0, -265)], dx=apex[0], dy=apex[1], s=s, a=tilt * DEG)[0]
    return filled(poly, number(text, dc[0], dc[1], unit))


def s_bells(n):
    """16: a digit on each bell."""
    t = str(n)
    K = (CX, 1295.0)
    a1, a2 = (285.0, 1150.0), (585.0, 900.0)
    path = [K] + bow(K, 170) + [a1] + bell(a1, 0.78, -8, t[0], 115) + [K, a2] + bell(a2, 0.78, 8, t[1], 115) + [K]
    return scene(hang=[(CX, path), hflake(760, 1290, 60), hflake(90, 1340, 45)],
                 stand=[tree(170, 250, 400), gift(330, 150, 120, bow_size=80)])


def s_stockings(n):
    """15: two stockings on the mantel, a fire below."""
    t = str(n)
    yt, yb = 1345.0, 1300.0
    path = [(60, yt), (800, yt), (800, yb)]
    x = 800.0
    spots = {560: (t[1], False), 300: (t[0], True)}
    while x > 60:
        x -= 37
        path += [(x + 18.5, yb), (x + 18.5, yb - 18), (x, yb - 18), (x, yb)]
        for sx, (ch, mir) in spots.items():
            if x <= sx < x + 37:
                top = (sx, yb - 45)
                path += [(sx, yb)] + [top] + tf(stocking(ch, mirror=mir), dx=sx, dy=yb - 45, s=0.92) + [(sx, yb)]
    path += [(60, yb), (60, yt)]
    fire = [(-200, 0), (200, 0)] + arc(200, 30, 30, -90, 90) + [(0, 60)]
    for h, w, dx in ((330, 250, 0), (220, 160, 0), (125, 85, 0), (190, 120, -105), (170, 110, 105)):
        fl = flame_loop((dx, 60), h, w)
        fire += [(dx, 60)] + (filled(fl, pitch=FINE) if h < 130 else fl) + [(0, 60)]
    fire += [(-200, 60)] + arc(-200, 30, 30, 90, 270) + [(-120, 0), (-120, 22), (120, 22), (120, 40), (-150, 40),
                                                         (-150, 0), (200, 0)]
    return scene(hang=[(60, path)], stand=[place(fire, CX, s=1.3)])


def s_candles(n):
    """14: the digits are candles."""
    t = str(n)
    u = 300.0
    tray = [(-340, 0), (-340, 44), (340, 44), (340, 0)]
    ins = []
    for i, ch in enumerate(t):
        cx = (i - (len(t) - 1) / 2) * u * 1.25
        cy = 44 + 4 + 0.8 * u + 0.12 * u
        tip_x = cx + (DIGITS[ch][max(range(len(DIGITS[ch])), key=lambda k: DIGITS[ch][k][1])][0] - 0.5) * u
        top = (tip_x, cy + 0.8 * u + 0.12 * u)
        wick = (top[0], top[1] + 26)
        glow = [wick] + flame_loop(wick, 150, 62) + flame_loop(wick, 95, 36)
        halo_c = (wick[0], wick[1] + 70)
        halo = polar(halo_c, lambda a: 118 + 12 * math.cos(14 * (a + math.pi / 2) + math.pi), -90, 270, 240)
        glow += [(wick[0], wick[1] - 0)] + [halo[0]] + halo + [halo[0], wick, top]
        ins.append(solid_digit(ch, cx, cy, u, entry="bottom", at_top=[top] + glow))
    path = filled(tray, ins, pitch=FINE, angle=0) + [(340, 0)]
    return scene(hang=[hflake(100, 1300, 70), hstar(300, 1420, 55, 28), hflake(455, 1330, 55),
                       hstar(620, 1410, 50, 26), hflake(770, 1290, 65)],
                 stand=[place(path, CX)])


def s_gifts(n):
    """13: a digit on each gift."""
    t = str(n)
    return scene(hang=[hflake(100, 1250, 65), bauble(255, 1300, 62), hstar(420, 1330, 60, 30),
                       bauble(585, 1210, 70), hflake(760, 1290, 70), hflake(430, 1010, 55)],
                 stand=[gift(235, 360, 420, t[0], 175), gift(625, 390, 560, t[1], 225)])


def s_baubles(n):
    """12: a digit on each bauble."""
    t = str(n)
    return scene(hang=[bauble(245, 1180, 195, t[0], 155), bauble(610, 930, 205, t[1], 160),
                       hstar(480, 1400, 55, 28), hflake(740, 1330, 60), hflake(70, 1340, 45)],
                 stand=[gift(150, 200, 170, bow_size=100), tree(330, 190, 260)])


def wool_hat():
    """Filled bobble hat hanging from (0, 0); local coordinates."""
    dome = arc(0, -240, 150, 90, 180) + arc(0, -240, 150, 0, 90)
    pom = scallop_circle((0, -45), 38, 9, 10, 90)
    brim = [(150, -240), (165, -240), (165, -292)]
    x = 165.0
    while x > -165:
        x -= 30
        brim += [(x, -292), (x, -240), (x, -292)]
    brim += [(-165, -292), (-165, -240), (-150, -240)]
    return ([(0, 0)] + pom + [(0, -90)] + filled(dome) + arc(0, -240, 150, 90, 0) + brim
            + arc(0, -240, 150, 180, 90) + [(0, 0)])


def s_mittens(n):
    """11: a digit on each mitten, pegged to a line."""
    t = str(n)
    line = (1330.0, 70.0, [
        (0.185, lambda p: [(p[0], p[1] - 30)] + tf(mitten(t[0], mirror=True), dx=p[0], dy=p[1] - 30, s=1.3)),
        (0.50, lambda p: [(p[0], p[1] - 330)] + tf(wool_hat(), dx=p[0], dy=p[1] - 330, s=0.8)),
        (0.815, lambda p: [(p[0], p[1] - 30)] + tf(mitten(t[1]), dx=p[0], dy=p[1] - 30, s=1.3)),
    ])
    return scene(lines=[line], stand=[tree(140, 230, 330), tree(330, 260, 400), tree(560, 260, 400),
                                      tree(725, 230, 330)])


def s_snowman(n):
    """10: the snowman's sign."""
    c1, r1, c2, r2, c3, r3 = (0, 165), 165, (0, 455), 125, (0, 670), 90

    def P(c, r, deg):
        return (c[0] + r * math.cos(deg * DEG), c[1] + r * math.sin(deg * DEG))

    def arm(deg, sx):
        p = P(c2, r2, deg)
        e = (p[0] + sx * (70 if sx > 0 else 110), p[1] + 75)
        return [p, e, (e[0] + sx * 30, e[1] + 40), e, (e[0] + sx * 38, e[1] - 8), e, p]

    def ball(c, r, ins=()):
        return filled(arc(c[0], c[1], r, -90, 270, 80), ins)

    buttons = [circle((0, y), 15, 90, 14) for y in (520, 455, 390)]
    eyes = [circle((x, 700), 11, 90, 12) for x in (-32, 32)]
    nose = [P(c3, r3, -8), (P(c3, r3, -8)[0] + 75, P(c3, r3, -8)[1] - 4), P(c3, r3, -8)]
    hat = filled([(0, 760), (-115, 760), (-75, 760), (-75, 880), (75, 880), (75, 760), (115, 760)], pitch=FINE, angle=0)
    man = (ball(c1, r1) + arc(*c1, r1, -90, 90) + ball(c2, r2, buttons) + arc(*c2, r2, -90, 20) + arm(20, 1)
           + arc(*c2, r2, 20, 90) + ball(c3, r3, eyes) + arc(*c3, r3, -90, -8) + nose + arc(*c3, r3, -8, 90)
           + hat + arc(*c3, r3, 90, 270) + arc(*c2, r2, 90, 160) + arm(160, -1) + arc(*c2, r2, 160, 270)
           + arc(*c1, r1, 90, 270))
    bw, bh, by = 330.0, 240.0, 300.0
    board = [(-bw / 2, by), (-bw / 2, by + bh), (bw / 2, by + bh), (bw / 2, by)]
    inner = [(-bw / 2 + 14, by + 14), (-bw / 2 + 14, by + bh - 14), (bw / 2 - 14, by + bh - 14),
             (bw / 2 - 14, by + 14), (-bw / 2 + 14, by + 14)]
    sign = ([(-12, 0), (-12, by), (-bw / 2, by)] + filled(board, [inner] + number(str(n), 0, by + bh / 2, 125), pitch=0)
            + [(12, by), (12, 0)])
    return scene(hang=[hflake(90, 1330, 60), hflake(250, 1380, 40), hflake(455, 1300, 70, BARBS3),
                       hflake(650, 1150, 60), hflake(780, 1340, 50)],
                 stand=[place(man, 320, s=1.1), place(sign, 660)])


def s_gingerbread(n):
    """9: iced on the gingerbread man."""
    half = [(-170, 0), (-195, 70), (-125, 300), (-135, 360), (-265, 405), (-305, 455), (-285, 505), (-235, 515),
            (-110, 480), (-70, 515)]
    left = smooth(half)
    right = [(-x, y) for x, y in left[::-1]]
    head = arc(0, 640, 135, 241, -61)
    legs = smooth([(170, 0), (55, 0), (0, 235), (-55, 0), (-170, 0)], 1)
    poly = left + head[1:-1] + right + legs[1:]

    def icing(a, b, k=7):
        z = []
        for i in range(k + 1):
            u = i / k
            off = 0 if i in (0, k) else (10 if i % 2 else -10)
            z.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u + off))
        return z + z[::-1]

    ins = [circle((-45, 675), 15, 90, 14), circle((45, 675), 15, 90, 14),
           arc(0, 640, 70, 215, 325) + arc(0, 640, 70, 325, 215),
           icing((-268, 418), (-232, 505)), icing((232, 505), (268, 418)),
           icing((-182, 55), (-88, 55)), icing((88, 55), (182, 55))]
    ins += number(str(n), 0, 385, 150)
    man = filled(poly, ins)
    return scene(hang=[hstar(90, 1390, 55, 28), hflake(455, 1420, 70), hstar(770, 1390, 55, 28),
                       hflake(120, 1050, 55), hflake(740, 1050, 55)],
                 stand=[place(man, CX, s=1.25)])


def s_wreath8(n):
    """8: two wreaths make the figure."""
    def ring(c, R):
        k = R / 300.0
        outer = scallop_circle(c, R, 22 * k, 18, 90)
        braid = polar(c, lambda a: R * 0.80 + R * 0.13 * math.sin((11 + 1 / 5) * (a - math.pi / 2)), 90, 90 + 1800, 1500)
        inner = polar(c, lambda a: R * 0.58 - 16 * k * abs(math.sin(7 * (a - math.pi / 2))), 90, 450, 300)
        return outer, outer + braid + inner + [outer[0]]

    cu, Ru, cl, Rl = (CX, 1085.0), 205.0, (CX, 590.0), 265.0
    ou, upper = ring(cu, Ru)
    ol, lower = ring(cl, Rl)
    T = ou[0]
    half = ou[:len(ou) // 2 + 1]
    path = [T] + bow(T, 170) + upper + half + [ol[0]] + lower + [ol[0]] + half[::-1]
    return scene(hang=[(CX, path), hflake(95, 1320, 60), hflake(765, 1320, 60), hstar(110, 900, 50, 26),
                       hstar(750, 900, 50, 26)],
                 stand=[gift(140, 170, 140, bow_size=90), gift(725, 170, 140, bow_size=90)])


def s_lights(n):
    """7: a string of lights bent into the numeral."""
    def bulb(p, ang):
        q = (p[0] + 14 * math.cos(ang * DEG), p[1] + 14 * math.sin(ang * DEG))
        return [q] + filled(at(petal(ang, 88, 64), q), pitch=FINE) + [p]

    def lerp(a, b, u):
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

    A1, B, C = (0.0, 46.0), (400.0, 1060.0), (-190.0, 1060.0)
    diag = math.degrees(math.atan2(B[1] - A1[1], B[0] - A1[0]))
    o = offset([A1, B, C], 5.0)                 # out along the inside of the 7 ...
    r = offset([C, B, A1], 5.0)                 # ... and back along the outside: a double wire
    path = [(-34, 0), (-34, 46), (34, 46), (34, 0), (-34, 0), (0, 0), (0, 46), o[0]]
    for k in range(5):
        p = lerp(o[0], o[1], (k + 0.75) / 6.3)
        path += [p] + bulb(p, diag + 90)
    path.append(o[1])
    for k in range(4):
        p = lerp(o[1], o[2], (k + 0.6) / 4.2)
        path += [p] + bulb(p, -90)
    path += [o[2], r[0]]
    for k in range(4):
        p = lerp(r[0], r[1], (k + 0.35) / 4.4)
        path += [p] + bulb(p, 90)
    path += [r[1], r[2]]
    for k in range(6):
        p = lerp(r[2], r[3], (k + 0.45) / 6.3)
        path += [p] + bulb(p, diag - 90)
    path += [r[3], (0, 46), (0, 0), (34, 0)]
    return scene(hang=[hflake(75, 1000, 55), hflake(790, 1000, 50)],
                 stand=[tree(130, 220, 400), place(path, 330), gift(690, 210, 200, bow_size=115)])


def s_angel(n):
    """6: embroidered on the angel's gown."""
    hem = []
    for k in range(9):
        x0 = 230 - 460 * k / 8
        hem.append((x0, 0))
        if k < 8:
            hem += arc(x0 - 28.75, 0, 28.75, 0, -180, 8)[1:-1]
    gown = [(-230, 0), (-40, 520), (40, 520)] + hem
    body = filled(gown, number(str(n), 0, 215, 150))

    def wing(deg, p):
        return at(petal(deg, 370, 250) + petal(deg, 280, 175) + petal(deg, 185, 105), p)

    halo = [(0, 670), (0, 690)] + [(85 * math.cos((-90 + 9 * k) * DEG), 715 + 25 * math.sin((-90 + 9 * k) * DEG))
                                   for k in range(41)] + [(0, 690), (0, 670)]
    head = filled(arc(0, 595, 75, -90, 270, 60)) + arc(0, 595, 75, 270, 90) + halo + arc(0, 595, 75, 90, -90)
    local = (body + [(-40, 520)] + wing(152, (-40, 520)) + [(0, 520)] + head + [(40, 520)]
             + wing(28, (40, 520)) + [(230, 0)])
    return scene(hang=[hstar(90, 1400, 55, 30), hstar(250, 1280, 45, 24), hstar(455, 1420, 65, 34),
                       hstar(660, 1280, 45, 24), hstar(770, 1400, 55, 30)],
                 stand=[place(local, CX, s=1.07)])


def s_star(n):
    """5: in the heart of the star over the town."""
    c, R = (CX, 1040.0), 300.0
    poly = star_loop(c, R)
    star = filled(poly, number(str(n), CX, c[1] - 6, 105))
    sky = [(70, 120, 0), (95, 230, 1), (115, 150, 1), (85, 300, 2), (140, 130, 1), (95, 250, 1), (120, 160, 0),
           (80, 105, 1)]
    x, prof, wins = 0.0, [(0.0, 0.0)], []
    for wd, h, kind in sky:
        prof.append((x, h))
        if kind:
            prof.append((x + wd / 2, h + wd * (0.45 if kind == 1 else 1.7)))
        prof.append((x + wd, h))
        if wd > 80:
            wins.append([(x + wd / 2 - 16, h * 0.5), (x + wd / 2 - 16, h * 0.5 + 34), (x + wd / 2 + 16, h * 0.5 + 34),
                         (x + wd / 2 + 16, h * 0.5), (x + wd / 2 - 16, h * 0.5)])
        x += wd
    prof.append((x, 0.0))
    town = [(px - x / 2, py) for px, py in prof]
    wins = [[(px - x / 2, py) for px, py in wn] for wn in wins]
    return scene(hang=[(CX, star), hstar(100, 1380, 40, 20), hstar(790, 1340, 40, 20), hstar(150, 1010, 34, 18),
                       hstar(760, 960, 34, 18)],
                 stand=[place(filled(town, wins) + [(x / 2, 0)], CX, s=1.0)])


def s_reindeer(n):
    """4: on the reindeer's collar tag."""
    def P(deg):
        a = deg * DEG
        return (125 * (1 + 0.22 * math.sin(a)) * math.cos(a), 300 + 185 * math.sin(a))

    def run(a0, a1):
        k = max(2, int(abs(a1 - a0) / 4))
        return [P(a0 + (a1 - a0) * i / k) for i in range(k + 1)]

    def antler(deg, sx):
        p = P(deg)
        b1, b2, b3 = (p[0] + sx * 60, p[1] + 120), (p[0] + sx * 150, p[1] + 230), (p[0] + sx * 190, p[1] + 330)
        one = [p, b1, (b1[0] - sx * 10, b1[1] + 100), b1, b2, (b2[0] + sx * 90, b2[1] + 40), b2,
               (b2[0] - sx * 20, b2[1] + 90), b2, b3]
        return one + at(one[::-1], (sx * 11, 0)) + [p]

    neck = [(-60, 130), (-185, -400), (185, -400), (60, 130)]
    tag = filled(circle((0, -215), 92), number(str(n), 0, -215, 92), pitch=FINE, angle=0)
    collar = [(-112, -90), (112, -90), (118, -116), (-118, -116), (-112, -90)]
    bust = filled(neck, [collar, [(0, -116), (0, -123)] + tag + [(0, -116)]])
    nose = filled(circle((0, 172), 50, 90), pitch=FINE, angle=0)
    eyes = [circle((x, 345), 15, 90, 12) for x in (-50, 50)]
    outline = (run(240, 390) + at(petal(20, 135, 80), P(30)) + run(390, 430) + antler(70, 1) + run(430, 470)
               + antler(110, -1) + run(470, 510) + at(petal(160, 135, 80), P(150)) + run(510, 600))
    local = ([(-185, -400)] + bust[1:] + outline + filled(run(240, 600), eyes + [nose])
             + [(-60, 130), (60, 130), (185, -400)])
    return scene(hang=[hflake(85, 760, 55), hflake(790, 760, 55)],
                 stand=[place(local, CX, s=1.0, dy=400)])


def s_forest(n):
    """3: three trees, and the numeral in the moon."""
    return scene(hang=[hflake(110, 1180, 60), hflake(280, 1340, 45), hflake(470, 1400, 40),
                       bauble(690, 1300, 135, str(n), 110)],
                 stand=[tree(165, 270, 580, 4), tree(CX - 15, 390, 870, 5, star_r=55), tree(700, 270, 580, 4)])


def s_hat(n):
    """2: stitched on Santa's hat."""
    body = [(-170, 100)] + bezier((-170, 100), (-150, 520), (150, 480))[1:] + bezier((150, 480), (110, 330), (190, 100))[1:]
    pom_c = (205.0, 455.0)
    a0 = math.degrees(math.atan2(480 - pom_c[1], 150 - pom_c[0]))
    pom = polar(pom_c, lambda a: 62 + 9 * math.cos(10 * (a - a0 * DEG)), a0, a0 + 360, 200)
    hat = filled(body, [[(150, 480), pom[0]] + pom + [(150, 480)]] + number(str(n), -5, 255, 140))
    fur = [(190 - 360 * k / 40, 100 - 22 * abs(math.sin(math.pi * 5 * k / 40))) for k in range(41)]
    local = ([(-240, 0), (-250, 50), (-240, 100), (-170, 100)] + hat + [(190, 100)] + fur + fur[::-1]
             + [(240, 100), (250, 50), (240, 0)])
    return scene(hang=[hflake(100, 1300, 70), hflake(270, 1150, 50), hflake(455, 1340, 60, BARBS3),
                       hflake(640, 1180, 50), hflake(780, 1310, 65)],
                 stand=[place(local, CX, s=1.4)])


def holly_ring(c, R, Lout, Lin, N=12):
    """Ring of holly leaves and berries; starts and ends at the top of the ring."""
    path, prev = [(c[0], c[1] + R)], 90.0
    for k in range(1, N):
        th = 90.0 - 360.0 * k / N
        path += arc(c[0], c[1], R, prev, th)[1:]
        q = path[-1]
        path += holly_leaf(q, th - 62, Lout, Lout * 0.52) + holly_leaf(q, th - 122, Lin, Lin * 0.52)
        if k % 2 == 0:
            for b in (0, 120, 240):
                bc = (q[0] + 18 * math.cos((th + b) * DEG), q[1] + 18 * math.sin((th + b) * DEG))
                path += arc(bc[0], bc[1], 18, th + b + 180, th + b + 540, 16) + [q]
        prev = th
    return path + arc(c[0], c[1], R, prev, -270)[1:]


def s_showpiece(_n=None):
    """Christmas Day: a great wreath medallion with 25 at its heart, over trees and gifts."""
    c = (CX, 900.0)
    outer = scallop_circle(c, 398, 16, 24, 90)
    braid = polar(c, lambda a: 364 + 20 * math.sin((15 + 1 / 5) * (a - math.pi / 2)), 90, 90 + 1800, 2000)
    inner = circle(c, 336, 90, 200)
    med = scallop_circle(c, 128, 12, 16, 90)
    T = outer[0]
    path = ([T] + bow(T, 150) + outer + braid + inner + holly_ring(c, 232, 108, 92)
            + filled(med, number("25", CX, c[1], 80)) + [T])
    return scene(hang=[(CX, path), hflake(85, 1410, 60), hstar(215, 1450, 52), hstar(645, 1450, 52),
                       hflake(775, 1410, 60)],
                 stand=[tree(85, 140, 430, 4), gift(245, 140, 190, bow_size=80), gift(CX, 160, 130, bow_size=90),
                        gift(615, 140, 190, bow_size=80), tree(775, 140, 430, 4)])


def styled(fn, comb_kind):
    """Wrap a scene function so its hatch suits the background: comb_kind None = FINE 8 mm (solid, for a textured background), otherwise BOLD 14 mm."""
    def motif(n):
        global HP, HA
        HP = BOLD if comb_kind else FINE
        HA = 90.0 if comb_kind == "horizontal" else 0.0
        return fn(n)
    motif.__name__ = fn.__name__
    motif.rich = True
    return motif


# day of December: (scene, cleaning pass, comb)
PLAN = {
    7: (s_candy, "maze", "horizontal"),
    8: (s_holly, "gosper", "diagonal"),
    9: (s_bells, "maze", None),
    10: (s_stockings, "hilbert", "horizontal"),
    11: (s_candles, "gosper", "diagonal"),
    12: (s_gifts, "maze", "vertical"),
    13: (s_baubles, "hilbert", None),
    14: (s_mittens, "gosper", "diagonal"),
    15: (s_snowman, "maze", "horizontal"),
    16: (s_gingerbread, "hilbert", None),
    17: (s_wreath8, "gosper", "horizontal"),
    18: (s_lights, "maze", "vertical"),
    19: (s_angel, "hilbert", "diagonal"),
    20: (s_star, "maze", None),
    21: (s_reindeer, "gosper", "horizontal"),
    22: (s_forest, "maze", None),
    23: (s_hat, "hilbert", "vertical"),
    25: (s_showpiece, "maze", "horizontal"),
}
PLAN = {d: (styled(fn, comb), clean, comb) for d, (fn, clean, comb) in PLAN.items()}
