# Labels

Every project's GitHub repo carries the same labels. [`labels.json`](labels.json) lists them
(name, colour, description); this file says what they mean and how triage uses them. A project
adds labels of its own only as **extras**, and says in its `docs/agents/issue-tracker.md` § Labels
what each extra means and what `priority:urgent` means in its domain.

## The set

Each label's description in [`labels.json`](labels.json) is its meaning, and GitHub shows it
beside the label. What a description cannot hold:

- **`priority:urgent`**: the project's § Labels says what counts as urgent in its domain.
- **`priority:parked`**: a comment on the issue names the trigger that wakes it; without one the
  issue is `priority:later`.
- **`source:architecture-review`**: the scheduled review lists its earlier proposals by it, so it
  stays after triage and after closing.

The labels Dependabot puts on its PRs (`dependencies`, and one per ecosystem such as
`github_actions` or `python:uv`) are not managed: the sync never deletes them, and triage does not
use them.

## Triage

Triage gives an issue exactly one `priority:*` label and at least one type label, and removes
`needs-triage`. An issue with no `priority:*` label has not been triaged.

**Triaged means ready.** A triaged issue without `question` is ready for an agent session to pick
up: no label marks it so. A decision the maintainer owes adds `question`; it comes off with the
answer. Hands-on work an agent cannot do (a console click, a call, a device in hand) is assigned
to the maintainer instead of labelled.

An issue that will not be done is closed as not planned, with the reason in a comment: there is no
`wontfix` or `needs-info` label.

Sub-issues are not triaged on their own: each takes its PRD's priority and type when it is
created.

## The queue

The work an agent session may take next is the open `priority:urgent` issues, then the
`priority:next` ones, with no `question` and no assignee, minus those with an open blocker (the read
`docs/agents/issue-tracker.md` gives):

```sh
gh issue list --label priority:urgent --search "no:assignee -label:question" --limit 200
gh issue list --label priority:next --search "no:assignee -label:question" --limit 200
```

Add `no:parent-issue` to the search for the PRD-level view. No label starts a run: a session picks
the issue up from the queue.

## Syncing a repo

Run from the project's checkout, after a release of this repo changes [`labels.json`](labels.json) or
the project changes its extras:

```sh
python3 -I ~/.agents/workflow/labels/sync.py --dry-run   # the plan
python3 -I ~/.agents/workflow/labels/sync.py             # apply it
```

[`sync.py`](sync.py) makes the repo's labels equal to this set plus the project's extras: it
creates, updates, and deletes every other label except Dependabot's. Deleting a label strips it
from every issue that carries it, so read the dry run first, and relabel the issues a deleted
label still marks before applying it. The extras come from the checkout the command runs in;
with `--repo owner/name`, from that repo's default branch instead, so the extras a branch adds
reach the repo from the checkout, not through `--repo`.

**Extras** live in the project's `.github/labels.json`, in the shape of [`labels.json`](labels.json)
(`{"groups": {"<group>": [{"name", "color", "description"}]}}`), and hold only labels this set
does not: the sync refuses an extra that reuses a shared name. A project with no extras has no such
file. A Dependabot label a workflow or script filters on goes in the extras too, so the label
check below knows it.

**A project's label check** (a script that fails CI when a workflow or doc names an unknown label)
reads the managed names from `python3 -I ~/.agents/workflow/labels/sync.py --names`, one per
line, never the extras file alone. In CI, where `~/.agents/workflow` does not exist, it checks out
this repo at the tag its `review-record` action pins, beside the project's, and runs that copy's
`labels/sync.py --names` with the project's checkout as the current directory.
