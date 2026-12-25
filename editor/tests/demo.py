"""The editor with a pretend table and a pretend GitHub, to try everything without risk.

    python editor/tests/demo.py        then open http://localhost:8096

GitHub sign-in for the demo: repository tester/sand, token tok_test.
The password of the demo is raked-sand; set EDITOR_PASSWORD to nothing to go without. There are three tables: the usual one, a round one
with a turning arm that takes .thr files, and a small CoreXY one on the same pretend controller.
"""
import os
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "server")]
import fakes  # noqa: E402

TABLE, GITHUB = fakes.FakeTable(), fakes.FakeGitHub()
TABLE.run_seconds = 90
os.environ.update(DATA_DIR=os.environ.get("DATA_DIR") or tempfile.mkdtemp(prefix="sand-demo-"), TABLE_HOST="127.0.0.1", TABLE_PAUSE="0.5",
                  TABLE_HTTP_PORT=str(TABLE.http_port), TABLE_TELNET_PORT=str(TABLE.telnet_port), GITHUB_API=GITHUB.url)
os.environ.setdefault("PORT", "8096")
os.environ.setdefault("EDITOR_PASSWORD", "raked-sand")
os.environ["EDITOR_VERSION"] = "demo"
import app  # noqa: E402
import tables  # noqa: E402

if len(tables.everything()) == 1:
    here = {"host": "127.0.0.1", "http": TABLE.http_port, "telnet": TABLE.telnet_port}
    tables.create({"name": "Round side table", "shape": "round", "w": 520, "mech": "polar", "format": "thr", "ball": 12.7, "sand": 3, "feed": 1500})
    tables.create({"name": "Small desk", "w": 400, "h": 280, "corner": 30, "x0": 0, "y0": 0, "home": "bl", "ball": 8, "sand": 2, "feed": 2500, "hours": 2, **here})
app.main()
