"""Check-mode dry run of files on the card (no motion). Used by table.sh dryrun, which puts
the controller into check mode first and takes it out again afterwards.

A file PASSES when the controller accepted the run command and printed no error, alarm or
warning before it went quiet again. A missing file, or a missing file called from inside
the job, shows up as error:66.

"files" lists what was seen running while polling. It is information only: a short file
finishes between two polls and is then not listed (until 24 Dec 2026 that was wrongly
reported as FAIL).
"""
import re
import socket
import sys
import time

from tn import address

s = socket.create_connection((address(), 23), timeout=5)
s.settimeout(0.3)


def rd(t):
    out = b""
    t0 = time.time()
    while time.time() - t0 < t:
        try:
            out += s.recv(4096)
        except socket.timeout:
            pass
    return out.decode(errors="replace")


rd(1)
s.sendall(b"?\n")
st = rd(1)
if "<Check" not in st:
    print("NOT IN CHECK MODE:", st)
    sys.exit(2)
bad = 0
for name in sys.argv[1:]:
    s.sendall(("$SD/Run=/%s\n" % name).encode())
    log = ""
    seen = set()
    t0 = time.time()
    idle = 0
    while time.time() - t0 < 600:
        s.sendall(b"?\n")
        r = rd(0.3)
        log += r
        m = re.findall(r"SD:[\d.]+,/sd/([^>|]+)", r)
        seen.update(m)
        if "<Check" in r and not m:
            idle += 1
        elif "<" in r:
            idle = 0
        if idle >= 7:
            break
        if "<Alarm" in r:                                # a refused line ends check mode: say so, do not wait
            log += rd(1)
            break
    errs = sorted(set(re.findall(r"(error:\d+|ALARM:\d+|\[MSG:ERR[^\]]*\]|\[MSG:WARN[^\]]*\])", log)))
    accepted = re.search(r"^ok\r*$", log, re.M) is not None
    finished = idle >= 7
    ok = accepted and finished and not errs
    if not ok:
        bad += 1
    alarm = "<Alarm" in log
    why = "" if ok else (" (ALARM: the table stays locked until $X)" if alarm else " (not accepted)" if not accepted else " (did not finish in 10 min)" if not finished else "")
    print("%s %-24s %5.1fs errs=%s files=%s%s" % ("PASS" if ok else "FAIL", name, time.time() - t0, errs, sorted(seen), why), flush=True)
    if alarm:
        break                                            # the files after this one cannot run now
s.sendall(b"?\n")
print((rd(1).strip().splitlines() or [""])[-1])
sys.exit(1 if bad else 0)
