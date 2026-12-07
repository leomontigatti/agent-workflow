#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command` and the session's directory as `cwd`.
#
# Runs the review-record check before a PR opens or turns ready, in a repo that follows the
# workflow (it has `docs/agents/review.md`): `gh pr create` checks its body file against HEAD,
# `gh pr ready` checks the PR. A missing or stale `## Review` record blocks the call with the
# check's own message, so the record is fixed before the PR exists rather than after CI fails.
# A draft opens unchecked: its record is checked when it turns ready. A body given inline is
# checked too; one `gh` would write itself (`--fill`, an editor) cannot be read, and is blocked.

set -euo pipefail

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"
here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.."

python3 -I - "$input" "$here" <<'PY'
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[2], "lib"))
from commands import commands

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
review = os.path.join(sys.argv[2], "skills", "implement", "scripts", "review.py")


def opt(args, *names):
    for i, a in enumerate(args):
        for n in names:
            if a == n and i + 1 < len(args):
                return args[i + 1]
            if n.startswith("--") and a.startswith(n + "="):
                return a[len(n) + 1:]
    return None


def check(args):
    top = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode or not os.path.exists(os.path.join(top.stdout.strip(), "docs", "agents", "review.md")):
        return None
    sub, rest = args[0], args[1:]
    if sub == "ready":
        if "--undo" in rest:
            return None
        number = next((a for a in rest if not a.startswith("-")), None)
        if number is None:
            view = subprocess.run(["gh", "pr", "view", "--json", "number", "-q", ".number"], cwd=cwd,
                                  capture_output=True, text=True)
            number = view.stdout.strip()
            if view.returncode or not number:
                return None
        run = [sys.executable, "-I", review, "check", "--pr", number]
    else:
        if "--draft" in rest or "-d" in rest:
            return None
        body_file = opt(rest, "--body-file", "-F")
        body = opt(rest, "--body", "-b")
        if body_file is None and body is None:
            return "write the PR body to a file and pass it with --body-file, so its `## Review` record can be checked"
        if body_file is None or body_file == "-":
            if body is None:
                return "pass the PR body as a file with --body-file, so its `## Review` record can be checked"
            fd, body_file = tempfile.mkstemp(suffix=".md")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(body)
        run = [sys.executable, "-I", review, "check", "--body", os.path.join(cwd, body_file)]
        title, base = opt(rest, "--title", "-t"), opt(rest, "--base", "-B")
        if title:
            run += ["--title", title]
        if base:
            run += ["--base", f"origin/{base}"]
    result = subprocess.run(run, cwd=cwd, capture_output=True, text=True)
    return None if result.returncode == 0 else (result.stderr or result.stdout).strip()


for words in commands(command):
    if len(words) >= 3 and words[0] == "gh" and words[1] == "pr" and words[2] in ("create", "ready"):
        problem = check(words[2:])
        if problem:
            print(f"Fix the review record before the PR opens or turns ready:\n{problem}", file=sys.stderr)
            sys.exit(2)
PY
