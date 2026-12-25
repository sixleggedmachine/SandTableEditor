"""Deliberately UNBALANCED cleaning passes that carry sand toward one side.

Every other full-table pass in this project is built to cancel net sand transport.
These are the opposite: a raster that only ever advances one way, so the ridge the
ball pushes ahead of each line is carried across the table. Use them to correct a
bed that has become uneven, not as a routine cleaning pass.

Directions are given the way the countdown pictures are viewed (top of the picture
toward Y min). In machine coordinates that is: viewer's left = +X, viewer's bottom = +Y.

    python make_push.py            writes Push_Left.gcode (left, slightly down)
"""
import math
import sys

from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

PITCH = 7.0
EPS = 1e-6


def _clip(u, c):
    """The two points where the line p.u = c crosses the pattern rectangle."""
    ux, uy = u
    hits = []
    for x in (XMIN, XMAX):
        if abs(uy) > EPS:
            y = (c - ux * x) / uy
            if YMIN - EPS <= y <= YMAX + EPS:
                hits.append((x, min(YMAX, max(YMIN, y))))
    for y in (YMIN, YMAX):
        if abs(ux) > EPS:
            x = (c - uy * y) / ux
            if XMIN - EPS <= x <= XMAX + EPS:
                hits.append((min(XMAX, max(XMIN, x)), y))
    out = []
    for h in hits:
        if all(math.hypot(h[0] - o[0], h[1] - o[1]) > 1e-3 for o in out):
            out.append(h)
    if len(out) < 2:
        return None
    out.sort(key=lambda p: -p[0] * uy + p[1] * ux)      # order along the line
    return out[0], out[-1]


def _along_wall(a, b):
    """Corner to pass through when a and b sit on different walls."""
    if abs(a[0] - b[0]) < EPS or abs(a[1] - b[1]) < EPS:
        return []
    for c in ((a[0], b[1]), (b[0], a[1])):
        on_wall = (c[0] in (XMIN, XMAX)) and (c[1] in (YMIN, YMAX))
        if on_wall:
            return [c]
    return []


def push(angle_deg, pitch=PITCH):
    """Raster whose lines advance in the direction angle_deg (machine frame, 0 = +X,
    90 = +Y). Sand is carried that way. Lines alternate direction, so there is no
    net push along the lines themselves."""
    a = math.radians(angle_deg)
    u = (math.cos(a), math.sin(a))
    cs = [x * u[0] + y * u[1] for x in (XMIN, XMAX) for y in (YMIN, YMAX)]
    c0, c1 = min(cs), max(cs)
    n = round((c1 - c0) / pitch)
    pts = []
    flip = False
    for k in range(n + 1):
        seg = _clip(u, c0 + (c1 - c0) * k / n)
        if seg is None:
            continue
        p, q = (seg[1], seg[0]) if flip else seg
        if pts:
            pts += _along_wall(pts[-1], p)
        pts += [p, q]
        flip = not flip
    return pts


def main():
    # Viewer's left is +X; "a bit" toward the viewer's bottom is a small +Y component.
    angle = 15.0
    pts = push(angle)
    length = path_length(pts)
    notes = [
        "UNBALANCED on purpose: carries sand toward the viewer's LEFT (+X) and a",
        "little toward the viewer's bottom (+Y). Lines advance %.0f deg off +X," % angle,
        "pitch %.0f mm. For correcting an uneven bed; not a routine cleaning pass." % PITCH,
        "Run once, look at the bed, repeat only if more sand still has to move.",
    ]
    finish("Push_Left", pts, notes)
    print("start", pts[0], "end", pts[-1], "about %.0f min at F%d" % (length / FEED, FEED))


if __name__ == "__main__":
    sys.exit(main())
