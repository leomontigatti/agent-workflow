#!/usr/bin/env bash
#
# Installs this repo as the user-level agent workflow, for Claude Code and Codex. Idempotent: a
# second run changes nothing. `--check` changes nothing and reports drift, exiting 1 when there
# is any.
#
#   ./install.sh           link everything, wire the hooks
#   ./install.sh --check   report what is missing, wrong or stale
#
# What goes where:
#
#   ~/.agents/workflow              -> this repo: the stable path skills, briefs and wrappers
#                                      name, whichever harness reads them
#   ~/.agents/skills/<name>         -> ~/.agents/workflow/skills/<name>
#                                      the one skills folder: Codex reads it directly
#   ~/.claude/skills/<name>         -> ~/.agents/skills/<name>
#                                      Claude Code reads only ~/.claude/skills, so each entry
#                                      there is a link into ~/.agents/skills
#   ~/.claude/agents/<name>.md      -> agents/claude/   Claude Code's user subagents
#   ~/.codex/agents/<name>.toml     -> agents/codex/    Codex's personal agents
#   ~/.t3/workflows/<skill>.ts      -> skills/<skill>/workflow.ts, a skill's T3 Labs workflow, when
#                                      T3 Code is on this machine
#   ~/.claude/settings.json hooks   the hooks/ scripts, merged into its "hooks" block
#   ~/.codex/hooks.json hooks       the same, in Codex's user hooks file
#
# A target that exists and is not this repo's link is a conflict: it is reported and left alone,
# never overwritten. Links into this repo whose source is gone are stale, and removed.

set -euo pipefail

repo="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
root_link="$HOME/.agents/workflow"
agents_skills="$HOME/.agents/skills"
claude_skills="$HOME/.claude/skills"
claude_agents="$HOME/.claude/agents"
codex_agents="$HOME/.codex/agents"
t3_workflows="$HOME/.t3/workflows"
claude_settings="$HOME/.claude/settings.json"
codex_hooks="$HOME/.codex/hooks.json"

check=false
case "${1:-}" in
  "") ;;
  --check) check=true ;;
  *) echo "usage: $0 [--check]" >&2; exit 64 ;;
esac

drift=0
note() { printf '%s\n' "$*"; }
drifted() { drift=1; note "$*"; }

for tool in jq python3; do
  command -v "$tool" >/dev/null 2>&1 || { echo "install.sh needs $tool" >&2; exit 1; }
done

# ours <path>: whether a link target is one this script makes.
ours() {
  [[ "$1" == "$repo"/* || "$1" == "$root_link"/* || "$1" == "$agents_skills"/* ]]
}

# link <source> <target>: make <target> a symlink to <source>.
link() {
  local src="$1" dst="$2"
  if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$src" ]; then
    return
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    if [ -L "$dst" ] && ours "$(readlink "$dst")"; then
      if $check; then drifted "WRONG    $dst -> $(readlink "$dst") (want $src)"; return; fi
      ln -sfn "$src" "$dst"; note "relinked $dst"; return
    fi
    drifted "CONFLICT $dst exists and is not this repo's link; left alone"
    return
  fi
  if $check; then drifted "MISSING  $dst -> $src"; return; fi
  mkdir -p "$(dirname "$dst")"
  # -T: when another run made the link since the checks above, ln fails rather than link inside it.
  if ln -sT "$src" "$dst" 2>/dev/null; then note "linked   $dst"; return; fi
  # The other run's link is this run's too. Anything else is ln's own error, and ends the install.
  [ "$(readlink "$dst" 2>/dev/null)" = "$src" ] || ln -sT "$src" "$dst"
}

# prune <dir>: remove links in <dir> that point into this repo at something that is gone.
prune() {
  local dir="$1" entry target
  [ -d "$dir" ] || return 0
  for entry in "$dir"/* "$dir"/.[!.]*; do
    [ -L "$entry" ] || continue
    target="$(readlink "$entry")"
    ours "$target" || continue
    [ -e "$entry" ] && continue
    if $check; then drifted "STALE    $entry -> $target"; continue; fi
    rm "$entry"; note "removed  $entry (stale)"
  done
}

# The hooks block both harnesses read, pointing at the scripts through the stable path.
hooks_json() {
  jq -n --arg dir "$root_link/hooks" '{
    SessionStart: [{hooks: [{type: "command", command: ($dir + "/check-tool-path.sh")},
                            {type: "command", command: ($dir + "/check-install.sh")},
                            {type: "command", command: ($dir + "/report-behind.sh")}]}],
    PreToolUse: [{matcher: "Bash", hooks: [{type: "command", command: ($dir + "/block-pkill-f.sh")},
                                            {type: "command", command: ($dir + "/block-sleep-poll.sh")},
                                            {type: "command", command: ($dir + "/block-push-default-branch.sh")},
                                            {type: "command", command: ($dir + "/block-no-verify.sh")},
                                            {type: "command", command: ($dir + "/block-destructive-git.sh")},
                                            {type: "command", command: ($dir + "/check-python-replace.sh")},
                                            {type: "command", command: ($dir + "/check-review-record.sh")},
                                            {type: "command", command: ($dir + "/keep-check-exit.sh")}]},
                 {matcher: "mcp__t3-code__pull_request_(create|update)",
                  hooks: [{type: "command", command: ($dir + "/check-review-record.sh")}]},
                 {matcher: "WebFetch", hooks: [{type: "command", command: ($dir + "/block-x-fetch.sh")}]}]
  }'
}

# wire_hooks <file>: merge hooks_json into the file's "hooks" block. Entries whose commands live
# under this repo's hooks/ are replaced; every other entry is kept as it was.
wire_hooks() {
  local file="$1" want current merged existed=false
  want="$(hooks_json)"
  if [ -f "$file" ]; then
    existed=true
    current="$(cat "$file")"
    jq -e . >/dev/null 2>&1 <<<"$current" || { drifted "CONFLICT $file is not valid JSON; left alone"; return; }
  else
    current='{}'
  fi
  merged="$(jq --argjson want "$want" --arg dir "$root_link/hooks/" '
    def ours: (.hooks // []) | any((.command? // "") | tostring | startswith($dir));
    .hooks = ((.hooks // {})
      | with_entries(.value |= map(select(ours | not)))
      | reduce ($want | keys[]) as $event (.; .[$event] = ((.[$event] // []) + $want[$event]))
      | with_entries(select(.value | length > 0)))' <<<"$current")"
  if [ "$(jq -S . <<<"$current")" = "$(jq -S . <<<"$merged")" ]; then
    return
  fi
  if $check; then drifted "HOOKS    $file is missing or has stale entries for $root_link/hooks"; return; fi
  mkdir -p "$(dirname "$file")"
  if $existed; then cp "$file" "$file.bak"; fi
  printf '%s\n' "$merged" >"$file.tmp" && mv "$file.tmp" "$file"
  if $existed; then note "wired    hooks in $file (previous copy: $file.bak)"; else note "wired    hooks in $file"; fi
}

link "$repo" "$root_link"

for dir in "$repo"/skills/*/; do
  name="$(basename "$dir")"
  link "$root_link/skills/$name" "$agents_skills/$name"
  link "$agents_skills/$name" "$claude_skills/$name"
done
prune "$agents_skills"
prune "$claude_skills"

for file in "$repo"/agents/claude/*.md; do
  link "$root_link/agents/claude/$(basename "$file")" "$claude_agents/$(basename "$file")"
done
for file in "$repo"/agents/codex/*.toml; do
  link "$root_link/agents/codex/$(basename "$file")" "$codex_agents/$(basename "$file")"
done
if [ -d "$HOME/.t3" ]; then
  for file in "$repo"/skills/*/workflow.ts; do
    [ -e "$file" ] || continue
    name="$(basename "$(dirname "$file")")"
    link "$root_link/skills/$name/workflow.ts" "$t3_workflows/$name.ts"
  done
fi
prune "$claude_agents"
prune "$codex_agents"
prune "$t3_workflows"

wire_hooks "$claude_settings"
wire_hooks "$codex_hooks"

if $check; then
  [ "$drift" -eq 0 ] && note "no drift"
  exit "$drift"
fi
[ "$drift" -eq 0 ] || { note "done, with conflicts above left alone"; exit 1; }
note "done"
