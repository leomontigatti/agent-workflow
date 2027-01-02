---
name: pr
description: "Write a PR body. Use when opening a PR or rewriting its description."
---

# PR body

PRs are squash-merged: the title becomes the commit subject.
The title is a Conventional Commit subject (`feat:`, `fix:`, `docs:`, `chore:`, `refactor:`,
`test:`, with a scope when one module owns the change) in English, whose words name the effect a
reader cares about, not the mechanism that delivers it (`cut websocket frames 70% with gzip`, not
`negotiate permessage-deflate`); when
`docs/agents/pull-requests.md` names a command that checks it, run it before opening the PR (T3's
`pull_request_create`, or `gh pr create` outside T3). When `gh pr create` fails because GitHub's GraphQL budget is spent (`gh api rate_limit --jq
.resources.graphql` shows `remaining` near 0), open it through REST, which has its own budget:
`gh api repos/{owner}/{repo}/pulls -f title=<title> -f head=<branch> -f base=<base> -F
body=@<file>`. T3 does not link a PR opened that way: link it as the `implement` skill's
[THREADS.md](../implement/THREADS.md) says.

The body has two readers: the `review-record` check, which reads `## Review`, and the user, who
opens a PR only now and then, and never to approve it: screens are approved in the thread before
the PR opens (the `implement` skill's step 7), and the agent merges a PR whose merge is its own
(the `babysit-pr` skill). Write it in this template and stop:

```markdown
<anything the user must do or decide, first; omit when there is nothing>

<one or two sentences on what changed, only when the title and the issue leave it unclear>

**Door: one-way.** <what a revert does not undo; the whole line only for a one-way door>

## Review

Tier: <tier>, reviewed <short sha>

- <axis> (<model>): <findings, fixed, declined>

Closes #N <the issue this PR builds; omit the line when it builds none>
```

## Rules

- **Nothing private leaves.** Before opening the PR or editing its body, read the title, the body and
  anything it quotes for a secret, a token, a private host or personal data, and take it out.
- **An agent's comment says so.** Every comment you post on GitHub under the user's account (a PR
  or issue comment, a review reply) opens with this note, then a blank line, then the comment:

  ```md
  > [!NOTE]
  > 🤖 **<model> responding on behalf of <user>**
  ```

  `<model>` is the public name of the model writing it (`Claude Opus 5.6`, `GPT-6.2 Sol`), or the
  harness's name when you cannot tell; `<user>` is `gh api user --jq .login`. A PR body, a commit
  message, and text the user asked to post word for word carry no note.
- **The issue carries the why.** The investigation, the alternatives and the domain reasoning live
  in the issue or an ADR; link them.
- **Anything the user must do or decide goes first**: a migration to run, a setting to change, a
  call that is theirs.
- **One concern per PR.** If the description needs the word "also", it is two PRs. A PRD PR is
  the deliberate exception (below).
- **`Closes #N`** closes a GitHub issue on merge. When `docs/agents/issue-tracker.md`
  § Closing an issue gives a built issue another closing line, write that one in its place.
  GitHub reads any form of close, fix or resolve before an issue reference as that keyword, in
  prose too: name an issue the PR does not build without one (`deferred from #N`, `see #N`), and
  leave the closing line out of a PR that builds no issue.
- Write in the code language `AGENTS.md` sets; the user's language only inside backticks, as
  data, or where a term is the one a user reads. Use the domain's terms from `GLOSSARY.md`.
- The PR carries no screenshots or recordings: they were shown and approved in the thread.

## Door

A **one-way door** is a change a revert does not take back: something survives it. Its line keeps
the merge with the user (the `babysit-pr` skill), so a doubtful call is one-way: the session that
wrote the change is the one grading it. These are always one-way, however small the diff:

- A migration that drops or rewrites data: the contract step of an expand–contract change (the
  old column, table or form removed once nothing uses it), a backfill that overwrites, or
  anything the previous release cannot run against during a deploy. The expand step is two-way.
- Anything that reaches outside the system: a message or an email sent, a document submitted to
  another party, a file someone downloads. A revert does not unsend it.
- Production infrastructure: the hosting, DNS, secrets, a storage volume.
- Deleting data or files anywhere outside a test database.
- Every entry in `docs/agents/review.md` § One-way doors.

## Review

The record of `implement` step 5, which the `review-record` check reads. The first line is the
tier, as `review.py tier` printed it or raised, and the **reviewed commit**: the commit the last
review round covered. Copy the latest completed `Reviewed tree: <tree>` line below
the tier. The local check compares it with the completed round and the commit. CI can compare
the tree with the commit but cannot attest that a reviewer ran. Older records lack the line. After a clean rebase use the new commit and its tree (`git rev-parse HEAD^{tree}`).
For a full Claude review include `- intent (Astra): <outcome>` or give the reason it was skipped.
Then one line per reviewer: its axis (`readback`, `standards`, `spec`,
`correctness`) and model (`Sol`, `Opus`, `Terra`, `Luna`, `Sonnet`). `review.py start` prints the
record with every line the tier needs:

```markdown
## Review

Tier: full, reviewed 1a2b3c4

- standards (Sol): 1 finding, fixed
- spec (Sol): no findings
- correctness (Opus): 2 findings, 1 fixed, 1 declined
- correctness (Sol): 1 finding, fixed; Opus also found it
```

- Count every finding, the fix rounds' included. With two correctness reviewers, name how many
  each also found of the other's: that overlap shows whether the second family still pays.
- An axis that could not run says `skipped, <why>`, and a **small** diff's readback
  `skipped, small diff`; a role on its same-family fallback says so.
- A later commit that changes more than docs or agent configuration, or a `full` doc, fails the check until
  its own review round runs and the record names the new commit. A merge from the base does not
  count.
- **Check the record before GitHub does**: run `python3 -I
  ~/.agents/workflow/skills/implement/scripts/review.py check --body <file>` (`--base <ref>` on a
  stacked layer, `--head <branch>` for one not checked out) on the body file before opening the PR and before every body edit, until it prints
  `review record: ok`; each failure names the line it expects.

## PRD PRs

One PR carries every sub-issue of a PRD. Its body is one sentence saying what the PRD delivers,
then `## Sub-issues` listing every sub-issue as a checkbox that carries its own closing line
(`- [ ] Closes #N <title>`), then the `Door: one-way` line when any slice is one, then `## Review` once the
chain has been reviewed, then the PRD's closing line (`Closes #<PRD>`). Each closing line takes the form
the Rules give. Only an issue a closing line names is closed, by GitHub or by the thread after the
merge, and closing a parent does not close its sub-issues: a bare
`- [x] #N` stays open after the merge. The PRD holds the rest.

The session ticks each box when its slice lands on the branch, so the body is the progress record:
a session that resumes the PR reads it there, not in the scrollback, and nothing is committed to
the repository to track it.

## Stacked PRs

A change too big for one review ships as a stack: each layer a PR whose base is the layer below,
the bottom one on the default branch, linked on GitHub so CI evaluates every layer as if it
targeted the default branch and its checks count. Open the layers bottom up with
`pull_request_create`, `base` the layer below: T3 links each layer above the bottom into the
stack. A layer above the bottom whose result has no `stack` (its `note` says it is "not in a
native stack"), or a chain opened outside T3, is linked with `gh stack link <pr> <pr> ...`,
bottom to top. Each layer's body is written as above, for that layer alone, with one line on top
naming its place (`Layer 2 of 3, on #<n>`).

- **Merge** a stack in one operation: `pull_request_merge` on the top layer with `stack: true`,
  `method: "squash"` and its `expectedHeadSha` merges every layer below it too; outside T3, `gh
  stack merge <stack> --squash`, which refuses unless every layer is green and the stack is
  linear. Bring the stack to that state before either: `stack: true` is untried on a non-linear one.
- **Linearity** breaks when the base moves or a lower layer gets a commit after the layer above
  branched. `gh stack rebase` and `gh stack push` restore it; the push force-pushes every rebased
  branch, so it waits for the user's sign-off. Never merge a branch into a layer by hand: a merge
  commit breaks linearity too.
- **Deleting a branch** that another open PR uses as its base closes that PR: delete only a leaf.
