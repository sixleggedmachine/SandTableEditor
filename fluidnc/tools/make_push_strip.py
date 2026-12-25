"""Push_Right_Strip: special pass for the deep sand banked along the X-min wall (viewer's right).

The sand-moving rasters stop 40 mm short of that wall, leaving a tall ridge and a strip of
deep sand. This pass continues the raster to the wall: lines parallel to the wall, stepping
toward it with a wide spacing (deep sand, so the ridge sits far out), run slowly so the
magnet keeps hold of the ball. Each line is driven twice (out and back on the same track).
The lines stop short of the Y-max corner, where the ball got stuck on 2026-12-17.

    python make_push_strip.py           writes patterns/Push_Right_Strip.gcode
    python make_push_strip.py full      writes patterns/Push_Right_Strip_Full.gcode (into the corner)
"""
import os
import sys

from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

XS = [66.0, 48.0, 30.0, 12.0]     # line positions, stepping toward the X-min wall
Y_STOP = YMAX - 90.0              # keep out of the corner pile
SLOW = 800
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    full = "full" in sys.argv[1:]            # "full": run the lines all the way into the Y-max corner
    y_stop = YMAX if full else Y_STOP
    name = "Push_Right_Strip_Full" if full else "Push_Right_Strip"
    pts = [(XS[0], YMIN)]
    for x in XS:
        pts += [(x, YMIN), (x, y_stop), (x, YMIN)]
    pts += [(XS[0] + 60.0, YMIN)]                 # park away from the deep strip
    notes = [
        "Special pass for the deep sand along the X-min wall (viewer's right). Lines parallel",
        "to the wall at X = %s mm, stepping toward the wall," % ", ".join("%.0f" % x for x in XS),
        "each driven out and back at F%d. " % SLOW + ("Runs all the way into the Y-max corner." if full else "Stops %.0f mm short of the Y-max corner." % (YMAX - Y_STOP)),
        "UNBALANCED on purpose. Watch it: the ball may lose the magnet in deep sand.",
    ]
    finish(name, pts, notes, preview=False)
    path = os.path.join(HERE, "..", "patterns", name + ".gcode")
    lines = open(path).read().splitlines()
    out, moves = [], 0
    for ln in lines:
        if ln.startswith("G1 X"):
            moves += 1
            if moves == 2:
                out.append("G1 F%d" % SLOW)
        out.append(ln)
    out.append("G1 F%d" % FEED)
    open(path, "w", newline="\n").write("\n".join(out) + "\n")
    print("about %.0f min" % (path_length(pts) / SLOW))


if __name__ == "__main__":
    sys.exit(main())
