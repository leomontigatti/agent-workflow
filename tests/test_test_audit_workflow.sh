#!/usr/bin/env bash
#
# Runs skills/test-audit/workflow.ts in Node with stand-ins for the globals T3 hands a workflow
# file: which tick starts a run, which projects get an audit, and what a failure does to the rest.

set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOME="$(mktemp -d)"
export HOME TZ=America/Argentina/Cordoba
trap 'rm -rf "$HOME"' EXIT

# The stand-in gate: mirana is due, clockwerk only once CLOCKWERK_DUE is set, underthing's gate
# crashes.
scripts="$HOME/.agents/workflow/skills/test-audit/scripts"
mkdir -p "$scripts"
cat >"$scripts/window.py" <<'PY'
import json, os, sys
name = sys.argv[sys.argv.index("--project") + 1].rsplit("/", 1)[1]
if name == "underthing":
    sys.exit("no network")
print(json.dumps({"due": name == "mirana" or "CLOCKWERK_DUE" in os.environ, "lines": 7, "why": "7 lines"}))
PY

cat >"$HOME/run.mjs" <<'JS'
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";

const { Skipped, effect, kept, tick: start } = await import(pathToFileURL(process.argv[3]).href);
let audits = [];
let slept = 0;
let failing = null;
T3.agent = { try: (name, options) => effect(() => {
  audits.push(options.project.split("/").pop());
  return name === failing ? { outcome: "failed", reason: "timeout" }
    : { outcome: "done", value: { prUrl: `pr/${name}`, summary: "1 deleted" } };
}) };
T3.sleep = () => effect(() => { slept += 1; });

await import(pathToFileURL(process.argv[2]).href);
const tick = (now) => {
  audits = [];
  slept = 0;
  return start("test-audit", now);
};
const skipped = (at) => assert.rejects(tick(at), Skipped);

await skipped("2026-12-28T13:59:00Z"); // Monday 10:59 in Córdoba
assert.equal(kept.size, 0);

const first = await tick("2026-12-28T14:00:00Z"); // Monday 11:00
assert.equal(first.week, "2026-W53");
assert.deepEqual(audits, ["mirana"]);
assert.match(first.report[1].note, /^no audit: 7 lines/);
assert.match(first.report[2].note, /^no audit: window.py failed: no network/);
assert.equal(slept, 2); // underthing's gate got its retries
assert.equal(first.report[0].prUrl, "pr/audit-mirana");

await skipped("2026-12-28T15:00:00Z"); // the same week again
await skipped("2027-01-03T20:00:00Z"); // its Sunday

failing = "audit-mirana";
process.env.CLOCKWERK_DUE = "1";
const late = await tick("2027-01-07T01:00:00Z"); // the laptop slept until Wednesday
assert.equal(late.week, "2027-W01");
assert.match(late.report[0].note, /^audit failed: timeout/);
assert.deepEqual(audits, ["mirana", "clockwerk"]);
assert.equal(late.report[1].prUrl, "pr/audit-clockwerk"); // a failed audit stops no other
console.log("ok   the test-audit workflow claims its week once and audits what is due");
JS

node --experimental-strip-types --no-warnings "$HOME/run.mjs" "$repo/skills/test-audit/workflow.ts" \
  "$repo/tests/workflow_standins.mjs"
