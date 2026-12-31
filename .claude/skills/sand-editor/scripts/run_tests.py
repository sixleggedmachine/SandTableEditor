"""Every test of the editor, in about half a minute instead of two.

    python .claude/skills/sand-editor/scripts/run_tests.py            all of them
    python .claude/skills/sand-editor/scripts/run_tests.py alarm folder   only server tests with one of these words in the name

Each server test gets its own process, six at a time, and the page's tests run beside them.
Exit 0 when everything passed. The workflow on GitHub runs the same tests one after another.
"""
import concurrent.futures as cf
import os
import pathlib
import re
import subprocess
import sys
import time

EDITOR = pathlib.Path(__file__).resolve().parents[4] / "editor"
TESTS = EDITOR / "tests"


def found():
    for file in sorted(TESTS.glob("test_*.py")):
        cls = None
        for line in file.read_text("utf-8").splitlines():
            if m := re.match(r"class (\w+)\(unittest", line):
                cls = m[1]
            elif m := re.match(r"    def (test_\w+)", line):
                yield "%s.%s.%s" % (file.stem, cls, m[1])


def run(job):
    name, cmd, cwd = job
    t = time.time()
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, r, time.time() - t


def main(words):
    jobs = [(n, [sys.executable, "-m", "unittest", n], TESTS) for n in found() if not words or any(w.lower() in n.lower() for w in words)]
    if not words:
        jobs.append(("page (node --test)", ["node", "--test"], EDITOR))
    if not jobs:
        sys.exit("No test has %s in its name." % " or ".join(words))
    t, bad = time.time(), 0
    with cf.ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as pool:
        done = list(pool.map(run, jobs))
    for name, r, _ in done:
        if r.returncode:
            bad += 1
            said = [x for x in (r.stdout + r.stderr).splitlines() if '"GET' not in x and '"POST' not in x]
            print("FAIL", name, "\n".join(said)[-2500:], sep="\n")
        elif name.startswith("page"):
            print("page:", " ".join(re.findall(r"^(?:#|ℹ) ((?:tests|pass|fail) \d+)", r.stdout, re.M)))
    slow = ", ".join("%s %.0f s" % (n.split(".")[-1], s) for n, _, s in sorted(done, key=lambda d: -d[2])[:3])
    print("%d runs, %d failed, %.0f s (slowest: %s)" % (len(done), bad, time.time() - t, slow))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
