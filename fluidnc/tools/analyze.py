"""Check sand-table G-code files against the table's limits.

usage: python analyze.py file.gcode [file2.gcode ...]
"""
import math
import os
import re
import sys
from collections import Counter

from sandlib import LINE_MAX

# Pattern area the table's patterns are designed for, and the controller's soft limits.
AREA = (10.0, 850.0, 40.0, 1490.0)
SOFT = (0.0, 851.0, 0.0, 1491.0)     # max_travel_mm in sandtable_v09.yaml
MAX_RATE = 3001.0
WORD = re.compile(r"([A-Za-z$])\s*([-+]?\d*\.?\d+)")


def strip(line):
    line = line.split(";", 1)[0]
    line = re.sub(r"\(.*?\)", "", line)
    return line.strip()


CALL = re.compile(r"^\$SD/Run=/?(\S+)", re.I)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MISSING = []


def expand(path, calls, depth=0):
    """Lines of the file with every $SD/Run call replaced by the called file's lines,
    the way the table runs it. Called files are looked up next to the file, then in
    patterns/ and sd_fixed/."""
    with open(path, "r", errors="replace") as fh:
        for raw in fh:
            m = CALL.match(raw.strip())
            if not m:
                yield raw
                continue
            calls.append("  " * depth + m.group(1))
            where = [os.path.dirname(path), os.path.join(ROOT, "patterns"), os.path.join(ROOT, "sd_fixed")]
            found = next((os.path.join(d, m.group(1)) for d in where if os.path.exists(os.path.join(d, m.group(1)))), None)
            if found is None or depth >= 2:
                MISSING.append((path, m.group(1), "too deep" if found else "not found"))
                continue
            yield from expand(found, calls, depth + 1)


def analyze(path):
    calls = []
    x = y = None
    absolute = True
    motion = None
    feed = None
    cmds = Counter()
    feeds = Counter()
    issues = []
    minx = miny = math.inf
    maxx = maxy = -math.inf
    length = 0.0
    minutes = 0.0
    maxseg = 0.0
    out_area = out_soft = 0
    moves = 0
    first = last = None
    code_lines = []
    if True:
        for n, raw in enumerate(expand(path, calls), 1):
            size = len(raw.rstrip("\r\n").encode("utf-8", "replace"))
            if size > LINE_MAX:
                issues.append(f"line {n}: {size} characters, the controller stops at more than {LINE_MAX}")
            s = strip(raw)
            if not s:
                continue
            code_lines.append((n, s))
            if s.startswith("$"):
                cmds[s] += 1
                continue
            words = WORD.findall(s)
            if not words:
                issues.append(f"line {n}: unparsed '{s}'")
                continue
            nx, ny = x, y
            has_xy = False
            for letter, val in words:
                letter = letter.upper()
                v = float(val)
                if letter == "G":
                    cmds[f"G{val}"] += 1
                    g = v
                    if g in (0, 1, 2, 3):
                        motion = int(g)
                    elif g == 90:
                        absolute = True
                    elif g == 91:
                        absolute = False
                    elif g == 20:
                        issues.append(f"line {n}: G20 inches")
                    elif g in (2, 3):
                        pass
                elif letter == "M":
                    cmds[f"M{val}"] += 1
                elif letter == "F":
                    feed = v
                    feeds[v] += 1
                elif letter == "X":
                    nx = v if absolute else (x or 0) + v
                    has_xy = True
                elif letter == "Y":
                    ny = v if absolute else (y or 0) + v
                    has_xy = True
                elif letter == "Z":
                    cmds["Z word"] += 1
                elif letter in "IJKR":
                    cmds["arc word"] += 1
                else:
                    cmds[f"{letter} word"] += 1
            if has_xy:
                if nx is None or ny is None:
                    # first move names only one axis
                    nx = nx if nx is not None else 0.0
                    ny = ny if ny is not None else 0.0
                if motion is None:
                    issues.append(f"line {n}: move before any G0/G1")
                if motion == 1 and feed is None:
                    issues.append(f"line {n}: G1 with no feed rate set in file (uses whatever was active)")
                    feed = -1
                moves += 1
                if first is None:
                    first = (nx, ny)
                if x is not None:
                    d = math.hypot(nx - x, ny - y)
                    length += d
                    maxseg = max(maxseg, d)
                    f = feed if (motion == 1 and feed and feed > 0) else MAX_RATE
                    minutes += d / min(f, MAX_RATE)
                x, y = nx, ny
                last = (x, y)
                minx, maxx = min(minx, x), max(maxx, x)
                miny, maxy = min(miny, y), max(maxy, y)
                e = 1e-6
                if x < AREA[0] - e or x > AREA[1] + e or y < AREA[2] - e or y > AREA[3] + e:
                    out_area += 1
                if x < SOFT[0] - e or x > SOFT[1] + e or y < SOFT[2] - e or y > SOFT[3] + e:
                    out_soft += 1
    print(f"== {path}")
    print(f"   moves {moves}, path {length/1000:.1f} m, about {minutes:.0f} min, longest segment {maxseg:.1f} mm")
    if moves:
        print(f"   X {minx:.3f} .. {maxx:.3f}   Y {miny:.3f} .. {maxy:.3f}")
        print(f"   start {first}  end {last}")
    print(f"   calls {calls}")
    for m in [m for m in MISSING if m[0] == path]:
        print("   ISSUE call", m[1], m[2])
    print(f"   feeds {dict(feeds)}")
    print(f"   words {dict(cmds)}")
    print(f"   outside pattern area: {out_area}   outside soft limits: {out_soft}")
    print(f"   first code: {[s for _, s in code_lines[:4]]}")
    print(f"   last code:  {[s for _, s in code_lines[-3:]]}")
    for i in issues[:6]:
        print("   ISSUE", i)
    if len(issues) > 6:
        print(f"   ... {len(issues)} issues total")
    return out_soft == 0 and out_area == 0 and not MISSING and not issues


if __name__ == "__main__":
    ok = True
    for p in sys.argv[1:]:
        ok = analyze(p) and ok
    sys.exit(0 if ok else 1)
