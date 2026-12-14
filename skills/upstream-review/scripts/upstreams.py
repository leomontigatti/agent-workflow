#!/usr/bin/env python3
"""Collect what changed in each watched upstream since its watermark.

Usage:
  python3 -I upstreams.py collect [--out DIR]
  python3 -I upstreams.py mark --report <path> [--out DIR]
  python3 -I upstreams.py gate

The sources and their watermarks are `upstreams/sources.json` in the shared-workflow repo, found
from this script's real path. `collect` fetches each source into a blobless git clone under
`~/.local/state/upstream-review/clones/` (plain HTTPS: no API, so no rate limit and no token),
diffs the watched paths between the watermark and its branch head, and writes, under --out:

  <id>.commits.<n>.md   the commits in the range, oldest first
  <id>.<n>.diff         the unified diff of the watched files
  index.md              every part above, with what it covers and its size
  heads.json            the head each source was diffed against, for `mark`

Each output is cut into parts that each fit one Read.

It changes nothing else. `mark` sets each source's `reviewed` to the head `collect` recorded, in
the repo's working tree, and refuses unless the report file exists and holds the `# Upstream review: <date>` title and,
for each watermark it moves, the `<id>: <old> → <new>` line: the watermark moves only once the
review it stands for is written down.

`gate` is the weekly scheduled task's gate script: it fetches each source and exits 10 (SKIP) only
when no source changed a watched path since its watermark; a change, or any doubt (a failed fetch,
a slow one), exits 0. The task's command, `python3 -I <this script> gate; [ $? -ne 10 ]`, turns
10 into the 1 that makes T3 skip the run and any other code, a crash's included, into a run.
"""

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib"))
import parts  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", ".."))
SOURCES = os.path.join(ROOT, "upstreams", "sources.json")
STATE_DIR = os.path.expanduser("~/.local/state/upstream-review")
CLONES = os.path.join(STATE_DIR, "clones")
REMOTE = "https://github.com/{}"
GATE_SECONDS = 40  # the gate's whole budget, inside the 60 s T3 gives a gate script
SKIP = 10  # the gate's exit code for "skip"; the task's command maps every other code to 0


def git(repo_dir, *args, errors="replace", timeout=None):
    """Git's output as text. Paths read with errors="surrogateescape" go back to git byte for byte."""
    out = subprocess.run(["git", "-C", repo_dir, "-c", "core.quotePath=false", *args], check=True,
                         capture_output=True, timeout=timeout).stdout
    return out.decode("utf-8", errors)


def shown(name):
    """A path read with errors="surrogateescape", printable."""
    return name.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def checkout(repo, branch, timeout=None):
    """A blobless clone of `repo` under CLONES, fetched to its branch's head; return its path."""
    path = os.path.join(CLONES, repo.replace("/", "__"))
    if os.path.isdir(path):
        git(path, "fetch", "--quiet", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}", timeout=timeout)
    else:
        os.makedirs(CLONES, exist_ok=True)
        subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", "--branch", branch,
                        REMOTE.format(repo), path], check=True, capture_output=True, text=True, timeout=timeout)
    return path


def watched_changes(path, s, head, timeout=None):
    """Each file in the source's watched paths that changed from its watermark to `head`:
    [status, name] or, for a rename or copy, [status, old, new]."""
    fields = iter(git(path, "diff", "-M", "-z", "--name-status", s["reviewed"], head, errors="surrogateescape",
                      timeout=timeout).split("\0")[:-1])
    changed = []
    for status in fields:
        names = [next(fields) for _ in range(2 if status[0] in "RC" else 1)]
        if any(fnmatch.fnmatch(n, g) for n in names for g in s["paths"]):
            changed.append([status, *names])
    return changed


def gate():
    """1 when no source changed a watched path since its watermark, else 0: a gate that fails open
    within the scheduled task's 60 s limit."""
    deadline = time.monotonic() + GATE_SECONDS

    def left():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError
        return seconds

    try:
        sources = json.load(open(SOURCES, encoding="utf-8"))["sources"]
        if not isinstance(sources, list) or not sources:
            return 0
        for s in sources:
            if not (isinstance(s["paths"], list) and s["paths"] and all(isinstance(g, str) and g for g in s["paths"])):
                return 0
        for s in sources:
            path = checkout(s["repo"], s["branch"], timeout=left())
            head = git(path, "rev-parse", f"refs/remotes/origin/{s['branch']}", timeout=left()).strip()
            if head != s["reviewed"] and watched_changes(path, s, head, timeout=left()):
                return 0
        left()
    except Exception:
        return 0
    return 1


def collect(out):
    sources = json.load(open(SOURCES, encoding="utf-8"))["sources"]
    os.makedirs(out, exist_ok=True)
    for name in os.listdir(out):
        os.remove(os.path.join(out, name))

    heads, written = {}, parts.Parts(out)
    for s in sources:
        sid, base = s["id"], s["reviewed"]
        path = checkout(s["repo"], s["branch"])
        head = git(path, "rev-parse", f"refs/remotes/origin/{s['branch']}").strip()
        heads[sid] = head
        if head == base:
            print(f"{sid}: UP TO DATE at {head[:7]}")
            continue

        commits = git(path, "log", "--reverse", "--format=- %h %cs %s", f"{base}..{head}").splitlines()
        written.add(f"{sid}.commits", "md", [("", c + "\n") for c in commits])

        changed = watched_changes(path, s, head)
        written.add(sid, "diff", [(shown(f[-1]), git(path, "diff", "-M", base, head, "--", *(f":(literal){n}" for n in f[1:])))
                                  for f in changed])

        print(f"{sid}: {base[:7]} -> {head[:7]}, {len(commits)} commits, {len(changed)} watched files changed")
        for f in changed:
            print(f"  {f[0][0]} {' -> '.join(map(shown, f[1:]))}")

    with open(os.path.join(out, "heads.json"), "w") as f:
        json.dump(heads, f, indent=2)
    print(f"PARTS: {len(written.rows)}, listed in {written.write_index()}")


def mark(out, report):
    if not os.path.isfile(report):
        sys.exit(f"no report at {report}: write it before moving the watermarks")
    heads = json.load(open(os.path.join(out, "heads.json")))
    data = json.load(open(SOURCES, encoding="utf-8"))
    text, fenced = "", False
    for line in open(report, encoding="utf-8").read().splitlines():
        if re.match(r"\s*(```|~~~)", line):
            fenced = not fenced
        elif not fenced:
            text += line + "\n"
    missing = [] if re.search(r"^# Upstream review: \S", text, re.M) else ["the title `# Upstream review: <date>`"]
    for s in data["sources"]:
        if s["id"] in heads and s["reviewed"] != heads[s["id"]]:
            line = rf"^{re.escape(s['id'])}: {s['reviewed'][:7]} (→|->) {heads[s['id']][:7]}\b"
            if not re.search(line, text, re.M):
                missing.append(f"the line `{s['id']}: {s['reviewed'][:7]} → {heads[s['id']][:7]}, ...`")
    if missing:
        sys.exit(f"{report} lacks {'; '.join(missing)}: the watermarks stay where they are")
    for s in data["sources"]:
        if s["id"] in heads and s["reviewed"] != heads[s["id"]]:
            s["reviewed"] = heads[s["id"]]
            s["reviewedAt"] = date.today().isoformat()
            print(f"{s['id']}: reviewed -> {s['reviewed'][:7]}")
    text = dumps(data) + "\n"
    with open(SOURCES + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(SOURCES + ".tmp", SOURCES)


def dumps(value, level=0):
    """JSON indented by two, with a list of plain values kept on one line (`"paths": ["a/**"]`),
    the layout sources.json is written in, so a moved watermark is the commit's only change."""
    pad, inner = "  " * level, "  " * (level + 1)
    if isinstance(value, dict) and value:
        items = [f"{inner}{json.dumps(k, ensure_ascii=False)}: {dumps(v, level + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(items) + f"\n{pad}}}"
    if isinstance(value, list) and any(isinstance(v, (dict, list)) for v in value):
        return "[\n" + ",\n".join(f"{inner}{dumps(v, level + 1)}" for v in value) + f"\n{pad}]"
    return json.dumps(value, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["collect", "mark", "gate"])
    ap.add_argument("--out", default=os.path.join(STATE_DIR, "work"))
    ap.add_argument("--report")
    a = ap.parse_args()
    if a.command == "gate":
        code = gate()
        print("upstreams: no watched path changed, skip" if code else "upstreams: something changed or unsure, run")
        sys.exit(SKIP if code else 0)
    if a.command == "collect":
        collect(a.out)
    else:
        if not a.report:
            sys.exit("mark needs --report <path>")
        mark(a.out, a.report)


if __name__ == "__main__":
    main()
