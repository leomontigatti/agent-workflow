# The shared merge grant

Which PRs an agent merges without asking, one text for every project. It is in force in a repo
whose root `AGENTS.md`, as committed on the default branch, says that merging follows this file. An
exception written there wins over this text.

A PR is yours to merge when you opened it, it is one of the kinds below, and it meets every
condition. Any other PR, and one you doubt, ends at READY for the user.

## Kinds

- **Docs**: it changes only files under `docs/` and the root `README.md`.
- **The dependency update** the project's dependency-update doc describes, inside the limits that
  doc and `AGENTS.md` put on its merge. It never holds a major: a higher first number, or, on
  `0.x`, a higher second one.
- **A major's own PR**, opened by the steps the dependency-update doc gives for one: one package,
  with the packages that must move with it, when every line holds. One that fails a line ends at
  READY, and you say which line.
  - The release notes leave nothing to decide. The PR body's `## Release notes` reads them against
    the repo, and shows no breaking change that touches it, or only ones fixed mechanically: no
    design choice, no ADR.
  - The project's full validation passed, its browser tests included.
  - It changes no check: beyond the files § Conditions names, no setting of a linter, a type check
    or a test runner.
  - No package it moves by a major is kept for the user, the ones that move with it included. The
    dependency-update doc's § Kept for the owner lists the kept ones: what runs in production, and
    the stack the project's ADRs chose. In a project with no such list every major is kept. So is
    every version the shared stack holds, which moves only by a release of it.
- **Low risk**: every line holds.
  - The `## Review` record's tier is not `full`, and the change stays out of every area
    `docs/agents/review.md` § Full review and § Always ask describe. Read their prose: the
    `review-paths` block lists fewer files than the prose covers.
  - It leaves every screen as it was.
  - It keeps every test: none deleted, skipped or weakened.
  - It keeps every dependency, migration and deploy setting as it was.

## Conditions

- **The gates stay as they were.** The PR changes no `AGENTS.md`, `CLAUDE.md`,
  `docs/agents/review.md`, dependency-update doc, workflow, hook or check script: these decide
  what you may merge, so a change to one is the user's to merge, a docs PR included, and so is a
  dependency update that fixes one of the project's own check scripts. In a workflow file the
  dependency update may make these two edits:
  - the version and checksum of a tool the file itself installs, where its doc says to;
  - the pinned commit of the shared stack (github.com/leomontigatti/stack), when every release
    after the old pin, up to the new one, changed only `versions.json` and moved no shared version
    by a major; on `0.x`, a minor counts as a major. Any other sync with stack is the user's to
    merge: a release can carry new check scripts and CI.
- **Every check reported on the head commit has passed or was skipped by its own condition**, the
  ones the branch does not require included. A repo with no branch protection refuses nothing, so
  this read is the only gate there: compare the list with the workflows that run on a PR, and wait
  for one not reported yet.
- The conditions of the `babysit-pr` skill's "The merge is the agent's" hold: no one-way door, no
  open **ask**, no draft, no stack layer.

A merge is all this grants. A deploy, a release tag and a label only the user adds keep the
go-ahead each project asks for; where a merge itself deploys or releases, the merge is the user's.
