#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command`.
#
# Blocks `git commit` and `git push` with `--no-verify` (or commit's `-n`, alone or in a cluster
# such as `-nm`). The project's hooks are its checks: a hook that cannot run is a problem to
# report (the `implement` skill's step 6), never one to skip.

set -euo pipefail

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"

python3 -I - "$input" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" <<'PY'
import json, sys
sys.path.insert(0, sys.argv[2])
from commands import commands

command = (json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}").get("tool_input") or {}).get("command") or ""
VALUE_FLAGS = set("mFCct")  # commit's short flags whose value follows


def skips(words):
    if len(words) < 2 or words[0] != "git":
        return False
    rest = words[1:]
    while rest and rest[0] in ("-C", "-c"):
        rest = rest[2:]
    if not rest or rest[0] not in ("commit", "push"):
        return False
    args = iter(rest[1:])
    for arg in args:
        if arg == "--":
            return False
        if arg == "--no-verify":
            return True
        if rest[0] == "commit" and arg.startswith("-") and not arg.startswith("--"):
            for i, ch in enumerate(arg[1:]):
                if ch == "n":
                    return True
                if ch in VALUE_FLAGS:
                    if i == len(arg) - 2:
                        next(args, None)
                    break
    return False


if any(skips(w) for w in commands(command)):
    print("Commit and push with the project's hooks running: drop --no-verify (or -n). When a hook "
          "cannot run on this machine, stop and tell the user, as the implement skill's step 6 says.",
          file=sys.stderr)
    sys.exit(2)
PY
