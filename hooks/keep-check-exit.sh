#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command` and the session's directory as `cwd`.
#
# Keeps the failure of a check whose output is piped. `pnpm check | tail` exits with tail's 0, so a
# failed check reads as a pass. A check is a package script named `check*` or `test*`, `vp check`,
# `vp test`, `cargo test` or `cargo clippy`.
#
#   - A call that pipes a check runs with `set -o pipefail` put before it.
#   - pipefail does not stop `check | tail; git commit`: a commit, push, or PR created or merged
#     after a piped check that no `&&` ties to it is refused.
#   - A direct `vp test` is refused where scripts/test-lock.sh exists: it skips the machine's lock.
#
# It runs on every Bash call, so what it cannot follow it lets by: an open quote, a directory held
# in a variable, a check in a block or subshell before the commit, or any test, `||`, `exit` or
# block between the two, which may be the caller reading the status itself. A piped `check:fix`
# holds no commit back: it is the fixer, not the gate. A call that also acts on the status of
# another pipe `head` or `grep -q` closes early runs unchanged, since pipefail would flip it.
#
# Both harnesses run a command rewritten through `updatedInput`. Codex takes it only with
# `permissionDecision: "allow"`; Claude Code needs no decision, and there "allow" would also skip
# the user's permission prompt, so only Codex (the one that sends `turn_id`) gets it.

set -euo pipefail
input="$(cat)"
# Most calls name no check: leave before starting Python.
case "$input" in *check* | *test* | *clippy*) ;; *) exit 0 ;; esac
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || exit 0

file="$(mktemp 2>/dev/null)" || exit 0
trap 'rm -f "$file" "$file.err"' EXIT
printf '%s' "$input" >"$file"

# Exit 2 blocks the call. Any other failure lets it by.
code=0
python3 -I - "$file" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" 2>"$file.err" <<'PY' || code=$?
import json, os, re, sys
sys.path.insert(0, sys.argv[2])
from commands import ASSIGNMENT, PREFIXES, sequence

data = json.loads(open(sys.argv[1], encoding="utf-8").read())
tool_input = data["tool_input"]
command = tool_input["command"]
seq = sequence(command)
if seq is None:
    sys.exit(0)
# Line breaks after `|`, `&&` or `||` separate nothing, however many blank or comment lines follow.
tokens, seq = seq, []
for part in tokens:
    if part[0] or part[1] != "\n" or not seq or seq[-1][1] not in ("|", "|&", "&&", "||"):
        seq.append(part)

CHECK = re.compile(r"(check|test)")
RUNNERS = {"pnpm", "npm", "yarn", "bun", "npx", "pnpx", "bunx"}
DIR_FLAGS = {"-C", "--dir", "--prefix", "--cwd"}
VALUED = DIR_FLAGS | {"--filter", "-F"}
OPENERS = {"if", "while", "until", "for", "case", "select", "{"}
CLOSERS = {"fi", "done", "esac", "}"}
# Commands that may read the check's status, or end the call on it.
GATES = {"[", "[[", "test", "exit", "return"}


def bare(words):
    """The words from the program on: no assignments, no wrapper such as `sudo` or `timeout 60`."""
    words = list(words)
    while words:
        if words[0] in PREFIXES or ASSIGNMENT.match(words[0]):
            words.pop(0)
        elif words[0] in ("timeout", "nice"):
            wrapper = words.pop(0)
            while words and words[0].startswith("-"):
                if words.pop(0) in ("-k", "-s", "-n") and words:
                    words.pop(0)
            if wrapper == "timeout":
                words = words[1:]
        else:
            break
    return words


def classify(words):
    """(is a check, is a direct `vp test` in the call's directory)."""
    words, direct = bare(words), True
    if len(words) > 2 and words[0] in ("sh", "bash") and os.path.basename(words[1]) == "test-lock.sh":
        words, direct = words[2:], False
    if not words:
        return False, False
    name, rest = os.path.basename(words[0]), words[1:]
    if name in RUNNERS:
        while rest and (rest[0].startswith("-") or rest[0] in ("run", "exec", "x", "dlx")):
            flag = rest.pop(0)
            if flag.split("=")[0] in DIR_FLAGS:
                direct = False
            if flag in VALUED:
                rest = rest[1:]
        if not rest or rest[0] != "vp":
            return bool(rest and CHECK.match(rest[0])), False
        name, rest = "vp", rest[1:]
    if name == "vp":
        if rest[:1] == ["run"]:
            return bool(rest[1:] and CHECK.match(rest[1])), False
        runs = rest[:1] == ["test"] and not {"--help", "-h", "--version"} & set(rest)
        return rest[:1] in (["check"], ["test"]), direct and runs
    if name == "cargo":
        while rest and rest[0].startswith(("+", "-")):
            rest = rest[1:]
        return rest[:1] in (["test"], ["clippy"]), False
    return False, False


def publishes(words):
    words = bare(words)
    if words[:1] == ["git"]:
        rest = words[1:]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in ("-C", "-c") else rest[1:]
        if rest[:1] == ["commit"]:
            return not {"--dry-run", "--short", "--porcelain", "--long"} & set(rest)  # each only previews
        return rest[:1] == ["push"] and not any(re.match(r"--dry-run$|-[a-z]*n", w) for w in rest)
    return words[:3] in (["gh", "pr", "create"], ["gh", "pr", "merge"])


def lock_root(path):
    """The directory at or above path, inside its repository, that has scripts/test-lock.sh."""
    while path:
        if os.path.isfile(os.path.join(path, "scripts/test-lock.sh")):
            return path
        parent = os.path.dirname(path)
        if parent == path or os.path.exists(os.path.join(path, ".git")):
            return None
        path = parent
    return None


def refuse(message):
    print(message, file=sys.stderr)
    sys.exit(2)


kinds = [classify(words) for words, _, _ in seq]

# Direct `vp test`, in the directory each `cd` leaves its scope in; None is one not known.
dirs = {(): data.get("cwd")}
before = [None] + [op for _, op, _ in seq]
for (words, _, scope), (_, direct), link in zip(seq, kinds, before):
    here = next(dirs[scope[:n]] for n in range(len(scope), -1, -1) if scope[:n] in dirs)
    words = bare(words)
    if words[:1] in (["cd"], ["pushd"], ["popd"]):
        target = os.path.join(here or "", os.path.expanduser(words[1])) if len(words) == 2 else ""
        dirs[scope] = os.path.normpath(target) if os.path.isabs(target) and os.path.isdir(target) else None
    root = lock_root(here) if direct and link != "||" else None  # after `cd x ||`, `cd` failed
    if root:
        try:
            scripts = json.load(open(os.path.join(root, "package.json"), encoding="utf-8"))["scripts"]
        except (OSError, ValueError, KeyError):
            scripts = {}
        names = ", ".join(f"`pnpm {s}`" for s in scripts if s.startswith("test:")) or "the `pnpm test:*` scripts"
        refuse("A direct `vp test` skips the lock that queues this machine's test runs. Run one of "
               f"{names}, with the same file arguments, or `sh scripts/test-lock.sh vp test ...` from {root}.")

# How deep in `if`, loops and `{ }` each command starts, and whether it is itself part of a block.
depth, blocks = 0, []
for words, _, _ in seq:
    start = depth
    for word in words:
        if word in OPENERS:
            depth += 1
        elif word in CLOSERS:
            depth -= 1
        elif word not in PREFIXES:
            break
    blocks.append(bool(start or depth))


def piped(i):
    """Whether command i's output, or that of a subshell around it, goes into a pipe."""
    if seq[i][1] in ("|", "|&"):
        return True
    for n in range(len(seq[i][2])):
        outer = seq[i][2][:n]
        after = next((op for _, op, scope in seq[i + 1:] if scope == outer), None)
        if after in ("|", "|&"):
            return True
    return False


def closes_early(words):
    words = bare(words)
    return words[:1] == ["head"] or (words[:1] in (["grep"], ["egrep"], ["rg"]) and any(
        re.match(r"--(quiet|silent|max-count)|-[a-zA-Z]*[qm]", w) for w in words[1:]))


def misread(errexit):
    """Whether the call acts on the status of another pipe that `head` or `grep -q` closes early:
    pipefail turns its success into 141, so `! git diff | grep -q secret && ...` would go on."""
    i = 0
    while i < len(seq):
        end = i
        while seq[end][1] in ("|", "|&") and end + 1 < len(seq):
            end += 1
        if not any(check for check, _ in kinds[i:end + 1]) and any(closes_early(w) for w, _, _ in seq[i + 1:end + 1]):
            if errexit or seq[end][1] in ("&&", "||") or {"if", "elif", "while", "until", "!"} & set(seq[i][0][:2]):
                return True
        i = end + 1
    return False


def untied(i, errexit):
    """Whether a commit, push or PR follows the pipeline command i is in, whatever it returned.
    `set -e` ends the call on a failed pipeline, except on the left of `&&` or `||`."""
    fixer = any(re.match(r"check\S*:fix$", w) for w in seq[i][0])  # it changes files, the check comes after
    if fixer or seq[i][1] not in ("|", "|&") or seq[i][2] or blocks[i]:
        return False
    end = next(k for k in range(i, len(seq)) if seq[k][1] not in ("|", "|&"))
    if errexit and seq[end][1] not in ("&&", "||"):
        return False
    tied, link = True, "|"
    for k in range(i + 1, len(seq)):
        words, op, scope = seq[k]
        if link == "||" or scope or blocks[k] or op == "(":
            return False
        if link in (";", "\n", "&"):
            tied = False
        plain = bare(words)
        if plain and (plain[0] in GATES or plain[0].startswith("((")):
            return False
        if plain[:1] in (["cd"], ["pushd"]) and "$" in "".join(plain[1:]):
            return False  # a directory not known: it may be another repository
        if not tied and publishes(words):
            return True
        link = op
    return False


pipefail = errexit = strict = needs = False
for i, (words, _, scope) in enumerate(seq):
    plain = bare(words)
    if "--" in plain:
        plain = plain[:plain.index("--")]
    if plain[:1] == ["set"] and not scope:
        if "pipefail" in plain:
            pipefail = True  # on or off, the caller chose
        if any(re.match(r"-[a-z]*e", w) for w in plain[1:]) or plain[1:3] == ["-o", "errexit"]:
            errexit = strict = True
        elif any(re.match(r"\+[a-z]*e", w) for w in plain[1:]) or plain[1:3] == ["+o", "errexit"]:
            errexit = False
    if not kinds[i][0] or not piped(i):
        continue
    if untied(i, errexit):
        refuse("This commits, pushes or opens or merges a PR whatever the piped check returned: `;` and a "
               "new line do not stop on a failure. Join every step from the check to it with `&&` "
               "(`pnpm check | tail && git add -A && git commit ...`; pipefail is set for you).")
    needs |= not pipefail

if needs and not misread(strict):
    output = {
        "hookEventName": "PreToolUse",
        "updatedInput": {**tool_input, "command": "set -o pipefail; " + command},
        "additionalContext": "A hook ran this with `set -o pipefail`, so a failed check fails its pipe. On a check "
                             "that passed, `grep` still exits 1 when nothing matches, and 141 means `head` closed the pipe.",
    }
    if "turn_id" in data:
        output["permissionDecision"] = "allow"
    print(json.dumps({"hookSpecificOutput": output}))
PY
if [ "$code" -eq 2 ]; then
  cat "$file.err" >&2
  exit 2
fi
exit 0
