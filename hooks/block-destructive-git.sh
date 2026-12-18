#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command` and the session's directory as `cwd`.
#
# Blocks the git commands that throw away work no commit or reflog holds. Agent threads run in
# Full access, so nothing else stands between such a command and the user's uncommitted changes.
#
# Blocked when the work tree has changes it would lose: `reset --hard`; `checkout` or `restore`
# of a path (after `--`, or a word that names an existing file) with changes under it;
# `checkout -f`, `switch -f` or `switch --discard-changes`; `clean -f` with untracked files to
# delete. Always blocked: `clean` with `-x` or `-X` (it deletes ignored files such as `.env`),
# `stash drop` and `stash clear` (the stash stack is shared by every worktree and session), and
# `worktree remove --force`. Let by: the same commands on a clean tree, `--ours` or `--theirs`
# (resolving a conflict), `restore --staged` alone, and `clean -n`. `-C <dir>` is followed;
# commands come from lib/commands.py, so text in quotes, comments and heredoc bodies is data.

set -euo pipefail
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || { cat >/dev/null; exit 0; }

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"

python3 -I - "$input" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" <<'PY'
import json, os, subprocess, sys
sys.path.insert(0, sys.argv[2])
from commands import commands

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
# Options whose value is the next word, so the value is not read as a path.
VALUED = {"-s", "--source", "-b", "-B", "--orphan", "--conflict", "-c", "-C", "--create",
          "--force-create", "--pathspec-from-file", "-e", "--exclude"}


def changed(where, paths=(), untracked=False):
    """True when `git status` in `where` lists a change (under `paths`, when given)."""
    args = ["git", "-C", where, "status", "--porcelain",
            "--untracked-files=" + ("all" if untracked else "no")]
    run = subprocess.run(args + ["--", *paths], capture_output=True, text=True)
    return run.returncode == 0 and run.stdout.strip() != ""


def short_flags(args):
    return {ch for a in args if a.startswith("-") and not a.startswith("--") for ch in a[1:]}


def split(args, where):
    """Flags, and the words that are paths: every word after `--`, and before it a word that
    names an existing file or directory."""
    flags, paths, it, after = [], [], iter(args), False
    for a in it:
        if after:
            paths.append(a)
        elif a == "--":
            after = True
        elif a.startswith("-"):
            flags.append(a)
            if a in VALUED:
                next(it, None)
        elif os.path.exists(os.path.join(where, a)):
            paths.append(a)
    return flags, paths


def reason(words):
    if not words or words[0] != "git":
        return None
    rest, where = words[1:], cwd
    while rest and rest[0] in ("-C", "-c"):
        if rest[0] == "-C" and len(rest) > 1:
            where = os.path.join(where, rest[1])
        rest = rest[2:]
    if not rest:
        return None
    sub, args = rest[0], rest[1:]
    flags, paths = split(args, where)
    lose = "it discards uncommitted changes that no commit or reflog holds"
    if sub == "stash" and args[:1] in (["drop"], ["clear"]):
        return ("the stash stack is shared by every worktree and session, so the entry may be "
                "another session's work")
    if sub == "worktree" and args[:1] == ["remove"] and ("--force" in args or "f" in short_flags(args[1:])):
        return "it deletes the worktree with its uncommitted changes"
    if sub == "reset" and "--hard" in flags and changed(where):
        return lose
    if sub in ("checkout", "restore") and not {"--ours", "--theirs"} & set(flags):
        if sub == "checkout" and ("--force" in flags or "f" in short_flags(flags)) and changed(where):
            return lose
        staged_only = (sub == "restore" and ({"--staged", "-S"} & set(flags) or "S" in short_flags(flags))
                       and not ({"--worktree", "-W"} & set(flags) or "W" in short_flags(flags)))
        if paths and not staged_only and changed(where, paths):
            return lose
    if sub == "switch" and ({"--force", "--discard-changes"} & set(flags) or "f" in short_flags(flags)) \
            and changed(where):
        return lose
    if sub == "clean" and not ({"--dry-run"} & set(flags) or "n" in short_flags(flags)):
        if {"x", "X"} & short_flags(flags):
            return "it deletes ignored files too, such as `.env`, which no commit holds"
        if ("--force" in flags or "f" in short_flags(flags)) and changed(where, paths, untracked=True):
            return "it deletes untracked files, which no commit holds"
    return None


for words in commands(command):
    why = reason(words)
    if why:
        print(f"Blocked `{' '.join(words)[:120]}`: {why}. Keep the work: commit it first (a WIP "
              "commit is fine), or ask the user to run the command.", file=sys.stderr)
        sys.exit(2)
PY
