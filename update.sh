#!/usr/bin/env bash
#
# Brings this clone to the newest release and installs it: the user runs it to update the laptop,
# and a session may run it at its start (the user's instructions say when).
#
#   ./update.sh
#
# The newest release is the highest `vX.Y.Z` tag, so a commit on `main` reaches a project only
# once a tag is on it. An origin that cannot be reached is reported and the newest tag already
# here is used: the update does not fail on it. A checkout with uncommitted changes is someone's
# work, and is refused and left alone. Two runs at once take turns: a run waits for the one
# before it to finish its install.

set -euo pipefail

# The whole script is read before any of it runs: the checkout below may replace this file.
main() {
  cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
  # Held on a descriptor install.sh inherits, so the lock lasts until the install ends.
  exec 9>"$(git rev-parse --git-dir)/update.lock"
  flock 9
  if ! git diff --quiet HEAD; then
    echo "update.sh: $(pwd) has uncommitted changes; left alone" >&2
    exit 1
  fi
  git fetch -q --tags origin || echo "update.sh: could not reach origin; using the newest tag already here" >&2
  local tag
  tag="$(git tag --list --sort=-v:refname | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | head -n 1 || true)"
  if [ -z "$tag" ]; then
    echo "update.sh: no release tag in $(pwd)" >&2
    exit 1
  fi
  git checkout -q --detach "$tag"
  echo "workflow at $tag"
  exec ./install.sh
}

main "$@"
