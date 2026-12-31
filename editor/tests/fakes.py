"""Stand-ins for the table's controller and for GitHub, so the tests touch neither.

FakeTable behaves like FluidNC 4.0.3 as described in fluidnc/README.md: 503 while a job runs,
a start that answers 200 with an empty body whatever happens, check mode over telnet, error:66
for a missing file. A line it cannot take, which includes every line over 127 characters, puts it
in alarm, and there it stays until $X. Its card has folders: `files` is keyed by the path below
the root ("Setup.gcode", "editor/Show.gcode") and `dirs` holds the folders ("editor"). A listing
is of one folder, a missing folder lists without "files", and an upload, a delete and a new
folder are answered with the listing of the folder they were in. demo.py runs the editor
against them.
"""
import base64
import hashlib
import json
import re
import socketserver
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeTable:
    def __init__(self, http_port=0, telnet_port=0):
        self.files, self.dirs, self.state, self.running, self.events = {}, set(), "Idle", None, []
        self.corrupt = self.refuse_start = False
        self.run_seconds = 30
        table = self

        class Http(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, code, body=b""):
                body = body.encode() if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                q = dict(urllib.parse.parse_qsl(url.query))
                if table.now() == "Run":
                    table.events.append("busy " + self.path)
                    return self.answer(503, "Try again when not moving")
                if q.get("plain") == "$State":
                    return self.answer(200, "State 0 (%s)\n" % table.state)
                if url.path.startswith("/SD/"):
                    name = urllib.parse.unquote(url.path[4:])
                    table.events.append("read " + name)
                    return self.answer(200, table.files[name]) if name in table.files else self.answer(404)
                at = q.get("path", "/").strip("/")
                if q.get("action") == "list":
                    table.events.append("list /" + at)
                    return self.answer(200, table.listing(at))
                if q.get("action") == "delete":
                    name = (at + "/" + q["filename"]).lstrip("/")
                    table.events.append("delete " + name)
                    table.files.pop(name, None)
                    return self.answer(200, table.listing(at))
                if q.get("action") == "createdir":
                    name = (at + "/" + q["filename"]).lstrip("/")
                    table.events.append("mkdir " + name)
                    if name not in table.files and table.inside(at) is not None:    # not where a file has that name
                        table.dirs.add(name)
                    return self.answer(200, table.listing(at))
                m = re.match(r"^\[ESP220\]/(.+)$", q.get("commandText", ""))
                if m:
                    table.events.append("start " + m.group(1))
                    if m.group(1) in table.files and not table.refuse_start:
                        table.running, table.until = m.group(1), time.time() + table.run_seconds
                    return self.answer(200)
                self.answer(404)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                if table.now() == "Run":
                    table.events.append("busy POST")
                    return self.answer(503)
                mark = self.headers["Content-Type"].split("boundary=")[1].encode()
                parts, name, data, at = raw.split(b"--" + mark), None, None, None
                for p in parts:
                    head, _, value = p.partition(b"\r\n\r\n")
                    if b'name="myfile[]"' in head:
                        name = re.search(rb'filename="/([^"]+)"', head).group(1).decode()
                        data = value[:-2]
                    if b'name="path"' in head:
                        at = value[:-2].decode()
                assert ('name="/%sS"' % name).encode() in raw and str(len(data)).encode() in raw
                assert at.startswith("/") and at.endswith("/") and "/" + name == at + name.rsplit("/", 1)[-1], (at, name)
                table.events.append("upload " + name)
                if table.inside(at.strip("/")) is None:               # no such folder: nothing is kept
                    return self.answer(500)
                table.files[name] = data[:-3] if table.corrupt else data
                self.answer(200, table.listing(at.strip("/")))

        class Telnet(socketserver.BaseRequestHandler):
            def handle(self):
                buf = b""
                while True:
                    try:
                        d = self.request.recv(1024)
                    except OSError:
                        return
                    if not d:
                        return
                    if b"!" in d:
                        table.events.append("hold")
                        d = d.replace(b"!", b"")
                    if b"\x18" in d:
                        table.events.append("reset")
                        table.running = None
                        d = d.replace(b"\x18", b"")
                    buf += d
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        try:
                            self.request.sendall(table.line(line.decode().strip()).encode())
                        except OSError:
                            return

        self.http = ThreadingHTTPServer(("127.0.0.1", http_port), Http)
        socketserver.ThreadingTCPServer.allow_reuse_address = True
        self.telnet = socketserver.ThreadingTCPServer(("127.0.0.1", telnet_port), Telnet)
        self.http.daemon_threads = self.telnet.daemon_threads = True
        for s in (self.http, self.telnet):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        self.http_port, self.telnet_port = self.http.server_address[1], self.telnet.server_address[1]

    def inside(self, at):
        """What is directly in a folder ("" is the root, "editor" a folder), or None when it is not there."""
        if at and at not in self.dirs:
            return None
        pre = at + "/" if at else ""
        rows = [{"name": n[len(pre):], "size": str(len(d))} for n, d in self.files.items() if n.startswith(pre) and "/" not in n[len(pre):]]
        rows += [{"name": d[len(pre):], "size": "-1"} for d in sorted(self.dirs) if d.startswith(pre) and d != at and "/" not in d[len(pre):]]
        return rows if at else rows + [{"name": "System Volume Information", "size": "-1"}]

    def listing(self, at):
        rows = self.inside(at)
        return json.dumps({**({} if rows is None else {"files": rows}), "path": "/" + at + "/" * bool(at), "total": "14.9 GB", "used": "9 MB", "status": "Ok"})

    def now(self):
        if self.running and time.time() > self.until:
            self.running = None
        return "Run" if self.running else self.state

    def missing(self, name, depth=0):
        if name not in self.files:
            return True
        return any(self.missing(c, depth + 1) for c in re.findall(r"^\$SD/Run=/(\S+)", self.files[name].decode(), re.M))

    def refused(self, name):
        """The first line the controller will not take, as (file, line number), in the order it runs them."""
        for n, ln in enumerate(self.files.get(name, b"").split(b"\n"), 1):
            call = re.match(rb"^\$SD/Run=/(\S+)", ln)
            bad = self.refused(call.group(1).decode()) if call else (name, n) if len(ln) > 127 else None
            if bad:
                return bad
        return None

    def line(self, text):
        if text == "?":
            sd = "|SD:%.2f,/sd/%s" % (100 * (1 - (self.until - time.time()) / self.run_seconds), self.running) if self.now() == "Run" else ""
            return "<%s|MPos:10.000,40.000,0.000|FS:0,0%s>\r\n" % (self.now(), sd)
        if text == "$X":
            self.events.append("unlock")
            self.state = "Idle"
            return "[MSG:INFO: Caution: Unlocked]\r\nok\r\n"
        if text == "$C" and self.state not in ("Idle", "Check"):
            return "error:8\r\n"
        if text == "$C":
            self.state = "Idle" if self.state == "Check" else "Check"
            self.events.append("check " + ("on" if self.state == "Check" else "off"))
            return "ok\r\n"
        m = re.match(r"^\$SD/Run=/(.+)$", text)
        if m:
            self.events.append("dry " + m.group(1))
            if self.missing(m.group(1)):
                return "error:66\r\n"
            bad = self.refused(m.group(1))
            if bad:
                self.state = "Alarm"
                return ("ok\r\n[MSG:ERR: Bad GCode: ; a line]\r\n[MSG:ERR: 14 (Line too long) in %s at line %d]\r\n"
                        "[MSG:INFO: ALARM: GCode Error]\r\nALARM:17\r\n" % bad)
            return "ok\r\n"
        return "ok\r\n"


class FakeGitHub:
    """Just enough of the REST API for github.py, with real object ids so equal trees are equal."""

    def __init__(self, empty=False):
        self.objects, self.refs, self.token, self.calls = {}, {}, "tok_test", []
        self.can_push, self.race = True, False
        if not empty:
            self.refs["main"] = self.commit("first", self.tree({"readme.md": self.blob(b"hi")}), [])
        gh = self

        class Http(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, code, obj):
                body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def any(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                gh.calls.append((self.command, self.path))
                if self.headers.get("Authorization") != "Bearer " + gh.token:
                    return self.answer(401, {"message": "Bad credentials"})
                self.answer(*gh.handle(self.command, urllib.parse.unquote(urllib.parse.urlsplit(self.path).path),
                                       dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query)), body))
            do_GET = do_POST = do_PUT = do_PATCH = any

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Http)
        self.http.daemon_threads = True
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d" % self.http.server_address[1]

    def put(self, kind, value):
        sha = hashlib.sha1((kind + repr(value)).encode()).hexdigest()
        self.objects[sha] = value
        return sha

    def blob(self, data):
        return self.put("blob", data)

    def tree(self, files):
        return self.put("tree", dict(sorted(files.items())))

    def commit(self, message, tree, parents):
        return self.put("commit", {"message": message, "tree": tree, "parents": parents, "n": len(self.objects)})

    def files(self, ref="main"):
        return self.objects[self.objects[self.refs.get(ref, ref)]["tree"]]

    def handle(self, verb, path, q, body):
        if path == "/user":
            return 200, {"login": "tester"}
        if path == "/repos/tester/sand":
            return 200, {"full_name": "tester/sand", "default_branch": "main", "private": True, "html_url": "https://github.com/tester/sand", "permissions": {"push": self.can_push}}
        rest = path.removeprefix("/repos/tester/sand")
        if rest == path:
            return 404, {"message": "Not Found"}
        m = re.match(r"^/git/ref/heads/(.+)$", rest)
        if m:
            if not self.refs:
                return 409, {"message": "Git Repository is empty."}
            return (200, {"object": {"sha": self.refs[m.group(1)]}}) if m.group(1) in self.refs else (404, {"message": "Not Found"})
        if rest == "/git/refs":
            self.refs[body["ref"].removeprefix("refs/heads/")] = body["sha"]
            return 201, {"object": {"sha": body["sha"]}}
        m = re.match(r"^/git/commits/(\w+)$", rest)
        if m:
            return 200, {"sha": m.group(1), "tree": {"sha": self.objects[m.group(1)]["tree"]}}
        if not self.refs and verb == "POST":
            return 409, {"message": "Git Repository is empty."}
        if rest == "/git/blobs":
            return 201, {"sha": self.blob(base64.b64decode(body["content"]))}
        if rest == "/git/trees":
            return 201, {"sha": self.tree({**self.objects[body["base_tree"]], **{t["path"]: t["sha"] for t in body["tree"]}})}
        if rest == "/git/commits":
            return 201, {"sha": self.commit(body["message"], body["tree"], body["parents"])}
        m = re.match(r"^/git/refs/heads/(.+)$", rest)
        if m:
            if self.race:                                  # somebody else commits first, once
                self.race = False
                self.refs[m.group(1)] = self.commit("other", self.tree({**self.files(m.group(1)), "other.txt": self.blob(b"x")}), [self.refs[m.group(1)]])
            if self.refs[m.group(1)] not in self.objects[body["sha"]]["parents"]:
                return 422, {"message": "Update is not a fast forward"}
            self.refs[m.group(1)] = body["sha"]
            return 200, {}
        m = re.match(r"^/git/trees/(.+)$", rest)
        if m:
            return 200, {"tree": [{"path": p} for p in self.files(m.group(1))]}
        m = re.match(r"^/contents/(.+)$", rest)
        if m and verb == "PUT":
            old = self.files(body["branch"]) if body["branch"] in self.refs else {}
            self.refs[body["branch"]] = self.commit(body["message"], self.tree({**old, m.group(1): self.blob(base64.b64decode(body["content"]))}), [])
            return 201, {}
        if m:
            f = self.files(q["ref"])
            return (200, self.objects[f[m.group(1)]]) if m.group(1) in f else (404, {"message": "Not Found"})
        if rest == "/commits":
            out, sha = [], self.refs[q["sha"]]
            while sha:
                c = self.objects[sha]
                parent = c["parents"][0] if c["parents"] else None
                if self.files(sha).get(q["path"]) != (self.files(parent).get(q["path"]) if parent else None):
                    out.append({"sha": sha, "commit": {"message": c["message"], "committer": {"date": "2026-12-24T12:00:00Z"}}})
                sha = parent
            return 200, out
        return 404, {"message": "Not Found"}

