#!/usr/bin/env bash
#
# SessionStart hook, wired at user level by install.sh for Claude Code and Codex. Both harnesses
# add a SessionStart hook's `hookSpecificOutput.additionalContext` to the session's context.
#
# Fetches the session's repo and says how far its checkout is behind the remote default branch,
# so a session merges it in before it reads a project file (THREADS.md, "Make the checkout
# current"). Silent when the checkout is current, offline, or not in a repo with an origin.

set -uo pipefail

cwd="$(jq -r '.cwd // empty' 2>/dev/null)"
cd "${cwd:-$PWD}" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0
git remote get-url origin >/dev/null 2>&1 || exit 0
timeout 15 git fetch -q origin 2>/dev/null || exit 0
default="$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)" || exit 0
behind="$(git rev-list --count "HEAD..$default" 2>/dev/null)" || exit 0
[ "${behind:-0}" -gt 0 ] || exit 0

message="This checkout is $behind commit(s) behind $default: merge $default in before reading any project file, or, in a read-only thread, read each one as \`git show $default:<path>\` (THREADS.md, \"Make the checkout current\")."
jq -cn --arg m "$message" '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $m}}'
