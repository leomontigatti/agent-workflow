# review-record action

A project's CI calls it on every pull request, after checking out the project with its full
history:

```yaml
name: review-record
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
permissions:
  contents: read
  pull-requests: read
jobs:
  review-record:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: leomontigatti/agent-workflow/actions/review-record@<commit sha> # v1.0.0
```

Beside the `## Review` record, a PR titled `fix:` must change a test file or carry a line of
its own, `No regression test: <reason>`: a fix to copy, styling or CI takes the line. The rules
are in `review.py`'s docstring.

A second step fails the PR when the project's root `AGENTS.md` holds no implement route, the
line `contract.md` requires (`tests/lint_skills.py --project`, whose docstring says what it
accepts).

The action reads the PR title and body when it runs, so `gh run rerun` checks them as they are now:
rerun a red run after fixing the record instead of pushing an empty commit. A private repository
needs `pull-requests: read` for that read; a public one reads it with `contents: read` alone.

The `edited` event fires on every body edit, and a project's other `edited` checks restart with
it and block the merge until they finish. Let a check that reads only the title, such as
`pr-title`, run on every edit too, always under its one name: GitHub's merge looks for a required
check in the workflow's newest run. A run whose job is skipped under another name leaves the check
missing and blocks the merge, though the PR still lists the earlier pass; a job skipped under its
own name counts as passed, which would turn a red title green.

Pin the action to the commit of a release tag, with the tag as the comment: zizmor checks that
the comment's ref still points at the pinned commit, and a branch such as `main` stops doing so
on the next merge, failing every PR of the project. A change to the review rules reaches the
project when it bumps the pin (Dependabot's `github-actions` ecosystem proposes each new tag).
The repo is public so that public projects can call it.

Make `review-record` a required context of the default branch's protection once the project's
`docs/agents/review.md` has its `review-paths` block. The rules are in
[`review.py`](../../skills/implement/scripts/review.py).
