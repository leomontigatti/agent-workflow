# Branches, worktrees and T3 Code threads

The rules every shared skill assumes about where a session works. Local sessions run inside T3
Code, and every thread gets its own git worktree and branch: `t3.json` sets
`defaultThreadEnvMode` to `worktree`, and its `runOnWorktreeCreate` script prepares a new worktree
before the agent starts, and again when it rebuilds a worktree its storage cleanup removed. New
work on a merged thread goes in a new thread. Agent threads run in Full access and default mode,
which is also what lets T3 run setup for the worktree children a thread starts
(`delegate_task` with `isolation: "worktree"`, `t3_thread_launch`): a thread below it would get
children without setup. The main checkout stays on the
default branch and is nobody's working directory: T3's Automatically pull keeps it current only
while it is clean and on that branch.

- **Check the install first.** `ls ~/.agents/skills` lists the shared skills and
  `~/.agents/workflow` resolves. When either is missing, `install.sh` has not run on this laptop:
  stop and say so. T3 runs setup from its own copy of `t3.json`'s scripts, never from the file:
  when `t3_project_read` on this project lacks the `runOnWorktreeCreate` script of `git show
  origin/<default branch>:t3.json` with the same command, write that file's scripts into it with
  `t3_project_update` (`scripts`; the project's other settings stay), then, once the checkout is
  current, run the script in this worktree with `T3CODE_PROJECT_ROOT` set to the main checkout,
  and say so in the final report.
- **Make the checkout current before reading a project file.** At the thread's start, a
  read-only thread's included, run `git fetch origin && git log --oneline HEAD..origin/<default
  branch>`: the worktree is current when it prints nothing. When it prints commits, merge
  `origin/<default branch>` in, then read again every project file already read. A read-only
  thread changes no branch: it reads each project file as `git show origin/<default
  branch>:<path>` instead of merging. A `delegate_task` child skips the check: its parent ran it.
- **Work where you started.** The thread's worktree is the working directory. Never `git checkout`
  or `git switch` in the main checkout, and never create a worktree of your own (`git worktree
  add`, Claude's `EnterWorktree`): T3 tracks only the branch and PR of the worktree it created,
  so a private worktree loses the PR badge, the settling of the thread and T3's storage cleanup. A
  session that needs another checkout gets it from T3: `t3_thread_launch` with a
  `workspaceStrategy`, or `delegate_task` with `isolation: "worktree"` for a child whose branch
  merges into the thread's.
- **Scratch goes on disk.** A repo copy, a clone or a build outside the worktree goes in
  `~/.cache/agent-scratch/<branch>/`, removed when done: `/tmp` is memory on this laptop, shared by
  every session and emptied by a reboot.
- **Branch names.** T3 names the branch when it creates the thread and may rename it once the
  thread starts, so read it with `git branch --show-current`, never from the worktree's folder
  name. A session that renames it or creates one uses `feat/`, `fix/`, `docs/`, `chore/`,
  `refactor/`, `research/` or `prototype/`.
- **One thread, one branch, one PR.** `pull_request_create` links the PR it opens to the thread,
  and T3 shows its status. A PR opened another way (`gh pr create`, `gh api`, a loop creating
  several) is linked with the `link_pull_request` tool, as is one missing from
  `list_thread_pull_requests`. To keep working on an existing PR, start the thread on
  that branch (or link the PR) instead of checking it out in another worktree. Link each issue the
  thread works on or files with the `link_issue` tool, by its URL, so T3 shows it beside the
  thread.
- **A launched thread reports to its own inbox.** A thread started with `t3_thread_launch`
  babysits its own PR, merges it when the merge is the agent's (the `babysit-pr` skill) and
  otherwise hands back to the user; its `unwatch_pull_request` wakes nobody else, so the launcher
  never hears that the PR is ready. When the user hands a merge that is theirs to the launcher,
  the child still babysits and the launcher owns only the wait: `list_thread_pull_requests` with
  the child's `threadId` gives the child's PR, the launcher calls `watch_pull_request` on it, and
  merges when its own read of the round (the `babysit-pr` state table) says READY. That list is
  the only source for a child PR's state. A launcher turn that ends before a child has opened its
  PR names that child in its report, since nothing will wake the launcher for it.
- **A lost context is recovered from T3.** When a turn starts without the goal, branch or PR of
  the work (a failed compaction, or a summary that left them out), rebuild them from the thread
  before searching logs or GitHub: `t3_thread_list` returns `currentThreadId`, and
  `t3_thread_read` on it gives the user's requests and your earlier reports. A read with no cursor
  starts at the newest items, cut to 500 characters each: read from the start with
  `afterPosition: -1`, then each `nextPosition`, and a `maxCharsPerItem` of a few thousand; an
  item marked `textTruncated` is read to its end with its `itemId` and each `nextTextOffset` as
  `textOffset` before the next page. Only
  the cursorless read carries `pullRequests`, at most five open PRs, watched first;
  `list_thread_pull_requests` gives every one with its state, a page per `nextCursor`, and
  `list_thread_issues` the issues the thread works on. An open PR
  with `watching: true` is one you were babysitting: pick `babysit-pr` up at its read of the
  round, and end the turn on the watch already running.
- **Merging is the user's**, or the repo's grant. Merge a PR only when the user asks for that
  merge in this thread, or when the repo's root `AGENTS.md` on its default branch grants the
  agent merges of that PR's kind in so many words, or adopts the shared grant (the `babysit-pr` skill). Turn on auto-merge
  only when the user asks.
- **Issues live where the project's `docs/agents/issue-tracker.md` puts them**: read and write
  them only the way that file says.
- **Read-only threads** (writing issues, triage, reviewing a PR without editing code) change no
  branch.
- **Leaving a worktree behind is fine; abandoning a branch is not.** Push the branch or delete it.
  T3's storage cleanup removes a worktree T3 created once its PR merges or its last thread is
  deleted, and keeps the branch: delete a merged branch with `git branch -d` when you are done
  with it.
- **Investigate before implementing.** A request to investigate, review, diagnose, audit or
  explain is a request for findings: return them with the options, their trade-offs and a
  recommended next step, then wait. Editing starts when the user asks to implement, fix, apply or
  change something.
