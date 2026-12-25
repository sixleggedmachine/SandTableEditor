"""Push_Test_Bands: spacing calibration for the sand-moving raster.

The user's theory (2026-12-17): sand moves when the ball runs on the far side of the ridge
the previous line left, instead of straddling it. This job draws four 200 mm wide bands of
straight lines along Y, advancing toward -X (viewer's left to right), each band with a
wider spacing, so one run shows which spacing moves sand best.

    viewer's left -> right:   band 1: 12 mm   band 2: 14 mm   band 3: 16 mm   band 4: 18 mm

    python make_push_bands.py      writes patterns/Push_Test_Bands.gcode
"""
import sys

from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length

MARGIN = 40.0
BANDS = [12.0, 14.0, 16.0, 18.0]


def main():
    x_lo = XMIN + MARGIN
    width = (XMAX - x_lo) / len(BANDS)
    pts = [(XMAX, YMIN), (XMAX, YMAX)]          # lead-in: down the X-max wall
    top = False                                  # we are at Y max
    x = XMAX
    edges = []
    for k, pitch in enumerate(BANDS):
        end = XMAX - (k + 1) * width
        edges.append((x, end, pitch))
        while x - pitch >= end - 1e-6:
            x -= pitch
            y_here = YMAX if not top else YMIN
            y_far = YMIN if not top else YMAX
            pts += [(x, y_here), (x, y_far)]
            top = not top
        # the next band starts from this band's last line
    notes = ["EXPERIMENT, run once: spacing calibration. Straight lines along Y advancing toward",
             "-X (viewer's left to right) in four bands of increasing line spacing:"]
    for a, b, p in edges:
        notes.append("  X %.0f..%.0f: %.0f mm" % (b, a, p))
    notes.append("Stays %.0f mm off the X-min wall." % MARGIN)
    finish("Push_Test_Bands", pts, notes, preview=False)
    print("end", pts[-1], "about %.0f min" % (path_length(pts) / FEED))
    for a, b, p in edges:
        print("band X %.0f..%.0f pitch %.0f" % (b, a, p))


if __name__ == "__main__":
    sys.exit(main())
