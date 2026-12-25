"""Push_Test_Wide: Push_Test's raster with the line spacing increased by 50 % (7 -> 10.5 mm).

Same direction of advance (toward -X, slightly -Y) and same 40 mm margin off the X-min
wall. No ball pick-up loop: it travels along the Y-min and X-max walls to the raster's
start, so the ball is not taken back into the corner pile.

    python make_push_test_wide.py      writes patterns/Push_Test_Wide.gcode
"""
import sys

import make_push as mp
from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

MARGIN = 40.0
PITCH = mp.PITCH * 1.5


def main():
    mp.XMIN = XMIN + MARGIN
    raster = mp.push(195.0, pitch=PITCH)
    mp.XMIN = XMIN
    lead = [(XMIN + MARGIN, YMIN), (XMAX, YMIN), (XMAX, YMAX)]
    pts = lead + raster
    notes = [
        "EXPERIMENT, run once: Push_Test with the line spacing widened by 50 %%, to %.1f mm." % PITCH,
        "Lines advance toward -X (viewer's right) and slightly -Y; raster stays",
        "%.0f mm off the X-min wall. Leads in along the Y-min and X-max walls." % MARGIN,
    ]
    finish("Push_Test_Wide", pts, notes, preview=False)
    print("raster start", raster[0], "end", raster[-1], "about %.0f min" % (path_length(pts) / FEED))


if __name__ == "__main__":
    sys.exit(main())
