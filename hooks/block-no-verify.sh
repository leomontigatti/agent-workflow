#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command` and the session's directory as `cwd`.
#
# Blocks `git commit` and `git push` with `--no-verify` (or commit's `-n`, alone or in a cluster
# such as `-nm`). The project's hooks are its checks: a hook that cannot run is a problem to
# report (the `implement` skill's step 6), never one to skip.
#
# Let by: a checkout whose real path is under the temp folder or `~/.cache/agent-scratch/`, when it
# is certain the command runs there (lib/place.py), and one the same line makes in a `mktemp -d`
# directory.

set -euo pipefail
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || { cat >/dev/null; exit 0; }

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"

python3 -I - "$input" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" <<'PY'
import json, os, sys
sys.path.insert(0, sys.argv[2])
from place import walk

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
SHORT_VALUES = {"commit": set("mFCct"), "push": set("o")}  # short flags whose value follows
LONG_VALUES = {
    "commit": {"--message", "--file", "--author", "--date", "--reuse-message", "--reedit-message",
               "--fixup", "--squash", "--template", "--cleanup", "--trailer", "--pathspec-from-file"},
    "push": {"--repo", "--push-option", "--receive-pack", "--exec"},
}


def judged(words, place):
    """The place the commit or push runs in, past git's `-C`."""
    rest, into = words[1:], []
    while rest[0] in ("-C", "-c"):
        into += [rest[1]] if rest[0] == "-C" else []
        rest = rest[2:]
    return place.within(into)


def skips(words):
    if len(words) < 2 or words[0] != "git":
        return False
    rest = words[1:]
    while rest and rest[0] in ("-C", "-c"):
        rest = rest[2:]
    if not rest or rest[0] not in ("commit", "push"):
        return False
    sub = rest[0]
    args = iter(rest[1:])
    for arg in args:
        if arg == "--":
            return False
        if arg == "--no-verify":
            return True
        if arg in LONG_VALUES[sub]:
            next(args, None)
        elif arg.startswith("-") and not arg.startswith("--"):
            for i, ch in enumerate(arg[1:]):
                if ch == "n" and sub == "commit":
                    return True
                if ch in SHORT_VALUES[sub]:
                    if i == len(arg) - 2:
                        next(args, None)
                    break
    return False


for words, place in walk(command, cwd):
    if not skips(words):
        continue
    place = judged(words, place)
    if not (place.fresh and not place.line.elsewhere or place.is_scratch()):
        print("Commit and push with the project's hooks running: drop --no-verify (or -n). When a "
              "hook cannot run on this machine, stop and tell the user, as the implement skill's "
              f"step 6 says.{place.note()}", file=sys.stderr)
        sys.exit(2)
PY
