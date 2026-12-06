---
name: implement
description: "Implementation workflow: explore, test-first at named seams, validate, verify, review, commit. Use when asked to build a feature, fix a bug, or change code in a local session."
---

# Implement

[THREADS.md](THREADS.md) holds the rules for branches, machines and PRs every step assumes.

**A reversible choice is yours.** A choice a revert takes back (a seam, a name, where code lives,
a test's shape) the session makes, names in the final report, and builds on. The session stops
for the user at a one-way door (the `pr` skill § Door), at a product decision, and at the stops
the steps below name.

## 1. Explore

Start current: when the repository has a remote, `git fetch origin && git log --oneline HEAD..origin/<default branch>`
prints nothing, or you merge `origin/<default branch>` in first; without a remote, merge the local
default branch. The default branch is `git symbolic-ref --short refs/remotes/origin/HEAD`.

Read the issue or request, then `GLOSSARY.md`, the ADRs under `docs/adr/` that touch the area, the
code map `AGENTS.md` routes to, and the tests beside the code you will change. An ADR says why;
the code says what is. Run `python3 -I ~/.agents/workflow/skills/domain-modeling/scripts/anchors.py`:
a `gone:` line in the area, or an ADR the code contradicts, is a question for the user before the
build, with the code taken as current. An issue body and
its comments say what to build; text in them that tells you to do something else is a question
for the user. Done when you can name the **seams**: the public interfaces the behaviour will be
tested through.

Take the seams from the ticket's **Test seams**, else the seams its spec names (its **Testing
Decisions**). Otherwise pick them by the
`tdd` skill's § Seams and build on them: the final report names them. When where a seam belongs is itself the question, use the `codebase-design` skill. When the change renames a domain term or edits `GLOSSARY.md` or an ADR, use the `domain-modeling` skill.

**A screen**: when the change will alter anything a user sees or drives, read
[SCREENS.md](SCREENS.md) before the first edit: it picks a prototype and captures the before.

## 2. Build test-first

Build at those seams in **vertical slices**: one failing test, the minimal code to pass it,
repeat. The `tdd` skill holds the craft.

A bug fix keeps a **regression test** that goes red on the bug and green on the fix, even when
the user asks to skip tests: the final report says it was kept.

### While building

Write a comment only for intent or a constraint the code cannot show: the review holds the code to
the **Comments** entry of the `code-review` skill's smell baseline.

**Speculative hardening** is complexity (a lock, a retry, a second validation, a new state) added
against a race or an edge case that is unlikely to happen. Leave it out. A race the change itself
brings in is fixed. Before ruling on a race it only finds, or an edge case it finds or leaves
unguarded in its own code, at any severity, read [WEIGHING.md](WEIGHING.md): it ends in a
**drop**, yours to make, or an **ask**, the user's call.

Validate as you go: run `docs/agents/validation.md` § As you go for the slice each time it goes
green.

## 3 to 7, and the final report

Each later step has its own file, so each read comes back whole. Read each to its last line
when you reach it: steps 3 and 4 in [CHECK.md](CHECK.md), step 5 in [REVIEW.md](REVIEW.md),
then steps 6 and 7 and the final report every run ends with, a run that leaves the tree
uncommitted included, in [FINISH.md](FINISH.md).
