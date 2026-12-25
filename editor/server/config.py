"""Where things live and how the container is configured (all through environment variables)."""
import os
import pathlib

VERSION = os.environ.get("EDITOR_VERSION", "dev")
EDITOR = pathlib.Path(__file__).resolve().parent.parent
REPO = EDITOR.parent
WEB = EDITOR / "web"
TOOLS = pathlib.Path(os.environ.get("SAND_TOOLS", REPO / "fluidnc" / "tools")).resolve()
PATTERNS = TOOLS.parent / "patterns"
DATA = pathlib.Path(os.environ.get("DATA_DIR", EDITOR / "data")).resolve()

PORT = int(os.environ.get("PORT", "8095"))
PASSWORD = os.environ.get("EDITOR_PASSWORD", "")          # empty: no sign-in
TABLE_HOST = os.environ.get("TABLE_HOST", "").strip()     # for the first table, unless its settings name one
TABLE_HTTP_PORT = int(os.environ.get("TABLE_HTTP_PORT", "80"))
TABLE_TELNET_PORT = int(os.environ.get("TABLE_TELNET_PORT", "23"))
TABLE_PAUSE = float(os.environ.get("TABLE_PAUSE", "3"))      # seconds after every card operation
GITHUB_API = os.environ.get("GITHUB_API", "https://api.github.com").rstrip("/")

PROJECTS = DATA / "projects"
JOBS = DATA / "jobs"
TRASH = DATA / "trash"
SECRETS = DATA / "secrets"


class ApiError(Exception):
    """An error the person using the editor should read as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def make_dirs():
    for d in (PROJECTS, JOBS, TRASH, SECRETS):
        d.mkdir(parents=True, exist_ok=True)
    try:
        SECRETS.chmod(0o700)
    except OSError:
        pass


def write_atomic(path, data, mode=None):
    """Write bytes or text so that a crash never leaves half a file."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode or 0o644)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)
