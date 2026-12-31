"""Helpers for table.sh: read the card listing and compare the card with patterns/.

    card.py names URL                  every file on the card, with its folder, one per line
    card.py compare PATTERNS_DIR URL   what differs between the card and the local folder,
                                       its sub-folders included (patterns/week/Mon is /week/Mon
                                       on the card). Lists one card folder at a time, with pauses.

Sizes are compared, not contents: the local files are written with LF line ends and uploads
are verified by read-back, so a size difference means the card copy is stale.
"""
import json
import os
import sys
import time
import urllib.request

SKIP = {"System Volume Information"}


def entries(d):
    """({file: size}, [folders]) of one listing."""
    files, folders = {}, []
    for f in d.get("files", []):
        if f["name"] in SKIP:
            continue
        if int(f.get("size", -1)) < 0:
            folders.append(f["name"])
        else:
            files[f["name"]] = int(f["size"])
    return files, folders


def listing(url, folder):
    with urllib.request.urlopen("%s/upload?action=list&path=/%s" % (url, folder + "/" if folder else ""), timeout=30) as r:
        return entries(json.load(r))


def whole_card(url):
    """({file with its folder: size}, number of folders read). One folder at a time, with pauses."""
    files, todo, seen = {}, [""], 0
    while todo:
        folder = todo.pop(0)
        if seen:
            time.sleep(2)
        seen += 1
        here, folders = listing(url, folder)
        files.update({(folder + "/" + n if folder else n): s for n, s in here.items()})
        todo += [folder + "/" + n if folder else n for n in folders]
    return files, seen


def main():
    if sys.argv[1] == "names":
        print("\n".join(sorted(whole_card(sys.argv[2])[0])))
        return 0
    root, url = sys.argv[2], sys.argv[3]
    local = {}
    for here, _, names in os.walk(root):
        rel = os.path.relpath(here, root).replace(os.sep, "/")
        for n in names:
            if n.lower().endswith((".gcode", ".g")):
                local[n if rel == "." else rel + "/" + n] = os.path.getsize(os.path.join(here, n))
    files, seen = whole_card(url)
    stale = sorted(n for n in files if n in local and files[n] != local[n])
    same = sorted(n for n in files if n in local and files[n] == local[n])
    only_card = sorted(n for n in files if n not in local)
    only_local = sorted(n for n in local if n not in files)
    print("card folders read: %d" % seen)
    print("same on card and in patterns/: %d files" % len(same))
    print("DIFFERENT (card copy is not the local one): %d" % len(stale))
    for n in stale:
        print("   %-36s card %8d   local %8d" % (n, files[n], local[n]))
    print("only on the card (no local copy in patterns/): %d" % len(only_card))
    for n in only_card:
        print("   %-36s %8d" % (n, files[n]))
    print("only local (never uploaded, or deleted from the card): %d" % len(only_local))
    for n in only_local:
        print("   %-36s %8d" % (n, local[n]))
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
