"""Server tests: the real server over HTTP, against a fake table and a fake GitHub.

    python -m unittest discover editor/tests
"""
import base64
import json
import math
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "server")]
import fakes  # noqa: E402

TABLE, GITHUB, DATA = fakes.FakeTable(), fakes.FakeGitHub(), tempfile.TemporaryDirectory()
os.environ.update(DATA_DIR=DATA.name, TABLE_HOST="127.0.0.1", TABLE_HTTP_PORT=str(TABLE.http_port), TABLE_PAUSE="0.02",
                  TABLE_TELNET_PORT=str(TABLE.telnet_port), GITHUB_API=GITHUB.url, EDITOR_PASSWORD="")
import app  # noqa: E402
import auth  # noqa: E402
import config  # noqa: E402
import github  # noqa: E402
import jobs  # noqa: E402
import table  # noqa: E402
import tables  # noqa: E402

SERVER = app.Server(("127.0.0.1", 0), app.Handler)
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d" % SERVER.server_address[1]
SQUARE = [[10, 40], [850, 40], [850, 1490], [10, 1490], [10, 40]]


def call(method, path, body=None, headers=None, raw=False):
    req = urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-Sand-Editor": "1", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            return r.status, data if raw else json.loads(data)
    except urllib.error.HTTPError as e:
        data = e.read()
        return e.code, data if raw else json.loads(data)


def ok(method, path, body=None):
    code, data = call(method, path, body)
    assert code == 200, (code, data)
    return data


def act(kind, name, table="main"):
    """Start a table action and wait for its end."""
    code, data = call("POST", "/api/table/" + kind, {"name": name, "table": table})
    if code != 200:
        return False, data["error"]
    for _ in range(600):
        t = ok("GET", "/api/table/task?table=" + table)
        if not t["running"]:
            return t["ok"], "\n".join(t["log"])
        time.sleep(0.05)
    raise AssertionError("did not finish")


class Basics(unittest.TestCase):
    def test_pages_and_paths(self):
        self.assertIn(b"Sand table editor", call("GET", "/", raw=True)[1])
        for path in ("/../server/app.py", "/%2e%2e/server/app.py", "/..%5cserver%5capp.py", "/js/../../package.json", "/C:/Windows/win.ini"):
            self.assertEqual(call("GET", path, raw=True)[0], 404, path)

    def test_changes_need_the_editor_header(self):
        self.assertEqual(call("POST", "/api/table/stop", headers={"X-Sand-Editor": ""})[0], 403)
        self.assertNotIn("reset", TABLE.events)

    def sign(self, method="POST", body=None, **headers):
        """(status, answer, Set-Cookie or None) of a request to /api/session."""
        req = urllib.request.Request(URL + "/api/session", method=method, data=None if body is None else json.dumps(body).encode(), headers={"X-Sand-Editor": "1", **headers})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read()), r.headers.get("Set-Cookie")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), e.headers.get("Set-Cookie")

    def test_sign_in(self):
        self.assertEqual(ok("GET", "/api/session"), {"needed": False, "ok": True})
        config.PASSWORD = "påss"
        auth.FAILS.clear()
        try:
            code, d = call("GET", "/api/config")
            self.assertEqual((code, d["signin"]), (401, True))
            for path in ("/api/projects", "/api/table/status", "/api/jobs/X.gcode", "/api/nothing"):
                self.assertEqual(call("GET", path)[0], 401, path)
            for path in ("/", "/js/boot.js", "/app.css"):                    # the page is what shows the sign-in screen
                self.assertEqual(call("GET", path, raw=True)[0], 200, path)
            for path, kind, start in (("/icon.svg?2", "image/svg+xml", b"<svg"), ("/icon.png", "image/png", b"\x89PNG")):    # Unraid fetches its icon without signing in
                with urllib.request.urlopen(URL + path, timeout=10) as r:
                    self.assertEqual((r.headers["Content-Type"], r.read(4)), (kind, start), path)
            self.assertEqual(call("GET", "/api/health")[0], 200)
            self.assertEqual(ok("GET", "/api/session"), {"needed": True, "ok": False})
            self.assertEqual(self.sign(body={"password": "nope"})[0], 403)
            self.assertEqual(self.sign(body={"password": "påss"}, **{"X-Sand-Editor": ""})[0], 403)

            code, _, cookie = self.sign(body={"password": "påss"})
            self.assertEqual(code, 200)
            for part in ("HttpOnly", "SameSite=Lax", "Path=/"):
                self.assertIn(part, cookie)
            self.assertNotIn("Max-Age", cookie)                              # gone when the browser closes
            self.assertNotIn("Secure", cookie)
            self.assertIn("Max-Age=2592000", self.sign(body={"password": "påss", "keep": True})[2])
            self.assertIn("Secure", self.sign(body={"password": "påss"}, **{"X-Forwarded-Proto": "https"})[2])
            mine = cookie.split(";")[0]
            self.assertEqual(call("GET", "/api/config", headers={"Cookie": "other=1; " + mine})[0], 200)
            value = mine.split("=")[1]
            end, salt, sig = value.split(".")
            for bad in ("", "x", "a.b.c", "%s.%s.%s" % (int(end) + 9, salt, sig), "%s.%s.%s" % (end, salt, "0" * 64), value[:-1], "ø.ø.ø"):
                self.assertEqual(call("GET", "/api/config", headers={"Cookie": ("sand_session=" + bad).encode().decode("latin-1")})[0], 401, bad)
            old = "%d.%s" % (time.time() - 5, salt)
            self.assertEqual(call("GET", "/api/config", headers={"Cookie": "sand_session=%s.%s" % (old, auth._sign(old))})[0], 401)
            self.assertIn("Max-Age=0", self.sign("DELETE")[2])
            config.PASSWORD = "new"                                          # a new password signs everyone out
            self.assertEqual(call("GET", "/api/config", headers={"Cookie": mine})[0], 401)
        finally:
            config.PASSWORD = ""
            auth.FAILS.clear()

    def test_guessing_is_slowed_down(self):
        config.PASSWORD = "right"
        auth.FAILS.clear()
        try:
            for _ in range(auth.TRIES):
                self.assertEqual(self.sign(body={"password": "wrong"})[0], 403)
            code, d, _ = self.sign(body={"password": "right"})
            self.assertEqual(code, 429)
            self.assertIn("seconds", d["error"])
            auth.FAILS.update({a: (n, at - auth.WAIT) for a, (n, at) in auth.FAILS.items()})
            self.assertEqual(self.sign(body={"password": "right"})[0], 200)
            self.assertEqual(auth.FAILS, {})
        finally:
            config.PASSWORD = ""
            auth.FAILS.clear()

    def test_designs(self):
        doc = {"objects": [{"id": "a", "type": "rect", "params": {}}]}
        a = ok("POST", "/api/projects", {"name": "Tæst / one", "doc": doc})
        b = ok("POST", "/api/projects", {"name": "Tæst / one", "doc": doc})
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(ok("PUT", "/api/projects/" + a["id"], {"name": "Two", "doc": doc, "rev": 1})["rev"], 2)
        self.assertEqual(call("PUT", "/api/projects/" + a["id"], {"name": "Old", "doc": doc, "rev": 1})[0], 409)
        self.assertEqual(ok("GET", "/api/projects/" + a["id"])["name"], "Two")
        ok("DELETE", "/api/projects/" + a["id"])
        self.assertEqual(call("GET", "/api/projects/" + a["id"])[0], 404)
        self.assertEqual(len(list(config.TRASH.glob(a["id"] + ".*"))), 1)
        self.assertEqual(call("GET", "/api/projects/..%2F..%2Fsecrets")[0], 404)
        self.assertEqual(call("POST", "/api/projects", {"name": "x", "doc": []})[0], 400)


class Jobs(unittest.TestCase):
    def test_same_file_as_the_command_line_builder(self):
        """A job from here equals one from make_job.py apart from its comments."""
        import make_advent
        info = ok("POST", "/api/jobs", {"name": "Match", "points": SQUARE, "date": "2027-01-01", "overwrite": True})
        mine = [ln for ln in jobs.job_path("Match").read_text().splitlines() if not ln.startswith(";")]
        import make_backgrounds as bg
        import make_level
        parts = jobs.prep_parts("rotation", make_level.step_for(__import__("datetime").date(2027, 1, 1))) + [(jobs.turn([tuple(p) for p in SQUARE]), None)]
        _, segs = bg.assemble(parts, make_advent.trim_lead_in)
        theirs = ["$SD/Run=/Setup.gcode"] + [ln for k, w in segs for ln in (["$SD/Run=/%s.gcode" % w] if k == "call" else ["G1 X%.3f Y%.3f" % p for p in jobs.sandlib.clean(w)])]
        self.assertEqual(mine, theirs)
        self.assertEqual(mine.count("$SD/Run=/Clean_Hilbert.gcode"), 2)
        self.assertGreater(info["minutes"], 160)

    def test_no_line_is_too_long_for_the_controller(self):
        """FluidNC takes 127 characters, comments included, and goes into alarm at a longer line."""
        for step in range(8):
            ok("POST", "/api/jobs", {"name": "Long", "title": "A long title " * 6, "points": SQUARE, "step": step, "overwrite": True})
            lines = jobs.job_path("Long").read_bytes().split(b"\n")
            self.assertLessEqual(max(map(len, lines)), 127, step)
            self.assertIn(b"; Rotation step %d" % step, b"\n".join(lines))
        for path in config.PATTERNS.glob("*.gcode"):
            self.assertEqual(jobs.sandlib.long_lines(path.read_bytes()), [], path.name)

    def test_refusals(self):
        for name in ("Setup", "level_x", "Clean_Me", "Advent_1225", "a", "9lives", "../x", "x" * 29, "home"):
            self.assertEqual(call("POST", "/api/jobs", {"name": name, "points": SQUARE})[0], 400, name)
        for pts in (None, [], [[1, 2]], [[10, 40], [900, 40]], [[10, 40], ["a", 1]], [[10, 40], [float("nan"), 50]]):
            self.assertEqual(call("POST", "/api/jobs", {"name": "Bad", "points": pts})[0], 400, str(pts))
        self.assertFalse((config.JOBS / "Bad.gcode").exists())
        ok("POST", "/api/jobs", {"name": "Once", "points": SQUARE, "prep": "none"})
        self.assertEqual(call("POST", "/api/jobs", {"name": "Once", "points": SQUARE})[0], 409)

    def test_turned_for_the_viewer(self):
        ok("POST", "/api/jobs", {"name": "Corner", "points": [[10, 1490], [100, 1490]], "prep": "none", "overwrite": True})
        text = jobs.job_path("Corner").read_text()
        self.assertIn("G1 X850.000 Y40.000\nG1 X760.000 Y40.000", text)     # top left for the viewer is X max, Y min
        self.assertNotIn("\r", jobs.job_path("Corner").read_bytes().decode())

    def test_library_and_prep(self):
        names = [p["name"] for p in ok("GET", "/api/library")]
        self.assertIn("ChristmasTree", names)
        self.assertNotIn("Clean_Hilbert", names)
        self.assertGreater(len(ok("GET", "/api/library/Guilloche")["points"]), 1000)
        self.assertEqual(call("GET", "/api/library/Setup")[0], 404)
        self.assertEqual(ok("GET", "/api/prep?prep=rotation&date=2026-12-18")["step"], 0)
        self.assertEqual(call("GET", "/api/prep?date=tomorrow")[0], 400)


class Tables(unittest.TestCase):
    ROUND = {"name": "Kitchen round", "shape": "round", "mech": "polar", "format": "polar", "w": 500, "ball": 10}
    RING = [[250 * math.cos(a / 20), 250 * math.sin(a / 20)] for a in range(126)]

    def tearDown(self):
        tables.FILE.unlink(missing_ok=True)

    def test_list(self):
        first, = ok("GET", "/api/tables")
        self.assertEqual((first["id"], first["address"], first["inherited"], first["card"], first["pitch"]), ("main", "127.0.0.1", True, True, 18))
        self.assertEqual(call("DELETE", "/api/tables/main")[0], 409)         # never without a table
        a = ok("POST", "/api/tables", self.ROUND)
        b = ok("POST", "/api/tables", self.ROUND)
        self.assertEqual((a["id"], b["id"]), ("kitchen-round", "kitchen-round-2"))
        self.assertEqual((a["set"], a["area"]["x0"], a["quick"]), (False, -250, "One spiral pass"))
        self.assertEqual(ok("PUT", "/api/tables/" + a["id"], {"ball": 12.5})["ball"], 12.5)
        self.assertEqual([t["id"] for t in ok("GET", "/api/config")["tables"]], ["main", a["id"], b["id"]])
        self.assertEqual(call("PUT", "/api/tables/" + a["id"], {"w": 1})[0], 400)
        self.assertEqual(call("PUT", "/api/tables/nope", {})[0], 404)
        self.assertEqual(call("GET", "/api/prep?table=nope")[0], 404)
        ok("DELETE", "/api/tables/" + b["id"])
        self.assertEqual(len(ok("GET", "/api/tables")), 2)
        self.assertEqual(call("GET", "/api/table/status?table=" + a["id"])[0], 503)

    def test_job_for_another_table(self):
        t = ok("POST", "/api/tables", {**self.ROUND, "host": "127.0.0.1", "http": TABLE.http_port, "telnet": TABLE.telnet_port})
        prep = ok("GET", "/api/prep?table=%s&date=2027-01-01" % t["id"])
        self.assertEqual((len(prep["passes"]), prep["steps"], prep["stripes"]), (2, 4, None))
        self.assertEqual(call("POST", "/api/jobs", {"name": "Ring", "table": t["id"], "points": SQUARE})[0], 400)
        info = ok("POST", "/api/jobs", {"name": "Ring", "table": t["id"], "points": self.RING, "overwrite": True})
        self.assertEqual((info["calls"], info["table"], info["fits"]), ([], t["id"], True))
        text = jobs.job_path("Ring").read_text()
        self.assertNotIn("$SD", text)
        self.assertNotIn("Setup", text)
        # the first table must not take it, its own table does
        code, d = call("POST", "/api/table/send", {"name": "Ring"})
        self.assertEqual((code, "another table" in d["error"]), (409, True))
        TABLE.files, TABLE.dirs, TABLE.state, TABLE.running = {}, set(), "Idle", None
        TABLE.events.clear()
        good, log = act("send", "Ring", t["id"])
        self.assertTrue(good, log)
        self.assertEqual([e for e in TABLE.events if e.startswith("upload")], ["upload editor/Ring.gcode"])   # every table's jobs have the folder
        good, log = act("run", "Ring", t["id"])
        self.assertTrue(good, log)
        TABLE.running = None
        self.assertTrue(next(j for j in ok("GET", "/api/jobs") if j["name"] == "Ring")["dryrun"])
        # another controller has not seen it; another size needs a new job
        ok("PUT", "/api/tables/" + t["id"], {"host": "localhost"})
        self.assertFalse(next(j for j in ok("GET", "/api/jobs") if j["name"] == "Ring")["uploaded"])
        self.assertFalse(act("run", "Ring", t["id"])[0])
        ok("PUT", "/api/tables/" + t["id"], {"w": 480})
        self.assertFalse(next(j for j in ok("GET", "/api/jobs") if j["name"] == "Ring")["fits"])
        self.assertIn("Build it again", act("send", "Ring", t["id"])[1])
        self.assertTrue(act("delete", "Ring", t["id"])[0])                   # removing it stays possible
        ok("DELETE", "/api/tables/" + t["id"])
        self.assertNotIn("Ring", [j["name"] for j in ok("GET", "/api/jobs")])
        self.assertTrue(list(config.TRASH.glob("Ring.*.gcode")) and list(config.TRASH.glob("table-kitchen-round.*")))

    def test_theta_rho_job(self):
        t = ok("POST", "/api/tables", {**self.ROUND, "format": "thr"})
        ok("POST", "/api/jobs", {"name": "Thr", "table": t["id"], "points": self.RING, "prep": "none", "overwrite": True})
        text = call("GET", "/api/jobs/Thr.thr", raw=True)[1].decode()
        self.assertRegex(text, r"\n1\.57080 1\.00000\n")
        self.assertEqual(call("GET", "/api/jobs/Thr.gcode")[0], 404)
        self.assertEqual(call("POST", "/api/jobs", {"name": "Thr", "points": SQUARE})[0], 409)
        ok("POST", "/api/jobs", {"name": "Thr", "points": SQUARE, "prep": "none", "overwrite": True})
        self.assertEqual([p.suffix for p in config.JOBS.glob("Thr.*") if p.suffix != ".json"], [".gcode"])
        self.assertEqual(call("POST", "/api/table/send", {"name": "Thr", "table": t["id"]})[0], 503)

    def test_jobs_from_before_there_was_a_choice(self):
        ok("POST", "/api/jobs", {"name": "Early", "points": SQUARE, "prep": "none", "overwrite": True})
        m = jobs.meta("Early")
        for k in ("table", "key", "ext"):
            del m[k]
        config.write_atomic(jobs.meta_path("Early"), json.dumps(m))
        self.assertTrue(next(j for j in ok("GET", "/api/jobs") if j["name"] == "Early")["fits"])
        ok("PUT", "/api/tables/main", {"w": 800})
        self.assertFalse(next(j for j in ok("GET", "/api/jobs") if j["name"] == "Early")["fits"])

    def test_first_table_with_its_own_passes(self):
        ok("PUT", "/api/tables/main", {"card": False, "feed": 1200})
        info = ok("POST", "/api/jobs", {"name": "Own", "points": SQUARE, "date": "2027-01-01", "overwrite": True})
        text = jobs.job_path("Own").read_text()
        self.assertNotIn("$SD", text)
        self.assertIn("G1 F1200\n", text)
        self.assertEqual(info["calls"], [])


class Table(unittest.TestCase):
    def setUp(self):
        TABLE.files = {n + ".gcode": jobs.shared_file(n).read_bytes() for n in ("Setup", "Clean_Hilbert", "Level_SP_D")}
        TABLE.dirs = set()                                                   # a card the editor has not used yet
        TABLE.state, TABLE.running, TABLE.corrupt, TABLE.refuse_start, TABLE.run_seconds = "Idle", None, False, False, 30
        ok("POST", "/api/jobs", {"name": "Show", "points": SQUARE, "date": "2026-12-24", "overwrite": True})
        TABLE.events.clear()
        table.link(tables.get()).state["at"] = 0

    def test_whole_way(self):
        self.assertFalse(act("run", "Show")[0])                              # not uploaded yet
        self.assertFalse(act("dryrun", "Show")[0])
        self.assertEqual([e for e in TABLE.events if e.startswith(("start", "dry"))], [])
        good, log = act("send", "Show")
        self.assertTrue(good, log)
        order = [e for e in TABLE.events if e.startswith(("mkdir", "upload", "read", "dry", "check"))]
        self.assertEqual(order, ["mkdir editor", "upload Level_UD_B.gcode", "read Level_UD_B.gcode", "upload editor/Show.gcode", "read editor/Show.gcode",
                                 "check on", "dry editor/Show.gcode", "check off"])
        self.assertEqual(TABLE.state, "Idle")
        good, log = act("run", "Show")
        self.assertTrue(good, log)
        self.assertEqual([e for e in TABLE.events if e.startswith("start")], ["start editor/Show.gcode"])
        self.assertEqual(ok("GET", "/api/table/status")["status"]["state"], "Run")
        self.assertEqual(ok("GET", "/api/table/status")["status"]["file"], "Show.gcode")

    def test_nothing_touches_the_card_while_drawing(self):
        TABLE.running, TABLE.until = "Other.gcode", time.time() + 30
        for kind in ("upload", "send", "delete"):
            good, log = act(kind, "Show")
            self.assertFalse(good)
            self.assertIn("drawing", log)
        self.assertEqual(call("GET", "/api/table/card")[0], 409)
        self.assertTrue(all("State" in e for e in TABLE.events), TABLE.events)

    def test_alarm_and_safe_mode(self):
        for state in ("Alarm", "ConfigAlarm"):
            TABLE.state = state
            self.assertFalse(act("send", "Show")[0])
        self.assertEqual(TABLE.events, [])

    def test_bad_copy_is_noticed(self):
        TABLE.corrupt = True
        good, log = act("send", "Show")
        self.assertFalse(good)
        self.assertIn("did not read back the same", log)
        self.assertFalse([e for e in TABLE.events if e.startswith("dry")])
        self.assertFalse(act("run", "Show")[0])

    def test_changed_job_needs_a_new_upload(self):
        self.assertTrue(act("send", "Show")[0])
        ok("POST", "/api/jobs", {"name": "Show", "points": SQUARE[:3], "date": "2026-12-24", "overwrite": True})
        self.assertFalse(act("run", "Show")[0])
        self.assertFalse([e for e in TABLE.events if e.startswith("start")])

    def test_other_versions_of_shared_files_are_kept(self):
        TABLE.files["Clean_Hilbert.gcode"] = b"; newer\nG1 X10 Y40\n"
        good, log = act("send", "Show")
        self.assertTrue(good, log)
        self.assertIn("Clean_Hilbert on the card is not the same version", log)
        self.assertEqual(TABLE.files["Clean_Hilbert.gcode"], b"; newer\nG1 X10 Y40\n")

    def test_dry_run_failure_leaves_check_mode(self):
        self.assertTrue(act("upload", "Show")[0])
        del TABLE.files["Setup.gcode"]
        good, log = act("dryrun", "Show")
        self.assertFalse(good)
        self.assertIn("missing from the card", log)
        self.assertEqual(TABLE.state, "Idle")

    def test_dry_run_that_ends_in_alarm(self):
        """The controller's own words arrive at once, not a time-out ten minutes later."""
        TABLE.files["Clean_Hilbert.gcode"] = b"; fine\n; " + b"x" * 200 + b"\nG1 X10 Y40\n"
        t0 = time.time()
        good, log = act("send", "Show")
        self.assertFalse(good)
        self.assertLess(time.time() - t0, 15)
        self.assertIn("line 2 of Clean_Hilbert.gcode: Line too long (error 14)", log)
        self.assertIn("alarm", log)
        self.assertEqual(TABLE.state, "Alarm")                               # clearing it is for the person at the table
        self.assertNotIn("unlock", TABLE.events)
        self.assertFalse(act("run", "Show")[0])
        self.assertFalse([e for e in TABLE.events if e.startswith("start")])

    def test_job_with_a_line_that_is_too_long_is_not_sent(self):
        """Jobs built before 27 Dec 2026 can have one."""
        path = jobs.job_path("Show")
        data = path.read_bytes().replace(b"; Picture", b"; " + b"x" * 130 + b"\n; Picture", 1)
        path.write_bytes(data)
        jobs.set_meta("Show", sha=jobs.digest(data))
        good, log = act("send", "Show")
        self.assertFalse(good)
        self.assertIn("Build it again", log)
        self.assertEqual(TABLE.events, [])
        jobs.set_meta("Show", uploaded={"sha": jobs.digest(data), "at": 0, "host": "127.0.0.1"})
        good, log = act("dryrun", "Show")
        self.assertFalse(good)
        self.assertIn("Build it again", log)
        self.assertEqual(TABLE.events, [])

    def test_start_that_does_nothing(self):
        self.assertTrue(act("send", "Show")[0])
        TABLE.refuse_start = True
        good, log = act("run", "Show")
        self.assertFalse(good)
        self.assertIn("did not start", log)

    def test_shared_files_cannot_be_deleted(self):
        self.assertEqual(call("POST", "/api/table/delete", {"name": "Setup"})[0], 400)
        self.assertTrue(act("upload", "Show")[0])
        TABLE.events.clear()
        good, log = act("delete", "Show")
        self.assertTrue(good, log)
        self.assertIn("deleted from /editor/", log)
        self.assertEqual(sorted(TABLE.files), ["Clean_Hilbert.gcode", "Level_SP_D.gcode", "Level_UD_B.gcode", "Setup.gcode"])
        self.assertEqual([e for e in TABLE.events if e.startswith("delete")], ["delete editor/Show.gcode"])
        self.assertNotIn("list /", TABLE.events)                             # the root is not even read for it

    # ---- the editor's folder on the card
    def test_first_job_makes_the_folder(self):
        """Jobs go to /editor/. The shared files stay in the root, where every job calls them."""
        good, log = act("send", "Show")
        self.assertTrue(good, log)
        self.assertIn("Made the folder /editor/", log)
        self.assertEqual((TABLE.dirs, TABLE.events.count("mkdir editor")), ({"editor"}, 1))
        self.assertEqual(sorted(TABLE.files), ["Clean_Hilbert.gcode", "Level_SP_D.gcode", "Level_UD_B.gcode", "Setup.gcode", "editor/Show.gcode"])
        self.assertEqual(TABLE.files["editor/Show.gcode"], jobs.job_path("Show").read_bytes())
        self.assertIn(b"$SD/Run=/Clean_Hilbert.gcode\n", TABLE.files["editor/Show.gcode"])
        self.assertEqual(jobs.meta("Show")["uploaded"]["dir"], "/editor/")
        ok("POST", "/api/jobs", {"name": "Show", "points": SQUARE[:3], "date": "2026-12-24", "overwrite": True})
        TABLE.events.clear()
        good, log = act("upload", "Show")                                    # the second time the folder is there
        self.assertTrue(good, log)
        self.assertNotIn("Made the folder", log)
        self.assertFalse([e for e in TABLE.events if e.startswith("mkdir")])

    def test_folder_that_cannot_be_made(self):
        TABLE.files["editor"] = b"a file where the folder should be"
        good, log = act("send", "Show")
        self.assertFalse(good)
        self.assertIn("could not be made on the card", log)
        self.assertFalse([e for e in TABLE.events if e.startswith("upload")])
        self.assertFalse(jobs.meta("Show")["uploaded"])

    def test_full_folder_takes_no_new_job(self):
        """A folder of 100 to 130 files has crashed the controller, so the editor's stops at 60."""
        TABLE.dirs.add("editor")
        TABLE.files.update({"editor/Old%02d.gcode" % i: b"G1 X10 Y40\n" for i in range(table.FOLDER_MAX)})
        good, log = act("send", "Show")
        self.assertFalse(good)
        self.assertIn("holds 60 files", log)
        self.assertFalse([e for e in TABLE.events if e.startswith("upload")])     # not even the shared file the job lacks
        self.assertTrue(act("delete", "Old00")[0])                           # a file whose job is gone can be cleared here
        self.assertNotIn("editor/Old00.gcode", TABLE.files)
        good, log = act("upload", "Show")
        self.assertTrue(good, log)
        ok("POST", "/api/jobs", {"name": "Show", "points": SQUARE[:3], "date": "2026-12-24", "overwrite": True})
        good, log = act("upload", "Show")                                    # 60 again, but this one replaces itself
        self.assertTrue(good, log)
        self.assertEqual(len([n for n in TABLE.files if n.startswith("editor/")]), table.FOLDER_MAX)

    def before_the_folder(self):
        """Show on the card as an editor without a folder left it: in the root, uploaded and dry-run, no folder noted."""
        data = jobs.job_path("Show").read_bytes()
        TABLE.files.update({c + ".gcode": jobs.shared_file(c).read_bytes() for c in jobs.meta("Show")["calls"]}, **{"Show.gcode": data})
        done = {"sha": jobs.digest(data), "at": 0, "host": "127.0.0.1"}
        jobs.set_meta("Show", uploaded=done, dryrun=done)

    def test_job_still_in_the_root_runs_from_there(self):
        self.before_the_folder()
        good, log = act("dryrun", "Show")
        self.assertTrue(good, log)
        good, log = act("run", "Show")
        self.assertTrue(good, log)
        self.assertEqual([e for e in TABLE.events if e.startswith(("mkdir", "upload", "dry", "start"))], ["dry Show.gcode", "start Show.gcode"])
        self.assertEqual(ok("GET", "/api/table/status")["status"]["file"], "Show.gcode")

    def test_job_moved_into_the_folder_by_hand_runs_from_there(self):
        """tools/table.sh move editor Show.gcode, with nothing said to the editor."""
        self.before_the_folder()
        TABLE.dirs.add("editor")
        TABLE.files["editor/Show.gcode"] = TABLE.files.pop("Show.gcode")
        good, log = act("run", "Show")
        self.assertTrue(good, log)
        self.assertEqual([e for e in TABLE.events if e.startswith("start")], ["start editor/Show.gcode"])
        self.assertNotIn("list /", TABLE.events)

    def test_sending_a_job_again_takes_it_out_of_the_root(self):
        self.before_the_folder()
        ok("POST", "/api/jobs", {"name": "Show", "points": SQUARE[:3], "date": "2026-12-24", "overwrite": True})
        self.assertFalse(act("run", "Show")[0])                              # the copy in the root is the old drawing
        good, log = act("send", "Show")
        self.assertTrue(good, log)
        self.assertIn("older copy in the root of the card was removed", log)
        self.assertEqual([n for n in TABLE.files if n.endswith("Show.gcode")], ["editor/Show.gcode"])
        self.assertIn("Setup.gcode", TABLE.files)
        self.assertTrue(act("run", "Show")[0])
        self.assertEqual([e for e in TABLE.events if e.startswith("start")], ["start editor/Show.gcode"])

    def test_deleting_a_job_from_before_takes_it_out_of_the_root(self):
        self.before_the_folder()
        good, log = act("delete", "Show")
        self.assertTrue(good, log)
        self.assertIn("deleted from the root of the card", log)
        self.assertNotIn("Show.gcode", TABLE.files)
        self.assertIn("Setup.gcode", TABLE.files)
        self.assertIsNone(jobs.meta("Show")["uploaded"])

    def test_job_that_left_the_card_is_not_started(self):
        self.assertTrue(act("send", "Show")[0])
        TABLE.files["Show.gcode"] = TABLE.files.pop("editor/Show.gcode")     # in the root, where this job was never sent
        TABLE.events.clear()
        good, log = act("run", "Show")
        self.assertFalse(good)
        self.assertIn("Send it again", log)
        self.assertFalse([e for e in TABLE.events if e.startswith(("start", "dry"))])
        job = next(j for j in ok("GET", "/api/jobs") if j["name"] == "Show")
        self.assertEqual((job["uploaded"], job["dryrun"]), (None, None))     # so the page offers to send it
        self.assertTrue(act("upload", "Show")[0])
        TABLE.files["editor/Show.gcode"] += b"; not what was sent\n"
        TABLE.events.clear()
        good, log = act("dryrun", "Show")
        self.assertFalse(good)
        self.assertIn("Send it again", log)
        self.assertFalse([e for e in TABLE.events if e.startswith(("dry", "check"))])

    def test_card_view(self):
        d = ok("GET", "/api/table/card")                                     # before the editor has a folder
        self.assertEqual((d["folder"], d["max"], d["made"]), ("/editor/", 60, False))
        self.assertEqual({f["kind"] for f in d["files"]}, {"shared"})
        self.before_the_folder()
        ok("POST", "/api/jobs", {"name": "Small", "points": SQUARE, "prep": "none", "overwrite": True})
        self.assertTrue(act("upload", "Small")[0])
        TABLE.files.update({"editor/Gone.gcode": b"G1 X10 Y40\n", "editor/notes.txt": b"x", "Stray.gcode": b"G1 X10 Y40\n", "home.g": b"$H\n"})
        d = ok("GET", "/api/table/card")
        self.assertTrue(d["made"])
        kinds = {f["dir"] + f["name"]: f["kind"] for f in d["files"]}
        self.assertEqual(kinds, {"/editor/Small.gcode": "job", "/editor/Gone.gcode": "left", "/editor/notes.txt": "other", "/Show.gcode": "old", "/Stray.gcode": "other",
                                 "/home.g": "shared", **{"/%s.gcode" % n: "shared" for n in ("Setup", "Clean_Hilbert", "Level_SP_D", "Level_UD_B")}})
        good, log = act("delete", "Gone")                                    # its job is gone; the file can follow
        self.assertTrue(good, log)
        self.assertNotIn("editor/Gone.gcode", TABLE.files)
        good, log = act("delete", "Stray")                                   # the root is not the editor's to clear
        self.assertIn("was not on the card", log)
        self.assertIn("Stray.gcode", TABLE.files)

    def test_alarm_names_a_file_in_a_folder(self):
        for said in ("in /sd/editor/Show.gcode at", "in /editor/Show.gcode at", "in editor/Show.gcode at"):
            self.assertIn("line 7 of editor/Show.gcode: Line too long", table.alarm_words("Show", "[MSG:ERR: 14 (Line too long) %s line 7]" % said))
        self.assertIn("line 7 of sdcard.gcode", table.alarm_words("x", "[MSG:ERR: 14 (Line too long) in sdcard.gcode at line 7]"))

    def test_stop(self):
        TABLE.running, TABLE.until = "Show.gcode", time.time() + 30
        ok("POST", "/api/table/stop")
        self.assertEqual([e for e in TABLE.events if e in ("hold", "reset")], ["hold", "reset"])


class GitHub(unittest.TestCase):
    def setUp(self):
        github.disconnect()
        fresh = fakes.FakeGitHub()
        github.GITHUB_API = fresh.url
        self.gh = fresh

    def connect(self, **kw):
        return call("POST", "/api/github/connect", {"token": "tok_test", "repo": "tester/sand", **kw})

    def test_connect(self):
        for repo in ("https://github.com/tester/sand", "tester/sand.git", "tester/sand"):
            code, d = self.connect(repo=repo)
            self.assertEqual((code, d["login"], d["branch"], d["folder"]), (200, "tester", "main", "designs"))
        self.assertNotIn("tok_test", json.dumps(ok("GET", "/api/config")) + json.dumps(ok("GET", "/api/github")))
        self.assertEqual(self.connect(token="wrong")[0], 401)
        self.assertEqual(self.connect(repo="tester/other")[0], 404)
        for bad in ({"token": "two words"}, {"repo": "nope"}, {"repo": "a/b/c"}, {"folder": "../x"}, {"branch": "a..b"}):
            self.assertEqual(self.connect(**bad)[0], 400, bad)
        self.gh.can_push = False
        self.assertEqual(self.connect()[0], 403)
        self.assertTrue(ok("GET", "/api/github")["connected"])               # a failed attempt keeps the old one
        ok("POST", "/api/github/disconnect")
        self.assertFalse(github.FILE.exists())
        self.assertEqual(call("GET", "/api/github/designs")[0], 409)

    def design(self):
        png = "data:image/png;base64," + base64.b64encode(b"\x89PNG fake").decode()
        return ok("POST", "/api/projects", {"name": "Gh", "doc": {"objects": [{"id": "a", "type": "rect", "params": {}}]}, "thumb": png})

    def test_push_history_and_open(self):
        self.connect()
        d = self.design()
        ok("POST", "/api/jobs", {"name": "GhJob", "points": SQUARE, "project": d["id"], "overwrite": True})
        r = ok("POST", "/api/github/push/" + d["id"], {"message": "one\n two"})
        self.assertTrue(r["changed"])
        have = set(self.gh.files())
        self.assertLessEqual({"readme.md"} | {"designs/%s/%s" % (d["id"], n) for n in ("design.json", "preview.png", "GhJob.gcode")}, have)
        self.assertFalse(ok("POST", "/api/github/push/" + d["id"], {})["changed"])
        ok("PUT", "/api/projects/" + d["id"], {"name": "Gh2", "doc": {"objects": []}, "rev": 1})
        self.gh.race = True
        self.assertTrue(ok("POST", "/api/github/push/" + d["id"], {})["changed"])
        self.assertIn("other.txt", self.gh.files())                          # the other commit is not lost
        rows = ok("GET", "/api/github/history/" + d["id"])
        self.assertEqual([r["message"] for r in rows], ["Save Gh2", "one two"])
        self.assertEqual(ok("GET", "/api/github/designs/%s?ref=%s" % (d["id"], rows[1]["sha"]))["name"], "Gh")
        self.assertIn({"id": d["id"], "here": True}, ok("GET", "/api/github/designs"))
        self.assertEqual(call("GET", "/api/github/designs/%s?ref=main:x" % d["id"])[0], 400)

    def test_empty_repository_and_new_branch(self):
        github.GITHUB_API = (gh := fakes.FakeGitHub(empty=True)).url
        self.connect()
        d = self.design()
        self.assertTrue(ok("POST", "/api/github/push/" + d["id"], {})["changed"])
        self.assertIn("designs/%s/design.json" % d["id"], gh.files())
        self.connect(branch="sand/designs")
        self.assertTrue(ok("GET", "/api/github")["branch"] == "sand/designs")
        ok("PUT", "/api/projects/" + d["id"], {"name": "Changed", "doc": {"objects": []}, "rev": 1})
        self.assertTrue(ok("POST", "/api/github/push/" + d["id"], {})["changed"])
        self.assertNotEqual(gh.refs["main"], gh.refs["sand/designs"])


if __name__ == "__main__":
    unittest.main()
