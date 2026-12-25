"""Push_Test: one-run experiment, the reverse of Push_Left.

Push_Left advanced toward machine +X (viewer's left) and the sand ended up banked on the
viewer's right, so this raster advances the other way (toward -X and a little -Y) to test
whether overlapping lines move sand back toward where the raster started.

It begins with a slow pick-up loop for a ball left in the (X min, Y max) corner pile and
keeps the raster MARGIN mm off the X-min wall, where the sand is banked.

    python make_push_test.py      writes patterns/Push_Test.gcode
"""
import os
import sys

import make_push as mp
from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

MARGIN = 40.0        # raster stays this far inside the X-min pattern edge
PICKUP_FEED = 600
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    pickup = [(XMIN, YMIN), (XMIN, YMAX), (XMIN + 60, YMAX), (XMIN, YMAX),
              (XMIN + 140, YMAX - 140), (XMIN + 140, YMAX)]
    mp.XMIN = XMIN + MARGIN
    raster = mp.push(195.0)
    mp.XMIN = XMIN
    link = [(raster[0][0], YMAX)] if abs(raster[0][1] - YMAX) > 1e-6 else []
    pts = pickup + link + raster
    notes = [
        "EXPERIMENT, run once: reverse of Push_Left. Lines advance toward -X (viewer's",
        "right) and slightly -Y, pitch %.0f mm, to test whether sand moves back toward" % mp.PITCH,
        "the start side (viewer's left). Starts with a slow loop into the X-min/Y-max",
        "corner to pick the ball up; raster stays %.0f mm off the X-min wall." % MARGIN,
    ]
    finish("Push_Test", pts, notes, preview=False)
    # slow feed for the pick-up loop, normal feed from the raster on
    path = os.path.join(HERE, "..", "patterns", "Push_Test.gcode")
    lines = open(path).read().splitlines()
    out, moves = [], 0
    n_slow = len(pickup)
    for ln in lines:
        if ln.startswith("G1 X"):
            moves += 1
            if moves == 2:
                out.append("G1 F%d" % PICKUP_FEED)
            if moves == n_slow + 1:
                out.append("G1 F%d" % FEED)
        out.append(ln)
    open(path, "w", newline="\n").write("\n".join(out) + "\n")
    print("raster start", raster[0], "end", raster[-1],
          "about %.0f min" % (path_length(pts) / FEED))


if __name__ == "__main__":
    sys.exit(main())
