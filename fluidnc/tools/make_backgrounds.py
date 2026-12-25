"""Cleaning passes, combs, and 'show' files that pair a cleaning pass with a design.

Sand stays level when the cleaning pass is varied, so there are several of each kind here
and each show uses a different one.

Writes  patterns/Clean_Hilbert.gcode     space-filling Hilbert curve fitted to the table
        patterns/Clean_Maze_A/B.gcode    two more random mazes (same style as Labyrinth)
        patterns/Comb_Vertical.gcode     straight combs for a smooth background,
        patterns/Comb_Horizontal.gcode   one direction each - rotate between them
        patterns/Comb_Diagonal.gcode
        patterns/ChristmasShow.gcode     Hilbert + vertical comb + Christmas tree
        patterns/GuillocheShow.gcode     Hilbert + Guilloche
        patterns/HarmonographShow.gcode  Gosper (the existing SD file) + Harmonograph
"""
import math
import os
import re

import make_christmas
import make_patterns
from sandlib import H, HERE, W, XMAX, XMIN, YMAX, YMIN, clean, finish

PITCH = 7.0


def sgn(v):
    return (v > 0) - (v < 0)


def gilbert(x, y, ax, ay, bx, by):
    """Generalised Hilbert curve over a w x h grid (Jakub Cerveny's construction)."""
    w, h = abs(ax + ay), abs(bx + by)
    dax, day, dbx, dby = sgn(ax), sgn(ay), sgn(bx), sgn(by)
    if h == 1:
        for _ in range(w):
            yield x, y
            x, y = x + dax, y + day
        return
    if w == 1:
        for _ in range(h):
            yield x, y
            x, y = x + dbx, y + dby
        return
    ax2, ay2, bx2, by2 = ax // 2, ay // 2, bx // 2, by // 2
    w2, h2 = abs(ax2 + ay2), abs(bx2 + by2)
    if 2 * w > 3 * h:
        if w2 % 2 and w > 2:
            ax2, ay2 = ax2 + dax, ay2 + day
        yield from gilbert(x, y, ax2, ay2, bx, by)
        yield from gilbert(x + ax2, y + ay2, ax - ax2, ay - ay2, bx, by)
    else:
        if h2 % 2 and h > 2:
            bx2, by2 = bx2 + dbx, by2 + dby
        yield from gilbert(x, y, bx2, by2, ax2, ay2)
        yield from gilbert(x + bx2, y + by2, ax, ay, bx - bx2, by - by2)
        yield from gilbert(x + (ax - dax) + (bx2 - dbx), y + (ay - day) + (by2 - dby),
                           -bx2, -by2, -(ax - ax2), -(ay - ay2))


def hilbert(nx=52, ny=90):
    """The Hilbert cleaning curve fitted to the table (Clean_Hilbert), as points."""
    cells = list(gilbert(0, 0, 0, ny, nx, 0))
    assert len(set(cells)) == nx * ny
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(cells, cells[1:]))
    gx, gy = W / (nx - 1), H / (ny - 1)
    return [(XMIN + i * gx, YMIN + j * gy) for i, j in cells]


def comb_vertical():
    """Straight comb, lines along Y, 7 mm apart (cosmetic smoothing)."""
    n = round(W / PITCH)
    pts = []
    for k in range(n + 1):
        x = XMIN + W * k / n
        pts += [(x, YMIN), (x, YMAX)] if k % 2 == 0 else [(x, YMAX), (x, YMIN)]
    return pts


def comb_horizontal():
    """Straight comb, lines along X, 7 mm apart (cosmetic smoothing)."""
    n = round(H / PITCH)
    pts = []
    for k in range(n + 1):
        y = YMIN + H * k / n
        pts += [(XMIN, y), (XMAX, y)] if k % 2 == 0 else [(XMAX, y), (XMIN, y)]
    return pts


def comb_diagonal():
    """Straight comb, 45-degree lines, 7 mm apart (cosmetic smoothing)."""
    step = PITCH * math.sqrt(2)
    c0, c1 = XMIN + YMIN, XMAX + YMAX
    n = round((c1 - c0) / step)
    pts = []
    for k in range(n + 1):
        c = c0 + (c1 - c0) * k / n
        x1 = max(XMIN, c - YMAX)
        x2 = min(XMAX, c - YMIN)
        a, b = (x1, c - x1), (x2, c - x2)          # upper-left end, lower-right end
        if k % 2:
            a, b = b, a
        if pts:                                     # follow the walls round a corner if needed
            p = pts[-1]
            if abs(p[0] - a[0]) > 1e-6 and abs(p[1] - a[1]) > 1e-6:
                pts.append((XMAX, YMIN) if p[1] < a[1] or p[0] < a[0] and p[1] == YMIN else (XMIN, YMAX))
        pts += [a, b]
    return pts


def from_gcode(path):
    """The (x, y) points of the 'G1 X.. Y..' moves in a file."""
    pts = []
    with open(path) as fh:
        for line in fh:
            m = re.match(r"G1 X([-\d.]+) Y([-\d.]+)", line)
            if m:
                pts.append((float(m.group(1)), float(m.group(2))))
    return pts


def _perimeter(p):
    """Nearest point on the wall, and its distance round the perimeter from the home corner."""
    x, y = p
    d = [(y - YMIN, 0), (XMAX - x, 1), (YMAX - y, 2), (x - XMIN, 3)]
    side = min(d)[1]
    if side == 0:
        return (x, YMIN), x - XMIN
    if side == 1:
        return (XMAX, y), W + (y - YMIN)
    if side == 2:
        return (x, YMAX), W + H + (XMAX - x)
    return (XMIN, y), 2 * W + H + (YMAX - y)


def wall_route(a, b):
    """Way from a to b that runs along the walls instead of cutting across the table."""
    (pa, sa), (pb, sb) = _perimeter(a), _perimeter(b)
    total = 2 * (W + H)
    corners = [((XMIN, YMIN), 0.0), ((XMAX, YMIN), W), ((XMAX, YMAX), W + H), ((XMIN, YMAX), 2 * W + H)]
    fwd = (sb - sa) % total
    if fwd <= total - fwd:
        mid = sorted((((s - sa) % total), c) for c, s in corners if 0 < (s - sa) % total < fwd)
    else:
        back = total - fwd
        mid = sorted((((sa - s) % total), c) for c, s in corners if 0 < (sa - s) % total < back)
    return [pa] + [c for _, c in mid] + [pb]


def chain(*parts):
    """Join parts into one job, travelling along the walls between them."""
    out = list(parts[0])
    for part in parts[1:]:
        part = list(part)
        # drop a design's own lead-in from the home corner if we are already where it leads
        if len(part) > 2 and part[0] == (XMIN, YMIN) and math.hypot(part[2][0] - out[-1][0], part[2][1] - out[-1][1]) < 20:
            part = part[2:]
        out += wall_route(out[-1], part[0]) + part
    return out


def assemble(parts, trim=None):
    """parts: [(points, shared file name or None)]. Returns (whole path, segments) for
    sandlib.finish: named parts become calls to that file, the rest are written inline,
    and the travel between parts runs along the walls."""
    full, segs, pending = [], [], []
    for pts, name in parts:
        part = list(pts)
        if full:
            if name is None and trim:
                part = trim(full[-1], part)
            link = wall_route(full[-1], part[0])
            pending += link
            full += link
        if name:
            if pending:
                segs.append(("moves", pending))
                pending = []
            segs.append(("call", name))
        else:
            pending += part
        full += part
    if pending:
        segs.append(("moves", pending))
    return full, segs


def show(name, parts, notes):
    full, segs = assemble(parts)
    return finish(name, full, notes, segments=segs)


if __name__ == "__main__":
    from sandlib import write_setup
    write_setup()
    hil = hilbert()
    finish("Clean_Hilbert", hil, ["Cleaning pass: Hilbert curve fitted to the table, 16.4 mm pitch"])
    make_patterns.labyrinth_named("Clean_Maze_A", 2026)
    make_patterns.labyrinth_named("Clean_Maze_B", 1225)
    make_patterns.labyrinth_named("Clean_Maze_C", 1503)
    make_patterns.labyrinth_named("Clean_Maze_D", 1877)
    combs = {"Comb_Vertical": comb_vertical(), "Comb_Horizontal": comb_horizontal(),
             "Comb_Diagonal": comb_diagonal()}
    for name, pts in combs.items():
        finish(name, pts, [f"Smoothing comb, {PITCH:g} mm pitch, one direction.",
                           "Run after a space-filling cleaning pass; rotate between the three combs"],
               preview=False)

    tree = make_christmas.christmas()
    gui = from_gcode(os.path.join(HERE, "..", "patterns", "Guilloche.gcode"))
    har = from_gcode(os.path.join(HERE, "..", "patterns", "Harmonograph.gcode"))
    gosper = from_gcode(os.path.join(HERE, "..", "sd_backup", "SpaceFiller_Gosper.gcode"))
    show("ChristmasShow", [(hil, "Clean_Hilbert"), (combs["Comb_Vertical"], "Comb_Vertical"), (tree, "ChristmasTree")],
         ["Hilbert cleaning pass, vertical comb for a smooth background, then ChristmasTree",
          "Calls Clean_Hilbert, Comb_Vertical and ChristmasTree on the card"])
    show("GuillocheShow", [(hil, "Clean_Hilbert"), (gui, "Guilloche")],
         ["Hilbert cleaning pass as the background, then Guilloche (calls both files on the card)"])
    show("HarmonographShow", [([(XMIN, YMIN)], None), (gosper, "SpaceFiller_Gosper"), (har, "Harmonograph")],
         ["Gosper cleaning pass (SpaceFiller_Gosper) as the background, then Harmonograph",
          "Calls both files on the card"])
