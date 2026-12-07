#!/usr/bin/env bash
#
# PreToolUse hook (matcher: WebFetch), wired at user level by install.sh. Claude Code sends the
# URL as `tool_input.url`; Codex has no WebFetch tool, so there the skill's description does it.
#
# Sends an x.com or twitter.com link to the `reading-x-posts` skill: a direct fetch of one fails
# (403), and two sessions spent their first fetches learning that.

set -euo pipefail

url="$(jq -r '.tool_input.url // ""')"
if printf '%s' "$url" | grep -Eiq '^https?://([a-z0-9-]+\.)*(x|twitter)\.com([/?#:]|$)'; then
  echo "A direct fetch of an X link fails. Read it with the reading-x-posts skill (~/.agents/skills/reading-x-posts/SKILL.md)." >&2
  exit 2
fi
exit 0
