#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command` and the session's directory as `cwd`.
#
# Blocks the git commands that throw away work no commit or reflog holds. Agent threads run in
# Full access, so nothing else stands between such a command and the user's uncommitted changes.
#
# Each command is blocked only when git shows it has work to lose: `reset --hard`, `checkout -f`,
# `switch -f` and `switch --discard-changes` with tracked changes, or an untracked file the target
# tracks; `checkout <paths>` and `restore <paths>` with changes under them that they overwrite
# (unstaged ones when they restore from the index); `clean` when `clean --dry-run` with the same
# flags lists a file. Always blocked: `stash drop` and `stash clear` (the stash stack is shared by
# every worktree and session) and `worktree remove --force`. Let by: `--ours` and `--theirs`
# (resolving a conflict) and `restore --staged` alone. A rev or a path is told apart as git does;
# `--pathspec-from-file` counts as the whole tree. The repo is the session's directory, moved by
# `cd`, `pushd` and `git -C`. Commands come from lib/commands.py, so text in quotes, comments and
# heredoc bodies is data.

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
# Options whose value is the next word: git's own, before the subcommand, and the subcommands'.
GLOBAL_VALUED = {"-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}
VALUED = {"-s", "--source", "-b", "-B", "--orphan", "--conflict", "-c", "-C", "--create",
          "--force-create", "-e", "--exclude", "--pathspec-from-file"}
LOSE = "it discards uncommitted changes that no commit or reflog holds"


def git(where, *args):
    """git's stdout as bytes, empty when it fails: a command git refuses loses nothing."""
    run = subprocess.run(["git", "-C", where, *args], capture_output=True)
    return run.stdout.strip() if run.returncode == 0 else b""


def short(flags):
    return {ch for f in flags if f.startswith("-") and not f.startswith("--") for ch in f[1:]}


def has(flags, long, letter=None):
    return any(f == long or f.startswith(long + "=") for f in flags) or (letter in short(flags))


def parse(args):
    """Flags, the values of valued flags, the words before `--` and the paths after it."""
    flags, values, words, paths, it, after = [], {}, [], [], iter(args), False
    for a in it:
        if after:
            paths.append(a)
        elif a == "--":
            after = True
        elif a.startswith("-") and a != "-":
            flags.append(a)
            if a in VALUED:
                values[a] = next(it, "")
            elif "=" in a:
                values[a.split("=", 1)[0]] = a.split("=", 1)[1]
        else:
            words.append(a)
    return flags, values, words, paths, after


def is_rev(where, word):
    return bool(git(where, "rev-parse", "--verify", "-q", word + "^{commit}"))


def tracked_changes(where, pathspecs=()):
    return bool(git(where, "status", "--porcelain", "--untracked-files=no", "--", *pathspecs))


def unstaged_changes(where, pathspecs=()):
    return bool(git(where, "diff", "--name-only", "--", *pathspecs))


def untracked_in(where, rev):
    """Whether an untracked file is one `rev` tracks, so switching to it overwrites the file."""
    untracked = set(git(where, "ls-files", "--others", "--exclude-standard", "--full-name", "-z").split(b"\0"))
    untracked.discard(b"")
    if not untracked:
        return False
    return bool(untracked & set(git(where, "ls-tree", "-r", "--full-tree", "--name-only", "-z", rev).split(b"\0")))


def reason(words, where):
    rest = words[1:]
    while rest and rest[0].startswith("-"):
        if rest[0] == "-C" and len(rest) > 1:
            where = os.path.join(where, os.path.expanduser(rest[1]))
        rest = rest[2:] if rest[0] in GLOBAL_VALUED | {"-C"} else rest[1:]
    if not rest:
        return None
    sub, args = rest[0], rest[1:]
    flags, values, plain, after_dash, dashed = parse(args)
    from_file = "--pathspec-from-file" in values

    if sub == "stash" and plain[:1] in (["drop"], ["clear"]):
        return ("the stash stack is shared by every worktree and session, so the entry may be "
                "another session's work")
    if sub == "worktree" and plain[:1] == ["remove"] and has(flags, "--force", "f"):
        return "it deletes the worktree with its uncommitted changes"
    if sub == "clean" and not has(flags, "--dry-run", "n") and git(where, "clean", "--dry-run", *args):
        if short(flags) & {"x", "X"}:
            return "it deletes untracked and ignored files (such as `.env`), which no commit holds"
        return "it deletes untracked files, which no commit holds"
    if sub == "reset" and "--hard" in flags:
        rev = plain[0] if plain else "HEAD"
        if tracked_changes(where) or untracked_in(where, rev):
            return LOSE
    if {"--ours", "--theirs"} & set(flags):
        return None
    if sub == "checkout":
        if dashed:
            rev, specs = (plain[0] if plain else None), after_dash
        elif plain and is_rev(where, plain[0]):
            rev, specs = plain[0], plain[1:]
        else:
            rev, specs = None, plain
        if specs or from_file:
            specs = [] if from_file else specs
            if tracked_changes(where, specs) if rev else unstaged_changes(where, specs):
                return LOSE
        elif has(flags, "--force", "f") and (tracked_changes(where) or untracked_in(where, rev or "HEAD")):
            return LOSE
    if sub == "switch" and (has(flags, "--force", "f") or "--discard-changes" in flags):
        target = plain[0] if plain else "HEAD"
        if tracked_changes(where) or untracked_in(where, target):
            return LOSE
    if sub == "restore":
        staged, worktree = has(flags, "--staged", "S"), has(flags, "--worktree", "W")
        if staged and not worktree:
            return None
        specs = [] if from_file else plain + after_dash
        if not specs and not from_file:
            return None
        source = values.get("-s") or values.get("--source")
        if tracked_changes(where, specs) if (source or staged) else unstaged_changes(where, specs):
            return LOSE
    return None


for words in commands(command):
    if words[:1] in (["cd"], ["pushd"]) and len(words) > 1 and words[1] != "-":
        cwd = os.path.join(cwd, os.path.expanduser(words[1]))
        continue
    why = reason(words, cwd) if words[:1] == ["git"] else None
    if why:
        print(f"Blocked `{' '.join(words)[:120]}`: {why}. Keep the work: commit it first (a WIP "
              "commit is fine), or ask the user to run the command.", file=sys.stderr)
        sys.exit(2)
PY
