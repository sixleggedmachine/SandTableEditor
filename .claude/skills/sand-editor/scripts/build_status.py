"""How did GitHub build a commit, and which commit is the published image?

    python .claude/skills/sand-editor/scripts/build_status.py [COMMIT] [--wait SECONDS]

COMMIT is the newest one on the public branch when left out. With --wait it looks again every
20 seconds until the build is over. Exit 0 only when the build succeeded and `latest` is that
commit. Uses only what anyone can see: no sign-in, about 60 questions an hour.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

IMAGE = "sand-table-editor"
KINDS = "application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, " \
        "application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json"


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()


def get(url, token=None):
    h = {"User-Agent": "build-status", "Accept": KINDS if token else "application/vnd.github+json"}
    if token:
        h["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20) as r:
        return json.load(r)


def published(owner):
    """The commit `latest` was built from, as the image itself says."""
    repo = "%s/%s" % (owner.lower(), IMAGE)
    token, at = get("https://ghcr.io/token?scope=repository:%s:pull" % repo)["token"], "https://ghcr.io/v2/" + repo
    m = get(at + "/manifests/latest", token)
    if "manifests" in m:
        m = get(at + "/manifests/" + next(x["digest"] for x in m["manifests"] if x["platform"]["os"] != "unknown"), token)
    c = get(at + "/blobs/" + m["config"]["digest"], token)
    return next((e.split("=", 1)[1] for e in c["config"]["Env"] if e.startswith("EDITOR_VERSION=")), "?"), c.get("created", "")[:16]


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("commit", nargs="?")
    p.add_argument("--wait", type=int, default=0, metavar="SECONDS")
    a = p.parse_args()
    owner, repo = re.search(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?$", git("remote", "get-url", "origin")).groups()
    sha = git("rev-parse", a.commit) if a.commit else git("ls-remote", "origin", "HEAD").split()[0]
    end, run = time.time() + a.wait, None
    while True:
        try:
            runs = get("https://api.github.com/repos/%s/%s/actions/runs?head_sha=%s" % (owner, repo, sha))["workflow_runs"]
            run = runs[0] if runs else None
        except (urllib.error.URLError, TimeoutError) as e:
            print("GitHub did not answer:", e, flush=True)
        if (run and run["status"] == "completed") or time.time() > end:
            break
        time.sleep(20)
    if not run:
        print("%s: no build. Only changes to the paths in .github/workflows/editor.yml start one." % sha[:7])
    else:
        print("%s: %s %s  %s" % (sha[:7], run["status"], run["conclusion"] or "", run["html_url"]))
        for j in get(run["jobs_url"])["jobs"]:
            wrong = [s["name"] for s in j["steps"] if s["conclusion"] not in ("success", "skipped", None)]
            print("  %-6s %s%s" % (j["name"], j["conclusion"] or j["status"], "  failed at: " + ", ".join(wrong) if wrong else ""))
    version, when = published(owner)
    print("latest image: %s, made %s UTC%s" % (version, when, "" if sha.startswith(version) else "  <- not this commit"))
    return 0 if run and run["conclusion"] == "success" and sha.startswith(version) else 1


if __name__ == "__main__":
    sys.exit(main())
