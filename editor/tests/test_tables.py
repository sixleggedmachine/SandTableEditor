"""Tables of other shapes and mechanisms: geometry, cleaning passes and file formats, without a server.

    python -m unittest discover editor/tests
"""
import datetime
import json
import math
import os
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "server")]
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="sand-test-"))
import tables  # noqa: E402  (first: it finds the tools)
import formats  # noqa: E402
import make_backgrounds as bg  # noqa: E402
import make_level  # noqa: E402
import passes  # noqa: E402
from config import ApiError  # noqa: E402

ROUND = {"name": "Round", "shape": "round", "w": 600, "x0": 0, "y0": 0, "home": "bl", "ball": 10, "feed": 2000}
POLAR = {**ROUND, "mech": "polar", "format": "polar"}
KINDS = {
    "first": {"name": "Home"},
    "own passes": {"name": "Own", "card": False},
    "landscape": {"name": "Wide", "w": 1200, "h": 500, "x0": 0, "y0": 0, "home": "br", "swap": True, "ball": 20},
    "small": {"name": "Small", "w": 300, "h": 200, "x0": 5, "y0": 5, "home": "tl", "ball": 6, "sand": 1},
    "rounded": {"name": "Soft", "w": 700, "h": 900, "corner": 120, "x0": 0, "y0": 0, "home": "bl"},
    "round": ROUND,
    "oval": {"name": "Oval", "shape": "oval", "w": 900, "h": 500, "x0": -20, "y0": 10, "home": "tr", "swap": True},
    "polar": POLAR,
    "polar xy": {**POLAR, "format": "xy", "x0": -300, "y0": -300},
    "coupled": {**POLAR, "ang_axis": "A", "ang_turn": 100, "rad_axis": "X", "rad_rim": 20, "couple": -6.25, "cw": False, "zero": "left"},
    "thr": {**POLAR, "format": "thr"},
}


def table(name):
    return {**tables.check(KINDS[name]), "id": "t"}


class Trace:
    """A line as dots in a grid, to ask quickly how far away it is."""

    def __init__(self, pts, reach, step):
        self.reach, self.cells = reach, {}
        for a, b in zip(pts, pts[1:]):
            n = max(1, math.ceil(math.dist(a, b) / step))
            for k in range(n + 1):
                p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                self.cells.setdefault((p[0] // reach, p[1] // reach), set()).add(p)

    def away(self, p):
        """Distance to the line, or infinity when it is further than `reach`."""
        cx, cy = p[0] // self.reach, p[1] // self.reach
        return min((math.dist(p, q) for i in (-1, 0, 1) for j in (-1, 0, 1) for q in self.cells.get((cx + i, cy + j), ())), default=math.inf)


def near(a, b, e=1e-6):
    return len(a) == len(b) and all(math.dist(p, q) < e for p, q in zip(a, b))


class Geometry(unittest.TestCase):
    def test_first_table_is_the_one_the_tools_were_made_for(self):
        t = tables.get()
        self.assertEqual((tables.box(t), tables.view_box(t)), ((10, 40, 850, 1490),) * 2)
        import jobs
        pts = [(10, 40), (123.4, 1000), (850, 41)]
        self.assertEqual(tables.to_machine(t, pts), jobs.turn(pts))
        self.assertTrue(t["card"])
        self.assertEqual(tables.pitch(t), make_level.PITCH)
        self.assertEqual(tables.unit(t), 1)

    def test_every_way_a_table_can_stand(self):
        for swap in (False, True):
            for home in ("bl", "br", "tl", "tr"):
                t = {**tables.check({"name": "x", "w": 400, "h": 300, "x0": 7, "y0": 9, "home": home, "swap": swap}), "id": "x"}
                x0, y0, x1, y1 = tables.view_box(t)
                self.assertEqual((x1 - x0, y1 - y0), (400, 300))
                corner = (x0 if home[1] == "l" else x1, y0 if home[0] == "b" else y1)
                self.assertEqual(tables.to_machine(t, [corner]), [(7, 9)], (home, swap))
                pts = [(x0 + 10, y0 + 20), (x1, y1), (x0 + 200, y0)]
                self.assertTrue(near(tables.to_view(t, tables.to_machine(t, pts)), pts))
                along = tables.to_machine(t, [(x0, y0), (x0 + 50, y0)])     # to the viewer's right
                self.assertEqual(along[0][1 if not swap else 0], along[1][1 if not swap else 0])

    def test_outside(self):
        t = table("rounded")
        x0, y0, x1, y1 = tables.view_box(t)
        self.assertGreater(tables.outside(t, (x0, y0)), 40)
        self.assertAlmostEqual(tables.outside(t, (x0, 400)), 0)
        self.assertAlmostEqual(tables.outside(t, (x0 - 3, 400)), 3)
        self.assertAlmostEqual(tables.outside(table("round"), (603, 300)), 3)
        self.assertLess(tables.outside(table("oval"), (440, 0)), 0)
        for name in KINDS:
            t = table(name)
            for p in tables.ring(t):
                self.assertAlmostEqual(tables.outside(t, p), 0, places=6, msg=name)

    def test_settings_that_make_no_sense(self):
        for bad in ({"w": 10}, {"w": "wide"}, {"w": float("nan")}, {"ball": True}, {"shape": "star"}, {"name": " "}, {"host": "http://x"}, {"host": "a b"},
                    {"host": "x:80"}, {"http": 0}, {"spacing": 1}, {"ball": 100, "w": 100}, {"mech": "polar", "format": "polar", "ang_axis": "Y"}):
            with self.assertRaises(ApiError, msg=str(bad)):
                tables.check({"name": "x", **bad})
        t = tables.check({"name": "x", "mech": "polar", "format": "thr", "w": 500, "h": 900, "host": "10.0.0.5"})
        self.assertEqual((t["shape"], t["h"], t["x0"], t["control"]), ("round", 500, -250, "none"))
        self.assertIsNone(tables.address({**t, "id": "x"}))
        self.assertFalse(tables.check({"name": "x", "w": 700})["card"])      # the files on the card are for one size
        self.assertEqual(tables.check({"name": "x", "feed": 900})["feed"], 1750)    # and hold the speed
        self.assertEqual(tables.check({"name": "x", "feed": 900, "card": False})["feed"], 900)

    def test_key_follows_what_a_job_depends_on(self):
        a = table("coupled")
        for k, v in (("ball", 12), ("sand", 5), ("feed", 900), ("name", "New"), ("host", "10.0.0.9"), ("w", 600.0)):
            self.assertEqual(tables.key(a), tables.key({**a, k: v}), k)
        for k, v in (("w", 610), ("couple", 0), ("cw", True), ("ang_turn", 360)):
            self.assertNotEqual(tables.key(a), tables.key({**a, k: v}), k)

    def test_spacing_follows_ball_and_sand(self):
        base = table("own passes")
        self.assertEqual(tables.pitch({**base, "ball": 31.7, "sand": 6}), 36)
        self.assertLess(tables.pitch({**base, "ball": 31.7}), 28)            # a big ball in little sand
        self.assertLess(tables.pitch({**base, "sand": 1}), 14)               # shallow sand: a narrower groove
        self.assertEqual(tables.pitch({**base, "sand": 7}), 18)
        self.assertEqual(tables.pitch({**base, "spacing": 11}), 11)


class Passes(unittest.TestCase):
    def test_same_lines_as_the_tools_on_the_first_table(self):
        t = table("own passes")
        rim = passes.Rim(tables.ring(t))
        for kind in make_level.KINDS:
            for corner in "ABCD":
                self.assertTrue(near(passes.straighten(passes.level(t, rim, kind, corner)), passes.straighten(make_level.points(kind, corner)), 1e-6), kind + corner)
        self.assertTrue(near(passes.hilbert(t, rim), passes.straighten(bg.hilbert())))

    def test_every_pass_on_every_table(self):
        """Inside the table, no jumps across it, and no place left further than a line's distance."""
        for name in KINDS:
            t = table(name)
            rim, gap = passes.Rim(tables.ring(t)), tables.pitch(t)
            x0, y0, x1, y1 = tables.view_box(t)
            spots = [(x0 + (x1 - x0) * (i + 0.5) / 14, y0 + (y1 - y0) * (j + 0.5) / 14) for i in range(14) for j in range(14)]
            spots = [p for p in spots if tables.outside(t, p) < -1]
            todo = {(k, c): passes.level(t, rim, k, c) for k in ("UD", "LR", "DG", "SP") for c in "AC" + "B" * (k == "SP")}
            todo["hilbert"] = passes.hilbert(t, rim)
            for what, pts in todo.items():
                self.assertLess(max(tables.outside(t, p) for p in pts), 1e-6, (name, what))
                line = Trace(pts, gap, gap / 6)
                for p in spots:
                    self.assertLess(line.away(p), 0.75 * gap, (name, what, p))

    def test_travel_between_passes_stays_on_the_rim(self):
        rim = passes.Rim(tables.ring(table("round")))
        way = rim.route((600, 300), (300, 600))
        self.assertEqual(len(way), 91)
        self.assertAlmostEqual(sum(math.dist(a, b) for a, b in zip(way, way[1:])), 300 * math.pi / 2, delta=0.1)
        back = rim.route((300, 600), (600, 300))
        self.assertTrue(near(back[::-1], way))
        for a, b in ((0.0, 5.0), (5.0, 0.0), (355.0, 3.0), (3.0, 355.0), (10.2, 10.7), (10.7, 10.2)):
            p, q = [(300 + 300 * math.cos(math.radians(v)), 300 + 300 * math.sin(math.radians(v))) for v in (a, b)]
            length = sum(math.dist(u, v) for u, v in zip(rim.route(p, q), rim.route(p, q)[1:]))
            self.assertAlmostEqual(length, 300 * math.radians(min(abs(a - b), 360 - abs(a - b))), delta=0.05, msg=(a, b))

    def test_rotation_is_balanced(self):
        for t in (table("round"), table("polar")):
            used = [p for pair in passes.plan(t) for p in pair]
            for kind in {k for k, _ in used}:
                corners = [c for k, c in used if k == kind]
                self.assertEqual(len({corners.count(c) for c in "ABCD"}), 1)
            days = [passes.step_for(t, datetime.date(2027, 1, 1) + datetime.timedelta(days=i)) for i in range(len(passes.plan(t)))]
            self.assertEqual(sorted(days), list(range(len(passes.plan(t)))))


class Formats(unittest.TestCase):
    def picture(self, t):
        x0, y0, x1, y1 = tables.view_box(t)
        cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) * 0.45
        out = [(cx - r, cy), (cx + r, cy), (cx + r * 0.3, cy - 0.4), (cx, cy), (cx, cy - r), (cx - 1, cy + r), (cx + 0.04, cy + 0.01), (cx + r * 0.5, cy + r * 0.5)]
        return out + [(cx + r * i / 400 * math.cos(i / 9), cy + r * i / 400 * math.sin(i / 9)) for i in range(400)]

    def test_what_is_written_reads_back_the_same(self):
        for name in KINDS:
            t = table(name)
            rim = passes.Rim(tables.ring(t))
            for prep in ("none", "hilbert", "rotation"):
                lists = [p for p, _, _ in passes.parts(t, rim, prep, 3)] + [self.picture(t)]
                pts = formats.thin(passes.join(rim, lists))
                text, minutes = formats.write(t, "Job", ["note"], pts)
                self.assertEqual(formats.check(t, text, pts), [], (name, prep))
                self.assertTrue(text.isascii())
                self.assertGreater(minutes, sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) / t["feed"] * 0.98)
                if t["format"] != "xy":                 # the arc a turning table makes stays close to the line
                    line = Trace(pts, 2, 0.5)
                    self.assertLess(max(line.away(g) for g in formats.read(t, text)[::7]), 0.3, (name, prep))

    def test_long_notes_become_several_lines(self):
        for name in KINDS:
            t = {**table(name), "name": "A table with quite a long name for this"}
            pts = formats.thin(self.picture(t))
            words = "Rotation step 5: " + "diagonal lines starting at the corner, " * 9
            text, _ = formats.write(t, "Job", [words], pts)
            self.assertLessEqual(max(map(len, text.split("\n"))), 127, name)
            self.assertEqual(formats.check(t, text, pts), [], name)
            mark = "#" if t["format"] == "thr" else ";"
            said = " ".join(" ".join(ln[1:] for ln in text.split("\n") if ln.startswith(mark)).split())
            self.assertIn(" ".join(words.split()), said)
            if mark == ";":
                self.assertTrue(formats.check(t, "; " + "x" * 126 + "\n" + text, pts), name)

    @staticmethod
    def off(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        u = min(1, max(0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)

    def test_straight_lines_stay_straight_on_a_turning_table(self):
        t = table("polar")
        for a, b in (((-290, 20), (290, 20)), ((-290, 0.2), (290, 0.2)), ((-200, -200), (200, 210))):
            path = formats.polar_path(t, [a, b])
            for (a0, r0), (a1, r1) in zip(path, path[1:]):
                for u in (0.25, 0.5, 0.75):
                    w, r = -(a0 + (a1 - a0) * u) + math.pi / 2, r0 + (r1 - r0) * u
                    self.assertLess(self.off((r * math.cos(w), r * math.sin(w)), a, b), 0.3, (a, b))

    def test_a_file_that_draws_something_else_is_noticed(self):
        for name in ("round", "polar", "thr"):
            t = table(name)
            pts = formats.thin(self.picture(t))
            text, _ = formats.write(t, "Job", [], pts)
            rows = text.splitlines(keepends=True)
            self.assertTrue(formats.check(t, "".join(rows[:60] + rows[90:]), pts), name)
            self.assertTrue(formats.check({**t, "w": t["w"] - 40, "h": t["h"] - 40}, text, pts), name)
        self.assertTrue(formats.check(table("round"), "; nothing\n", [(0, 0)]))

    def test_theta_rho_convention(self):
        """Angle 0 points up and runs clockwise; 1 is the rim. This is how .thr files are usually written."""
        t = table("thr")
        text, _ = formats.write(t, "Job", [], [(0, 300), (300, 0), (0, -300)])
        rows = [[float(v) for v in ln.split()] for ln in text.splitlines() if ln[0] != "#"]
        self.assertEqual(rows[0], [0, 1])
        self.assertIn([1.5708, 1.0], [[round(a, 4), r] for a, r in rows])
        self.assertAlmostEqual(rows[-1][0], math.pi, places=4)

    def test_speed_on_a_turning_table(self):
        """F makes the ball run at the set speed, slower only where the table cannot turn fast enough."""
        t = table("coupled")
        circle = lambda r: [(r * math.cos(a / 30), r * math.sin(a / 30)) for a in range(0, 188)]
        for r, want in ((280, t["feed"]), (20, 20 * 2 * math.pi * t["spin"])):
            _, minutes = formats.write(t, "Job", [], circle(r))
            self.assertAlmostEqual(r * 187 / 30 / minutes, want, delta=want * 0.03)

    def test_turns_do_not_pile_up(self):
        t = table("coupled")
        text, _ = formats.write(t, "Job", [], formats.thin(passes.level(t, passes.Rim(tables.ring(t)), "SP", "A")))
        last = [ln for ln in text.splitlines() if ln.startswith("G1")][-1].split()
        end = text.splitlines()[-1].split()
        self.assertEqual(end[0], "G92")
        turns = (float(last[1][1:]) - float(end[1][1:])) / t["ang_turn"]
        self.assertAlmostEqual(turns, round(turns), places=3)
        self.assertGreater(abs(turns), 10)
        self.assertLessEqual(abs(float(end[1][1:])), t["ang_turn"] / 2 + 1e-6)
        self.assertAlmostEqual(float(last[2][1:]) - float(end[2][1:]), turns * t["couple"], places=2)


class Page(unittest.TestCase):
    def test_what_the_page_gets_is_complete(self):
        """geometry.test.mjs draws the same rims from these numbers."""
        for name in KINDS:
            p = tables.public(table(name))
            json.dumps(p, allow_nan=False)
            self.assertEqual(set(p["area"]), {"x0", "y0", "x1", "y1", "shape", "corner"})


if __name__ == "__main__":
    unittest.main()
