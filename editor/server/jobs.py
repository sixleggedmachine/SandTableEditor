"""Turns a drawing into a job the table can run.

A table that has the shared files on its card ("card" in its settings) gets the kind of job this
project began with: the levelling rotation, travel along the walls, the G-code dialect and the
limits come from fluidnc/tools, the same code the command-line builder uses, so a job made here
and a job made with make_job.py have the same structure. Any other table gets one file with
everything in it, made by passes.py and formats.py.

Drawings arrive upright, as the viewer sees them, and are turned to the machine's axes here.
"""
import base64
import contextlib
import datetime
import hashlib
import io
import json
import math
import re
import threading
import time

import formats
import passes
import tables
from config import JOBS, PATTERNS, TRASH, ApiError, write_atomic

import analyze                      # noqa: E402
import make_backgrounds as bg       # noqa: E402
import make_level                   # noqa: E402
import sandlib                      # noqa: E402
from sandlib import FEED, XMAX, XMIN, YMAX, YMIN  # noqa: E402

LOCK = threading.RLock()            # analyze and sandlib keep module-level state
SHARED = ("Setup", "Clean_", "Level_", "Push_", "Comb_", "Advent_", "Leveler", "SpaceFiller_", "home")
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,27}$")
MAX_POINTS = 400_000
EXTENSIONS = (".gcode", ".thr")
HOME_KEY = tables.key(tables.HOME)


def turn(pts):
    """Half a turn between the viewer's view and the machine. Its own inverse."""
    return [(XMIN + XMAX - x, YMIN + YMAX - y) for x, y in pts]


def check_name(name):
    if not NAME.match(name or ""):
        raise ApiError(400, "Job names use letters, digits and _ only, 2 to 28 characters, starting with a letter.")
    if name.lower().startswith(tuple(s.lower() for s in SHARED)):
        raise ApiError(400, "%s would look like one of the shared files on the card. Pick another name." % name)
    return name


def points_from(raw, t):
    if not isinstance(raw, list) or len(raw) < 2:
        raise ApiError(400, "There is nothing to draw yet.")
    if len(raw) > MAX_POINTS:
        raise ApiError(400, "The drawing has %d points; the most a job can hold is %d." % (len(raw), MAX_POINTS))
    pts = []
    try:
        for p in raw:
            x, y = float(p[0]), float(p[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError
            pts.append((x, y))
    except (TypeError, ValueError, IndexError):
        raise ApiError(400, "The drawing contains a point that is not a pair of numbers.") from None
    bad = [p for p in pts if tables.outside(t, p) > 0.01]
    if bad:
        raise ApiError(400, "%d points are outside the drawing area, for example (%.1f, %.1f)." % (len(bad), *bad[0]))
    x0, y0, x1, y1 = tables.view_box(t)
    return [(min(x1, max(x0, x)), min(y1, max(y0, y))) for x, y in pts]


def pick_step(t, date=None, step=None):
    steps = len(make_level.SCHEDULE if t["card"] else passes.plan(t))
    if step is not None:
        return int(step) % steps, None
    try:
        day = datetime.date.fromisoformat(date) if date else datetime.date.today()
    except ValueError:
        raise ApiError(400, "The date must look like 2027-01-01.") from None
    return make_level.step_for(day) if t["card"] else passes.step_for(t, day), day


def check_prep(prep):
    if prep not in ("rotation", "hilbert", "none"):
        raise ApiError(400, "The cleaning choice must be rotation, hilbert or none.")


def prep_parts(prep, step):
    """[(points, shared file name)] for the passes that run before the picture, on a table with the shared files."""
    if prep == "none":
        return []
    hil = bg.hilbert()
    if prep == "hilbert":
        return [(hil, "Clean_Hilbert")]
    first, second = make_level.day_plan(step)
    return [(hil, "Clean_Hilbert"), (make_level.points(*first), make_level.name(*first)),
            (hil, "Clean_Hilbert"), (make_level.points(*second), make_level.name(*second))]


STRIPES = {"UD": 90, "LR": 0, "SP": None}     # direction of the last pass's lines, degrees, as the viewer sees them


def prep_info(t, prep, date=None, step=None):
    """What runs before the picture on a day, and the lines it leaves, upright."""
    check_prep(prep)
    step, day = pick_step(t, date, step)
    if not t["card"]:
        parts = passes.parts(t, passes.Rim(tables.ring(t)), prep, step)
        rows = [{"name": "", "words": words, "minutes": sandlib.path_length(pts) / t["feed"]} for pts, words, _ in parts]
        return _prep_answer(t, prep, step, len(passes.plan(t)), day, rows, passes.stripes(t, prep, step), [pts for pts, _, _ in parts[-2:]])
    parts = prep_parts(prep, step)
    rows = []
    for pts, name in parts:
        if name == "Clean_Hilbert":
            words = "Hilbert curve over the whole table"
        else:
            _, kind, corner = name.split("_")
            words = make_level.describe(kind, corner)
        rows.append({"name": name, "words": words, "minutes": sandlib.path_length(pts) / FEED})
    stripes = None
    if prep == "rotation":
        kind, corner = make_level.day_plan(step)[1]
        # DG_A and DG_C lean like a backslash to the viewer, DG_B and DG_D like a slash
        stripes = STRIPES[kind] if kind in STRIPES else (135 if corner in "AC" else 45)
    return _prep_answer(t, prep, step, len(make_level.SCHEDULE), day, rows, stripes, [turn(pts) for pts, _ in parts[-2:]])


def _prep_answer(t, prep, step, steps, day, rows, stripes, under):
    return {"step": step if prep == "rotation" else None, "steps": steps,
            "date": day.isoformat() if day else None, "passes": rows, "stripes": stripes,
            "pitch": tables.pitch(t), "feed": t["feed"], "minutes": sum(p["minutes"] for p in rows),
            "background": [[[round(x, 2), round(y, 2)] for x, y in pts] for pts in under]}


def meta_path(name):
    return JOBS / (name + ".json")


def meta(name):
    try:
        return json.loads(meta_path(name).read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def set_meta(name, **kw):
    with LOCK:
        m = meta(name)
        m.update(kw)
        write_atomic(meta_path(name), json.dumps(m, indent=1))
        return m


def find(name):
    """The file of a job, whatever kind it is, or None."""
    return next((p for p in (JOBS / (name + e) for e in EXTENSIONS) if p.exists()), None)


def job_path(name):
    if not NAME.match(name or ""):
        raise ApiError(400, "That is not a valid job name.")
    path = find(name)
    if path is None:
        raise ApiError(404, "There is no job called %s." % name)
    return path


def fits(m, t):
    """Whether a job was made for this table as it is set up now. Jobs from before there was a
    choice of tables carry no table and belong to the one the tools were made for."""
    return m.get("table", tables.HOME["id"]) == t["id"] and m.get("key", HOME_KEY) == tables.key(t)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(body):
    t = tables.get(body.get("table"))
    name = check_name(str(body.get("name") or "").strip())
    prep = body.get("prep") or "rotation"
    check_prep(prep)
    picture = points_from(body.get("points"), t)
    step, day = pick_step(t, body.get("date"), body.get("step"))
    if find(name) and not body.get("overwrite"):
        raise ApiError(409, "A job called %s already exists." % name)
    title = re.sub(r"[^\x20-\x7e]", " ", str(body.get("title") or name))[:80]
    when = "for %s" % day.strftime("%a %d %b %Y") if day else "step chosen by hand"
    notes = ["Picture: %s (sand table editor)" % title]

    with LOCK:
        make = _with_shared_files if t["card"] else _all_in_one
        data, facts = make(t, name, prep, step, when, notes, picture)
        old = find(name)
        path = JOBS / (name + "." + formats.extension(t))
        write_atomic(path, data)
        if old and old != path:
            old.unlink()
        thumb = body.get("thumb")
        info = {"name": name, "title": title, "project": body.get("project"), "prep": prep,
                "table": t["id"], "key": tables.key(t), "ext": formats.extension(t),
                "step": step if prep == "rotation" else None, "date": day.isoformat() if day and prep == "rotation" else None,
                "size": len(data), "sha": digest(data), "built": datetime.datetime.now().timestamp(),
                "uploaded": None, "dryrun": None, **facts,
                "thumb": thumb if isinstance(thumb, str) and thumb.startswith("data:image/") and len(thumb) < 2_000_000 else None}
        write_atomic(meta_path(name), json.dumps(info, indent=1))
    return {**info, "fits": True}


def _with_shared_files(t, name, prep, step, when, notes, picture):
    """A job that calls the cleaning passes on the card, checked with the tools' own checker."""
    sandlib.OUT_GCODE = str(JOBS)
    full, segs = bg.assemble(prep_parts(prep, step) + [(turn(picture), None)])
    called = [w for k, w in segs if k == "call"]
    if prep == "rotation":
        first, second = make_level.day_plan(step)
        notes.append("Rotation step %d (%s): %s, then %s." % (step, when, make_level.describe(*first), make_level.describe(*second)))
    notes.append("Calls %s on the card, then draws the picture. One job." % ", ".join(called) if called
                 else "Picture only, no cleaning pass. The ball travels straight to the first point.")
    pts = sandlib.clean(full)
    segs = [(k, sandlib.clean(w) if k == "moves" else w) for k, w in segs]
    segs = [(k, w) for k, w in segs if k == "call" or w]
    tmp = name + ".building"
    path, length = sandlib.write_gcode(tmp, pts, notes, segs)
    building = JOBS / (tmp + ".gcode")
    try:
        text = building.read_text("ascii").replace("; %s\n" % tmp, "; %s\n" % name, 1)
        building.write_bytes(text.encode("ascii"))
        analyze.MISSING.clear()
        report = io.StringIO()
        with contextlib.redirect_stdout(report):
            ok = analyze.analyze(path)
        if not ok:
            raise ApiError(422, "The finished job did not pass the table's checks, so it was not kept:\n" + report.getvalue())
        data = building.read_bytes()
    finally:
        building.unlink(missing_ok=True)
    return data, {"calls": ["Setup"] + sorted(set(called)), "minutes": length / FEED, "metres": length / 1000,
                  "picture_minutes": sandlib.path_length(picture) / FEED,
                  "report": [ln.strip() for ln in report.getvalue().replace(tmp, name).splitlines()[1:]]}


def _all_in_one(t, name, prep, step, when, notes, picture):
    """A job with its cleaning passes inside, read back and compared with what it should draw."""
    rim = passes.Rim(tables.ring(t))
    before = passes.parts(t, rim, prep, step)
    if prep == "rotation":
        notes.append("Rotation step %d (%s): %s, then %s." % (step, when, *[w for _, w, p in before if p]))
    notes.append("Cleaning passes first, then the picture. One job." if before
                 else "Picture only, no cleaning pass. The ball travels straight to the first point.")
    pts = formats.thin(passes.join(rim, [p for p, _, _ in before] + [picture]))
    text, minutes = formats.write(t, name, notes, pts)
    wrong = formats.check(t, text, pts)
    if wrong:
        raise ApiError(422, "The finished job did not pass its check, so it was not kept. " + " ".join(wrong))
    length = sandlib.path_length(pts)
    return text.encode("ascii"), {"calls": [], "minutes": minutes, "metres": length / 1000,
                                  "picture_minutes": sandlib.path_length(picture) / t["feed"],
                                  "report": ["%d moves, %.1f m, about %.0f min" % (len(pts), length / 1000, minutes)]}


def listing():
    out, now = [], {t["id"]: t for t in tables.everything()}
    for p in JOBS.iterdir():
        if p.suffix in EXTENSIONS and NAME.match(p.stem):
            m = {"name": p.stem, "size": p.stat().st_size, "built": p.stat().st_mtime, "table": tables.HOME["id"], **meta(p.stem)}
            t = now.get(m["table"])
            at = tables.address(t) if t else None
            for step in ("uploaded", "dryrun"):         # done on a controller the table no longer has
                if at and m.get(step) and m[step].get("host", at[0]) != at[0]:
                    m[step] = None
            out.append({**m, "ext": p.suffix[1:], "fits": bool(t) and fits(m, t)})
    return sorted(out, key=lambda m: -m["built"])


def delete(name):
    job_path(name).unlink()
    meta_path(name).unlink(missing_ok=True)


def discard_for(tid):
    """Move the jobs of a table that is being removed to the trash."""
    for m in listing():
        if m["table"] == tid:
            job_path(m["name"]).replace(TRASH / ("%s.%d.%s" % (m["name"], time.time(), m["ext"])))
            meta_path(m["name"]).unlink(missing_ok=True)


def shared_file(name):
    """The local copy of a shared file such as Clean_Hilbert, or None."""
    p = PATTERNS / (name + ".gcode")
    return p if re.match(r"^\w+$", name) and p.exists() else None


# ------------------------------------------------------------------ pictures that already exist
def _picture(path):
    """The moves after the last call to another file, which is the picture itself."""
    tail = re.split(r"^\$SD/Run=.*$", path.read_text("utf-8", errors="replace"), flags=re.M)[-1]
    return [(float(a), float(b)) for a, b in re.findall(r"^G1 X([-\d.]+) Y([-\d.]+)", tail, re.M)]


LIBRARY_FOLDERS = ("", "advent", "pictures")      # below patterns/: where sandlib.folder_of puts pictures


def _library_files():
    """{name: file} of the pictures that can be reused. The shared passes stay out, and so does
    the week of layered pictures (week/), whose files are far too long to edit."""
    found = {}
    for folder in LIBRARY_FOLDERS:
        for p in sorted((PATTERNS / folder).glob("*.gcode")):
            advent = p.stem.startswith("Advent_")
            if p.stem.endswith("Show") or p.stat().st_size < 2000 or (p.stem.startswith(SHARED) and not advent):
                continue
            found.setdefault(p.stem, p)
    return found


def library():
    out = []
    for name, p in sorted(_library_files().items()):
        note = next((ln[2:].strip() for ln in p.read_text("utf-8", errors="replace").splitlines()[1:4] if ln.startswith("; ")), "")
        out.append({"name": name, "note": note, "countdown": name.startswith("Advent_")})
    return out


def library_points(name):
    p = _library_files().get(name)
    if p is None:
        raise ApiError(404, "There is no pattern called %s." % name)
    return [[round(x, 2), round(y, 2)] for x, y in turn(_picture(p))]


def png_bytes(data_url):
    if not data_url or not data_url.startswith("data:image/png;base64,"):
        return None
    try:
        return base64.b64decode(data_url.split(",", 1)[1])
    except ValueError:
        return None
