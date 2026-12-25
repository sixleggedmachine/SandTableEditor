"""Birthday picture: a two-tier cake on a stand with candles and a number, under balloons.
A worked example of a full scene: shapes stacked on each other, twisted strings, hatch
directions chosen against the background. (Drawn on 24 Dec 2026 as the test of the
sand-picture skill; it has not been run on the table.)

    python tools/make_job.py Birthday_0612 pic_birthday:picture --draft --date 2027-06-12
    python tools/make_job.py Birthday_0612 pic_birthday:picture --date 2027-06-12
    python tools/make_job.py Birthday50 "pic_birthday:birthday('50')" --draft

One continuous line, drawn upright and turned at the end:
frame -> pennants and balloons on twisted strings along the top edge -> table line ->
cake (stand, two tiers with icing, the number, candles) -> scalloped tablecloth back along
the table line. Everything that matters is hatch-filled at FINE with the lines running
across the table, because the levelling pass for 12 June leaves stripes that run up and
down the picture.
"""
import math

import make_scenes as S
from make_advent import DEG, arc, bezier, tf
from sandlib import CX, XMAX, XMIN, YMAX, YMIN, orient

FINE = S.FINE
BASE = 135.0          # the table line the cake stand rests on


# ------------------------------------------------------------------ balloons
def balloon(x, drop, r, tilt=0.0, hatch=0.0, tall=1.12):
    """Balloon hanging knot-up on a twisted string `drop` long from the top edge at x.

    r is the radius of the round part, tilt swings it about the knot (degrees, positive =
    body to the right), hatch is the direction of its fill. Returns (x, path); the path
    starts and ends on the top edge at x."""
    L = 1.3 * r                                   # knot to the centre of the round part
    phi = math.degrees(math.acos(r / L))
    body = [(0.0, 0.0)] + arc(0.0, -L, r, 90 - phi, phi - 270)
    body = [(px, -18.0 + py * tall) for px, py in body]
    path = [(0.0, 0.0), (-12.0, 0.0), (0.0, -18.0), (12.0, 0.0), (0.0, 0.0), (0.0, -18.0)]
    path += S.filled(body, pitch=FINE, angle=hatch)
    path += [(0.0, 0.0)]
    down, up = S.twist(x, YMAX, YMAX - drop)
    return (x, down + tf(path, dx=x, dy=YMAX - drop, a=tilt * DEG) + up)


def pennants(x0, x1, count, first, depth=70.0):
    """`count` triangular flags hanging from the top edge between x0 and x1, every other
    one filled; `first` is the running number of the first flag. Ends at (x1, YMAX)."""
    w = (x1 - x0) / count
    out = []
    for k in range(count):
        a, b = x0 + k * w, x0 + (k + 1) * w
        tri = [(a, YMAX), ((a + b) / 2, YMAX - depth), (b, YMAX)]
        out += S.filled(tri, pitch=FINE, angle=0) + [(b, YMAX)] if (first + k) % 2 == 0 else tri
    return out


# ---------------------------------------------------------------------- cake
def drips(x0, x1, y, depths):
    """Icing edge from (x0, y) to (x1, y): one rounded drip per entry of depths."""
    w = (x1 - x0) / len(depths)
    pts = []
    for i, d in enumerate(depths):
        for k in range(14):
            t = k / 14
            pts.append((x0 + (i + t) * w, y - d * math.sin(math.pi * t)))
    return pts + [(x1, y)]


def tier(x0, x1, y0, y1, band, depths):
    """A cake tier as two polygons that share the icing edge: (body, icing)."""
    yd = y1 - band
    edge = drips(x0, x1, yd, depths)
    body = [(x0, y0), (x0, yd)] + edge[1:-1] + [(x1, yd), (x1, y0)]
    icing = [(x0, yd), (x0, y1), (x1, y1), (x1, yd)] + edge[-2:0:-1]
    return body, icing


def candle(cx, y, w=34.0, h=115.0):
    """Filled candle standing on (cx, y) with a wick and a filled flame; starts and ends at (cx, y)."""
    rect = [(cx, y), (cx - w / 2, y), (cx - w / 2, y + h), (cx + w / 2, y + h), (cx + w / 2, y)]
    top, wick = (cx, y + h), (cx, y + h + 14)
    loop = S.flame_loop(wick, 80, 48)
    flame = [top] + S.filled(loop, pitch=FINE, angle=0) + loop + [top]       # outline again, over the hatch
    return S.filled(rect, inside=[flame], pitch=FINE, angle=0) + S.closed(rect)


def swags(x0, x1, y, n, sag, pearl=13.0):
    """A garland of n sagging curves from (x0, y) to (x1, y) with a pearl on every joint,
    there and back."""
    w = (x1 - x0) / n
    line = []
    for i in range(n + 1):
        a = x0 + i * w
        line += S.circle((a, y + pearl), pearl, start=270)
        if i < n:
            line += bezier((a, y), (a + w / 2, y - 2 * sag), (a + w, y), 16)
    return line + line[::-1]


def cake(text):
    """The whole cake, from the left foot of its stand on the table line to the right foot."""
    y_plate, y1, y2, y3 = 222.0, 254.0, 624.0, 864.0      # plate, bottom tier, top tier, top
    a, b = (CX - 140, BASE), (CX + 140, BASE)
    p = (CX - 45, y_plate)
    foot = [a] + bezier(a, (CX - 50, BASE + 12), p, 20)[1:] + bezier((CX + 45, y_plate), (CX + 50, BASE + 12), b, 20)
    plate = [p, (60.0, y_plate), (60.0, y1), (800.0, y1), (800.0, y_plate)]
    t1 = (110.0, y1)
    body1, icing1 = tier(110.0, 750.0, y1, y2, 28.0, [34, 20, 40, 24, 36, 18, 38, 26])
    t2 = (200.0, y2)
    body2, icing2 = tier(200.0, 660.0, y2, y3, 26.0, [30, 18, 34, 20, 28, 16])

    # the number: bold solid digits on the hatched bottom tier, clear of the icing drips
    unit, half, n = 135.0, 19.0, len(text)
    digits = [S.solid_digit(ch, CX + (i - (n - 1) / 2) * unit * 1.15, (y1 + y2 - 68) / 2, unit, half=half)
              for i, ch in enumerate(text)]
    garland = swags(230.0, 630.0, y2 + 112, 5, 32.0)
    candles = [candle(CX + (k - 2) * 85.0, y3) for k in range(5)]

    path = S.filled(foot, pitch=FINE)
    path += S.walk(S.closed(foot), a, p)
    path += S.filled(plate, pitch=FINE)
    path += S.walk(S.closed(plate), p, t1)
    path += S.filled(body1, inside=digits, pitch=FINE, angle=0)
    path += S.walk(S.closed(body1), t1, icing1[0])
    path += S.filled(icing1, pitch=FINE, angle=45)
    path += S.walk(S.closed(icing1), icing1[0], t2)
    path += S.filled(body2, inside=[garland], pitch=FINE, angle=0)
    path += S.walk(S.closed(body2), t2, icing2[0])
    path += S.filled(icing2, inside=candles, pitch=FINE, angle=45)
    # back down the outlines to the table line
    path += S.walk(S.closed(body2), icing2[0], t2)
    path += S.walk(S.closed(icing1), t2, icing1[0])
    path += S.walk(S.closed(body1), icing1[0], t1)
    path += S.walk(S.closed(plate), t1, p)
    path += S.walk(S.closed(foot), p, b)
    return path


def tablecloth(n=12, sag=36.0):
    """Scalloped edge under the table line, from the right wall back to the left wall."""
    w = (XMAX - XMIN) / n
    out = []
    for i in range(n):
        x = XMAX - i * w
        out += bezier((x, BASE), (x - w / 2, BASE - 2 * sag), (x - w, BASE), 16)
    return out


# ------------------------------------------------------------------- picture
def birthday(text="40"):
    """The birthday picture for any number, e.g. "pic_birthday:birthday('50')"."""
    hang = [balloon(120, 385, 80, tilt=4, hatch=25),
            balloon(290, 100, 66, tilt=-5, hatch=60),
            balloon(430, 200, 66, tilt=3, hatch=0),
            balloon(570, 112, 66, tilt=5, hatch=-60),
            balloon(742, 322, 80, tilt=-5, hatch=-25)]
    flags = [2, 3, 2, 2, 3, 2]                                         # pennants in each gap
    pts = [(XMIN, YMIN), (XMIN, YMAX)]                                 # up the left side
    x_prev, n = XMIN, 0
    for (x, path), count in zip(hang, flags):                          # along the top edge
        pts += pennants(x_prev, x, count, n) + [(x, YMAX)] + path + [(x, YMAX)]
        x_prev, n = x, n + count
    pts += pennants(x_prev, XMAX, flags[-1], n)
    pts += [(XMAX, YMAX), (XMAX, YMIN), (XMIN, YMIN), (XMIN, BASE)]    # right side, bottom, up to the table
    pts += cake(text)
    pts += [(XMAX, BASE)]
    pts += tablecloth()                                                # ends on the left wall
    return orient(pts)


def picture():
    """Birthday 40: a two-tier cake with candles and 40 on it, balloons and pennants hanging from the top."""
    return birthday("40")


PICTURES = [picture, birthday]      # what make_job.py --list shows for this file
