"""Talks to a table's FluidNC controller, following the rules in fluidnc/README.md:

* the SD card is never touched while the table is moving or not Idle;
* one file at a time, a pause after every card operation, every upload read back and compared
  (back-to-back uploads have crashed the controller);
* a job only runs after this exact file was uploaded, verified and passed a dry run;
* shared files (cleaning and levelling passes, Setup) are never overwritten or deleted, only
  added when the card does not have them;
* no websocket is ever opened (a web client that goes away crashes firmware 4.0.3).

This is tools/table.sh, tn.py and dry.py in one place. There is one Link per controller address,
so two tables never share a conversation, and two settings for the same controller always do.
Long operations run one at a time in a background thread; the page reads their progress from `task`.
"""
import http.client
import json
import re
import socket
import threading
import time
import urllib.parse
import uuid

import jobs
import tables
from config import TABLE_PAUSE, ApiError

import sandlib                      # noqa: E402  (tables found it)

LINKS, LINKS_LOCK = {}, threading.Lock()
STATUS_AGE = 8.0                    # seconds a status answer is reused, however many pages ask


class TableError(ApiError):
    def __init__(self, message, status=502):
        super().__init__(status, message)


def link(t):
    """The connection to a table's controller."""
    at = tables.address(t)
    if at is None:
        raise TableError("No controller is set up for %s. Put its address in the table's settings." % t["name"], 503)
    with LINKS_LOCK:
        return LINKS.setdefault(at, Link(*at))


class Telnet:
    def __init__(self, host, port):
        try:
            self.s = socket.create_connection((host, port), timeout=5)
        except OSError as e:
            raise TableError("The table did not answer (%s)." % e) from None
        self.s.settimeout(0.2)

    def read(self, seconds, until=None):
        out, t0 = b"", time.time()
        while time.time() - t0 < seconds:
            try:
                d = self.s.recv(4096)
                if not d:
                    break
                out += d
                if until and re.search(until, out):
                    break
            except socket.timeout:
                pass
            except OSError:
                break
        return out.decode("utf-8", "replace")

    def send(self, data):
        try:
            self.s.sendall(data)
        except OSError as e:
            raise TableError("The connection to the table was lost (%s)." % e) from None

    def report(self):
        self.send(b"?\n")
        m = re.findall(r"<[^>]*>", self.read(2, rb"<[^>]*>"))
        return m[-1] if m else ""

    def close(self):
        self.s.close()


def parse(report):
    """'<Run|MPos:1,2,0|FS:..|SD:12.3,/sd/x.gcode>' as a dictionary."""
    if not report:
        return {"state": "Unknown", "raw": ""}
    fields = report.strip("<>").split("|")
    out = {"state": fields[0].split(":")[0], "raw": report}
    for f in fields[1:]:
        key, _, val = f.partition(":")
        if key in ("MPos", "WPos"):
            try:
                out["x"], out["y"] = [float(v) for v in val.split(",")[:2]]
            except ValueError:
                pass
        elif key == "SD":
            pct, _, name = val.partition(",")
            try:
                out["percent"] = float(pct)
            except ValueError:
                pass
            out["file"] = name.rsplit("/", 1)[-1]
    return out


def alarm_words(name, text):
    """What the controller said when a dry run of a job ended in alarm, for the person at the page."""
    m = re.search(r"(\d+) \(([^)]*)\) in (?:/?sd)?/?([\w.-]+) at line (\d+)", text)
    if m:
        why = "The dry run stopped at line %s of %s: %s (error %s)." % (m[4], m[3], m[2], m[1])
    else:
        said = sorted(set(re.findall(r"error:\d+|ALARM:\d+|\[MSG:(?:ERR|WARN)[^\]]*\]", text)))
        why = "The dry run of %s stopped: %s." % (name, ", ".join(said) or "the controller went into alarm")
    return why + " Nothing moved. The controller is in alarm now and takes no jobs until that is cleared."


class Link:
    def __init__(self, host, http_port, telnet_port):
        self.host, self.http_port, self.telnet_port = host, http_port, telnet_port
        self.wire = threading.Lock()                     # one conversation with the controller at a time
        self.busy = threading.Lock()                     # one long operation at a time
        self.state = {"at": 0.0, "status": None}
        self.task = {"id": None, "kind": None, "name": None, "log": [], "running": False, "ok": None}

    def telnet(self):
        return Telnet(self.host, self.telnet_port)

    def _http(self, method, path, body=None, headers=None, timeout=20):
        conn = http.client.HTTPConnection(self.host, self.http_port, timeout=timeout)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            r = conn.getresponse()
            return r.status, r.read()
        except (OSError, http.client.HTTPException) as e:
            raise TableError("The table did not answer (%s)." % (e or type(e).__name__)) from None
        finally:
            conn.close()

    def status(self, fresh=False):
        """Position and state. Safe at any time; answers are shared so many pages cost one question."""
        if not fresh and self.state["status"] and time.time() - self.state["at"] < STATUS_AGE:
            return self.state["status"]
        if self.task["running"] and self.state["status"]:
            return self.state["status"]                 # the controller is in use; do not interrupt
        with self.wire:
            try:
                t = self.telnet()
            except TableError as e:
                st = {"state": "Offline", "raw": "", "message": e.message}
            else:
                t.read(0.3)
                st = parse(t.report())
                t.close()
        self.state.update(at=time.time(), status=st)
        return st

    def need_idle(self):
        code, body = self._http("GET", "/command?plain=%24State", timeout=8)
        text = body.decode("utf-8", "replace").strip()
        if code == 200 and "Idle" in text:
            return
        if code == 503:
            raise TableError("The table is drawing. The card is left alone until it has finished.", 409)
        if "ConfigAlarm" in text:
            raise TableError("The controller is in safe mode after a crash (%s). Restart it before using the card." % text, 409)
        raise TableError("The table is not idle (%s). Nothing was sent." % (text or "HTTP %d" % code), 409)

    # card
    def files(self):
        self.need_idle()
        code, body = self._http("GET", "/upload?action=list&path=/")
        try:
            d = json.loads(body.decode("utf-8", "replace"))
            out = {f["name"]: int(f.get("size", -1)) for f in d.get("files", []) if int(f.get("size", -1)) >= 0}
        except (ValueError, KeyError, TypeError):
            raise TableError("The card listing could not be read (HTTP %d)." % code) from None
        if d.get("status") not in (None, "Ok", "ok") and not out:
            raise TableError("The controller cannot read its SD card (%s)." % d.get("status"))
        return out, d.get("used"), d.get("total")

    def _upload(self, name, data, log):
        """One paced upload with a read-back. name includes the extension."""
        self.need_idle()
        mark = "----sand" + uuid.uuid4().hex
        parts = [("path", None, b"/"), ("/%sS" % name, None, str(len(data)).encode()), ("myfile[]", "/" + name, data)]
        body = b""
        for field, filename, value in parts:
            body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"%s\r\n" % (
                mark, field, '; filename="%s"\r\nContent-Type: application/octet-stream' % filename if filename else "")).encode()
            body += b"\r\n" + value + b"\r\n"
        body += ("--%s--\r\n" % mark).encode()
        log("Sending %s (%d kB)" % (name, max(1, len(data) // 1024)))
        code, _ = self._http("POST", "/upload", body, {"Content-Type": "multipart/form-data; boundary=" + mark}, timeout=300)
        time.sleep(TABLE_PAUSE)
        back_code, back = self._http("GET", "/SD/" + urllib.parse.quote(name), timeout=300)
        time.sleep(TABLE_PAUSE)
        if back_code != 200 or back != data:
            raise TableError("%s did not read back the same (upload HTTP %d, read %d of %d bytes). Do not run it; upload it again."
                             % (name, code, len(back) if back_code == 200 else 0, len(data)))
        log("%s verified by reading it back" % name)

    def _missing_shared(self, calls, on_card, log):
        """Shared files the job needs that are not on the card. Different ones are reported, not replaced."""
        missing = []
        for c in calls:
            local = jobs.shared_file(c)
            size = on_card.get(c + ".gcode")
            if size is None:
                if local is None:
                    raise TableError("The job calls %s, which is neither on the card nor in this editor." % c)
                missing.append(local)
            elif local is not None and local.stat().st_size != size:
                log("Note: %s on the card is not the same version as the editor's. The card's version is kept." % c)
        return missing

    def _job(self, name):
        """The bytes of a job. One the controller is known to refuse goes no further: it would end in alarm."""
        data = jobs.job_path(name).read_bytes()
        long = sandlib.long_lines(data)
        if long:
            raise TableError("Line %d of %s is longer than the controller accepts (%d characters), so nothing was sent. "
                             "Build it again on the Job tab." % (long[0], name, sandlib.LINE_MAX), 409)
        return data

    def _do_upload(self, name, log):
        data = self._job(name)
        sha = jobs.digest(data)
        on_card, _, _ = self.files()
        time.sleep(TABLE_PAUSE)
        for local in self._missing_shared(jobs.meta(name).get("calls", []), on_card, log):
            log("The card has no %s yet; it goes up first" % local.name)
            self._upload(local.name, local.read_bytes(), log)
        self._upload(name + ".gcode", data, log)
        jobs.set_meta(name, uploaded={"sha": sha, "at": time.time(), "host": self.host}, dryrun=None)

    def _has(self, m, step):
        """Whether this version of a job went through a step on this controller."""
        d = m.get(step)
        return bool(d) and d["sha"] == m.get("sha") and d.get("host", self.host) == self.host

    def _do_dryrun(self, name, log):
        m = jobs.meta(name)
        if not self._has(m, "uploaded"):
            raise TableError("Upload this version of %s first." % name, 409)
        self._job(name)
        self.need_idle()
        t = self.telnet()
        checking = False
        try:
            t.read(1)
            t.send(b"$C\n")
            t.read(2)
            if "<Check" not in t.report():
                raise TableError("The controller did not go into check mode, so nothing was run.")
            checking = True
            log("Check mode is on. Running %s without moving the table" % name)
            t.send(("$SD/Run=/%s.gcode\n" % name).encode())
            text, idle, t0 = "", 0, time.time()
            while idle < 7:
                if re.search(r"<Alarm|^ALARM:", text, re.M):
                    checking = False                     # the alarm ended check mode, and $C is refused in it
                    raise TableError(alarm_words(name, text + t.read(1)))
                if time.time() - t0 > 600:
                    raise TableError("The dry run did not finish in 10 minutes.")
                t.send(b"?\n")
                r = t.read(0.4)
                text += r
                idle = idle + 1 if "<Check" in r and "SD:" not in r else 0 if "<" in r else idle
            errs = sorted(set(re.findall(r"error:\d+|ALARM:\d+|\[MSG:(?:ERR|WARN)[^\]]*\]", text)))
            if errs or not re.search(r"^ok\r*$", text, re.M):
                why = ", ".join(errs) or "the controller did not accept the file"
                if "error:66" in errs:
                    why += " (a file it calls is missing from the card)"
                raise TableError("The dry run failed: %s." % why)
            jobs.set_meta(name, dryrun={"sha": m["sha"], "at": time.time(), "host": self.host})
            log("Dry run passed with no errors")
        finally:
            try:
                if checking or "<Check" in t.report():
                    t.send(b"$C\n")
                    t.read(4, rb"ok")
            finally:
                t.close()
                time.sleep(1)

    def _do_run(self, name, log):
        m = jobs.meta(name)
        for step, word in (("uploaded", "uploaded"), ("dryrun", "dry-run")):
            if not self._has(m, step):
                raise TableError("This version of %s has not been %s yet." % (name, word), 409)
        self.need_idle()
        log("Starting %s" % name)
        self._http("GET", "/command?commandText=" + urllib.parse.quote("[ESP220]/%s.gcode" % name, safe=""), timeout=10)
        # a start answers 200 whether or not it worked, so ask the table itself
        for _ in range(6):
            time.sleep(min(TABLE_PAUSE, 3))
            t = self.telnet()
            t.read(0.3)
            st = parse(t.report())
            t.close()
            self.state.update(at=time.time(), status=st)
            if st["state"] == "Run":
                jobs.set_meta(name, ran=time.time())
                log("The table is drawing %s" % name)
                return
            if st["state"] == "Alarm":
                raise TableError("The table went into Alarm instead of starting.")
        raise TableError("The table took the request but did not start moving.")

    def _do_delete(self, name, log):
        on_card, _, _ = self.files()
        time.sleep(TABLE_PAUSE)
        if name + ".gcode" in on_card:
            self.need_idle()
            self._http("GET", "/upload?path=/&action=delete&filename=" + urllib.parse.quote(name + ".gcode"))
            time.sleep(TABLE_PAUSE)
            left, _, _ = self.files()
            if name + ".gcode" in left:
                raise TableError("%s is still on the card." % name)
            log("%s was deleted from the card" % name)
        else:
            log("%s was not on the card" % name)
        if jobs.meta(name):
            jobs.set_meta(name, uploaded=None, dryrun=None)

    def _do_send(self, name, log):
        """Upload and dry run in one go: everything short of moving the table."""
        self._do_upload(name, log)
        self._do_dryrun(name, log)

    ACTIONS = {"upload": _do_upload, "dryrun": _do_dryrun, "send": _do_send, "run": _do_run, "delete": _do_delete}

    def start(self, kind, name, t):
        """Begin a long operation for table t; its progress is in self.task."""
        if kind not in self.ACTIONS:
            raise ApiError(404, "Unknown table action.")
        jobs.check_name(name)
        jobs.job_path(name)
        if kind != "delete" and not jobs.fits(jobs.meta(name), t):
            raise ApiError(409, "%s was built for another table, or before this table's settings were changed. Build it again." % name)
        if not self.busy.acquire(blocking=False):
            raise ApiError(409, "The table is still busy with: %s %s." % (self.task["kind"], self.task["name"]))
        lines = []
        self.task.update(id=uuid.uuid4().hex, kind=kind, name=name, log=lines, running=True, ok=None)

        def log(text):
            lines.append(text)
            print("[table] %s %s: %s" % (kind, name, text), flush=True)

        def work():
            ok = False
            try:
                with self.wire:
                    self.ACTIONS[kind](self, name, log)
                ok = True
            except ApiError as e:
                log(e.message)
            except Exception as e:               # the page must always hear how it ended
                log("Unexpected problem: %s: %s" % (type(e).__name__, e))
            finally:
                self.state["at"] = 0.0
                self.task.update(running=False, ok=ok)
                self.busy.release()

        threading.Thread(target=work, daemon=True).start()
        return dict(self.task)

    def stop(self):
        """Feed hold, then reset: the job stops and the position is kept, with no re-homing.
        Does not wait for a running task: stopping has to work at any moment."""
        t = self.telnet()
        try:
            t.send(b"!")
            time.sleep(3)
            t.send(b"\x18")
            t.read(2)
        finally:
            t.close()
        self.state["at"] = 0.0
        time.sleep(1)
        return self.status(fresh=True) if not self.task["running"] else {"state": "Stopping"}

    def card(self):
        with self.wire:
            listing, used, total = self.files()
        mine = {m["name"]: m for m in jobs.listing()}
        out = []
        for n, size in sorted(listing.items()):
            stem = n.rsplit(".", 1)[0]
            kind = "shared" if stem.startswith(jobs.SHARED) and not stem.startswith("Advent_") else "job" if stem in mine else "other"
            out.append({"name": n, "size": size, "kind": kind})
        return {"files": out, "used": used, "total": total}
