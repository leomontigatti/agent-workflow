#!/usr/bin/env bash
#
# Runs the two weekly reviews' workflow.ts in Node, through a link as T3 loads them, with stand-ins
# for the globals T3 gives them: which tick starts a review, what the gate's exit code does, and
# what a run hands back.

set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOME="$(mktemp -d)"
export HOME TZ=America/Argentina/Cordoba
trap 'rm -rf "$HOME"' EXIT

# Stand-in gates, each at the path and with the argument its real script takes. GATE is the exit code.
stand_in() {
  mkdir -p "$HOME/.agents/workflow/skills/$1/scripts"
  printf 'import os, sys\nsys.exit(int(os.environ["GATE"]) if sys.argv[1:] == ["%s"] else 10)\n' "$3" \
    >"$HOME/.agents/workflow/skills/$1/scripts/$2"
}
stand_in t3-update-review changes.py --gate
stand_in upstream-review upstreams.py gate

mkdir -p "$HOME/.t3/workflows"
for name in t3-update-review upstream-review; do
  ln -s "$repo/skills/$name/workflow.ts" "$HOME/.t3/workflows/$name.ts"
done

cat >"$HOME/run.mjs" <<'JS'
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";

const { Skipped, effect, kept, tick } = await import(pathToFileURL(process.argv[2]).href);
const agents = [];
T3.agent = (name, options) => effect(() => {
  agents.push(options);
  return { value: { reportPath: "report.md", prUrl: "pr/1", needsYou: ["merge it"] } };
});
for (const name of ["t3-update-review", "upstream-review"]) {
  await import(pathToFileURL(`${process.env.HOME}/.t3/workflows/${name}.ts`).href);
}
const skipped = (name, at) => assert.rejects(tick(name, at), Skipped);

process.env.GATE = "0";
await skipped("t3-update-review", "2026-12-28T12:59:00Z"); // Monday 9:59 in Córdoba
await skipped("upstream-review", "2026-12-28T13:59:00Z"); // Monday 10:59
assert.equal(kept.size, 0);

const first = await tick("t3-update-review", "2026-12-28T13:00:00Z"); // Monday 10:00
assert.deepEqual(first, { week: "2026-W53", reportPath: "report.md", prUrl: "pr/1", needsYou: ["merge it"] });
assert.equal(agents[0].project, `${process.env.HOME}/.t3/projects/agent-workflow`);
assert.match(agents[0].brief, /t3-update-review skill/);
await skipped("t3-update-review", "2026-12-28T14:00:00Z"); // the same week again

// One review's claim leaves the other's week open.
await tick("upstream-review", "2026-12-28T14:00:00Z");
assert.match(agents[1].brief, /upstream-review skill/);
assert.equal(agents.length, 2);

process.env.GATE = "10"; // nothing new
for (const name of ["t3-update-review", "upstream-review"]) await skipped(name, "2027-01-04T15:00:00Z");
assert.equal(agents.length, 2);
process.env.GATE = "0"; // and that week is spent
await skipped("t3-update-review", "2027-01-05T15:00:00Z");

process.env.GATE = "1"; // a gate that crashed cannot say there is nothing new
await tick("t3-update-review", "2027-01-14T01:00:00Z"); // the laptop slept until Wednesday
await tick("upstream-review", "2027-01-14T01:00:00Z");
assert.equal(agents.length, 4);

await tick("t3-update-review", "2027-01-18T15:00:00Z", "cut");
await tick("t3-update-review", "2027-01-18T15:01:00Z", "cut"); // a replayed run knows its own claim
await skipped("t3-update-review", "2027-01-18T16:00:00Z");
const over = await tick("t3-update-review", "2027-01-25T05:00:00Z", "cut"); // still, after its week ended
assert.equal(over.week, "2027-W03");
console.log("ok   each weekly review claims its week once and runs unless its gate says nothing is new");
JS

node --experimental-strip-types --no-warnings "$HOME/run.mjs" "$repo/tests/workflow_standins.mjs"
