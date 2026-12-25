"""Example picture: copy this file to pic_<something>.py and change it.

    python tools/make_job.py Example pic_example:picture --draft                    the picture alone
    python tools/make_job.py Example pic_example:picture --draft --date 2027-01-01  on that day's background
    python tools/make_job.py Example pic_example:picture --date 2027-01-01          build the job

A picture is one function that returns one continuous line as a list of (x, y) points.
Draw it upright, the way the viewer should see it:

    x  10 .. 850   left to right
    y  40 .. 1490  bottom to top

and finish with sandlib.orient(), which turns it for the table (the viewer stands at the
far end). The ball never lifts, so every move between two shapes is a visible groove. Hide
those moves: on the frame, on a ground line, on a "string" from the top edge, or inside a
hatch fill.

The background is striped (the last levelling pass leaves lines 18 mm apart, up/down on
some days and left/right on others), and a single straight line that runs along the
stripes vanishes. So the strings here are twisted cords and the fills are hatched at 45
degrees: both read on either kind of day.

make_job.py --list shows the function called picture (and any called picture_<something>);
for other names, add  PICTURES = [fn, ...]  at the bottom of the file.
"""
import make_scenes as S
from make_advent import star_loop
from sandlib import CX, XMAX, XMIN, YMAX, YMIN, orient

BASE = 250.0          # height of the ground line the standing shapes rest on


def frame_picture(hang=(), stand=(), base=BASE):
    """Frame, things hanging from the top edge, and things standing on a ground line.

    hang   [(x, path)]  path starts and ends at its own top point, which must be at this x;
                        a twisted string joins that point to the top edge
    stand  [path]       each path starts and ends on the ground line (y = base)
    """
    pts = [(XMIN, YMIN), (XMIN, YMAX)]                        # up the left side
    for x, path in sorted(hang, key=lambda h: h[0]):          # along the top edge
        down, up = S.twist(x, YMAX, path[0][1])
        pts += down + list(path) + up
    pts += [(XMAX, YMAX), (XMAX, YMIN), (XMIN, YMIN), (XMIN, base)]   # right side, bottom, up to the ground
    for path in sorted(stand, key=lambda p: p[0][0]):         # along the ground line, left to right
        pts += list(path)
    pts += [(XMAX, base)]                                     # the ball parks at the end of the ground line
    return orient(pts)


def burst(x, top, r, rays):
    """A star with rays, filled so it reads as solid. Hangs from its top point."""
    star = star_loop((x, top - r - rays), r, ratio=0.45, rays=rays, skip_top_ray=True)
    return (x, S.filled(star, pitch=S.FINE, angle=45))


def standing_number(text, cx, unit):
    """Solid digits resting on the ground line, entered from below."""
    out = []
    for digit in S.number(text, cx, BASE + 0.8 * unit + 0.14 * unit + 12, unit, entry="bottom"):
        foot = (digit[0][0], BASE)
        out.append([foot] + digit + [foot])
    return out


def picture():
    """Example: the year in solid digits under three star bursts."""
    hang = [burst(190, 1330, 70, 45), burst(CX, 1180, 95, 60), burst(670, 1330, 70, 45)]
    return frame_picture(hang=hang, stand=standing_number("2027", CX, 150))
