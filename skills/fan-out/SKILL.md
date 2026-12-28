---
name: fan-out
description: "Fan one change out across several projects: pick the projects, fix the shared wording, launch one thread per project, track their PRs."
disable-model-invocation: true
---

# Fan out a change

The argument is a change that has to land in several projects: most often a breaking
`contract.md` change from an agent-workflow PR, whose body names the projects and what each must
add or rename. This thread is the **coordinator**: it writes no project's code. Each project gets
its own thread, in its own worktree, running its own contract through `implement`, and opens its
own PR. The coordinator owns the list, the shared wording and the report.

## 1. Scope

Discover the projects; keep no index of them. List them with `t3_project_list`, then:

- skip an entry whose `repositoryIdentity` is null ("No project", scratch);
- keep one entry per `repositoryIdentity.canonicalKey`, preferring the one whose `workspaceRoot`
  is under `~/.t3/projects/`. Two entries with similar titles and different keys are two repos;
- leave out the coordinator's own project: its change is the shared PR, not a child.

For each project left, `git fetch` and read the top of `AGENTS.md` on its remote default branch
(`git show origin/<default>:AGENTS.md`), plus whatever the change touches there (a contract file,
a skill it renames). Mark it **in** or **out**, with a one-line reason. Show the user the list and
wait for their agreement.

Done when every project is in or out with a reason and the user has agreed to the list.

## 2. Fix the shared parts

Write `~/.local/state/fan-out/<slug>/notes.md`, outside every repo:

- the change, and the PR or issue it comes from;
- one section per **in** project: what that project must do, and its merge order (step 5);
- every name, heading, wording and file path that must be identical in every project, spelled
  out exactly once.

When a part changes something you cannot read from here (a secret, a dashboard, a setting
outside the repo), the notes are a guess. First probe one project: a `t3_thread_launch` like
step 3's, with `clientRequestId` `fan-out-<slug>-<project>-probe`, a message that says "Read
only: change nothing. Report what you find for § <project> of the notes with
`t3_submit_output`.", and an `outputSchema` of `{type: "object", required: ["findings",
"blocked"], properties: {findings: {type: "string"}, blocked: {type: "boolean"}}}`, and
`notifyOnCompletion: true`; then end your turn. On its wake, collect from it as step 3 says.
Add the findings to the notes, then launch every project, the probed one too, in step 3.

The notes are the single source of truth for what is shared, so the children stay in step. A
question a child raises about shared wording is answered in the notes, then pointed at.

## 3. Launch one thread per project

`delegate_task` refuses a local `target.projectId` other than the parent's, so each child is a
top-level thread: `t3_thread_launch` with

- `projectId`: the project's id from step 1;
- `workspaceStrategy`: `{type: "worktree", baseRef: "origin/<default>", startFromOrigin: true}`;
- `clientRequestId`: `fan-out-<slug>-<project>`, so a retry returns the same thread;
- `title`: the change and the project;
- `outputSchema`: `{type: "object", required: ["pr", "validation"], properties: {pr: {type:
  "string"}, validation: {type: "string"}}}`, the PR's URL (empty when blocked) and the
  validation's outcome or the blocker;
- `notifyOnCompletion: true`: T3 wakes the coordinator once, when the child's first run ends;
- `message`: pointers only:

```
Notes: ~/.local/state/fan-out/<slug>/notes.md (read it first; its shared names are exact)
Your part: § <project>
Run the `implement` skill, then commit, push, open your PR and babysit it.
Once the PR is open or you are blocked, return {pr, validation} with `t3_submit_output`.
<only when your part merges with the shared PR:> Leave the merge to the user.
```

**Count the test runs first.** Every child runs its project's suite on this laptop: start at
most two that run a full suite or a dev server at once, each next one after one of them has
returned its output: its validation finished, or it is blocked. Launch, end your turn, and collect
from each child on its wake. A T3 restart drops the wakes still pending, so a turn that starts with
no wake (the user wrote, or the session resumed) first collects from the probe and every launched
child, then goes on from what they show.

**Collecting from a child**: T3 stores the `output` on whichever run was asked for it, and a child
can have several runs: its own reviewers wake it, a usage limit cuts it off, T3 or you continue it.
So never pick one: `t3_thread_read` the child with `runLimit: 50`, then call `t3_thread_wait` with
`untilOutput: true` and the `runId` of each run in `recentRuns` that is not queued, newest first,
then of the launch's own run when the list no longer reaches it, until one returns an `output`. Take
it whenever it is there, a timed-out result included. When no run has one, read the child again: ask
any run that is new since, then go by the thread's own state in this last read, whichever run it
comes from:

- **`failed` with `lastErrorClass: "usage_limit"`: waiting, not failed.** Its provider cut it off
  until `usageLimitResetAt`. Replace nothing and launch no next child before then: it would meet the
  same limit. T3 can continue it at the reset (Settings → Threads → Resume after usage limits) but
  wakes nobody, so schedule a wake 30 minutes after the reset. When that time has already passed,
  nothing continued it: `t3_thread_send` it "Continue where you left off." with the `outputSchema`
  it was launched with, and schedule a wake 30 minutes out.
- **Any other `failed`**, a limit with no reset time included, `interrupted`, `cancelled` or
  `rolled_back`: tell the user, with the reason.
- **Every other state**: it is working, or waiting on its own reviewers. Schedule a wake 30 minutes
  out. `completed` on two wakes in a row with no new run between them: tell the user.

A wake is `schedule_task` on this thread, `{type: "once", runAt: <time>}`, and collects from the
child again.

Invoking this skill and agreeing to the step 1 list is the user's whole go-ahead for these
threads, and for those wakes: launch every **in** project without asking again. Each child opens
and babysits its own PR, and merges it itself unless its message holds the merge
([THREADS.md](../implement/THREADS.md), "A launched thread reports to its own inbox").
Record each child's `threadId`, `link` and launch `runId` in the notes file. When
`t3_thread_group` is listed (Settings → Labs → Thread groups), put this thread and every child in
one group, `{id: <a new UUID, kept in the notes>, name: "fan-out: <slug>"}`, so the user finds
them together.

## 4. Track and report

`list_thread_pull_requests` with each child's `threadId` gives its PR and state; it is the only
source for a child's PR. Report one row per **in** project:

| Project | Thread | PR | State |
| ------- | ------ | -- | ----- |

with the thread's `link` verbatim, and name every child that has not opened its PR yet; one stopped
at a usage limit reads `waiting until <reset time>`. Each
child's wake runs this step again, and so does a message from the user. When the user
hands the coordinator a merge that is theirs, follow THREADS.md's launcher rule for each PR.

## 5. Order the merges

When the change comes from an agent-workflow PR, link every project PR from its body, then:

- a project PR that only adds what a new required contract row asks for merges before the shared
  PR, so the row is met the moment it lands;
- a project PR that renames something the shared files name merges together with the shared PR,
  back to back, so neither side reads a name the other has dropped. Its launch message held the
  merge (step 3), so it waits at READY until the user merges both, or hands the merges to the
  coordinator.

Say which order applies to each PR in the step 4 report.
