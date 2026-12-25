"""Helpers for table.sh: read the card listing (JSON on stdin) and compare it with patterns/.

    card.py names                 file names on the card, one per line
    card.py compare PATTERNS_DIR  what differs between the card and the local folder

Sizes are compared, not contents: the local files are written with LF line ends and uploads
are verified by read-back, so a size difference means the card copy is stale.
"""
import json
import os
import sys

SKIP = {"System Volume Information"}


def card():
    d = json.load(sys.stdin)
    return {f["name"]: int(f.get("size", -1)) for f in d.get("files", []) if f["name"] not in SKIP and int(f.get("size", -1)) >= 0}


def main():
    files = card()
    if sys.argv[1] == "names":
        print("\n".join(sorted(files)))
        return 0
    folder = sys.argv[2]
    local = {n: os.path.getsize(os.path.join(folder, n)) for n in os.listdir(folder) if n.lower().endswith((".gcode", ".g"))}
    stale = sorted(n for n in files if n in local and files[n] != local[n])
    same = sorted(n for n in files if n in local and files[n] == local[n])
    only_card = sorted(n for n in files if n not in local)
    only_local = sorted(n for n in local if n not in files)
    print("same on card and in patterns/: %d files" % len(same))
    print("DIFFERENT (card copy is not the local one): %d" % len(stale))
    for n in stale:
        print("   %-28s card %8d   local %8d" % (n, files[n], local[n]))
    print("only on the card (no local copy in patterns/): %d" % len(only_card))
    for n in only_card:
        print("   %-28s %8d" % (n, files[n]))
    print("only local (never uploaded, or deleted from the card): %d" % len(only_local))
    for n in only_local:
        print("   %-28s %8d" % (n, local[n]))
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
