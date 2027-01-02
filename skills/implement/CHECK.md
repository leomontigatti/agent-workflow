# Implement: validate and verify

Steps 3 and 4 of the `implement` skill ([SKILL.md](SKILL.md)), after step 2's build. Step 5
follows in [REVIEW.md](REVIEW.md).

## 3. Validate once at the end

When `docs/agents/validation.md` has a § Heavy, its commands leave the local list and run as the
CI job it names: follow [HEAVY.md](HEAVY.md) first, which also says when they run here instead.

Run `docs/agents/validation.md` § Before committing. Fix and re-run each command until it is
clean before moving to the next. Read a failure where the command prints it: output cut with
`tail` or `head` hides it.

When `docs/agents/validation.md` has a § Before review, run it next, once the list above is clean:
it holds the costly checks (a paid eval, a long replay) whose findings would otherwise arrive
after the review rounds. A command it routes to the user is asked for now, and step 5 starts once
every result is in; its results go to the reviewers with the diff. After a later fix, run again
only the checks whose subject the fix changed (for an eval, the prompt or the code it calls).

## 4. Verify what a user sees

Trace the original request through the last observable effect. For a migration establish that
effect on the old path first, asking about hidden handoffs. A saved row proves storage alone.
For a runbook replay the documented sequence from its stated starting state, using a dry run
for external effects. Report what you observed and exactly where verification stopped.

When the change alters anything a user sees or drives, prove it by `docs/agents/verification.md`:
launch, drive the flows its § Feature map names for the area (with the browser CLI § Drive names;
when it names none, with T3's preview as [PREVIEW.md](PREVIEW.md) says), and capture the
**after** on the same screen, data and account as the reference: the before, or the approved
variant, captured from a `git worktree add --detach` of `origin/prototype/<n>` beside the clone,
with its dependencies installed when its lockfile differs, and removed after. Clean up what you launched, then check that each
capture is still at its path: step 7 embeds it from there. A check you can run is
never handed to the user: run it and show the result. Skip this step for changes with no surface a
user reaches, and say so.

Next: read [REVIEW.md](REVIEW.md) to its last line.
