"""Container start: hand the data folder to PUID:PGID (99:100 on Unraid), drop root, start the server."""
import os
import signal
import sys

DATA = os.environ.get("DATA_DIR", "/data")


def main():
    if os.getuid() == 0:
        uid, gid = int(os.environ.get("PUID", "99")), int(os.environ.get("PGID", "100"))
        os.makedirs(DATA, exist_ok=True)
        for root, dirs, files in os.walk(DATA):
            for p in [root] + [os.path.join(root, f) for f in files]:
                st = os.lstat(p)
                if (st.st_uid, st.st_gid) != (uid, gid):
                    os.lchown(p, uid, gid)
        os.setgroups([])
        os.setgid(gid)
        os.setuid(uid)
    os.umask(0o002)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))      # so docker stop is immediate
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import app
    app.main()


if __name__ == "__main__":
    main()
