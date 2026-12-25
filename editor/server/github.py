"""Keeps designs in a GitHub repository, signed in with a token that belongs to the user.

The token is typed into the page by its owner, checked, and kept in DATA/secrets/github.json,
readable by the server only. It is never sent back to the browser and never logged. A
fine-grained token limited to one repository with "Contents: read and write" is enough.

Each save is one commit holding three files per design:
    FOLDER/<id>/design.json     the editable drawing
    FOLDER/<id>/preview.png     the sand preview
    FOLDER/<id>/<Job>.gcode     jobs built from it, if there are any (or .thr)
"""
import base64
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

import jobs
import store
from config import GITHUB_API, SECRETS, ApiError, write_atomic

FILE = SECRETS / "github.json"
LOCK = threading.Lock()
REPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
BRANCH = re.compile(r"^(?!/)(?!.*(?:\.\.|//|@\{))[A-Za-z0-9._/-]{1,100}(?<!/)$")
FOLDER = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._ -]*(?:/[A-Za-z0-9_-][A-Za-z0-9._ -]*)*$")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the token to another address, so none is followed."""

    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def _saved():
    try:
        return json.loads(FILE.read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        return None


def _need():
    s = _saved()
    if not s:
        raise ApiError(409, "GitHub is not connected yet.")
    return s


def _call(token, method, path, body=None, raw=False, ok404=False):
    req = urllib.request.Request(GITHUB_API + path, method=method,
                                 data=None if body is None else json.dumps(body).encode())
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github.raw+json" if raw else "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "sand-table-editor")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with OPENER.open(req, timeout=30) as r:
            data = r.read()
            return data if raw else json.loads(data or b"null")
    except urllib.error.HTTPError as e:
        if e.code == 404 and ok404:
            return None
        try:
            said = json.loads(e.read()).get("message", "")
        except (ValueError, AttributeError):
            said = ""
        if e.code == 401:
            raise ApiError(401, "GitHub did not accept the token. It may be mistyped, expired or revoked.") from None
        if e.code == 403:
            raise ApiError(403, "GitHub refused: %s. The token needs Contents: read and write on this repository." % (said or "no permission")) from None
        if e.code == 404:
            raise ApiError(404, "GitHub cannot find that with this token. Check the name, and that the token covers this repository.") from None
        if e.code in (301, 302, 307, 308):
            raise ApiError(409, "The repository was renamed or moved. Connect again with its new name.") from None
        err = ApiError(502, "GitHub answered with an error (%d %s)." % (e.code, said))
        err.github = (e.code, said)
        raise err from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError(502, "GitHub could not be reached (%s)." % getattr(e, "reason", e)) from None


def status():
    s = _saved()
    if not s:
        return {"connected": False}
    return {"connected": True, **{k: s.get(k) for k in ("login", "repo", "branch", "folder", "private", "url")}}


def connect(body):
    token = str(body.get("token") or "").strip()
    repo = str(body.get("repo") or "").strip()
    repo = re.sub(r"^(?:https?://)?github\.com/", "", repo).removesuffix("/").removesuffix(".git")
    folder = str(body.get("folder") or "designs").strip().strip("/")
    branch = str(body.get("branch") or "").strip()
    old = _saved()
    if not token and old:
        token = old["token"]                          # changing repository or folder only
    if not token or re.search(r"\s", token) or not token.isascii():
        raise ApiError(400, "Paste the token exactly as GitHub shows it.")
    if not REPO.match(repo):
        raise ApiError(400, "Write the repository as owner/name.")
    if not FOLDER.match(folder) or ".." in folder:
        raise ApiError(400, "The folder can use letters, digits, spaces, dots, - and _.")
    if branch and not BRANCH.match(branch):
        raise ApiError(400, "That is not a valid branch name.")
    user = _call(token, "GET", "/user")
    info = _call(token, "GET", "/repos/" + repo)
    if not (info.get("permissions") or {}).get("push"):
        raise ApiError(403, "The token can read %s but not write to it. Give it Contents: read and write." % repo)
    rec = {"token": token, "login": user.get("login"), "repo": info.get("full_name", repo),
           "branch": branch or info.get("default_branch") or "main", "folder": folder,
           "private": bool(info.get("private")), "url": info.get("html_url")}
    write_atomic(FILE, json.dumps(rec), mode=0o600)
    return status()


def disconnect():
    FILE.unlink(missing_ok=True)
    return status()


def _head(s):
    """(commit sha, tree sha) of the branch, creating the first commit in an empty repository."""
    base = "/repos/%s/git" % s["repo"]
    ref_path = "%s/ref/heads/%s" % (base, urllib.parse.quote(s["branch"], safe="/"))
    try:
        ref = _call(s["token"], "GET", ref_path, ok404=True)
    except ApiError as e:
        if getattr(e, "github", (0,))[0] != 409:      # 409: the repository is empty
            raise
        ref = None
    if ref is None:
        info = _call(s["token"], "GET", "/repos/" + s["repo"])
        default = info.get("default_branch") or "main"
        other = None
        if default != s["branch"]:
            try:
                other = _call(s["token"], "GET", "%s/ref/heads/%s" % (base, urllib.parse.quote(default, safe="/")), ok404=True)
            except ApiError:
                other = None
        if other:                                      # the repository has content: start the branch from it
            ref = _call(s["token"], "POST", base + "/refs", {"ref": "refs/heads/" + s["branch"], "sha": other["object"]["sha"]})
        else:
            _call(s["token"], "PUT", "/repos/%s/contents/%s" % (s["repo"], urllib.parse.quote(s["folder"] + "/README.md")), {
                "message": "Start of the sand table designs", "branch": s["branch"],
                "content": base64.b64encode(b"# Sand table designs\n\nSaved by the sand table editor.\n").decode()})
            ref = _call(s["token"], "GET", ref_path)
    commit = _call(s["token"], "GET", "%s/commits/%s" % (base, ref["object"]["sha"]))
    return commit["sha"], commit["tree"]["sha"]


def push(pid, message=None):
    """One commit with the design, its preview and its jobs."""
    s = _need()
    project = store.load(pid)
    folder = "%s/%s" % (s["folder"], pid)
    files = {"design.json": (json.dumps({"name": project["name"], "doc": project["doc"]}, indent=1, sort_keys=True) + "\n").encode()}
    png = jobs.png_bytes(project.get("thumb"))
    if png:
        files["preview.png"] = png
    for m in jobs.listing():
        if m.get("project") == pid:
            files["%s.%s" % (m["name"], m["ext"])] = jobs.job_path(m["name"]).read_bytes()
    message = re.sub(r"\s+", " ", str(message or "")).strip()[:200] or "Save %s" % project["name"]
    base = "/repos/%s/git" % s["repo"]
    with LOCK:
        for attempt in range(3):
            parent, tree = _head(s)
            entries = []
            for name, data in files.items():
                blob = _call(s["token"], "POST", base + "/blobs", {"content": base64.b64encode(data).decode(), "encoding": "base64"})
                entries.append({"path": "%s/%s" % (folder, name), "mode": "100644", "type": "blob", "sha": blob["sha"]})
            new_tree = _call(s["token"], "POST", base + "/trees", {"base_tree": tree, "tree": entries})
            if new_tree["sha"] == tree:
                return {"changed": False, "commit": parent[:7], "url": s.get("url")}
            commit = _call(s["token"], "POST", base + "/commits", {"message": message, "tree": new_tree["sha"], "parents": [parent]})
            try:
                _call(s["token"], "PATCH", "%s/refs/heads/%s" % (base, urllib.parse.quote(s["branch"], safe="/")), {"sha": commit["sha"], "force": False})
            except ApiError as e:
                if getattr(e, "github", (0,))[0] == 422 and attempt < 2:
                    continue                           # someone else committed in between: try again on top
                raise
            return {"changed": True, "commit": commit["sha"][:7], "url": "%s/commit/%s" % (s["url"], commit["sha"]) if s.get("url") else None}


def history(pid):
    s = _need()
    store.path_for(pid)
    q = urllib.parse.urlencode({"path": "%s/%s/design.json" % (s["folder"], pid), "sha": s["branch"], "per_page": 30})
    rows = _call(s["token"], "GET", "/repos/%s/commits?%s" % (s["repo"], q), ok404=True) or []
    return [{"sha": r["sha"], "message": r["commit"]["message"].split("\n")[0], "date": r["commit"]["committer"]["date"]} for r in rows]


def remote():
    """Designs in the repository, whether or not they are on this server."""
    s = _need()
    tree = _call(s["token"], "GET", "/repos/%s/git/trees/%s?recursive=1" % (s["repo"], urllib.parse.quote(s["branch"], safe="")), ok404=True)
    here = {p["id"] for p in store.listing()}
    found = re.findall(r"^%s/([a-z0-9][a-z0-9-]*)/design\.json$" % re.escape(s["folder"]),
                       "\n".join(t["path"] for t in (tree or {}).get("tree", [])), re.M)
    return [{"id": pid, "here": pid in here} for pid in found]


def fetch(pid, ref=None):
    """A design as it is (or was, at a commit) in the repository. Nothing is saved here."""
    s = _need()
    store.path_for(pid)
    if ref and not re.match(r"^[0-9a-f]{7,40}$", ref):
        raise ApiError(400, "That is not a version.")
    path = urllib.parse.quote("%s/%s/design.json" % (s["folder"], pid))
    data = _call(s["token"], "GET", "/repos/%s/contents/%s?ref=%s" % (s["repo"], path, urllib.parse.quote(ref or s["branch"], safe="")), raw=True)
    try:
        d = json.loads(data)
        assert isinstance(d["doc"]["objects"], list)
        return {"id": pid, "name": str(d["name"]), "doc": d["doc"]}
    except (ValueError, KeyError, TypeError, AssertionError):
        raise ApiError(502, "The file in the repository is not a design this editor can read.") from None
