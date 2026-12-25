"""Projects: one JSON file each, in DATA/projects. Deleting moves the file to DATA/trash."""
import json
import re
import threading
import time

from config import PROJECTS, TRASH, ApiError, write_atomic

LOCK = threading.Lock()
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:48].strip("-")
    return s or "design"


def path_for(pid):
    if not ID.match(pid or ""):
        raise ApiError(400, "That is not a valid design id.")
    return PROJECTS / (pid + ".json")


def _read(path):
    try:
        return json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        raise ApiError(404, "That design is not saved here.") from None
    except ValueError:
        raise ApiError(500, "The saved file %s is damaged and cannot be read." % path.name) from None


def listing():
    out = []
    for p in PROJECTS.glob("*.json"):
        try:
            d = _read(p)
        except ApiError:
            out.append({"id": p.stem, "name": p.stem, "damaged": True, "modified": 0})
            continue
        out.append({"id": p.stem, "name": d.get("name", p.stem), "modified": d.get("modified", 0),
                    "thumb": d.get("thumb"), "objects": len(d.get("doc", {}).get("objects", []))})
    return sorted(out, key=lambda d: -d["modified"])


def load(pid):
    d = _read(path_for(pid))
    d["id"] = pid
    return d


def _check(body):
    doc = body.get("doc")
    if not isinstance(doc, dict) or not isinstance(doc.get("objects"), list):
        raise ApiError(400, "The design has no list of objects.")
    name = str(body.get("name") or "").strip()[:80]
    if not name:
        raise ApiError(400, "Give the design a name first.")
    thumb = body.get("thumb")
    if thumb is not None and not (isinstance(thumb, str) and thumb.startswith("data:image/") and len(thumb) < 2_000_000):
        thumb = None
    return name, doc, thumb


def create(body):
    name, doc, thumb = _check(body)
    with LOCK:
        base, pid, n = slug(name), slug(name), 2
        while (PROJECTS / (pid + ".json")).exists():
            pid, n = "%s-%d" % (base, n), n + 1
        rec = {"name": name, "rev": 1, "modified": time.time(), "doc": doc, "thumb": thumb}
        write_atomic(path_for(pid), json.dumps(rec))
    return dict(rec, id=pid)


def save(pid, body):
    """Refuses to overwrite a newer copy unless the caller says force."""
    name, doc, thumb = _check(body)
    with LOCK:
        path = path_for(pid)
        old = _read(path) if path.exists() else {"rev": 0}
        if old["rev"] != body.get("rev", 0) and not body.get("force"):
            raise ApiError(409, "This design was changed in another window or device since you opened it.")
        rec = {"name": name, "rev": old["rev"] + 1, "modified": time.time(), "doc": doc, "thumb": thumb or old.get("thumb")}
        write_atomic(path, json.dumps(rec))
    return dict(rec, id=pid)


def delete(pid):
    with LOCK:
        path = path_for(pid)
        if not path.exists():
            raise ApiError(404, "That design is not saved here.")
        path.replace(TRASH / ("%s.%d.json" % (pid, time.time())))
