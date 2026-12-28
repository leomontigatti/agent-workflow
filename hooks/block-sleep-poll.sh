#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command`.
#
# Blocks a foreground `sleep` of 30 s or more followed by a read of a file or a task's output: it
# holds the turn to poll work whose end the harness announces. A call sent with
# `run_in_background` is let by, since a detached wait blocks nothing.
#
# It runs on every Bash call, so what it cannot follow it lets by: an open quote, a duration held in
# a variable, a `&` after the sleep. A call that does something before it sleeps may be waiting to
# see the effect (a server it started, a message it sent), so it is blocked only for reading a
# task's output.

set -euo pipefail
input="$(cat)"
# Most calls never sleep: leave before starting Python.
case "$input" in *sleep*) ;; *) exit 0 ;; esac
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || exit 0

# Exit 2 blocks the call. Any other failure lets it by.
code=0
# shellcheck disable=SC2016 # the backticks are Python's
message="$(printf '%s' "$input" | python3 -I -c '
import json, re, sys
sys.path.insert(0, sys.argv[1])
from commands import ASSIGNMENT, PREFIXES, sequence

LIMIT = 30
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
READERS = {"cat", "tail", "head", "grep", "egrep", "rg", "sed", "awk", "jq", "wc", "less"}
# Of those, the ones whose first operand is a pattern or a program, not a file.
SCRIPTED = {"grep", "egrep", "rg", "sed", "awk", "jq"}
# What may come before the sleep of a call that only polls.
LOOKS = READERS | {"cd", "echo", "printf", "date", "ls", "ps", "pgrep", "test", "[", "[[", "true", ":",
                   "for", "done", "fi"}
TASK_OUTPUT = re.compile(r"/tasks/[^/]+\.output$")
REDIRECTION = re.compile(r"[0-9&]*[<>]")


def bare(words):
    words = list(words)
    while words and (words[0] in PREFIXES or ASSIGNMENT.match(words[0])):
        words.pop(0)
    return words


def seconds(words):
    """How long a `sleep` lasts, 0 when a variable holds it."""
    total = 0
    for word in words[1:]:
        match = re.fullmatch(r"(\d+\.?\d*|\.\d+)([smhd]?)", word)
        if not match:
            break
        total += float(match[1]) * UNITS[match[2] or "s"]
    return total


def edits(words):
    """Whether a command changes a file: `sed -i`, or output sent anywhere but /dev/null."""
    if words[0] == "sed" and any(re.match(r"-[nEr]*i|--in-place", w) for w in words):
        return True
    for word, after in zip(words, words[1:] + [""]):
        match = re.fullmatch(r"(?:\d*|&)>[>|]?(.*)", word)
        if match and not match[1].startswith("&") and (match[1] or after) != "/dev/null":
            return True
    return False


def files(words):
    """The files a command prints, none for `cat > notes.md` or `sed -i`."""
    if words[0] not in READERS or edits(words):
        return []
    operands, redirected = [], None
    for word in words[1:]:
        match = REDIRECTION.match(word)
        if redirected:
            word = redirected + word
            redirected = None
        elif match and word.endswith((">", "<")):
            redirected = word
            continue
        if word.startswith("<"):
            operands.append(word[1:])
        elif not word.startswith("-") and not REDIRECTION.match(word):
            operands.append(word)
    named = any(re.match(r"-[a-zA-Z]*[ef]$|--(regexp|file|expression)", w) for w in words[1:])
    return operands[1:] if words[0] in SCRIPTED and not named else operands


data = json.load(sys.stdin)["tool_input"]
seq = None if data.get("run_in_background") else sequence(data["command"])
slept = acted = False
found = False
link = None
inner = []  # the scopes that are a `$( )` or `<( )`, whose output is an argument and is not shown
for i, (words, op, scope) in enumerate(seq or []):
    if op == "(" and words and words[-1].endswith(("$", "<", ">")):
        inner.append(seq[i + 1][2])
    argument = any(scope[:len(s)] == s for s in inner)
    words = bare(words)
    if argument:
        acted |= bool(words) and not slept and (words[0] not in LOOKS or edits(words))
    elif words and not slept:
        slept = words[0] == "sleep" and op != "&" and seconds(words) >= LIMIT
        acted |= op == "&" or words[0] not in LOOKS | {"sleep"} or edits(words)
    elif slept and op == "&":
        sys.exit(0)
    elif words and link not in ("|", "|&"):
        read = files(words)
        found |= any(TASK_OUTPUT.search(f) for f in read) if acted else bool(read)
    link = op
if found:
    print("Do not `sleep` in the foreground to poll background work: this call holds the turn and nothing in it ran. "
          "A background task wakes you when it ends, so call `t3_background_wait` with its task ID (skip that call "
          "where the tool is absent) and end your turn. For something no task tracks, send the wait itself with "
          "`run_in_background: true`.")
    sys.exit(2)
' "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" 2>/dev/null)" || code=$?
if [ "$code" -eq 2 ]; then
  printf '%s\n' "$message" >&2
  exit 2
fi
exit 0
