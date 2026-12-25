"""Push_Graded_Y: the Push_Graded idea turned 90 degrees, for the top-to-bottom difference.

Straight lines along X (viewer's left to right), wall to wall, stepping from the viewer's
bottom (Y max) to the top (Y min). Asked for by the user on 2026-12-18. The user reported on
18 Dec that the top (Y min) has the least sand, so the pass starts there by default:

    python make_push_graded_y.py                 writes patterns/Push_Graded_Y.gcode
    python make_push_graded_y.py bottom          start at the bottom (Y max) instead

Every line reaches the deep sand at the X-min wall, so everything within SLOW_ZONE of that
wall is driven at SLOW_FEED (the speed at which the ball stayed on in Push_Graded).
"""
import os
import sys

from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

P_THIN, P_DEEP = 18.0, 18.0          # uniform, at the user's request (2026-12-18); set apart to grade
SLOW_ZONE = 75.0
SLOW_FEED = FEED   # was 800 until 2026-12-24: the pile at the X-min wall is gone (user), so no slow zone
HERE = os.path.dirname(os.path.abspath(__file__))


def line_positions(from_top):
    """Distances from the starting wall, stretched a little so the last line is on the far wall."""
    span = YMAX - YMIN
    ds, d = [0.0], 0.0
    while True:
        pitch = P_THIN + (P_DEEP - P_THIN) * d / span
        if d + pitch > span + 0.5 * pitch:
            break
        d += pitch
        ds.append(d)
    k = span / ds[-1]
    ys = [(YMIN + v * k) if from_top else (YMAX - v * k) for v in ds]
    ys[-1] = YMAX if from_top else YMIN
    return ys


def points(from_top=False):
    ys = line_positions(from_top)
    pts, at_min = [], len(ys) % 2 == 1           # chosen so the pass ends at the X-max wall
    for y in ys:
        x0, x1 = (XMIN, XMAX) if at_min else (XMAX, XMIN)
        pts += [(x0, y), (x1, y)]
        at_min = not at_min
    return pts


def main():
    from_top = not (len(sys.argv) > 1 and sys.argv[1] == "bottom")   # top is thinnest (user, 2026-12-18)
    pts = points(from_top)
    ys = line_positions(from_top)
    edge = XMIN + SLOW_ZONE
    notes = [
        "Sand-moving raster for the top-to-bottom difference: straight lines along X, wall to",
        "wall, stepping from the viewer's %s. %d lines," % ("top to the bottom" if from_top else "bottom to the top", len(ys)),
        "spacing %.0f mm at the start growing to %.0f mm. UNBALANCED on purpose." % (P_THIN, P_DEEP),
    ]
    if SLOW_FEED < FEED:
        notes.append("Within %.0f mm of the X-min wall the ball runs at F%d." % (SLOW_ZONE, SLOW_FEED))
    finish("Push_Graded_Y", pts, notes, preview=False)
    if SLOW_FEED >= FEED:
        print("lines", len(ys), "start", pts[0], "end", pts[-1], "about %.0f min" % (path_length(pts) / FEED))
        return
    path = os.path.join(HERE, "..", "patterns", "Push_Graded_Y.gcode")
    out, prev, feed, slow_len, fast_len = [], None, FEED, 0.0, 0.0

    def emit(x, y, f):
        nonlocal feed
        if f != feed:
            out.append("G1 F%d" % f)
            feed = f
        out.append("G1 X%.3f Y%.3f" % (x, y))

    for ln in open(path).read().splitlines():
        if not ln.startswith("G1 X"):
            out.append(ln)
            continue
        x, y = float(ln.split()[1][1:]), float(ln.split()[2][1:])
        if prev is None:
            emit(x, y, SLOW_FEED if x <= edge else FEED)    # the approach runs along the X-min wall
        else:
            px, py = prev
            if (px - edge) * (x - edge) < 0:                 # crosses the slow-zone edge
                emit(edge, y, SLOW_FEED if px < edge else FEED)
                slow_len += abs((px if px < edge else x) - edge)
                fast_len += abs((x if px < edge else px) - edge)
            else:
                slow = max(px, x) <= edge + 1e-6
                emit(x, y, SLOW_FEED if slow else FEED)
                d = abs(x - px) + abs(y - py)
                slow_len, fast_len = (slow_len + d, fast_len) if slow else (slow_len, fast_len + d)
                prev = (x, y)
                continue
            emit(x, y, FEED if px < edge else SLOW_FEED)
        prev = (x, y)
    if feed != FEED:
        out.append("G1 F%d" % FEED)
    open(path, "w", newline="\n").write("\n".join(out) + "\n")
    gaps = [abs(a - b) for a, b in zip(ys, ys[1:])]
    print("lines", len(ys), "gaps %.1f .. %.1f" % (gaps[0], gaps[-1]), "start", pts[0], "end", pts[-1],
          "about %.0f min" % (fast_len / FEED + slow_len / SLOW_FEED))


if __name__ == "__main__":
    sys.exit(main())
