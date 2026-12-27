"""Turns an upright line into the file a table runs, and reads that file back to check it.

    xy      G-code in X and Y, for CoreXY and Cartesian tables, and for polar ones whose
            controller works out the angle itself
    polar   G-code for one axis that turns and one that slides, each in its own units
    thr     theta-rho, one angle and radius per line, for tables that take .thr files

A table that turns moves in arcs, not in straight lines, so straight lines are cut into pieces
short enough that the difference cannot be seen (TOL).
"""
import math
import re

import tables                       # first: it finds the tools
import sandlib

TAU = 2 * math.pi
TOL = 0.15                          # mm a piece may bulge from the straight line
AT_CENTRE = 0.05                    # mm; closer than this counts as through the centre
ZERO = {"right": 0.0, "top": math.pi / 2, "left": math.pi, "bottom": -math.pi / 2}


def extension(t):
    return "thr" if t["format"] == "thr" else "gcode"


def thin(pts, step=0.05):
    """Without points that are practically on top of the one before."""
    out = []
    for p in pts:
        if not out or math.dist(p, out[-1]) >= step:
            out.append(p)
    return out


def polar_path(t, pts):
    """[(angle in radians, radius in mm)], the angle running on without jumps."""
    x0, y0, x1, y1 = tables.view_box(t)
    cx, cy, way, zero = (x0 + x1) / 2, (y0 + y1) / 2, -1 if t["cw"] else 1, ZERO[t["zero"]]
    out = []

    def turned(p, near):
        """The angle of a point, as the whole turn that is nearest to `near`."""
        a = way * (math.atan2(p[1], p[0]) - zero)
        return a + TAU * round((near - a) / TAU)

    def leg(a, ta, b, depth):
        ra, rb, tb = math.hypot(*a), math.hypot(*b), turned(b, ta)
        if depth:
            m, w = (ra + rb) / 2, way * (ta + tb) / 2 + zero
            size = math.dist(a, b)
            if size > 1e-9:
                off = abs((b[0] - a[0]) * (m * math.sin(w) - a[1]) - (b[1] - a[1]) * (m * math.cos(w) - a[0])) / size
                if off > TOL or abs(tb - ta) > 2:
                    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    leg(mid, leg(a, ta, mid, depth - 1), b, depth - 1)
                    return out[-1][0]
        out.append((tb, rb))
        return tb

    prev = None
    for p in pts:
        p = (p[0] - cx, p[1] - cy)
        if prev is None:
            out.append((turned(p, 0.0) if math.hypot(*p) > AT_CENTRE else 0.0, math.hypot(*p)))
        else:
            now, d = out[-1][0], (p[0] - prev[0], p[1] - prev[1])
            u = -(prev[0] * d[0] + prev[1] * d[1]) / (d[0] * d[0] + d[1] * d[1])
            starts, ends = math.hypot(*prev) <= AT_CENTRE, math.hypot(*p) <= AT_CENTRE
            if ends:
                out.append((now, 0.0))
            elif starts or (0 < u < 1 and math.hypot(prev[0] + u * d[0], prev[1] + u * d[1]) <= AT_CENTRE):
                if not starts:
                    out.append((now, 0.0))              # in to the centre, turn on the spot, out again
                there = turned(p, now)
                out.extend([(there, 0.0), (there, math.hypot(*p))])
            else:
                leg(prev, now, p, 16)
        prev = p
    return out


def write(t, name, notes, pts):
    """(file text, minutes)"""
    x0, y0, x1, y1 = tables.view_box(t)
    size = "%g mm round" % t["w"] if t["shape"] == "round" else "%g x %g mm" % (t["w"], t["h"])
    mark = "#" if t["format"] == "thr" else ";"
    head = [name] + notes + ["Made for %s: %s, ball %g mm" % (re.sub(r"[^\x20-\x7e]", " ", t["name"]), size, t["ball"])]
    head = [row for note in head for row in sandlib.comment(note, mark)]
    length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    if t["format"] == "xy":
        rows = head + ["G90 G21 G94 G54", "G1 F%g" % t["feed"]]
        rows += ["G1 X%.3f Y%.3f" % p for p in tables.to_machine(t, pts)]
        return "\n".join(rows) + "\n", length / t["feed"]

    path, rim, minutes = polar_path(t, pts), (x1 - x0) / 2, 0.0
    if t["format"] == "thr":
        rows = head + ["%.5f %.5f" % (a, min(1.0, r / rim)) for a, r in path]
        return "\n".join(rows) + "\n", length / t["feed"]

    # Angle and arm units mix in F, so each piece gets the F that moves the ball at the set speed.
    def axes(a, r):
        return a / TAU * t["ang_turn"], r / rim * t["rad_rim"] + a / TAU * t["couple"]

    rows = head + ["G90 G21 G94 G54"]
    letters, last, at, f = (t["ang_axis"], t["rad_axis"]), None, None, None
    for a, r in path:
        now = axes(a, r)
        if last is None:
            f = max(1.0, math.hypot(t["ang_turn"] * t["spin"], t["rad_rim"] / rim * t["feed"]) / 4)     # to the start: unhurried
            rows.append("G1 %s%.4f %s%.4f F%.1f" % (letters[0], now[0], letters[1], now[1], f))
        else:
            moved = math.hypot(now[0] - at[0], now[1] - at[1])
            if moved < 5e-5:
                continue
            m = (r + last[1]) / 2
            time = max(math.hypot(r - last[1], m * (a - last[0])) / t["feed"], abs(a - last[0]) / TAU / t["spin"])
            minutes += time
            want = max(0.1, moved / time)
            word = ""
            if abs(want - f) > 0.01 * f:
                f, word = want, " F%.1f" % want
            rows.append("G1 %s%.4f %s%.4f%s" % (letters[0], now[0], letters[1], now[1], word))
        last, at = (a, r), now
    turns = round(last[0] / TAU)
    if turns:                                           # so that the next job does not unwind all the turns first
        end = axes(last[0] - turns * TAU, last[1])
        rows += ["; %d whole turns are taken off the position, so the next job does not unwind them" % turns,
                 "G92 %s%.4f %s%.4f" % (letters[0], end[0], letters[1], end[1])]
    return "\n".join(rows) + "\n", minutes


def read(t, text):
    """The upright points a file draws."""
    x0, y0, x1, y1 = tables.view_box(t)
    if t["format"] == "xy":
        return tables.to_view(t, [(float(a), float(b)) for a, b in re.findall(r"^G1 X([-\d.]+) Y([-\d.]+)$", text, re.M)])
    cx, cy, rim, way, zero = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, -1 if t["cw"] else 1, ZERO[t["zero"]]
    if t["format"] == "thr":
        rows = [(float(a), float(b) * rim) for a, b in re.findall(r"^([-\d.]+) ([-\d.]+)$", text, re.M)]
    else:
        rows = []
        for a, b in re.findall(r"^G1 %s([-\d.]+) %s([-\d.]+)" % (t["ang_axis"], t["rad_axis"]), text, re.M):
            turns = float(a) / t["ang_turn"]
            rows.append((turns * TAU, (float(b) - turns * t["couple"]) / t["rad_rim"] * rim))
    return [(cx + r * math.cos(way * a + zero), cy + r * math.sin(way * a + zero)) for a, r in rows]


def check(t, text, pts):
    """What is wrong with a finished file, as a list of sentences. Empty when it draws `pts`."""
    got, wrong = read(t, text), []
    if not got:
        return ["The file has no moves."]
    long = sandlib.long_lines(text.encode("utf-8")) if t["format"] != "thr" else []
    if long:
        wrong.append("Line %d is longer than a controller accepts." % long[0])
    worst = max(tables.outside(t, p) for p in got)
    if worst > 0.05:
        wrong.append("The ball would go %.2f mm outside the drawing area." % worst)
    near = max(0.06, 2e-4 * t["w"])
    i, missed = 0, 0
    for p in pts:                                       # every point, in order
        k = i
        while k < len(got) and math.dist(got[k], p) > near:
            k += 1
        if k == len(got):
            missed += 1
        else:
            i = k
    if missed:
        wrong.append("%d of %d points of the drawing are missing from the file." % (missed, len(pts)))
    want, have = [sum(math.dist(a, b) for a, b in zip(q, q[1:])) for q in (pts, got)]
    if abs(want - have) > 0.01 * want + 1:
        wrong.append("The file draws %.1f m instead of %.1f m." % (have / 1000, want / 1000))
    return wrong
