# Implement: commit, PR and the final report

Steps 6 and 7 of the `implement` skill ([SKILL.md](SKILL.md)), after step 5's review in
[REVIEW.md](REVIEW.md), and the final report every run ends with.

## 6. Commit

Commit to the current branch when the run started from an issue, or the user asked for a commit or
a PR; otherwise report the result and leave the tree for the user. An explicit request from the
user not to commit overrides this. Conventional-commit subject and body, in the code language
`AGENTS.md` sets. When the change builds what an ADR or a README says is not built yet, update
that line before the run ends.

A commit runs the project's hooks. When one cannot run (a missing tool, a crash before it
starts), end the turn, leave the checkout as it is, and tell the user the work is uncommitted
and why; then wait for their direction. Commit with the hooks running, never with `--no-verify`.

## 7. Open the PR and hand it off

**Screens are approved before the PR.** When step 4 captured a reference and an after, show them
to the user. An after that matches its approved variant was approved at the pick: show the pair
and go on. Any other pair, a before included, ends the turn on the question, with what step 4 launched already stopped:
in a T3 thread, embed each image by its absolute path in the reply; elsewhere, list the paths. An adjustment the
user asks for is a change like any other: steps 2 to 6 again, then show the new after. The
approval holds until a later commit changes what a captured screen shows; then show it again.
Done when every captured screen matches its approved variant or the user has approved it, or
step 4 captured none. The images stay
in the thread: the PR carries none.

When the run started from an issue or the user asked for a PR: open it ready for review (never a
draft; a PRD run under `implement-spec` keeps its PR a draft until the last slice lands) with a
body written by following the `pr` skill, carrying its closing line. In T3, open it with
`pull_request_create` (`title`, `body`, and `base` when it is not the default branch), which
pushes the branch, opens the PR and links it to the thread in one call; outside T3, push and run
`gh pr create --body-file <file>`. Before opening it, write the body to a file
and run `python3 -I <this-skill-dir>/scripts/review.py check --body <file> --title <title>`: open the PR only
once it prints `review record: ok`, so the record's check never goes red on a PR already called
ready (a hook runs the same check on `gh pr create` and `pull_request_create`). A `fix:` PR that changes no test carries a line of its own, `No regression test: <reason>`,
or the check fails. The check reads only that a reason is there; write one that names what the fix
touched and how it was checked (`copy only; read on the rendered page`). An issue is the unit of work here, so a run that starts from one ends in the PR
that closes it unless the user says otherwise.
Done when the PR is open: `pull_request_create` returns its URL, or `gh pr view` shows it.

Then follow the `babysit-pr` skill: this session judges the review rounds and merges the PR when
the merge is the agent's, and T3's `watch_pull_request` (or, outside T3, a background
`gh pr checks --watch`) does the waiting, so the session wakes only when a round needs it. Stop only at the
skill's report.

## The final report

What needs the user first: every **ask**, one bullet each however many there are, with the call,
your pick, the evidence behind it, its risk (a low one too) and its link when there is one, so the
user can decide from the report alone; then every check you could not run and why, and every
§ Heavy command with where it ran, its commit and its result ([HEAVY.md](HEAVY.md)). Then what
changed, with every reversible choice you made in the user's place (the seams first, when the
ticket named none), then what was found, each **drop** as its one line. Label each claim about behaviour **measured** (you ran it: paste the
failing-then-passing output), **inferred** (from reading the code: give the `file:line`) or
**guess**.
