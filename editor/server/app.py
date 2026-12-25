"""The editor's web server: static files plus a small JSON API. Standard library only.

    python editor/server/app.py          then open http://localhost:8095
"""
import gzip
import json
import mimetypes
import re
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
from config import WEB, ApiError

config.make_dirs()

import auth          # noqa: E402
import github        # noqa: E402
import jobs          # noqa: E402
import store         # noqa: E402
import table         # noqa: E402
import tables        # noqa: E402

MAX_BODY = 48 * 1024 * 1024
TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml",
         ".json": "application/json", ".webmanifest": "application/manifest+json"}
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
ROUTES = []


def route(method, pattern):
    def add(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn))
        return fn
    return add


@route("GET", "/api/config")
def _config(q, body):
    return {"version": config.VERSION, "tables": tables.listing(), "github": github.status(), "password": bool(config.PASSWORD)}


@route("GET", "/api/health")
def _health(q, body):
    return {"ok": True}


@route("GET", "/api/tables")
def _tables(q, body):
    return tables.listing()


@route("POST", "/api/tables")
def _table_new(q, body):
    return tables.create(body)


@route("PUT", "/api/tables/([^/]+)")
def _table_save(q, body, tid):
    return tables.save(tid, body)


@route("DELETE", "/api/tables/([^/]+)")
def _table_delete(q, body, tid):
    tables.delete(tid)
    jobs.discard_for(tid)
    return {"ok": True}


@route("GET", "/api/projects")
def _projects(q, body):
    return store.listing()


@route("POST", "/api/projects")
def _create(q, body):
    return store.create(body)


@route("GET", "/api/projects/([^/]+)")
def _load(q, body, pid):
    return store.load(pid)


@route("PUT", "/api/projects/([^/]+)")
def _save(q, body, pid):
    return store.save(pid, body)


@route("DELETE", "/api/projects/([^/]+)")
def _delete(q, body, pid):
    store.delete(pid)
    return {"ok": True}


@route("GET", "/api/library")
def _library(q, body):
    return jobs.library()


@route("GET", "/api/library/([^/]+)")
def _library_one(q, body, name):
    return {"name": name, "points": jobs.library_points(name)}


@route("GET", "/api/prep")
def _prep(q, body):
    step = q.get("step")
    if step is not None and not step.isdigit():
        raise ApiError(400, "The step must be a number.")
    return jobs.prep_info(tables.get(q.get("table")), q.get("prep", "rotation"), q.get("date"), step)


@route("GET", "/api/jobs")
def _jobs(q, body):
    return jobs.listing()


@route("POST", "/api/jobs")
def _build(q, body):
    return jobs.build(body)


@route("DELETE", "/api/jobs/([^/]+)")
def _job_delete(q, body, name):
    jobs.delete(name)
    return {"ok": True}


@route("GET", "/api/table/status")
def _status(q, body):
    at = table.link(tables.get(q.get("table")))
    return {"status": at.status(), "task": at.task}


@route("GET", "/api/table/task")
def _task(q, body):
    return table.link(tables.get(q.get("table"))).task


@route("GET", "/api/table/card")
def _card(q, body):
    return table.link(tables.get(q.get("table"))).card()


@route("POST", "/api/table/stop")
def _stop(q, body):
    return table.link(tables.get(body.get("table"))).stop()


@route("POST", "/api/table/([a-z]+)")
def _table(q, body, kind):
    t = tables.get(body.get("table"))
    return table.link(t).start(kind, str(body.get("name") or ""), t)


@route("GET", "/api/github")
def _gh(q, body):
    return github.status()


@route("POST", "/api/github/connect")
def _gh_connect(q, body):
    return github.connect(body)


@route("POST", "/api/github/disconnect")
def _gh_disconnect(q, body):
    return github.disconnect()


@route("GET", "/api/github/designs")
def _gh_designs(q, body):
    return github.remote()


@route("POST", "/api/github/push/([^/]+)")
def _gh_push(q, body, pid):
    return github.push(pid, body.get("message"))


@route("GET", "/api/github/history/([^/]+)")
def _gh_history(q, body, pid):
    return github.history(pid)


@route("GET", "/api/github/designs/([^/]+)")
def _gh_fetch(q, body, pid):
    return github.fetch(pid, q.get("ref"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "SandEditor"
    sys_version = ""
    timeout = 120

    def log_message(self, fmt, *args):
        if "/api/table/" not in self.path and "/api/health" not in self.path:
            sys.stdout.write("%s %s\n" % (self.log_date_time_string(), fmt % args))
            sys.stdout.flush()

    def reply(self, status, data, ctype="application/json", extra=None):
        zipped = len(data) > 1400 and not ctype.startswith("image/p") and "gzip" in self.headers.get("Accept-Encoding", "")
        if zipped:
            data = gzip.compress(data, 5)
        self.send_response(status)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("json") else ""))
        self.send_header("Content-Length", str(len(data)))
        if zipped:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def json(self, status, obj):
        self.reply(status, json.dumps(obj).encode())

    def session(self, method, body):
        """Signing in and out. The page itself is not secret, so it is served to everyone; all else is behind this."""
        secure = self.headers.get("X-Forwarded-Proto", "") == "https"
        if method == "GET":
            return self.json(200, {"needed": bool(config.PASSWORD), "ok": auth.allowed(self.headers)})
        if method not in ("POST", "DELETE"):
            raise ApiError(404, "There is nothing at that address.")
        cookie = auth.sign_in(body, self.client_address[0], secure) if method == "POST" else auth.sign_out(secure)
        return self.reply(200, b'{"ok": true}', extra={"Set-Cookie": cookie} if cookie else None)

    def handle_any(self):
        # The body is always read first, so the connection stays usable after an error.
        length = self.headers.get("Content-Length") or "0"
        if not length.isdigit() or int(length) > MAX_BODY or self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self.json(413, {"error": "That is too large to send in one piece."})
        raw = self.rfile.read(int(length))
        url = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(url.path)
        try:
            if not path.startswith("/api/"):
                return self.static(path)
            if path not in ("/api/health", "/api/session") and not auth.allowed(self.headers):
                return self.json(401, {"error": "Sign in first.", "signin": True})
            method = "GET" if self.command == "HEAD" else self.command
            body = {}
            if method != "GET":
                # A page on another site cannot set this header, so it cannot drive the table.
                if self.headers.get("X-Sand-Editor") != "1":
                    raise ApiError(403, "This request did not come from the editor.")
                if raw:
                    try:
                        body = json.loads(raw)
                    except ValueError:
                        raise ApiError(400, "The request could not be read.") from None
                    if not isinstance(body, dict):
                        raise ApiError(400, "The request could not be read.")
            if path == "/api/session":
                return self.session(method, body)
            m = re.match(r"^/api/jobs/([^/]+)\.(gcode|thr)$", path)
            if m and method == "GET":
                file = jobs.job_path(m.group(1))
                if file.suffix != "." + m.group(2):
                    raise ApiError(404, "There is no job file with that name.")
                return self.reply(200, file.read_bytes(), "text/plain", {"Content-Disposition": 'attachment; filename="%s"' % file.name})
            for verb, pattern, fn in ROUTES:
                m = pattern.match(path)
                if m and verb == method:
                    return self.json(200, fn(dict(urllib.parse.parse_qsl(url.query)), body, *m.groups()))
            raise ApiError(404, "There is nothing at that address.")
        except ApiError as e:
            self.json(e.status, {"error": e.message})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:
            traceback.print_exc()
            self.json(500, {"error": "The server ran into a problem. Its log has the details."})

    def static(self, path):
        if self.command not in ("GET", "HEAD"):
            return self.json(405, {"error": "Not possible here."})
        target = (WEB / path.lstrip("/")).resolve()
        if path == "/":
            target = WEB / "index.html"
        if not target.is_relative_to(WEB) or not target.is_file():
            return self.reply(404, b"Not found", "text/plain")
        ctype = TYPES.get(target.suffix) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.reply(200, target.read_bytes(), ctype)

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = handle_any


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"       # on Windows it would let two servers share the port

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


def main():
    srv = Server(("", config.PORT), Handler)
    print("Sand table editor %s on port %d, data in %s, table %s%s" % (
        config.VERSION, config.PORT, config.DATA, config.TABLE_HOST or "not set",
        "" if config.PASSWORD else ", no password"), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
