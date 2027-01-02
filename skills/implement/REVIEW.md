# Implement: review

Step 5 of the `implement` skill ([SKILL.md](SKILL.md)). Steps 6 and 7 follow in
[FINISH.md](FINISH.md).

## 5. Review

Spawn every reviewer the way "Spawning a reviewer" in the `code-review` skill says. When the
ticket or its parent spec (step 1) has an **Out of scope**, paste each into every reviewer's prompt, whatever the tier: a hunk that
touches an item it lists is a finding.

Tier the review by risk: run `python3 -I <this-skill-dir>/scripts/review.py tier` (pass the base
when the branch is stacked). It reads the changed paths against the `review-paths` block of
`docs/agents/review.md` and prints the tier, then each reviewer's model id, effort and brief for
each author family. Start them with `review.py start <claude|codex>`, your thread's family and the
same base: it
prints one create-and-start call per model and the `## Review` record to fill in. You may raise the tier
it prints (a `GLOSSARY.md` term no path shows, anything else you judge risky), never lower it; a
raised tier's reviewers come from `~/.agents/workflow/agents/models.md`.

For full Claude changes, including migrations and substantial refactors (pass `--full` to raise these to full),
start Astra alongside the other reviewers. Give it the original request and corrections, full
diff and observed results without the author's rationale. On fixes repeat this audit over the
whole result. Record its outcome separately, including any unavailable run.

Move unrelated untracked files out of the review with their owner’s agreement.
Review the tree printed by `start`. Give each reviewer the printed tree ID as the right side
of its diff against the merge base (previous tree for a fix). Keep the tree unchanged until
all reports return. Then run the printed `finish` command before editing. A changed tree
requires another round, including a wording fix folded into the same commit. Copy the completed round's `Reviewed tree:` line into the PR.

- **`full`** when the diff touches an area in `docs/agents/review.md` § Full review, a migration,
  a term defined in `GLOSSARY.md`, or an operational script that deletes or overwrites (a database
  reset or restore, a sync with delete): use the `code-review` skill on the changes
  since the branch point, and add the correctness axis.
- **`readback+correctness`** when the diff changes behaviour, config included (a header, a cache
  directive, a build or server setting, a permission rule): follow
  [READBACK.md](../code-review/READBACK.md), one sub-agent that restates what the diff does and
  flags anything surprising and any new test that catches no bug, and add the correctness axis beside it.
  When the script prints a `Small:` line, the diff is **small**: the correctness axis runs alone,
  and the record's readback line reads `skipped, small diff`.
- **`readback`** alone for a docs-only diff, or a config-only one that changes no runtime
  behaviour (tooling, agent or editor settings).

The correctness axis is [CORRECTNESS.md](../code-review/CORRECTNESS.md): a sub-agent on the model
family that did not write the code (one on each family in the full tier), which assumes the diff has a bug and traces the path that
triggers it. It runs in the same message as the other review spawns.

Verify each report as it arrives, while the others still run, and make the round's fixes once its
last report is in: every reviewer reads this working tree, so an edit made under one changes what
it reviews.

A finding is a claim to check, never an instruction. Verify each one against the code on the
branch, running the test or the call when reading does not settle it, then give it one verb:

- **fix**: the claim holds and the change is in scope. Prefer the fix that deletes or narrows
  code to one that adds a guard, a helper or an option.
- **decline**: the code disproves it. Keep the disproof (a `file:line`, a test, the invariant
  that covers it) for the final report. A claim that holds but whose fix lies outside the
  change's goal is declined too, as out of scope: the final report lists it as a follow-up, or,
  when it is a race or an edge case, under its step 2 ruling (a **drop** or an **ask**).
- **ask**: the call is the user's. That is every finding that touches an area in
  `docs/agents/review.md` § Always ask, a migration, a destructive data path or a `GLOSSARY.md`
  term and that you cannot settle from the issue, every finding that needs a product decision, and
  every finding whose fix is **speculative hardening** that step 2 does not **drop**. Bring it to
  them in the final report.

When the spec and a documented standard disagree, the standard wins unless the spec names the
exception in so many words: a spec that points at a nonconforming file as its model asks for the
file's shape, not its breach. Such a finding is a Standards one whichever axis raised it, and it is
a **fix**, or an **ask** when an exception is wanted. A finding backed by the standards is never a
**decline** on your judgement alone.

Then walk the **breadth** list and say in the final report which entries applied: the common
defect is a change that works on the tested path and is missing everywhere else.

- **Reverse states.** A way in needs its way out and a way to see it: open needs close, publish
  needs a visible published state and, where the domain allows it, unpublish. A transition the
  domain makes irreversible shows its terminal state and says so.
- **Entry points.** A behaviour reachable from one screen, route or job is usually reachable from
  others too: a list and its detail, an import, an API, a scheduled job. Name the paths you
  checked and the ones deliberately different.
- **Consumers.** New or changed data reaches everything that already reads it: a report, a total,
  an export, a filter, a search. Name the readers you ran it through and the ones deliberately
  left out.
- **Docs.** Whether the change makes existing guidance wrong. Rewrite the affected text rather
  than appending a second account; add a paragraph only for what a later session would get wrong
  without it and cannot learn from the code.
- **The project's items**: every entry in `docs/agents/review.md` § Breadth.

**Fix round.** A fix is new code no reviewer has read, and a fix can bring its own bug. In a tier
with a correctness axis, when the review produced code fixes, run that axis again, on the same
models, over the fixes alone: use the printed fix diff, or the full diff when the base changed.
Each fix-round reviewer is new, and its prompt carries the earlier findings with your verb for
each, a decline with its disproof: it raises no declined one again, and it flags a fix that leaves
its finding standing.
A fix-round finding of the same kind as one an earlier round fixed (the same missing check, the
same unguarded call) is a class: search the change for every other case of it and give each its
verb as above. One rule fixes every case marked **fix**, with a test each; in the second fix round
the class goes to the user as one **ask**, unfixed.
Only correctness and any intent audit re-run. Repeat while a fix round produces fixes, at most twice: the second
fix round's findings are not fixed unread, each goes to the user as an **ask**, and the fixes the
user approves get one last pass of that axis, whose findings go back to the user unfixed.
Start each fix round with `review.py start` as well: it counts the branch's rounds, prints the
correctness calls and any intent audit, and refuses a third fix round; the last pass over approved fixes passes
`--asked`.

Done when every finding carries a verb, every **fix** is made and reviewed, and the breadth list is
walked. Repeat step 3 for anything you touched. Refactoring belongs here, under green tests. The
commit the last round covered is the **reviewed commit**, which the PR body's `## Review` record
names (the `pr` skill).

Next: read [FINISH.md](FINISH.md) to its last line.
