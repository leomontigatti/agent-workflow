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
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || { cat >/dev/null; exit 0; }

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"
here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.."

python3 -I - "$input" "$here" <<'PY'
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(sys.argv[2], "lib"))
from commands import commands

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
review = os.path.join(sys.argv[2], "skills", "implement", "scripts", "review.py")


# gh pr create/ready options that take a value, each short name mapped to its long one.
VALUED = {"-t": "--title", "-b": "--body", "-F": "--body-file", "-B": "--base", "-H": "--head",
          "-a": "--assignee", "-l": "--label", "-m": "--milestone", "-p": "--project",
          "-r": "--reviewer", "-R": "--repo", "-T": "--template"}
FLAGS = {"-d": "--draft", "-f": "--fill", "-w": "--web", "-e": "--editor"}
FALSE = {"0", "f", "F", "false", "FALSE", "False"}  # what gh reads as false in --flag=<value>


def origin_repo():
    """The checkout's origin as owner/name, or None."""
    url = subprocess.run(["git", "-C", cwd, "remote", "get-url", "origin"], capture_output=True, text=True).stdout
    found = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$", url.strip())
    return found.group(1).lower() if found else None


def parse(args):
    """The options (by long name) and the positional arguments, as gh reads them."""
    opts, positional, it = {}, [], iter(args)
    for a in it:
        if a == "--":
            positional += list(it)
            break
        name, eq, value = a.partition("=") if a.startswith("--") else (a, "", "")
        name = VALUED.get(name, FLAGS.get(name, name))
        if name in VALUED.values() or name == "--recover":
            opts[name] = value if eq else next(it, None)
        elif a.startswith("-") and len(a) > 1:
            opts[name] = value not in FALSE if eq else True
        else:
            positional.append(a)
    return opts, positional


def check(args):
    top = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode or not os.path.exists(os.path.join(top.stdout.strip(), "docs", "agents", "review.md")):
        return None
    sub = args[0]
    opts, positional = parse(args[1:])
    env = None
    if sub == "ready":
        # Another repo's PR is not this checkout's to check; CI's review-record check covers it.
        repo = opts.get("--repo")
        if opts.get("--undo") or (repo and repo.lower().removeprefix("github.com/") != origin_repo()):
            return None
        # A number, URL or branch: gh resolves it to the PR's number.
        view = ["gh", "pr", "view", *positional[:1], "--json", "number", "-q", ".number"]
        # The repo gh pr ready targets, for both lookups: --repo, else GH_REPO, else the checkout's.
        env = {**os.environ, "GH_REPO": repo} if repo else None
        try:
            resolved = subprocess.run(view, cwd=cwd, capture_output=True, text=True, env=env)
        except FileNotFoundError:
            return None
        number = resolved.stdout.strip()
        if resolved.returncode or not number:
            return None
        run = [sys.executable, "-I", review, "check", "--pr", number]
    else:
        if opts.get("--draft") is True:
            return None
        body_file = opts.get("--body-file")
        body = opts.get("--body")
        if body_file is None and body is None:
            return "write the PR body to a file and pass it with --body-file, so its `## Review` record can be checked"
        if body_file is None or body_file == "-":
            if body is None:
                return "pass the PR body as a file with --body-file, so its `## Review` record can be checked"
            fd, body_file = tempfile.mkstemp(suffix=".md")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(body)
        run = [sys.executable, "-I", review, "check", "--body", os.path.join(cwd, body_file)]
        title, base = opts.get("--title"), opts.get("--base")
        if title:
            run += ["--title", title]
        if base:
            run += ["--base", f"origin/{base}"]
    result = subprocess.run(run, cwd=cwd, capture_output=True, text=True, env=env)
    return None if result.returncode == 0 else (result.stderr or result.stdout).strip()


for words in commands(command):
    if len(words) >= 3 and words[0] == "gh" and words[1] == "pr" and words[2] in ("create", "ready"):
        problem = check(words[2:])
        if problem:
            print(f"Fix the review record before the PR opens or turns ready:\n{problem}", file=sys.stderr)
            sys.exit(2)
PY
