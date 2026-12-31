"""Build a sand-table job from any picture: cleaning and levelling first, then the picture.

    python tools/make_job.py --list                 pictures that already exist
    python tools/make_job.py --helpers [WORD]       drawing helpers and what they do
    python tools/make_job.py --jobs                 jobs built here, the day each is for, and
                                                    whether its levelling passes still match
                                                    the rotation (with the rebuild command)
    python tools/make_job.py NAME SOURCE --draft    picture only -> previews/NAME_draft.png
    python tools/make_job.py NAME SOURCE --draft --date YYYY-MM-DD
                                                    picture on the background that day's last
                                                    levelling pass leaves (no G-code written)
    python tools/make_job.py NAME SOURCE [options]  the job -> patterns/pictures/NAME.gcode, previews/NAME.png

SOURCE is where the picture comes from:
    pic_example:picture            a function in tools/ that returns the finished points
                                   (machine coordinates: its last step is sandlib.orient)
    "make_scenes:s_snowman(3)"     the same, with literal arguments
    Guilloche.gcode                the G1 moves of an existing file (Sandify export, old pattern)

Options for the job:
    --date YYYY-MM-DD   the day it will run; picks that day's step of the levelling rotation
                        (default: today)
    --step N            pick the rotation step directly (see make_level.py --schedule)
    --prep rotation     Hilbert, levelling pass, Hilbert, levelling pass, picture (default,
                        the standard since 18 Dec 2026, about 2 h 50 min before the picture)
    --prep hilbert      one Hilbert, then the picture (about 45 min before the picture)
    --prep none         the picture alone; the ball travels straight to its first point
    --double            come back along a 9 mm shifted copy so every line is a double stroke
    --note TEXT         first comment line of the file

The job is checked with analyze.py as it is written; a non-zero exit means do not upload it.
Nothing here talks to the table. Upload and dry-run with tools/table.sh afterwards.
"""
import ast
import datetime
import glob
import importlib
import inspect
import os
import re
import sys

import analyze
import make_advent as adv
import make_backgrounds as bg
import make_level
import sandlib
from sandlib import (FEED, HERE, OUT_GCODE, OUT_PNG, XMAX, XMIN, YMAX, YMIN, finish, path_length,
                     render_values, save_grey)

SHARED = ("Setup", "Clean_", "Level_", "Push_", "Comb_", "Advent_", "Leveler", "SpaceFiller_")
HELPER_MODULES = ["sandlib", "make_advent", "make_scenes", "make_christmas", "make_backgrounds", "make_level"]


def load(source):
    """Points of the picture and a short description of where they came from."""
    if source.lower().endswith((".gcode", ".nc", ".g")):
        path = next((p for p in (source, os.path.join(OUT_GCODE, source), os.path.join(HERE, "..", source))
                     if os.path.exists(p)), None) or sandlib.find_gcode(os.path.basename(source))
        if path is None:
            sys.exit("no such file: %s" % source)
        pts = bg.from_gcode(path)
        if not pts:
            sys.exit("%s has no 'G1 X.. Y..' moves that could be read" % source)
        return pts, "the moves of " + os.path.basename(path)
    m = re.match(r"^(\w+):(\w+)(?:\((.*)\))?$", source)
    if not m:
        sys.exit("SOURCE must be module:function, module:function(args) or a .gcode file")
    fn = getattr(importlib.import_module(m.group(1)), m.group(2))
    args = ast.literal_eval("(%s,)" % m.group(3)) if m.group(3) else ()
    pts = fn(*args)
    try:
        pts = [(float(x), float(y)) for x, y in pts]
    except (TypeError, ValueError):
        sys.exit("%s did not return a list of (x, y) points, so it is not a picture "
                 "(a helper that returns (x, path) or several paths has to be put into a picture function)" % source)
    if len(pts) < 2:
        sys.exit("%s returned fewer than two points" % source)
    return pts, source


def outside(pts):
    return [p for p in pts if not (XMIN - 1e-6 <= p[0] <= XMAX + 1e-6 and YMIN - 1e-6 <= p[1] <= YMAX + 1e-6)]


def prep_parts(prep, step):
    if prep == "none":
        return []
    hil = bg.hilbert()
    if prep == "hilbert":
        return [(hil, "Clean_Hilbert")]
    first, second = make_level.day_plan(step)
    return [(hil, "Clean_Hilbert"), (make_level.points(*first), make_level.name(*first)),
            (hil, "Clean_Hilbert"), (make_level.points(*second), make_level.name(*second))]


def canvas(prep, step):
    """(points of the pass that leaves the background, words for it) for a job's prep."""
    if prep == "none":
        return [], "whatever is on the table (no cleaning pass)"
    if prep == "hilbert":
        return bg.hilbert(), "the Hilbert curve's texture"
    kind, corner = make_level.day_plan(step)[1]
    words = {"UD": "stripes running up and down (as the viewer sees them)", "LR": "stripes running left to right",
             "DG": "diagonal stripes", "SP": "the rectangles of the spiral"}.get(kind, make_level.WORDS[kind])
    return make_level.points(kind, corner), "%s, %.0f mm apart, left by %s" % (words, make_level.PITCH, make_level.name(kind, corner))


def view(p):
    """A machine point in the viewer's words."""
    lr = "left" if p[0] > (XMIN + XMAX) / 2 else "right"
    tb = "top" if p[1] < (YMIN + YMAX) / 2 else "bottom"
    return "(%.0f, %.0f) = your %s %s" % (p[0], p[1], tb, lr)


def list_pictures():
    print("Picture functions (use as SOURCE, e.g. pic_example:picture):")
    mods = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, "pic_*.py"))) + ["make_scenes", "make_advent", "make_christmas"]
    for name in mods:
        mod = importlib.import_module(name)
        chosen = getattr(mod, "PICTURES", None)
        for fname, fn in inspect.getmembers(mod, inspect.isfunction):
            if fn.__module__ != name:
                continue
            if name.startswith("pic_") and (fn in chosen if chosen else fname == "picture" or fname.startswith("picture_")) \
                    or not name.startswith("pic_") and (fname.startswith(("s_", "m_")) or fname == "christmas"):
                doc = (inspect.getdoc(fn) or "").split("\n")[0]
                print("  %-34s %s" % ("%s:%s%s" % (name, fname, "(N)" if fname[:2] in ("s_", "m_") else ""), doc))
    print("  (s_ and m_ are the Christmas countdown scenes. Each was designed around the number its")
    print("   description starts with; another number may not fit the same way, so check the draft.)")
    print("Picture files in patterns/pictures/ (use the file name as SOURCE):")
    for p in sorted(glob.glob(os.path.join(OUT_GCODE, "pictures", "*.gcode"))):
        b = os.path.basename(p)
        if not b.startswith(SHARED) and os.path.getsize(p) > 1000 and not b.endswith("Show.gcode"):
            print("  %s" % b)
    return 0


def list_helpers(word=None):
    for name in HELPER_MODULES:
        mod = importlib.import_module(name)
        rows = []
        for fname, fn in inspect.getmembers(mod, inspect.isfunction):
            if fn.__module__ != name or fname.startswith(("_", "s_", "m_")) or fname == "main":
                continue
            doc = " ".join((inspect.getdoc(fn) or "").split())
            line = "  %s%s" % (fname, inspect.signature(fn))
            if word and word.lower() not in (line + doc).lower():
                continue
            rows.append(line + ("\n      " + doc if doc else ""))
        if rows:
            print("%s.py" % name)
            print("\n".join(rows))
    return 0


def list_jobs():
    """Jobs written by this builder: the day each is for, the passes it names, and whether
    those still match the rotation for that day."""
    stale = 0
    for p in sorted(glob.glob(os.path.join(OUT_GCODE, "*.gcode")) + glob.glob(os.path.join(OUT_GCODE, "pictures", "*.gcode"))):
        text = open(p, errors="replace").read(4000)
        m = re.search(r"^; Built with: (.*(?:\n;   .*)*)$", text, re.M)       # a long one goes on in indented lines
        if not m:
            continue
        cmd = re.sub(r"\n; +", " ", m.group(1)).strip()
        named = re.findall(r"^\$SD/Run=/(Level_\w+)\.gcode", open(p, errors="replace").read(), re.M)
        d = re.search(r"--date (\S+)", cmd)
        s = re.search(r"--step (\d+)", cmd)
        when = d.group(1) if d else ("step %s" % s.group(1) if s else "")
        state = "no levelling passes"
        if named:
            step = make_level.step_for(datetime.date.fromisoformat(d.group(1))) if d else int(s.group(1))
            want = [make_level.name(*x) for x in make_level.day_plan(step)]
            state = "matches the rotation" if named == want else "STALE: rotation now gives %s" % ", ".join(want)
            stale += named != want
        print("%-22s %-11s %-26s %s" % (os.path.basename(p), when, ", ".join(named) or "-", state))
        if state.startswith("STALE"):
            print("     rebuild: %s" % cmd)
    if stale:
        print("%d job(s) name passes that no longer match the rotation. Rebuild, upload and dry-run them" % stale)
        print("if they are still going to run (a job for a day that has passed needs nothing).")
    return 0


def main(argv):
    if not argv or "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    if "--list" in argv:
        return list_pictures()
    if "--jobs" in argv:
        return list_jobs()
    if "--helpers" in argv:
        rest = [a for a in argv if a != "--helpers"]
        return list_helpers(rest[0] if rest else None)
    opts = {"--date": None, "--step": None, "--prep": "rotation", "--note": None}
    flags, pos, i = set(), [], 0
    while i < len(argv):
        a = argv[i]
        if a in opts:
            opts[a] = argv[i + 1]
            i += 1
        elif a in ("--draft", "--double"):
            flags.add(a)
        elif a.startswith("--"):
            sys.exit("unknown option %s (see the top of tools/make_job.py)" % a)
        else:
            pos.append(a)
        i += 1
    if len(pos) != 2:
        print(__doc__)
        return 2
    name, source = pos
    if not re.match(r"^[A-Za-z][A-Za-z0-9_]{1,27}$", name):
        sys.exit("NAME: letters, digits and _ only, 2 to 28 characters, starting with a letter")
    if name.startswith(SHARED):
        sys.exit("NAME %s would look like one of the shared files on the card; pick another" % name)
    if opts["--prep"] not in ("rotation", "hilbert", "none"):
        sys.exit("--prep must be rotation, hilbert or none")

    picture, origin = load(source)
    out = outside(picture)
    if out:
        print("WARNING: %d of %d picture points are outside the pattern area and will be pushed onto the wall,"
              % (len(out), len(picture)))
        print("         e.g. (%.1f, %.1f). The picture is distorted there; fix the drawing." % out[0])
    if "--double" in flags:
        picture = adv.doubled(picture)
    plen = path_length(picture)
    print("picture: %s, %d points, %.1f m, about %.0f min" % (origin, len(picture), plen / 1000, plen / FEED))
    print("         starts %s, ends %s" % (view(picture[0]), view(picture[-1])))

    os.makedirs(OUT_PNG, exist_ok=True)
    rebuild = 'python tools/make_job.py %s "%s"' % (name, source)
    if opts["--step"] is not None:
        step, when = int(opts["--step"]) % len(make_level.SCHEDULE), "step chosen by hand"
        rebuild += " --step %d" % step
    else:
        day = datetime.date.fromisoformat(opts["--date"]) if opts["--date"] else datetime.date.today()
        step, when = make_level.step_for(day), "for %s" % day.strftime("%a %d %b %Y")
        rebuild += " --date %s" % day.isoformat()
    under, under_words = canvas(opts["--prep"], step)

    if "--draft" in flags:
        png = os.path.join(OUT_PNG, name + "_draft.png")
        inside = [(min(XMAX, max(XMIN, x)), min(YMAX, max(YMIN, y))) for x, y in picture]
        dated = opts["--date"] is not None or opts["--step"] is not None
        if dated and under:
            whole, _ = bg.assemble([(under, "x"), (inside, None)], adv.trim_lead_in)
            save_grey(png, *render_values(whole, start=whole[0]))
            print("background (%s): %s" % (when, under_words))
            print("draft preview (picture on that background, as the viewer sees it): %s" % os.path.normpath(png))
        else:
            save_grey(png, *render_values(inside, start=inside[0]))
            print("draft preview (picture only, as the viewer sees it): %s" % os.path.normpath(png))
            print("   add --date YYYY-MM-DD to draw it on the background the levelling pass leaves that day")
        return 1 if out else 0

    if opts["--prep"] != "rotation":
        rebuild += " --prep %s" % opts["--prep"]
    if "--double" in flags:
        rebuild += " --double"
    parts = prep_parts(opts["--prep"], step) + [(picture, None)]
    full, segs = bg.assemble(parts, adv.trim_lead_in)
    called = [w for k, w in segs if k == "call"]
    notes = [opts["--note"] or "Picture: %s" % origin]
    if opts["--prep"] == "rotation":
        first, second = make_level.day_plan(step)
        notes.append("Rotation step %d (%s): %s, then %s." % (step, when, make_level.describe(*first), make_level.describe(*second)))
    if called:
        notes.append("Calls %s on the card, then draws the picture. One job." % ", ".join(called))
    else:
        notes.append("Picture only, no cleaning pass. The ball travels straight to the first point.")
    notes.append("Built with: " + rebuild)
    pts = finish(name, full, notes, preview=False, segments=segs)
    png = os.path.join(OUT_PNG, name + ".png")
    save_grey(png, *render_values(pts, start=pts[0]))
    print("preview (whole job, as the viewer sees it): %s" % os.path.normpath(png))
    if opts["--prep"] == "rotation":
        print("levelling: rotation step %d %s: %s, then %s" % (step, when, make_level.describe(*first), make_level.describe(*second)))
    print("background under the picture: %s" % under_words)
    path = sandlib.gcode_path(name)
    ok = analyze.analyze(path)
    if out or not ok:
        print("NOT READY: fix the problems above before uploading.")
        return 1
    print("READY. Next, from fluidnc/ in Git Bash, with the table Idle:")
    print("   tools/table.sh upload patterns/%s.gcode" % sandlib.card_name(name))
    print("   tools/table.sh dryrun %s.gcode" % sandlib.card_name(name))
    if called:
        print("   (the card must already hold: %s; tools/table.sh compare shows stale or missing files)" % ", ".join(sorted(set(called + ["Setup"]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
