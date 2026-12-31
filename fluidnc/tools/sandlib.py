"""Shared helpers for generating sand-table patterns (standard library only).

Table: CoreXY, FluidNC. Pattern area X 10..850, Y 40..1490 mm. Ball 15.85 mm.
"""
import math
import os
import struct
import textwrap
import zlib

XMIN, XMAX, YMIN, YMAX = 10.0, 850.0, 40.0, 1490.0
W, H = XMAX - XMIN, YMAX - YMIN
CX, CY = (XMIN + XMAX) / 2, (YMIN + YMAX) / 2
FEED = 1750   # 60% of the original 2900, chosen by the owner on 2026-12-12 for noise
BALL = 15.85
LINE_MAX = 127   # bytes; FluidNC goes into alarm at a longer line, even a comment (gc_execute_line, v4.0.3)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_GCODE = os.path.join(HERE, "..", "patterns")
OUT_PNG = os.path.join(HERE, "..", "previews")


# The table is viewed from the far (Y max) end, so every pattern is turned half a turn
# before it is written, and previews are drawn the way the viewer sees the table.
VIEWED_FROM_FAR_END = True


def orient(pts):
    """Turn a design half a turn for the viewer. If that moves its start to the far corner,
    lead in from the home corner along two walls so the travel reads as a frame line."""
    if not VIEWED_FROM_FAR_END:
        return list(pts)
    out = [(XMIN + XMAX - x, YMIN + YMAX - y) for x, y in pts]
    if dist(out[0], (XMAX, YMAX)) < 20:
        out = [(XMIN, YMIN), (XMIN, YMAX)] + out
    return out


def clamp(p):
    return (min(XMAX, max(XMIN, p[0])), min(YMAX, max(YMIN, p[1])))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def adaptive(f, t0, t1, n, tol=2.0, depth=14):
    """Sample f(t) -> (x, y) on [t0, t1], subdividing until points are < tol apart."""
    out = []

    def rec(ta, pa, tb, pb, d):
        if d > 0 and dist(pa, pb) > tol:
            tm = (ta + tb) / 2
            pm = f(tm)
            rec(ta, pa, tm, pm, d - 1)
            rec(tm, pm, tb, pb, d - 1)
        else:
            out.append(pb)

    prev_t = t0
    prev_p = f(t0)
    out.append(prev_p)
    for i in range(1, n + 1):
        t = t0 + (t1 - t0) * i / n
        p = f(t)
        rec(prev_t, prev_p, t, p, depth)
        prev_t, prev_p = t, p
    return out


def clean(points, min_step=0.4, flat=0.04):
    """Clamp to the table, drop near-duplicate points and points on straight runs."""
    pts = []
    for p in points:
        p = clamp(p)
        if not pts or dist(p, pts[-1]) >= min_step:
            pts.append(p)
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    a = 0
    i = 2
    while i < len(pts):
        ax, ay = pts[a]
        bx, by = pts[i]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy)
        ok = L > 1e-9 and (i - a) <= 60
        if ok:
            for k in range(a + 1, i):
                px, py = pts[k]
                # perpendicular deviation, and the point must lie between a and i
                dev = abs((px - ax) * dy - (py - ay) * dx) / L
                along = ((px - ax) * dx + (py - ay) * dy) / (L * L)
                if dev > flat or along < 0 or along > 1:
                    ok = False
                    break
        if not ok:
            out.append(pts[i - 1])
            a = i - 1
        i += 1
    out.append(pts[-1])
    return out


def path_length(pts):
    """Length of a polyline in mm."""
    return sum(dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


SETUP = "Setup"          # shared settings file every program calls first

# ---- where a file lives below patterns/, and so on the card (table.sh upload mirrors patterns/)
# The root holds only what other jobs call by name: Setup and the cleaning and levelling
# passes. Everything else goes in a folder, because the controller has crashed while listing a
# big folder (README, "Crashes", 30 Dec 2026): the Advent countdown in advent/, the week of
# layered pictures in week/<Day>/ (make_week.py), other pictures and their Show jobs in pictures/.
IN_ROOT = ("Setup", "Clean_", "Level_", "Push_", "Comb_", "Leveler", "SpaceFiller_")


def folder_of(name):
    """The folder below patterns/ (and on the card) for a file name without .gcode; "" is the root."""
    if name.startswith(IN_ROOT):
        return ""
    return "advent" if name.startswith("Advent_") else "pictures"


def card_name(name):
    """The name with its folder, as a job calls it and as table.sh takes it: pictures/Guilloche."""
    folder = folder_of(name)
    return folder + "/" + name if folder else name


def gcode_path(name):
    """The local file for a name, in its folder (made when missing)."""
    folder = os.path.join(OUT_GCODE, folder_of(name))
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name + ".gcode")


def find_gcode(file_name):
    """The local file with this name (with .gcode), wherever it is below patterns/, or None."""
    for here, _, names in os.walk(OUT_GCODE):
        if file_name in names:
            return os.path.join(here, file_name)
    return None


def write_setup():
    """The one place that holds the modes and the drawing speed for every program."""
    os.makedirs(OUT_GCODE, exist_ok=True)
    with open(os.path.join(OUT_GCODE, SETUP + ".gcode"), "w", newline="\n") as fh:
        fh.write(f"; {SETUP} - shared settings, called first by every program on the card.\n")
        fh.write("; Change the drawing speed here and it changes for all of them\n")
        fh.write("; (home.g keeps its own copy for the sweep it does after homing).\n")
        fh.write("G90 G21 G54\n")
        fh.write(f"G1 F{FEED}\n")


def comment(text, mark=";"):
    """A note as comment lines. One that is too long for the controller goes on in indented lines."""
    room = LINE_MAX - len(mark) - 1 - (len(text.encode("utf-8")) - len(text))
    rows = textwrap.wrap(text, max(40, room), subsequent_indent="  ", break_on_hyphens=False)
    return ["%s %s" % (mark, r) for r in rows or [""]]


def long_lines(data):
    """The numbers of the lines in a file (as bytes) that the controller would refuse for their length."""
    return [n for n, ln in enumerate(data.splitlines(), 1) if len(ln) > LINE_MAX]


def write_gcode(name, pts, notes, segments=None, folder=""):
    """segments: [("call", file name without .gcode) | ("moves", points)]. A call runs
    another file on the card (FluidNC 3.8+ job nesting). pts is always the whole path.
    folder is where the file goes below OUT_GCODE; finish() passes folder_of(name)."""
    os.makedirs(os.path.join(OUT_GCODE, folder), exist_ok=True)
    if segments is None:
        segments = [("moves", pts)]
    for x, y in pts:
        assert XMIN - 1e-6 <= x <= XMAX + 1e-6 and YMIN - 1e-6 <= y <= YMAX + 1e-6, (name, x, y)
    length = path_length(pts)
    path = os.path.join(OUT_GCODE, folder, name + ".gcode")
    with open(path, "w", newline="\n") as fh:
        fh.write(f"; {name}\n")
        for n in notes:
            fh.write("\n".join(comment(n)) + "\n")
        fh.write(f"; Table area X {XMIN:g}..{XMAX:g}  Y {YMIN:g}..{YMAX:g} mm, ball {BALL} mm\n")
        fh.write(f"; Path {length/1000:.1f} m, about {length/FEED:.0f} min at F{FEED}\n")
        fh.write(f"$SD/Run=/{SETUP}.gcode\n")
        for kind, what in segments:
            if kind == "call":
                fh.write(f"$SD/Run=/{card_name(what)}.gcode\n")
            else:
                for x, y in what:
                    fh.write(f"G1 X{x:.3f} Y{y:.3f}\n")
    return path, length


def _png(path, width, height, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = width * 3
    for r in range(height):
        raw.append(0)
        raw += rgb[r * stride:(r + 1) * stride]
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        fh.write(chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
        fh.write(chunk(b"IEND", b""))


def render_values(pts, scale=1.5, start=(XMIN, YMIN)):
    """Rough sand simulation: the ball ploughs a dark groove with bright ridges,
    and later passes overwrite earlier ones. Drawn as seen from the viewing end.
    Returns (width, height, grey values)."""
    margin = 12.0
    wpx = int((W + 2 * margin) / scale)
    hpx = int((H + 2 * margin) / scale)
    val = bytearray([150]) * (wpx * hpx)
    mark = [-1e9] * (wpx * hpx)
    groove_r = 4.2 / scale
    ridge_r = 7.6 / scale
    R = int(ridge_r + 1)
    groove, ridge = [], []
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            d = math.hypot(dx, dy)
            if d <= groove_r:
                groove.append((dx, dy, int(70 + 45 * d / groove_r)))
            elif d <= ridge_r:
                ridge.append((dx, dy, int(250 - 70 * (d - groove_r) / (ridge_r - groove_r))))
    travelled = 0.0
    step = scale
    allpts = [start] + list(pts)
    for i in range(len(allpts) - 1):
        (x0, y0), (x1, y1) = allpts[i], allpts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L / step))
        for k in range(1, n + 1):
            x = x0 + (x1 - x0) * k / n
            y = y0 + (y1 - y0) * k / n
            s = travelled + L * k / n
            px = int((x - XMIN + margin) / scale)
            py = hpx - 1 - int((y - YMIN + margin) / scale)
            if VIEWED_FROM_FAR_END:
                px, py = wpx - 1 - px, hpx - 1 - py
            for dx, dy, v in ridge:
                qx, qy = px + dx, py + dy
                if 0 <= qx < wpx and 0 <= qy < hpx:
                    idx = qy * wpx + qx
                    if s - mark[idx] > 40.0:
                        val[idx] = v
            for dx, dy, v in groove:
                qx, qy = px + dx, py + dy
                if 0 <= qx < wpx and 0 <= qy < hpx:
                    idx = qy * wpx + qx
                    val[idx] = v
                    mark[idx] = s
        travelled += L
    return wpx, hpx, val


def save_grey(path, wpx, hpx, val):
    rgb = bytearray(wpx * hpx * 3)
    for i, v in enumerate(val):
        rgb[3 * i] = v
        rgb[3 * i + 1] = int(v * 0.93)
        rgb[3 * i + 2] = int(v * 0.80)
    _png(path, wpx, hpx, rgb)


def render_png(name, pts, scale=1.5, start=(XMIN, YMIN)):
    """Write previews/NAME.png, the simulated picture as the viewer sees it."""
    os.makedirs(OUT_PNG, exist_ok=True)
    wpx, hpx, val = render_values(pts, scale, start)
    path = os.path.join(OUT_PNG, name + ".png")
    save_grey(path, wpx, hpx, val)
    return path


def finish(name, raw_points, notes, preview=True, segments=None):
    """Clean the points, write the file in its folder below patterns/ (see folder_of; and previews/NAME.png if preview), print a summary and return the cleaned points."""
    pts = clean(raw_points)
    if segments is not None:
        segments = [(k, clean(w) if k == "moves" else w) for k, w in segments]
        segments = [(k, w) for k, w in segments if k == "call" or w]
    path, length = write_gcode(name, pts, notes, segments, folder_of(name))
    if preview:
        render_png(name, pts)
    print(f"{name}: {len(pts)} moves, {length/1000:.1f} m, ~{length/FEED:.0f} min")
    return pts
