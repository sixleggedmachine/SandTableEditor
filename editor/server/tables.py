"""The tables this editor draws for: shape, size, mechanism, ball, sand, and how each is reached.

One list in DATA/tables.json. Until something is changed there is one table, the one the tools in
fluidnc/tools were made for; its address comes from TABLE_HOST.

Drawings are always upright, as the viewer sees the table. `to_machine` and `to_view` translate:
the viewer says in which corner X0 Y0 is and which way the X axis runs, which covers every way a
table can stand. Sizes are where the middle of the ball can go, not the size of the glass.
"""
import hashlib
import json
import math
import re
import sys
import threading
import time

import store
from config import DATA, TABLE_HOST, TABLE_HTTP_PORT, TABLE_TELNET_PORT, TOOLS, TRASH, ApiError, write_atomic

sys.path.insert(0, str(TOOLS))
import sandlib                      # noqa: E402

FILE = DATA / "tables.json"
LOCK = threading.RLock()
TAU = 2 * math.pi
FACETS, CORNER_FACETS = 360, 12     # straight pieces of a round rim, and of one rounded corner

HOME = {
    "id": "main", "name": "Sand table",
    "shape": "rect", "w": sandlib.W, "h": sandlib.H, "corner": 0.0,
    "mech": "corexy", "ball": sandlib.BALL, "sand": 3.0, "feed": sandlib.FEED, "hours": 6.0, "spacing": None,
    "x0": sandlib.XMIN, "y0": sandlib.YMIN, "home": "tr", "swap": False,
    "format": "xy", "zero": "top", "cw": True, "ang_axis": "X", "ang_turn": 360.0, "rad_axis": "Y", "rad_rim": 100.0, "couple": 0.0, "spin": 5.0,
    "card": True, "control": "fluidnc", "host": "", "http": 80, "telnet": 23,
}
GEOMETRY = ("shape", "w", "h", "corner", "mech", "x0", "y0", "home", "swap", "format")
POLAR = ("zero", "cw", "ang_axis", "ang_turn", "rad_axis", "rad_rim", "couple", "spin")
NUMBERS = {                         # name: (lowest, highest, what the page calls it)
    "w": (50, 6000, "width"), "h": (50, 6000, "height"), "corner": (0, 3000, "corner radius"),
    "ball": (2, 100, "ball diameter"), "sand": (0.5, 60, "sand depth"), "feed": (50, 30000, "drawing speed"),
    "hours": (0.25, 48, "longest job"), "x0": (-6000, 6000, "X start"), "y0": (-6000, 6000, "Y start"),
    "ang_turn": (0.01, 1e6, "units for one turn"), "rad_rim": (0.01, 1e6, "units from the centre to the rim"),
    "couple": (-1e6, 1e6, "arm units added per turn"), "spin": (0.05, 200, "fastest turn"),
}
PICKS = {
    "shape": ("rect", "round", "oval"), "mech": ("corexy", "cartesian", "polar"), "home": ("bl", "br", "tl", "tr"),
    "format": ("xy", "polar", "thr"), "zero": ("right", "top", "left", "bottom"), "control": ("fluidnc", "none"),
    "ang_axis": tuple("XYZABC"), "rad_axis": tuple("XYZABC"),
}
HOST = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$")


# ------------------------------------------------------------------ the list
def everything():
    try:
        rows = json.loads(FILE.read_text("utf-8"))["tables"]
        return [{**HOME, **r} for r in rows] or [dict(HOME)]
    except FileNotFoundError:
        return [dict(HOME)]
    except (ValueError, KeyError, TypeError):
        raise ApiError(500, "The saved list of tables is damaged and cannot be read (tables.json).") from None


def _write(rows):
    write_atomic(FILE, json.dumps({"v": 1, "tables": rows}, indent=1))


def get(tid=None):
    """A table by its id; the first one when no id is given."""
    rows = everything()
    for t in rows:
        if tid in (None, "", t["id"]):
            return t
    raise ApiError(404, "That table is no longer set up here.")


def listing():
    return [public(t) for t in everything()]


def create(body):
    with LOCK:
        rows = everything()
        t = check(body)
        base, n = store.slug(t["name"]), 2
        t["id"] = base
        while any(r["id"] == t["id"] for r in rows):
            t["id"], n = "%s-%d" % (base, n), n + 1
        _write(rows + [t])
    return public(t)


def save(tid, body):
    with LOCK:
        rows, old = everything(), get(tid)
        t = check({**old, **body})
        t["id"] = tid
        _write([t if r["id"] == tid else r for r in rows])
    return public(t)


def delete(tid):
    with LOCK:
        rows, t = everything(), get(tid)
        if len(rows) == 1:
            raise ApiError(409, "This is the only table. Add another one before you remove it.")
        write_atomic(TRASH / ("table-%s.%d.json" % (tid, time.time())), json.dumps(t, indent=1))
        _write([r for r in rows if r["id"] != tid])


def check(body):
    """A complete, valid table from what the page sent. Settings that cannot matter are put in order."""
    t = dict(HOME)
    t["name"] = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:40]
    if not t["name"]:
        raise ApiError(400, "Give the table a name.")
    for k, options in PICKS.items():
        t[k] = body.get(k, HOME[k])
        if t[k] not in options:
            raise ApiError(400, "%r is not a choice for %s." % (str(t[k])[:30], k))
    for k, (low, high, words) in NUMBERS.items():
        v = body.get(k, HOME[k])
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not low <= v <= high:
            raise ApiError(400, "The %s must be between %g and %g." % (words, low, high))
        t[k] = v
    for k in ("swap", "cw", "card"):
        t[k] = bool(body.get(k, HOME[k]))
    v = body.get("spacing")
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 3 <= v <= 100):
        raise ApiError(400, "The space between cleaning lines must be between 3 and 100 mm.")
    t["spacing"] = v

    if t["mech"] == "polar":
        t["shape"] = "round"
    else:
        t["format"] = "xy"
    if t["shape"] == "round":
        t["h"] = t["w"]
    t["corner"] = min(t["corner"], t["w"] / 2, t["h"] / 2) if t["shape"] == "rect" else 0.0
    if t["format"] != "xy":                             # angle and radius are measured from the centre
        t.update(x0=-t["w"] / 2, y0=-t["w"] / 2, home="bl", swap=False)
        if t["format"] == "polar" and t["ang_axis"] == t["rad_axis"]:
            raise ApiError(400, "The turning axis and the arm axis need different letters.")
    if t["format"] == "thr":
        t["control"] = "none"
    if t["ball"] > min(t["w"], t["h"]) / 4:
        raise ApiError(400, "The ball is too large for a table of this size.")
    t["card"] = t["card"] and matches_tools(t)
    if t["card"]:
        t["feed"], t["spacing"] = sandlib.FEED, None    # both are in the files on the card

    t["host"] = str(body.get("host") or "").strip()
    if t["host"] and not HOST.match(t["host"]):
        raise ApiError(400, "The address must be an IP address or a name, without http:// and without a port.")
    for k in ("http", "telnet"):
        v = body.get(k, HOME[k])
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 65535:
            raise ApiError(400, "A port is a number from 1 to 65535.")
        t[k] = v
    return t


def matches_tools(t):
    """Whether the files in fluidnc/patterns were made for a table like this."""
    return all(t[k] == HOME[k] for k in ("shape", "w", "h", "corner", "x0", "y0", "home", "swap", "format"))


def address(t):
    """(host, http port, telnet port), or None when there is nothing to talk to."""
    if t["control"] == "none":
        return None
    if t["host"]:
        return t["host"], t["http"], t["telnet"]
    if t["id"] == HOME["id"] and TABLE_HOST:
        return TABLE_HOST, TABLE_HTTP_PORT, TABLE_TELNET_PORT
    return None


def key(t):
    """Changes when a job built before would no longer fit the table."""
    want = GEOMETRY + (POLAR if t["format"] == "polar" else ("zero", "cw") if t["format"] == "thr" else ())
    return hashlib.sha256(json.dumps([t[k] if not isinstance(t[k], (int, float)) or isinstance(t[k], bool) else float(t[k]) for k in want]).encode()).hexdigest()[:16]


def public(t):
    """The table with what the page needs worked out."""
    x0, y0, x1, y1 = view_box(t)
    at = address(t)
    return {**t, "area": {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "shape": t["shape"], "corner": t["corner"]},
            "set": bool(at), "address": at[0] if at else "", "inherited": bool(at) and not t["host"], "pitch": pitch(t),
            "toolmade": matches_tools(t), "quick": "One spiral pass" if t["mech"] == "polar" else "One Hilbert pass"}


# ------------------------------------------------------------------ sand
def track(ball, sand):
    """Width of the groove a ball leaves: where it meets the surface of the sand."""
    r = ball / 2
    return 2 * math.sqrt(r * r - (r - min(sand, r)) ** 2)


def unit(t):
    """Size of a line here compared with the table the spacings were found on. Shallow sand
    narrows the line; deep sand does not widen it beyond what the ball's size says."""
    return min(t["ball"] / HOME["ball"], track(t["ball"], t["sand"]) / track(HOME["ball"], HOME["sand"]))


def pitch(t):
    """Space between levelling lines: 18 mm for the 15.85 mm ball, in proportion for others."""
    return t["spacing"] or round(18 * unit(t), 1)


# ------------------------------------------------------------------ geometry
def box(t):
    """The drawing area in the machine's coordinates."""
    w, h = (t["h"], t["w"]) if t["swap"] else (t["w"], t["h"])
    return t["x0"], t["y0"], t["x0"] + w, t["y0"] + h


def view_box(t):
    """The same area upright. Its numbers stay those of the machine axis that runs that way."""
    x0, y0, x1, y1 = box(t)
    return (y0, x0, y1, x1) if t["swap"] else (x0, y0, x1, y1)


def _flips(t):
    """Whether X and Y run against the viewer's directions."""
    left, bottom = t["home"][1] == "l", t["home"][0] == "b"
    return (not bottom, not left) if t["swap"] else (not left, not bottom)


def to_machine(t, pts):
    x0, y0, x1, y1 = box(t)
    fx, fy = _flips(t)
    if t["swap"]:
        pts = [(y, x) for x, y in pts]
    return [(x0 + x1 - x if fx else x, y0 + y1 - y if fy else y) for x, y in pts]


def to_view(t, pts):
    x0, y0, x1, y1 = box(t)
    fx, fy = _flips(t)
    out = [(x0 + x1 - x if fx else x, y0 + y1 - y if fy else y) for x, y in pts]
    return [(y, x) for x, y in out] if t["swap"] else out


def outside(t, p):
    """How far, in mm, an upright point is outside the drawing area; 0 or less inside."""
    x0, y0, x1, y1 = view_box(t)
    x, y = p
    if t["shape"] != "rect":
        a, b = (x1 - x0) / 2, (y1 - y0) / 2
        return (math.hypot((x - x0 - a) / a, (y - y0 - b) / b) - 1) * min(a, b)
    r = t["corner"]
    dx, dy = max(x0 + r - x, x - x1 + r), max(y0 + r - y, y - y1 + r)
    if r and dx > 0 and dy > 0:
        return math.hypot(dx, dy) - r
    return max(dx, dy) - r


def ring(t):
    """The rim as an upright polygon, counter-clockwise. geom.js makes the same one."""
    x0, y0, x1, y1 = view_box(t)
    if t["shape"] != "rect":
        a, b = (x1 - x0) / 2, (y1 - y0) / 2
        return [(x0 + a + a * math.cos(TAU * i / FACETS), y0 + b + b * math.sin(TAU * i / FACETS)) for i in range(FACETS)]
    r = t["corner"]
    if not r:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    out = []
    for cx, cy, start in ((x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90)):
        for i in range(CORNER_FACETS + 1):
            a = math.radians(start + 90 * i / CORNER_FACETS)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out
