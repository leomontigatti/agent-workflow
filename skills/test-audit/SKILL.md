---
name: test-audit
description: "Audit the tests a project gained since the last audit and open a PR that deletes the low-signal ones. Use when the weekly test audit runs, or when asked for a test audit."
---

A suite grows one reasonable test at a time, and most of the growth is tests that cannot name the
bug they catch. This audit reads only the tests added or grown since the last audit, judges each
against the test rules, and opens one PR that deletes, folds or rewrites the **low-signal** ones
and retitles the **overstated** ones. The user's merge is the verdict: a test the user wants kept is
restored on the PR, or the PR is closed.

It runs in a fresh thread on the project, from the default branch. It reads
the whole window and edits only test files.

## The rules

A test is judged by the bar the project already holds new tests to:

- `~/.agents/workflow/skills/implement/SKILL.md`: § Anti-patterns and the "Name the bug first"
  and "Name only what it asserts" rules, and `~/.agents/workflow/skills/tdd/SKILL.md` § Keeping
  the suite lean;
- the coding standards and test notes `AGENTS.md` routes to, which win where they differ.

A test is **kept** when you can name the bug it catches: the wrong implementation that makes it
fail. A test named for a real bug stays, rewritten when its assertion is one of the anti-patterns
and the test is not protected. A test is **protected**
when it covers an area in `docs/agents/review.md` § Full review or § Always ask: the audit never
edits a protected test beyond renaming it, and lists a low-signal one as an ask.

A test is a **shared copy** when the project's docs say its file is copied from another repo, where
a check fails on an edited one, and the file exists in that repo at the commit the project pins.
Check each file, since a folder can hold copies beside the project's own tests: for
github.com/leomontigatti/stack, whose commit the workflow files pin, a copy of `<path>` is its
`files/<path>`. The audit leaves shared copies out: it judges and edits none. A
low-signal one it comes across while judging its neighbours is an ask, naming the repo that owns it.

## Steps

1. **Window.** The watermark is the default-branch commit the last audit reached, in
   `~/.local/state/test-audit/<repo>.json` (`{"reviewed": "<sha>"}`, `<repo>` the GitHub
   `owner-name`). With no file, start at the default-branch commit of 30 days ago
   (`git rev-list -1 --before="30 days ago" origin/<default>`), or at the empty tree
   (`git hash-object -t tree /dev/null`) when the repo is younger than that. The window is
   `git diff <watermark> origin/<default>` over the test files, as the tests layout `AGENTS.md`
   routes to names them, shared copies left out. The `origin/<default>` commit you diff against is the new watermark.
   - No test case added or grown → write the new watermark, reply with one line ("test audit:
     nothing new since <short sha>") and stop.

2. **Judge every case.** For each test case the window adds or grows, read it beside the code it
   exercises and the tests already near it, and give it one verdict:
   - **keep**: name the bug it catches in one line.
   - **delete**: name the anti-pattern or the rule it breaks, or the existing case that already
     catches its bug. A named case is proved, not asserted: break the line the deleted test
     exercises (a scratch edit, reverted at once), run the named case, and keep the edit, the
     command and the red output: a failed assertion on that behaviour, not a crash. Green, red
     for another reason, or a case this audit also deletes or changes, and the verdict turns
     to keep.
   - **fold**: its one new assertion belongs in an existing case; name that case.
   - **rewrite**: it names a real bug no other case catches, but its assertion is one of the
     anti-patterns (implementation-coupled, tautological, pass-through). Rewrite it to assert what a
     caller sees, against an independent expected value. Name the anti-pattern and the bug.
   - **retitle**: a keep whose name is **overstated**: it promises a clause no assertion checks.
     Add the assertion when the clause names a real bug, it costs a line or two and the test is
     not protected; otherwise rename the test to what it asserts. Name the clause.
   - **ask**: low-signal but protected, or a call only the user can make.

   Done when every case in the window carries a verdict and a reason.

3. **Apply.** On a `test/audit-<YYYY-MM-DD>` branch, make every delete, fold, rewrite and retitle,
   and remove a fixture, helper or import only the deleted tests used. Production code only the
   deleted tests used (a `_resetForTests` export, a test-only flag) stays: list it as an ask.
   Run `docs/agents/validation.md` § Before committing until clean; a case whose removal breaks it is a keep after all, so restore
   it and move its verdict. An added assertion that fails has found a bug in the code: drop it,
   rename the test to what it asserts, and list the bug as an ask. A rewrite that fails: check its
   expected value against the spec. A wrong one is fixed; a right one has found a bug in the code,
   so restore the original test and list the bug as an ask.
   - Nothing to delete, fold, rewrite or retitle → write the new watermark, reply with the report from
     step 5 and open no PR.

4. **Review.** Commit as
   `test: delete <n> low-signal tests, rewrite <k> and retitle <m> added since <short sha>`, leaving out a part
   that is zero, then review the branch as step 5 of `~/.agents/workflow/skills/implement/SKILL.md`
   says, tier and fix round included. The spec any axis asks for is this skill and the step 2
   verdicts. A reviewer's finding that a deleted case does catch a bug restores it as a keep.
   Commit each round's fixes before the next step, so the reviewed commit is the branch's head.

5. **Report and open the PR.** Push, and open the PR ready for review, with a body written by
   using the `pr` skill (its `## Review` record included, and passing that skill's
   `review.py check --body` before the PR opens) and holding:

   ```
   Window: <watermark short sha>..<new short sha>, <n> cases judged

   ## Asks       (protected or user's call: file, test, reason, your pick)
   ## Deleted    (file, test, reason; for a case covered elsewhere, that case, the edit, command and red output)
   ## Folded     (file, test, the case it went into)
   ## Rewritten  (file, test, the anti-pattern it dropped)
   ## Retitled   (file, old name → new name, or the assertion added)
   ## Kept       (count, and one line per kept case only when the bug it names is not obvious from its title)
   ```

   Leave out an empty section. Then write the new watermark. Merging is the user's: link the PR
   to the thread and leave it there, without a babysit.

## Cadence

One T3 Labs workflow audits every project its `PROJECTS` list names, one after another:
[`workflow.ts`](workflow.ts), linked into `~/.t3/workflows/` by `install.sh`. It runs once a week,
from Monday 11:00 on; a laptop asleep at that hour runs it when it wakes. A project is audited when
it gained the test lines its `minLines` asks for since its watermark, counted by
`scripts/window.py`; a quiet week spends no agent, and its lines count towards the next. A project
joins the audit by a line in that list. The run lists each project's PR, or why it had no audit
(`t3 workflow list`, then `t3 workflow show <id>`).
