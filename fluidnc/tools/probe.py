"""Measure what the controller's memory does during card operations (list, download, upload, delete).

    python tools/probe.py STEP [STEP ...] [--pause 3]

Each step is done once, then the controller's free heap and its low-water mark since boot
($Heap/Show) are read and printed with the change from the step before. Steps:

    heap                 only read the heap
    wait:SECONDS         do nothing for a while
    list:/  list:/week/  list a folder                      (GET /upload?action=list)
    get:/Setup.gcode     download a file and discard it     (GET /SD/...)
    up:LOCAL:/           upload a local file to a folder    (POST /upload), no read-back
    del:/x.gcode         delete a file
    mkdir:/week          create a folder
    rmdir:/week          delete an empty folder
    N*STEP               repeat a step N times, e.g. 5*list:/

It stops at once if the table is not Idle or stops answering, and says after which step. The
table must be idle: this touches the card. The low-water mark only ever falls, so put the
gentle steps first; a restart resets it.
"""
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tn

H = "http://" + tn.address()


def curl(*args, timeout=180):
    r = subprocess.run(["curl", "-s", "-m", str(timeout), "-w", "\n%{http_code}"] + list(args), capture_output=True)
    body, _, code = r.stdout.rpartition(b"\n")
    return code.decode(errors="replace"), body


def state():
    return curl(H + "/command?plain=%24State", timeout=8)[1].decode(errors="replace").strip()


def heap():
    try:
        out = tn.session([("$Heap/Show", 1.5)], maxt=6)
    except OSError as e:
        return None, None, "telnet: %s" % e
    m = re.search(r"Heap free: (\d+) min: (\d+)", out)
    return (int(m.group(1)), int(m.group(2)), "") if m else (None, None, "no heap line")


def do(step):
    kind, _, arg = step.partition(":")
    if kind == "heap":
        return "", ""
    if kind == "wait":
        time.sleep(float(arg))
        return "", ""
    if kind == "list":
        code, body = curl(H + "/upload?action=list&path=" + arg, timeout=30)
        return code, "%d bytes, %d files" % (len(body), body.count(b'"name"'))
    if kind == "get":
        code, body = curl(H + "/SD" + arg)
        return code, "%d bytes" % len(body)
    if kind == "up":
        local, _, folder = arg.rpartition(":")
        if len(local) == 1:                                  # a drive letter was split off: C:/x.gcode:/
            local, folder = arg, "/"
        name = folder.rstrip("/") + "/" + os.path.basename(local)
        code, body = curl("-F", "path=" + folder, "-F", "%sS=%d" % (name, os.path.getsize(local)),
                          "-F", "myfile[]=@%s;filename=%s" % (local, name), H + "/upload")
        return code, "%d sent, answer %d bytes" % (os.path.getsize(local), len(body))
    if kind in ("del", "rmdir", "mkdir"):
        folder, name = arg.rsplit("/", 1)
        action = {"del": "delete", "rmdir": "deletedir", "mkdir": "createdir"}[kind]
        code, body = curl(H + "/upload?path=%s/&action=%s&filename=%s" % (folder, action, name), timeout=30)
        return code, "answer %d bytes" % len(body)
    sys.exit("unknown step: " + step)


def main(argv):
    pause = 3.0
    steps = []
    i = 0
    while i < len(argv):
        if argv[i] == "--pause":
            pause = float(argv[i + 1])
            i += 1
        else:
            m = re.match(r"(\d+)\*(.+)", argv[i])
            steps += [m.group(2)] * int(m.group(1)) if m else [argv[i]]
        i += 1
    if not steps:
        print(__doc__)
        return 2
    s = state()
    if "Idle" not in s:
        print("STOP: table is not Idle (%r)" % s)
        return 2
    free0, low0, err = heap()
    print("%-8s %-34s %-5s %-34s %8s %8s %8s %8s" % ("time", "step", "http", "result", "free", "change", "low", "change"))
    print("%-8s %-34s %-5s %-34s %8s %8s %8s %8s" % (time.strftime("%H:%M:%S"), "(start)", "", err, free0, "", low0, ""))
    for n, step in enumerate(steps, 1):
        code, result = do(step)
        time.sleep(pause)
        free, low, err = heap()
        if free is None:
            print("%-8s %-34s %-5s %-34s  NO ANSWER (%s) after step %d of %d; state: %r" % (
                time.strftime("%H:%M:%S"), step[-34:], code, result, err, n, len(steps), state()))
            return 1
        print("%-8s %-34s %-5s %-34s %8d %+8d %8d %+8d" % (time.strftime("%H:%M:%S"), step[-34:], code, result,
                                                         free, free - free0, low, low - low0))
        sys.stdout.flush()
        free0, low0 = free, low
        s = state()
        if "Idle" not in s:
            print("STOP: table is not Idle (%r) after step %d of %d" % (s, n, len(steps)))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
