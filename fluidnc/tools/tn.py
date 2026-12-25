import os, socket, sys, time
def address():
    """The table's address: $SAND_TABLE, or the first line of fluidnc/table_address.txt (not in git)."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "table_address.txt"), encoding="utf-8") as f:
            saved = f.readline().strip()
    except OSError:
        saved = ""
    return os.environ.get("SAND_TABLE") or saved or sys.exit("Put your table's address in fluidnc/table_address.txt, or set SAND_TABLE.")
def session(cmds, quiet=4, maxt=600):
    s = socket.create_connection((address(), 23), timeout=5)
    s.settimeout(1)
    out = b""
    def drain(q, m):
        nonlocal out
        t0 = time.time(); last = time.time()
        while time.time() - last < q and time.time() - t0 < m:
            try:
                d = s.recv(4096)
                if d: out += d; last = time.time()
            except socket.timeout:
                pass
    drain(1, 3)
    for c, q in cmds:
        out += ("\n>>> %s\n" % c).encode()
        s.sendall((c + "\n").encode())
        drain(q, maxt)
    s.close()
    return out.decode(errors="replace")
if __name__ == "__main__":
    cmds = []
    for a in sys.argv[1:]:
        c, _, q = a.rpartition("@")
        cmds.append((c, float(q)))
    print(session(cmds))
