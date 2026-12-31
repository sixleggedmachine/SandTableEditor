"""Which version is a running editor? Without signing in.

    python .claude/skills/sand-editor/scripts/installed.py http://SERVER:8095

The page's own files are served to anyone, so they are compared with those of recent commits.
A commit that changed only the server looks the same as the one before it; then both are listed,
and the exact version is at the bottom of the eye button's window, after signing in.
"""
import hashlib
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[4]


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True).stdout


def main(at):
    seen, asked = [], {}
    for line in git("log", "-25", "--format=%h %ad %s", "--date=format:%d %b %H:%M").decode("utf-8").splitlines():
        sha, files = line.split()[0], {}
        for f in git("ls-tree", "-r", "--name-only", sha, "editor/web/js", "editor/web/app.css").decode().split():
            files[f] = hashlib.sha1(git("show", "%s:%s" % (sha, f)).replace(b"\r", b"")).hexdigest()
        if not files:
            continue
        for f in files.keys() - asked.keys():
            try:
                with urllib.request.urlopen(at.rstrip("/") + f.removeprefix("editor/web"), timeout=10) as r:
                    asked[f] = hashlib.sha1(r.read().replace(b"\r", b"")).hexdigest()
            except urllib.error.HTTPError:
                asked[f] = None
        same = sum(asked[f] == h for f, h in files.items())
        seen.append((same == len(files), line, "%d of %d files" % (same, len(files))))
        if seen[-1][0] is False and any(s[0] for s in seen):
            break                                       # older than the ones that fit
    fits = [line for ok, line, _ in seen if ok]
    print("\n".join(["Installed (the page is the same in all of these):", *fits]) if fits else "No recent commit fits:\n" + "\n".join("%s  %s" % (n, x) for _, x, n in seen[:5]))
    newer = [line for ok, line, _ in seen[:next((i for i, s in enumerate(seen) if s[0]), 0)]]
    if newer:
        print("Newer in this checkout:", *newer, sep="\n")
    return 0 if fits else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
