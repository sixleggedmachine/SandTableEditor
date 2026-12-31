"""Would the Docker image work? For a computer without Docker.

    python .claude/skills/sand-editor/scripts/as_image.py

Copies only the files that .dockerignore and the Dockerfile let into the image to a temporary
folder, starts the server there, and makes the checks of the workflow's step "Start it and look".
It also compares the picture library and the cleaning passes with those of the full checkout:
a folder that .dockerignore does not name is missing from the image without any error, and that
is how the build of 30 December 2026 failed. Exit 0 when all is well. Nothing is published.
"""
import http.cookiejar
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[4]
PASSWORD = "only-for-this-test"


def allowed():
    """Files of this checkout that end up in the image. In .dockerignore the last rule that fits counts."""
    def rule(p):
        body = re.escape(p.lstrip("!")).replace(r"\*\*/", "(?:.*/)?").replace(r"\*", "[^/]*")
        return p.startswith("!"), re.compile("^%s(?:/.*)?$" % body)
    lines = (ROOT / ".dockerignore").read_text("utf-8").splitlines()
    rules = [rule(x.strip()) for x in lines if x.strip() and not x.startswith("#")]
    copied = tuple(s.rstrip("/") + "/" for s in re.findall(r"^COPY (\S+) ", (ROOT / "editor/Dockerfile").read_text("utf-8"), re.M))
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", *copied], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    for f in files:
        keep = None
        for yes, r in rules:
            if r.match(f):
                keep = yes
        if f and keep is not False and (ROOT / f).is_file():
            yield f


class Server:
    def __init__(self, folder):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.at = "http://127.0.0.1:%d" % s.getsockname()[1]
        self.data = tempfile.mkdtemp(prefix="sand-data-")
        env = dict(os.environ, DATA_DIR=self.data, PORT=self.at.rsplit(":", 1)[1], EDITOR_PASSWORD=PASSWORD, TABLE_HOST="", PYTHONDONTWRITEBYTECODE="1")
        self.p = subprocess.Popen([sys.executable, "editor/server/app.py"], cwd=folder, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def get(self, path, data=None):
        q = urllib.request.Request(self.at + path, data=data, headers={"X-Sand-Editor": "1"})
        try:
            with self.web.open(q, timeout=30) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""

    def look(self):
        for _ in range(60):
            try:
                self.get("/api/health")
                break
            except OSError:
                time.sleep(0.25)
        checks = {"page": "Sand table editor" in self.get("/")[1], "scripts": "useTable" in self.get("/js/boot.js")[1],
                  "asks for a sign-in": self.get("/api/library")[0] == 401}
        self.get("/api/session", json.dumps({"password": PASSWORD}).encode())
        code, library = self.get("/api/library")
        checks["library"] = code == 200 and "StarWars" in library
        checks["tables"] = "corexy" in self.get("/api/tables")[1]
        return checks, library, self.get("/api/prep?prep=rotation&date=2027-01-01")[1]

    def stop(self):
        self.p.terminate()
        self.p.wait()
        shutil.rmtree(self.data, ignore_errors=True)


def main():
    box, servers = pathlib.Path(tempfile.mkdtemp(prefix="sand-image-")), []
    try:
        files = list(allowed())
        for f in files:
            (box / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, box / f)
        print("%d files, %.1f MB in the image" % (len(files), sum((box / f).stat().st_size for f in files) / 1e6))
        servers = [Server(box), Server(ROOT)]
        (checks, library, prep), (_, all_of_it, prep_here) = [s.look() for s in servers]
        checks["same library as the checkout"] = library == all_of_it
        checks["same cleaning passes as the checkout"] = prep == prep_here and bool(prep)
    finally:
        for s in servers:
            s.stop()
        shutil.rmtree(box, ignore_errors=True)
    for name, ok in checks.items():
        print("ok  " if ok else "FAIL", name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
