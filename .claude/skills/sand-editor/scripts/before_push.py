"""What would a push show the world? Run it after `git add` and before `git commit`, and again before pushing.

    python .claude/skills/sand-editor/scripts/before_push.py

Compares what is staged, and every commit that is not on GitHub yet, with the public branch, and
looks in the added lines for addresses on the home network, the table's address, this computer's
user name, email addresses and tokens. Pictures cannot be read, so they are listed for looking at.
Exit 0 when nothing was found, 2 when nothing is staged or waiting, so that nothing was looked at.
That is no proof: read the diff as well.
"""
import getpass
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
# not part of this project, private, or only meant for this computer
KEEP_OUT = ("end-table-designer/", "fluidnc/sd_backup_2026-12-30/", "fluidnc/table_address.txt", "editor/data/", "fluidnc/firmware/")
LOOK_FOR = {
    "address on a home network": r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
    "email address": r"\b[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com|example\.)[\w-]+\.[a-z]{2,}\b",
    "token": r"\b(?:gh[pousr]_\w{20,}|github_pat_\w{20,}|eyJ[\w-]{20,}\.[\w-]{10,})",
    "folder of a Windows user": r"[A-Za-z]:[\\/]+Users[\\/]+(?!you\b|name\b|<)\w+",
}


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def main():
    look = {k: re.compile(v, re.I) for k, v in LOOK_FOR.items()}
    look["user name of this computer"] = re.compile(r"\b%s\b" % re.escape(getpass.getuser()), re.I)
    own = ROOT / "fluidnc/table_address.txt"
    if own.exists() and own.read_text().strip():
        look["address of the table"] = re.compile(re.escape(own.read_text().split()[0]))
    git("fetch", "-q", "origin")
    branch = "origin/" + git("rev-parse", "--abbrev-ref", "HEAD").strip()
    found, files, file, n = [], [], "", 0
    for line in git("diff", "--cached", "-U0", "--no-color", branch).splitlines():
        if line.startswith("+++ "):
            file = line[6:] if line.startswith("+++ b/") else ""
        elif m := re.match(r"@@ -\S+ \+(\d+)", line):
            n = int(m[1]) - 1
        elif line.startswith("+"):
            n += 1
            found += ["%s:%d  %s: %s" % (file, n, what, m[0]) for what, r in look.items() if (m := r.search(line[1:]))]
    for row in git("diff", "--cached", "--numstat", branch).splitlines():
        added, _, name = row.split("\t")
        files.append(name)
        if added == "-":
            print("look at it:", name)
        if name.startswith(KEEP_OUT):
            found.append("%s  does not belong in the public repository" % name)
    commits = git("log", "--format=%h%x09%ae%x09%ce%x09%s", branch + "..HEAD").splitlines()
    for c in commits:
        sha, *mails, subject = c.split("\t", 3)
        found += ["commit %s  written with the address %s" % (sha, m) for m in set(mails) if not m.endswith("noreply.github.com")]
    if len(commits) > 25:
        found.append("%d commits are not on GitHub yet. Did the private history get in?" % len(commits))
    if not files and not commits:
        print("NOTHING LOOKED AT: nothing is staged and no commit is waiting. Run `git add` with the names of your files first.")
        return 2
    print("%d files and %d commits would be new on %s" % (len(files), len(commits), branch))
    if rest := git("status", "--porcelain", "-uall").splitlines():
        rest = [r[3:] for r in rest if r[1] != " " and not r[3:].startswith(KEEP_OUT)]
        if rest:
            print("Not staged, so not looked at: " + ", ".join(rest[:12]) + (" and %d more" % (len(rest) - 12) if len(rest) > 12 else ""))
    print("\n".join(["FOUND", *dict.fromkeys(found)]) if found else "Nothing private found.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
