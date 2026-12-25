"""Christmas scene for the sand table, plus a one-hour leveler.

Writes  patterns/Leveler_Fast.gcode   - vertical comb, 7 mm pitch, erases the table
        patterns/ChristmasTree.gcode  - the scene on its own (run on a levelled table)
        patterns/ChristmasShow.gcode  - leveler followed by the scene, as one job
"""
import math

from sandlib import CX, W, XMAX, XMIN, YMAX, YMIN, finish, orient

TAU = 2 * math.pi


def leveler():
    n = 119
    pts = []
    # Out across the table on the even lines, back on the odd ones, so the comb does not
    # carry sand toward one side the way a one-way raster does.
    order = list(range(0, n + 1, 2)) + list(range(n, 0, -2))
    for s, k in enumerate(order):
        x = XMIN + W * k / n
        pts += [(x, YMIN), (x, YMAX)] if s % 2 == 0 else [(x, YMAX), (x, YMIN)]
    pts.append((XMIN, YMIN))          # back along the home wall to the start corner
    return pts


# ------------------------------------------------------------------ snowflakes
def arm(c, ang, r):
    """Centre -> tip of one snowflake arm, with two pairs of barbs."""
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [c]
    for frac, bl in ((0.45, 0.36), (0.72, 0.26)):
        p = (c[0] + r * frac * ca, c[1] + r * frac * sa)
        pts.append(p)
        for s in (1, -1):
            a = ang + s * math.radians(55)
            pts.append((p[0] + r * bl * math.cos(a), p[1] + r * bl * math.sin(a)))
            pts.append(p)
    pts.append((c[0] + r * ca, c[1] + r * sa))
    return pts


def snowflake(cx, cy, r):
    """Starts and ends at the tip of the top arm (where its string attaches)."""
    c = (cx, cy)
    top = arm(c, TAU / 4, r)
    pts = top[::-1]
    for k in range(1, 6):
        pts += arm(c, TAU / 4 + k * TAU / 6, r) + [c]
    pts.append(top[-1])
    return pts


FLAKES = [  # x, y, radius - each hangs on a string from the top border
    (70, 700, 50), (180, 1010, 55), (295, 1210, 50),
    (565, 1262, 45), (680, 1120, 55), (790, 860, 50),
]

# ------------------------------------------------------------------------ tree
ROWS = 67
ROW_PITCH = 16.0
Y_BASE = 250.0
TIERS = 6
TRUNK = 32.0
GROUND_ROWS = 8


def row_width(i):
    h = i / (ROWS - 1)
    frac = (h * TIERS) % 1.0
    return (250 * (1 - h) + 12) * (1 + 0.25 * (1 - 2 * frac))


def row_point(i, x):
    w = row_width(i)
    return (x, Y_BASE + ROW_PITCH * i - 0.14 * w * ((x - CX) / w) ** 2)


def ornament(p):
    cx, cy, r = p[0], p[1] - 7 - 13, 13
    pts = [p]
    for k in range(0, 41):
        a = TAU / 4 - TAU * k / 40
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append(p)
    return pts


def ornaments_for(i):
    w = row_width(i)
    if i < 3 or i > ROWS - 9 or i % 4 != 2 or w < 60:
        return []
    fr = (-0.55, 0.15) if (i // 4) % 2 == 0 else (-0.12, 0.6)
    return [CX + f * w for f in fr]


def bough(i, x_from, x_to, with_ornaments=True):
    """One drooping bough line from x_from to x_to."""
    n = max(2, int(abs(x_to - x_from) / 6))
    xs = [x_from + (x_to - x_from) * k / n for k in range(n + 1)]
    orn = [x for x in (ornaments_for(i) if with_ornaments else []) if min(x_from, x_to) < x < max(x_from, x_to)]
    marks = sorted([(x, False) for x in xs] + [(x, True) for x in orn], reverse=x_to < x_from)
    pts = []
    for x, is_orn in marks:
        p = row_point(i, x)
        pts += ornament(p) if is_orn else [p]
    return pts


def ground(k, x):
    """Point at x on wavy snow line number k (0 = lowest)."""
    return (x, YMIN + 16.0 * k + 2.2 * k * math.sin(TAU * x / 280 + 0.9 * k))


def ground_row(k, x_from, x_to):
    """Snow line k from x_from to x_to."""
    n = max(2, int(abs(x_to - x_from) / 5))
    return [ground(k, x_from + (x_to - x_from) * j / n) for j in range(n + 1)]


def star(notch, R=85.0, r_in=34.0):
    """Five-point star drawn twice (full size, then half) above the point `notch`."""
    cx, cy = notch[0], notch[1] + r_in
    pts = []
    for scale in (1.0, 0.5):
        for k in range(11):
            a = -TAU / 4 + TAU * k / 10
            rad = (r_in if k % 2 == 0 else R) * scale
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts


def christmas():
    """The Christmas tree scene (tree of boughs with ornaments, star, snowflakes, snow), turned for the table."""
    pts = [(XMIN, YMIN), (XMIN, YMAX)]                      # up the left side
    for x, y, r in sorted(FLAKES):                          # top border with hanging snowflakes
        pts += [(x, YMAX)] + snowflake(x, y, r) + [(x, YMAX)]
    pts += [(XMAX, YMAX), (XMAX, YMIN)]                     # down the right side

    # snow drifts, bottom row first; the top row ends on the right wall
    top = GROUND_ROWS - 1
    for k in range(GROUND_ROWS):
        a, b = (XMAX, XMIN) if k % 2 == 0 else (XMIN, XMAX)
        pts += ground_row(k, a, b)
    xl, xr = CX - TRUNK, CX + TRUNK
    pts += ground_row(top, XMAX, xr)                        # back along the top drift to the trunk

    # trunk and the two lowest boughs
    w0, w1 = row_width(0), row_width(1)
    pts += bough(0, xr, CX + w0, False)
    pts += bough(1, CX + w1, CX - w1)
    pts += bough(0, CX - w0, xl, False)
    pts += [ground(top, xl), row_point(0, xl)]
    pts += bough(0, xl, CX - w0, False)
    pts += [row_point(1, CX - w1)]
    # the rest of the tree, bottom to top
    for i in range(2, ROWS):
        w = row_width(i)
        a, b = (CX - w, CX + w) if i % 2 == 0 else (CX + w, CX - w)
        pts += bough(i, a, b)
    apex = (CX, Y_BASE + ROW_PITCH * (ROWS - 1) + 18)
    pts += [apex] + star(apex)
    return orient(pts)


if __name__ == "__main__":
    lev = leveler()
    tree = christmas()
    finish("Leveler_Fast", lev, ["Balanced vertical comb, 7 mm pitch: out on every other line and back on the rest",
                                  "Starts and ends at the home corner"], preview=False)
    finish("ChristmasTree", tree, [
        "Christmas tree with ornaments and a star, snow drifts, and snowflakes hanging from the frame",
        "Run on a levelled table. Starts at the home corner, ends in the star"])
    finish("ChristmasShow", lev + tree, [
        "Leveler_Fast followed by ChristmasTree as a single job"])
