"""Cleaning and levelling passes for any table, upright, as the viewer sees them.

The table the project began with keeps its passes as files on its card, made by make_level.py and
make_backgrounds.py. Every other table gets the same kinds of pass from here, fitted to its shape
and ball and written into the job. For the first table's measurements both give the same lines
(test_tables.py checks it).

    UD  lines up and down          DG  diagonal lines
    LR  lines left and right       SP  spiral, inward from corner A or C, outward to B or D

Corners as the viewer sees them: A bottom left, B bottom right, C top right, D top left.
"""
import bisect
import math

import tables                       # first: it knows where the two below are

import make_backgrounds as bg       # noqa: E402
import make_level                   # noqa: E402

TAU = 2 * math.pi
# Each pass starts from another corner than the one before, and over the eight days every kind
# starts from every corner once, so no side collects sand.
PLAN = [(("SP", "A"), ("UD", "C")), (("DG", "B"), ("LR", "D")), (("SP", "B"), ("UD", "D")), (("DG", "C"), ("LR", "A")),
        (("SP", "C"), ("UD", "A")), (("DG", "D"), ("LR", "B")), (("SP", "D"), ("UD", "B")), (("DG", "A"), ("LR", "C"))]
# An arm that turns does spirals best. One inward and one outward carry sand both ways.
SPIRALS = [(("SP", "A"), ("SP", "B")), (("SP", "C"), ("SP", "D")), (("SP", "A"), ("SP", "D")), (("SP", "C"), ("SP", "B"))]
PLACE = {"A": "bottom-left", "B": "bottom-right", "C": "top-right", "D": "top-left"}


class Rim:
    """The edge of the drawing area: travel along it, and what is inside it. Any convex shape."""

    def __init__(self, pts):
        self.pts, n = pts, len(pts)
        self.edges = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
        self.at = [0.0]
        self.half = []                                  # (nx, ny, k): inside when nx*x + ny*y <= k
        for a, b in self.edges:
            size = math.dist(a, b)
            nx, ny = (b[1] - a[1]) / size, (a[0] - b[0]) / size
            self.half.append((nx, ny, nx * a[0] + ny * a[1]))
            self.at.append(self.at[-1] + size)
        self.total = self.at.pop()

    def nearest(self, p):
        """(point on the rim, distance along the rim to it)"""
        best = None
        for i, (a, b) in enumerate(self.edges):
            dx, dy = b[0] - a[0], b[1] - a[1]
            u = min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
            q = (a[0] + u * dx, a[1] + u * dy)
            d = math.dist(p, q)
            if best is None or d < best[0] - 1e-9:
                best = (d, q, self.at[i] + u * math.hypot(dx, dy))
        return best[1], best[2] % self.total

    def route(self, a, b):
        """From a to b along the rim, the shorter way round. Both ends are moved onto the rim."""
        (pa, sa), (pb, sb) = self.nearest(a), self.nearest(b)
        ahead = (sb - sa) % self.total
        mid = []
        if ahead <= self.total - ahead:
            i = bisect.bisect_right(self.at, sa + 1e-6)
            while len(mid) < len(self.pts) and 1e-6 < (self.at[i % len(self.at)] - sa) % self.total < ahead - 1e-6:
                mid.append(self.pts[i % len(self.at)])
                i += 1
        else:
            i = bisect.bisect_left(self.at, sa - 1e-6) - 1
            while len(mid) < len(self.pts) and 1e-6 < (sa - self.at[i % len(self.at)]) % self.total < self.total - ahead - 1e-6:
                mid.append(self.pts[i % len(self.at)])
                i -= 1
        return [pa] + mid + [pb]

    def lap(self, start):
        """Once round, from the point of the rim nearest to start and back to it."""
        p, s = self.nearest(start)
        i = bisect.bisect_right(self.at, s + 1e-6)
        return [p] + [self.pts[(i + k) % len(self.pts)] for k in range(len(self.pts))] + [p]

    def span(self, p, d):
        """The stretch (t0, t1) of the line p + t*d that is inside, or None."""
        lo, hi = -math.inf, math.inf
        for nx, ny, k in self.half:
            speed, room = nx * d[0] + ny * d[1], k - nx * p[0] - ny * p[1]
            if abs(speed) < 1e-12:
                if room < -1e-7:
                    return None
            elif speed > 0:
                hi = min(hi, room / speed)
            else:
                lo = max(lo, room / speed)
        if hi < lo - 1e-6:
            return None
        return (lo, hi) if hi >= lo else ((lo + hi) / 2,) * 2

    def clip(self, pts):
        """The part of a line that is inside. Where it goes outside, it follows the rim instead."""
        out = []
        inside = [all(nx * x + ny * y <= k + 1e-9 for nx, ny, k in self.half) for x, y in pts]
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            if inside[i] and inside[i + 1]:
                p, q = a, b
            else:
                d = (b[0] - a[0], b[1] - a[1])
                if not (d[0] or d[1]):
                    continue
                reach = self.span(a, d)
                if reach is None or reach[1] <= 0 or reach[0] >= 1 or reach[1] - reach[0] < 1e-9:
                    continue
                t0, t1 = max(0.0, reach[0]), min(1.0, reach[1])
                p, q = (a[0] + d[0] * t0, a[1] + d[1] * t0), (a[0] + d[0] * t1, a[1] + d[1] * t1)
            if not out:
                out.append(p)
            elif math.dist(out[-1], p) > 1e-6:
                out += self.route(out[-1], p)[1:]
            out.append(q)
        return out


def sweep(rim, angle, pitch):
    """Parallel lines from rim to rim, stepping in the direction `angle` and linked along the rim.
    Steps to the right or up, from the low end of the first line."""
    nx, ny = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    reach = [nx * x + ny * y for x, y in rim.pts]
    lo, hi = min(reach), max(reach)
    n = max(1, round((hi - lo) / pitch))
    pts, drawn = [], 0
    for i in range(n + 1):
        c = lo + (hi - lo) * i / n
        hit = rim.span((nx * c, ny * c), (ny, -nx))
        if hit is None:
            continue
        a, b = [(nx * c + ny * t, ny * c - nx * t) for t in hit]
        first, second = (b, a) if (drawn % 2 == 0) == (angle < 90) else (a, b)
        if pts:
            pts += rim.route(pts[-1], first)[1:]
        else:
            pts.append(first)
        if math.dist(first, second) > 1e-3:             # at a corner or a round side the first line is only a point
            pts.append(second)
            drawn += 1
    return pts


def square_spiral(area, pitch):
    """Inward from the bottom left corner of a rectangle (make_level.spiral for any size)."""
    l, b, r, t = area
    p = (min(r - l, t - b)) / (2 * max(1, round(min(r - l, t - b) / (2 * pitch))))      # rings close up exactly
    pts = [(l, b)]
    while r - l > 1.0 and t - b > 1.0:
        pts += [(r, b), (r, t), (l, t)]
        if t - (b + p) < 1e-6 or r - l < p + 1e-6:
            break
        pts.append((l, b + p))
        l, r, b, t = l + p, r - p, b + p, t - p
    if r - l <= 1.0 and t - b > 1.0:                    # finish with the line down the middle
        pts += [((l + r) / 2, b), ((l + r) / 2, t)]
    elif t - b <= 1.0 and r - l > 1.0:
        pts += [(l, (b + t) / 2), (r, (b + t) / 2)]
    return pts


def round_spiral(rim, area, pitch):
    """Once round the rim from its bottom left, then inward to the centre."""
    x0, y0, x1, y1 = area
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    turns = max(1.0, max(a, b) / pitch)
    start, n = math.radians(225), math.ceil(turns * 180)
    pts = rim.lap((cx + a * math.cos(start), cy + b * math.sin(start)))
    for i in range(1, n + 1):
        k, w = 1 - i / n, start + TAU * turns * i / n
        pts.append((cx + a * k * math.cos(w), cy + b * k * math.sin(w)))
    return rim.clip(pts)                                # the rim is made of straight pieces, just inside the curve


def hilbert(t, rim):
    """The Hilbert curve fitted to the table, a little closer than the levelling lines."""
    x0, y0, x1, y1 = tables.view_box(t)
    w, h, gap = x1 - x0, y1 - y0, tables.pitch(t) * 16.4 / 18
    nx, ny = [2 * max(1, round((v / gap + 1) / 2)) for v in (w, h)]
    cells = bg.gilbert(0, 0, 0, ny, nx, 0) if h >= w else bg.gilbert(0, 0, nx, 0, 0, ny)
    pts = straighten([(x0 + i * w / (nx - 1), y0 + j * h / (ny - 1)) for i, j in cells])
    return pts if t["shape"] == "rect" and not t["corner"] else rim.clip(pts)


def straighten(pts):
    """Without the points in the middle of a straight run."""
    out = []
    for p in pts:
        if len(out) > 1:
            a, b = out[-2], out[-1]
            if abs((b[0] - a[0]) * (p[1] - b[1]) - (b[1] - a[1]) * (p[0] - b[0])) < 1e-9 and (b[0] - a[0]) * (p[0] - b[0]) + (b[1] - a[1]) * (p[1] - b[1]) > 0:
                out.pop()
        out.append(p)
    return out


def level(t, rim, kind, corner):
    """One levelling pass. Built from corner A; the shapes are symmetrical, so the rest are mirrored."""
    area = x0, y0, x1, y1 = tables.view_box(t)
    gap = tables.pitch(t)
    if kind == "SP":
        pts = square_spiral(area, gap) if t["shape"] == "rect" else round_spiral(rim, area, gap)
        if t["corner"]:
            pts = rim.clip(pts)
    else:
        pts = sweep(rim, {"UD": 0, "LR": 90, "DG": 45}[kind], gap)
        if t["shape"] != "rect" or t["corner"]:
            pts += rim.lap(pts[-1])[1:]                 # the steps between lines leave half of the rim out
    fx, fy = corner in "BC", corner in "CD"
    pts = [(x0 + x1 - x if fx else x, y0 + y1 - y if fy else y) for x, y in pts]
    return pts[::-1] if kind == "SP" and corner in "BD" else pts


def describe(t, kind, corner):
    side = "wall" if t["shape"] == "rect" else "side"
    if kind == "UD":
        return "up/down lines starting at your %s %s" % ("right" if corner in "BC" else "left", side)
    if kind == "LR":
        return "left/right lines starting at the %s" % ("top" if corner in "CD" else "bottom")
    if kind == "DG":
        return "diagonal lines starting at the %s" % PLACE[corner]
    return "spiral %s the %s" % ("inward from" if corner in "AC" else "outward, ending at", PLACE[corner])


def plan(t):
    return SPIRALS if t["mech"] == "polar" else PLAN


def step_for(t, day):
    return (day - make_level.EPOCH).days % len(plan(t))


def parts(t, rim, prep, step):
    """[(points, what it is in words, kind and corner or None)] for the passes before the picture."""
    if prep == "none":
        return []
    levels = [(level(t, rim, *p), describe(t, *p), p) for p in plan(t)[step % len(plan(t))]]
    if t["mech"] == "polar":
        return levels if prep == "rotation" else levels[:1]
    curve = (hilbert(t, rim), "Hilbert curve over the whole table", None)
    return [curve, levels[0], curve, levels[1]] if prep == "rotation" else [curve]


def stripes(t, prep, step):
    """Direction of the lines the last pass leaves, in degrees, or None."""
    if prep != "rotation":
        return None
    kind, corner = plan(t)[step % len(plan(t))][1]
    return {"UD": 90, "LR": 0, "SP": None}.get(kind, 135 if corner in "AC" else 45)


def join(rim, lists):
    """One line through all of them, travelling along the rim in between."""
    out = []
    for pts in lists:
        if out and math.dist(out[-1], pts[0]) > 1:
            out += rim.route(out[-1], pts[0])
        out += pts
    return out
