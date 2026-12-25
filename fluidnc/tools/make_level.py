"""Rotating levelling passes (asked for by the user on 2026-12-18).

Sixteen shared files, Level_<kind>_<corner>.gcode, all wall to wall at an even PITCH.
Each kind is built for corner A and mirrored for the others, so the letter is where the pass
starts (for the outward spirals B and D, where it ends). Mirroring also flips the lean of the
diagonals: to the viewer DG_A and DG_C lean like a backslash, DG_B and DG_D like a slash.

    UD  straight lines along Y (viewer's up/down), stepping across the table
    LR  straight lines along X (viewer's left/right), stepping along the table
    DG  45-degree lines, stepping away from the start corner
    SP  rectangular spiral: from corner A or C inward to the centre, or from the centre
        outward to corner B or D

Corners (machine coordinates): A = (X min, Y min), B = (X max, Y min), C = (X max, Y max),
D = (X min, Y max). The viewer sees A top-right, B top-left, C bottom-left, D bottom-right.

Why rotate: on this table a raster seems to carry sand back toward the side it started
from (see the Push_* experiments, 13-18 Dec). Starting from each corner in turn should
cancel that out instead of banking sand against one wall.

Until 2026-12-24 everything within SLOW_ZONE of the X-min wall (deep sand, where the ball
had come off the magnet) ran at SLOW_FEED = 800. The user reported the pile gone, so
SLOW_FEED is now FEED and the files carry no feed changes. Set SLOW_FEED below FEED to
bring the slow zone back.

SCHEDULE gives the daily plan used by make_advent.py: Hilbert, pass 1, Hilbert, pass 2.

    python make_level.py                        writes the sixteen files to patterns/
    python make_level.py --schedule [YYYY-MM-DD] shows the rotation in the viewer's words,
                                                which step falls on which day, and how the
                                                starts are weighted (writes nothing)

A job built for a given day uses step_for(day): one step per day, step 0 on EPOCH.
"""
import datetime
import math
import os
import sys

from sandlib import XMIN, XMAX, YMIN, YMAX, FEED, finish, path_length
import make_backgrounds as bg

PITCH = 18.0
SLOW_ZONE = 75.0
SLOW_FEED = FEED   # was 800 until 2026-12-24: the pile at the X-min wall is gone (user), so no slow zone
HERE = os.path.dirname(os.path.abspath(__file__))
CORNERS = {"A": (XMIN, YMIN), "B": (XMAX, YMIN), "C": (XMAX, YMAX), "D": (XMIN, YMAX)}


def _steps(span):
    n = max(1, round(span / PITCH))
    return [span * i / n for i in range(n + 1)]


def _mirror(pts, corner):
    """Reflect a path built for corner A so that it starts from the given corner."""
    cx, cy = CORNERS[corner]
    fx, fy = cx == XMAX, cy == YMAX
    return [((XMIN + XMAX - x) if fx else x, (YMIN + YMAX - y) if fy else y) for x, y in pts]


def updown(corner):
    """Lines along Y stepping across the table, starting at `corner`."""
    pts, at_far = [], False
    for d in _steps(XMAX - XMIN):
        y0, y1 = (YMAX, YMIN) if at_far else (YMIN, YMAX)
        pts += [(XMIN + d, y0), (XMIN + d, y1)]
        at_far = not at_far
    return _mirror(pts, corner)


def leftright(corner):
    """Lines along X stepping along the table, starting at `corner`."""
    pts, at_far = [], False
    for d in _steps(YMAX - YMIN):
        x0, x1 = (XMAX, XMIN) if at_far else (XMIN, XMAX)
        pts += [(x0, YMIN + d), (x1, YMIN + d)]
        at_far = not at_far
    return _mirror(pts, corner)


def diagonal(corner):
    """Lines x + y = const (built from corner A), linked along the walls."""
    w, h = XMAX - XMIN, YMAX - YMIN
    pts, flip = [(XMIN, YMIN)], False
    for d in _steps((w + h) / math.sqrt(2))[1:-1]:
        c = d * math.sqrt(2)                              # u + v = c, u along X, v along Y
        a = (min(c, w), c - min(c, w))                    # end on the Y-min or X-max wall
        b = (c - min(c, h), min(c, h))                    # end on the X-min or Y-max wall
        a, b = (XMIN + a[0], YMIN + a[1]), (XMIN + b[0], YMIN + b[1])
        first, second = (b, a) if flip else (a, b)
        pts += bg.wall_route(pts[-1], first)[1:] + [second]
        flip = not flip
    pts += bg.wall_route(pts[-1], (XMAX, YMAX))[1:]
    return _mirror(pts, corner)


def spiral(corner):
    """Corner A or C: inward from that corner. Corner B or D: outward, ending at that corner."""
    l, r, b, t = XMIN, XMAX, YMIN, YMAX
    p = (XMAX - XMIN) / (2 * round((XMAX - XMIN) / (2 * PITCH)))     # rings close up exactly
    pts = [(l, b)]
    while r - l > 1.0 and t - b > 1.0:
        pts += [(r, b), (r, t), (l, t)]
        if t - (b + p) < 1e-6 or r - l < p + 1e-6:
            break
        pts.append((l, b + p))
        l, r, b, t = l + p, r - p, b + p, t - p
    if r - l <= 1.0:                              # finish with the line down the middle
        pts += [((l + r) / 2, b), ((l + r) / 2, t)]
    pts = _mirror(pts, corner)
    return pts[::-1] if corner in "BD" else pts


KINDS = {"UD": updown, "LR": leftright, "DG": diagonal, "SP": spiral}
WORDS = {"UD": "straight lines along Y (up/down)", "LR": "straight lines along X (left/right)",
         "DG": "45-degree lines", "SP": "rectangular spiral"}

# Daily plan: (pass after the first Hilbert, pass after the second Hilbert). The spiral is
# always the first of the two, so the travel line to or from the centre is wiped by the
# Hilbert that follows. The user asked (2026-12-18) for each pass to start from a different
# corner than the one before; the weighting below broke that in one place (step 2's UD_C is
# followed by step 3's DG_C), which --schedule reports.
# Weighted slightly toward the top (Y min) at the user's request on 2026-12-18, because the
# top is a little thin: three of the four left/right passes start at the top (A, B, B) and
# one at the bottom (C). Also weighted toward the viewer's left (X max), where the sand is
# thin: all four up/down passes start at that wall (C, C, B, B) until the right side has
# come down (agreed with the user 2026-12-18). Diagonals and spirals use each corner once.
# Level_LR_D, Level_UD_A and Level_UD_D are not scheduled.
SCHEDULE = [
    (("SP", "A"), ("UD", "C")),
    (("DG", "B"), ("LR", "A")),
    (("SP", "B"), ("UD", "C")),
    (("DG", "C"), ("LR", "B")),
    (("SP", "C"), ("UD", "B")),
    (("DG", "D"), ("LR", "C")),
    (("SP", "D"), ("UD", "B")),
    (("DG", "A"), ("LR", "B")),
]


EPOCH = datetime.date(2026, 12, 18)     # the day step 0 first ran; one step per day since
VIEW = {"A": "top-right", "B": "top-left", "C": "bottom-left", "D": "bottom-right"}


def step_for(day):
    """Step of SCHEDULE for a calendar day, continuing the daily rotation begun on EPOCH."""
    return (day - EPOCH).days % len(SCHEDULE)


def describe(kind, corner):
    """The pass in the viewer's words (top = Y min, left = X max)."""
    if kind == "UD":
        return "up/down lines starting at your %s wall" % ("left" if corner in "BC" else "right")
    if kind == "LR":
        return "left/right lines starting at the %s" % ("top" if corner in "AB" else "bottom")
    if kind == "DG":
        return "diagonal lines starting in your %s corner" % VIEW[corner]
    if kind == "SP":
        return "spiral %s your %s corner" % ("inward from" if corner in "AC" else "outward, ending in", VIEW[corner])
    return "%s starting in your %s corner" % (WORDS[kind], VIEW[corner])       # a kind added later


def show_schedule(start):
    """Print the rotation, the dates it falls on from `start`, and how the starts are weighted."""
    n = len(SCHEDULE)
    print("Rotation (%d steps, one per day). A lines pass carries sand toward the side it starts from." % n)
    for d in range(n):
        day = start + datetime.timedelta(days=d)
        i = step_for(day)
        (k1, c1), (k2, c2) = SCHEDULE[i]
        print("  %s  step %d  %-5s %-52s %-5s %s" % (day.strftime("%a %d %b"), i, name(k1, c1)[6:], describe(k1, c1),
                                                 name(k2, c2)[6:], describe(k2, c2)))
    used = [p for pair in SCHEDULE for p in pair]
    ud = [c for k, c in used if k == "UD"]
    lr = [c for k, c in used if k == "LR"]
    print("Weighting of the lines passes:")
    print("  up/down    start at your left wall %d times, right wall %d times" % (sum(c in "BC" for c in ud), sum(c in "AD" for c in ud)))
    print("  left/right start at the top %d times, at the bottom %d times" % (sum(c in "AB" for c in lr), sum(c in "CD" for c in lr)))
    for kind, word in (("DG", "diagonal"), ("SP", "spiral  ")):
        cs = [c for k, c in used if k == kind]
        print("  %s   corners %s" % (word, ", ".join("%s (%s) x%d" % (c, VIEW[c], cs.count(c)) for c in "ABCD")))
    spare = [name(k, c) for k in KINDS for c in "ABCD" if (k, c) not in used]
    print("Not in the rotation: %s" % (", ".join(spare) or "none"))
    for i in range(n):
        prev, cur = SCHEDULE[i - 1][1], SCHEDULE[i][0]
        if SCHEDULE[i][0][1] == SCHEDULE[i][1][1] or prev[1] == cur[1]:
            print("NOTE: step %d uses the same corner letter as the pass before it (the pass before may be the last one of the previous day)" % i)
        if SCHEDULE[i][1][0] == "SP":
            print("NOTE: step %d has a spiral second; its centre travel line would not be wiped" % i)
    return 0


def name(kind, corner):
    return "Level_%s_%s" % (kind, corner)


def points(kind, corner):
    """Points of the pass KINDS[kind] for a corner, e.g. points('SP', 'A')."""
    return KINDS[kind](corner)


def day_plan(index):
    """The two passes of rotation step `index`: ((kind, corner), (kind, corner))."""
    return SCHEDULE[index % len(SCHEDULE)]


def add_feeds(path):
    """Rewrite a file written by finish(): split moves at the slow-zone edge and add F words."""
    edge = XMIN + SLOW_ZONE
    out, prev, feed = [], None, FEED
    slow_len = fast_len = 0.0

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
            emit(x, y, SLOW_FEED)                 # the approach may run along the X-min wall
        else:
            px, py = prev
            if min(px, x) < edge - 1e-6 and max(px, x) > edge + 1e-6:
                my = py + (y - py) * (edge - px) / (x - px)
                emit(edge, my, SLOW_FEED if px < edge else FEED)
                emit(x, y, FEED if px < edge else SLOW_FEED)
                near = math.hypot(edge - min(px, x), (my - py) if px < edge else (y - my))
                slow_len += near
                fast_len += math.hypot(x - px, y - py) - near
            else:
                slow = max(px, x) <= edge + 1e-6
                emit(x, y, SLOW_FEED if slow else FEED)
                d = math.hypot(x - px, y - py)
                slow_len, fast_len = (slow_len + d, fast_len) if slow else (slow_len, fast_len + d)
        prev = (x, y)
    if feed != FEED:
        out.append("G1 F%d" % FEED)
    open(path, "w", newline="\n").write("\n".join(out) + "\n")
    return fast_len / FEED + slow_len / SLOW_FEED


def main():
    if "--schedule" in sys.argv:
        rest = [a for a in sys.argv[1:] if a != "--schedule"]
        return show_schedule(datetime.date.fromisoformat(rest[0]) if rest else datetime.date.today())
    for kind in KINDS:
        for corner in "ABCD":
            pts = points(kind, corner)
            how = ("outward, ending at corner %s" % corner) if kind == "SP" and corner in "BD" else ("starting at corner %s" % corner)
            notes = [
                "Levelling pass: %s, wall to wall, %.0f mm apart, %s." % (WORDS[kind], PITCH, how),
                "One of %s in rotation (see tools/make_level.py)." % {16: "sixteen", 20: "twenty", 24: "twenty-four"}.get(4 * len(KINDS), str(4 * len(KINDS))),
            ]
            if SLOW_FEED < FEED:
                notes.append("Within %.0f mm of the X-min wall the ball runs at F%d." % (SLOW_ZONE, SLOW_FEED))
            finish(name(kind, corner), pts, notes, preview=False)
            mins = path_length(pts) / FEED
            if SLOW_FEED < FEED:
                mins = add_feeds(os.path.join(HERE, "..", "patterns", name(kind, corner) + ".gcode"))
            print("   %s start (%.0f, %.0f) end (%.0f, %.0f) about %.0f min" % ((name(kind, corner),) + pts[0] + pts[-1] + (mins,)))


if __name__ == "__main__":
    sys.exit(main())
