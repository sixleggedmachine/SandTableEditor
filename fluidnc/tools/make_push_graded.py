"""Push_Graded: sand-moving raster whose line spacing widens across the table, wall to wall.

User's observation (2026-12-17): the ridge a line leaves sits further out where the sand is
deeper, and sand moves when the ball runs on the far side of that ridge. Sand is thin on the
viewer's left (X max) and deep on the right (X min), so the spacing grows from P_LEFT at the
left wall to P_RIGHT at the right wall. Straight lines along Y, advancing toward -X, all the
way to the X-min wall (rewritten 2026-12-17; the first version stopped 40 mm short). The
lines within SLOW_ZONE of the X-min wall are driven at SLOW_FEED so the magnet keeps the
ball in the deep sand; the feed is set back to FEED at the end.

From 18 December 2026 this is also the cleaning pass of the remaining countdown jobs
(make_advent.py imports graded_points()).

    python make_push_graded.py      writes patterns/Push_Graded.gcode
"""
import os
import sys

from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

P_LEFT, P_RIGHT = 15.0, 20.0          # history: 10..17 (17 Dec), 14..23, even 18 (18 Dec), then this
SLOW_ZONE = 75.0
SLOW_FEED = FEED   # was 800 until 2026-12-24: the pile at the X-min wall is gone (user), so no slow zone
HERE = os.path.dirname(os.path.abspath(__file__))


def line_positions():
    """Line X positions from the X-max side to the X-min wall. Steps grow from P_LEFT to
    P_RIGHT; the whole set is then stretched by a percent or two so the last line lands
    exactly on the wall instead of leaving one short step there."""
    xs, x = [], XMAX
    while True:
        pitch = P_LEFT + (P_RIGHT - P_LEFT) * (XMAX - x) / (XMAX - XMIN)
        if x - pitch < XMIN - 0.5 * pitch:
            break
        x -= pitch
        xs.append(x)
    k = (XMAX - XMIN) / (XMAX - xs[-1])
    return [XMAX - (XMAX - x) * k for x in xs[:-1]] + [XMIN]


def graded_points():
    """The whole pass as a polyline: along the X-max wall, then lines along Y stepping to X min."""
    xs = line_positions()
    at_top = len(xs) % 2 == 0                    # pick the start end so the pass finishes at
    pts = [(XMAX, YMAX), (XMAX, YMIN)] if at_top else [(XMAX, YMIN), (XMAX, YMAX)]
    for x in xs:                                 # (X min, Y min), away from the corner pile
        y0, y1 = (YMIN, YMAX) if at_top else (YMAX, YMIN)
        pts += [(x, y0), (x, y1)]
        at_top = not at_top
    return pts


def main():
    # Optional: python make_push_graded.py <left mm> <right mm> <file name>  (a variant
    # under another name; the countdown keeps using Push_Graded).
    global P_LEFT, P_RIGHT
    name = "Push_Graded"
    if len(sys.argv) == 4:
        P_LEFT, P_RIGHT, name = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
    pts = graded_points()
    xs = line_positions()
    notes = [
        "Sand-moving raster, spacing graded for sand depth: straight lines along Y, advancing",
        "toward -X (viewer's left to right), wall to wall. Spacing grows from %.0f mm at the" % P_LEFT,
        "viewer's left wall to %.0f mm at the right, %d lines." % (P_RIGHT, len(xs)),
        "UNBALANCED on purpose (meant to move sand toward the viewer's left).",
    ]
    if SLOW_FEED < FEED:
        notes.insert(3, "The last %.0f mm before the X-min wall runs at F%d, then back to F%d." % (SLOW_ZONE, SLOW_FEED, FEED))
    finish(name, pts, notes, preview=False)
    if SLOW_FEED >= FEED:
        print("lines", len(xs), "end", pts[-1], "about %.0f min" % (path_length(pts) / FEED))
        return
    path = os.path.join(HERE, "..", "patterns", name + ".gcode")
    out, slowed = [], False
    for ln in open(path).read().splitlines():
        if ln.startswith("G1 X") and not slowed and float(ln.split()[1][1:]) < XMIN + SLOW_ZONE:
            out.append("G1 F%d" % SLOW_FEED)
            slowed = True
        out.append(ln)
    out.append("G1 F%d" % FEED)
    open(path, "w", newline="\n").write("\n".join(out) + "\n")
    slow_len = sum(YMAX - YMIN for x in xs if x < XMIN + SLOW_ZONE)
    mins = (path_length(pts) - slow_len) / FEED + slow_len / SLOW_FEED
    print("lines", len(xs), "first gap", round(XMAX - xs[0], 1), "last gaps", [round(a - b, 1) for a, b in zip(xs[-4:], xs[-3:])],
          "end", pts[-1], "about %.0f min" % mins)


if __name__ == "__main__":
    sys.exit(main())
