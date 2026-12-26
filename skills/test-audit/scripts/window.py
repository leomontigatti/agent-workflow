#!/usr/bin/env python3
"""Say whether a project has gained enough tests for an audit.

Usage: window.py --project CHECKOUT --min-lines N

Prints one JSON object: `due`, `lines` (test lines added on the default branch
since the last audit's watermark, null when there is no usable watermark) and
`why`. A project never audited, or whose watermark is not in its history, is due.
Reads the watermark the skill's step 1 names; changes nothing but the checkout's
remote refs.

A test file is known by its path (`x.test.ts`, `x_test.go`, `test_x.py`, a
`tests/` or `test/` folder). Tests written inside a source file, as Rust unit
tests are, are not counted.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

STATE = Path.home() / ".local" / "state" / "test-audit"
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__)/|[._](test|spec)\.\w+$|(^|/)test_[^/]+\.py$")


def git(project, *args, check=True):
    out = subprocess.run(["git", "-C", project, *args], capture_output=True, text=True)
    if check and out.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {out.stderr.strip()}")
    return out


def added_lines(numstat):
    """Lines added to test files in `git diff --numstat -z -M` output."""
    total = 0
    fields = iter(numstat.split("\0"))
    for row in filter(None, fields):
        added, _, path = row.split("\t", 2)
        if not path:  # a rename: its old and new paths are the next two fields
            next(fields)
            path = next(fields)
        if added != "-" and TEST_FILE.search(path):
            total += int(added)
    return total


def window(project, min_lines):
    git(project, "fetch", "-q", "origin")
    head = git(project, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").stdout.strip()
    url = git(project, "remote", "get-url", "origin").stdout.strip()
    owner, name = re.search(r"([^/:]+)/([^/]+?)(?:\.git)?/?$", url).groups()
    file = STATE / f"{owner}-{name}.json"
    if not file.exists():
        return {"due": True, "lines": None, "why": "never audited"}
    reviewed = json.loads(file.read_text(encoding="utf-8"))["reviewed"]
    if git(project, "merge-base", "--is-ancestor", reviewed, head, check=False).returncode != 0:
        return {"due": True, "lines": None, "why": f"watermark {reviewed[:7]} is not in {head}"}
    lines = added_lines(git(project, "diff", "--numstat", "-z", "-M", reviewed, head).stdout)
    return {"due": lines >= min_lines, "lines": lines,
            "why": f"{lines} test lines added since {reviewed[:7]}, audited from {min_lines}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--min-lines", type=int, required=True)
    a = ap.parse_args()
    print(json.dumps(window(a.project, a.min_lines)))


if __name__ == "__main__":
    main()
