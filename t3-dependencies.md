# T3 Code dependencies: shared workflow

What the shared skills, agents and hooks in this repo assume about T3 Code. The
`t3-update-review` skill reads this file in its weekly review of the nightlies, beside each project's own
`docs/agents/t3-dependencies.md`, which records only what that project assumes beyond this file.
Agents don't need it for everyday work.

Status of an entry:

- **active**: we rely on T3 behaving this way; an update that changes it breaks us.
- **watching**: a workaround for something T3 can't do (yet), or a workflow T3 could do natively
  better, faster or cheaper. "Would improve if" is the exact condition that lets us simplify.
- **ready**: the condition is met in the installed T3, but we haven't adopted it yet.
- **resolved**: adopted; the entry leaves this file, and git history keeps it.

T3 source paths below are in pingdotgg/t3code.

## Active

### worktree-per-thread

- **Relies on:** a project's `t3.json` sets `defaultThreadEnvMode` to `worktree`, and its
  `runOnWorktreeCreate` script with `async: false` runs in each new thread worktree and holds the
  agent until it exits. The script gets `T3CODE_PROJECT_ROOT`, and `T3CODE_WORKTREE_PATH` for a
  worktree (`packages/contracts/src/t3ProjectFile.ts`, `packages/shared/src/projectScripts.ts`).
  T3 runs the script only once the project imported `t3.json` (project settings → Actions →
  Import from t3.json). Since 0.1.4-nightly.20261027.3796 the runner skips the script
  (`skipped-for-link`) for a thread a linked environment started under a link below full access
  (`ProjectSetupScriptRunner.ts`); since pingdotgg/t3code#52140
  (0.1.16-nightly.20261210.6030) linked environments are always on, out of Labs: the
  `linkedEnvironmentsEnabled` setting is gone, and only a managed policy
  (`limits.linkedEnvironments: false`) turns them off; since the move back to one laptop (#212) the user's T3 has no linked environment. Since pingdotgg/t3code#31857
  (0.1.8-nightly.20261106.4262) a script may set `stopOnSettle`, which stops its terminal and child
  processes when the thread settles; it defaults to false and no project's `t3.json` sets it. Since pingdotgg/t3code#37924 (0.1.11-nightly.20261117.4825) the terminal shell is a setting, and project scripts are run with `T3CODE_TERMINAL_SHELL` cleared, so they keep the default shell; the result of an `async: true` script is now recorded when it exits, not after the agent starts (`ThreadLaunchService.ts`).
  Since pingdotgg/t3code#42386 (0.1.12-nightly.20261125.5222; widened by #49254,
  0.1.14-nightly.20261205.5765) T3 runs setup for a worktree an agent asks for only when the asking
  thread is in Full access and default mode: `projectCommandsForAgent` in
  `apps/server/src/workspace/TaskFolders.ts` ("Below Full access the agent's own commands wait for
  a person, so the project's do not run for it either") returns `permitted` only for
  `runtimeMode === "full-access"` with `interactionMode === "default"`, and
  `ThreadLaunchService.ts` skips setup otherwise, an unreadable asking thread counting as below;
  the skip shows only as a "skipped" stage. Threads the user starts and scheduled runs are not
  gated. The user's agent threads run in Full access (2026-12-07), which `THREADS.md` and
  `agents/models.md` state, and `agents/implementer.md` checks that setup ran.
  Since pingdotgg/t3code#30773 (0.1.12-nightly.20261124.5178; retries in #45897, #47679, #47681,
  #47685, #47694) T3 also runs setup when it rebuilds a worktree its storage cleanup removed:
  `ProviderTurnStartService.ts` calls `worktreeRestore.markSetupPending(...)`, then runs setup
  once, and `restoreMissingWorktree.ts` keeps an on-disk marker "cleared only once setup
  succeeds, so a failed, stopped or restarted setup runs again on the next turn". A thread an
  agent started below Full access meets the same gate on that rebuild.
  Since pingdotgg/t3code#48259 (0.1.17-nightly.20261212.6133) a pending setup survives a failed
  `post-checkout` hook and a restart (a recreated worktree marks its setup pending, persisted), so
  the agent no longer starts without setup; since #53951 (0.1.17-nightly.20261213.6145) a one-line
  script is sent as one bracketed paste with a leading space, its cwd unchanged; since #54929
  (0.1.17-nightly.20261213.6171) setup gains a "Check project and base branch" stage and starts
  without waiting for Git status.
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): Stop no longer
  kills a new worktree's background setup script (pingdotgg/t3code#64727); after an `async: true`
  script T3 rescans the worktree's skills (#61663); steers sent during setup join the first prompt
  (#62428); a provider update no longer holds a new worktree thread in setup (#63968). With
  `branchNamingMode` static, a chosen title names the branch, `t3/<title-slug>`, with no model asked
  (#62382). Fast worktree checkout (Labs, `fastWorktreeCheckout`, on on this laptop) now works on
  Linux: a worktree is prepared while the user types, detached as `.early-<uuid>` under the managed
  folder, moved into place on Send, and `post-checkout` runs then, once it has its final folder and
  branch (#56559, #66141); agents type no draft, so a launched or delegated thread takes the usual
  path.
- **Used by:** `skills/implement/THREADS.md` (the intro); `agents/implementer.md` step 1 (checks
  that setup ran, else `blocked`); `agents/models.md` (Reaching each model)
- **Breaks if:** T3 stops applying `defaultThreadEnvMode` or running create-time scripts, starts
  the agent before an `async: false` script exits, or stops passing `T3CODE_PROJECT_ROOT`; the
  setup gate for agent-asked worktrees asks for more than Full access and default mode; or the
  user's agent threads leave Full access, so their worktree children start without setup.

### auto-pull-default

- **Relies on:** T3's Automatically pull (Settings → Source Control) fast-forwards a project's
  main checkout only when it is on the default branch with no changed or untracked files and no
  local commits (`docs/user/project-settings.md` § Keep the default branch current).
- **Used by:** `skills/implement/THREADS.md` (the main checkout stays on the default branch)
- **Breaks if:** it pulls a checkout with local changes or commits, or pulls another branch.

### own-worktrees-only

- **Relies on:** T3 tracks the branch and PR of the worktree it created for a thread, and leaves
  any worktree outside its managed folder alone: it neither sets one up nor removes it ("outside
  the managed worktree folder" in `apps/server/src/storageCleanup.ts`).
- **Used by:** `skills/implement/THREADS.md` ("Work where you started")
- **Breaks if:** T3's cleanup starts removing worktrees outside its managed folder.

### storage-cleanup-removes-thread-worktrees

- **Relies on:** T3's storage cleanup is on (`storageCleanup` in `~/.t3/userdata/settings.json`:
  `worktreeOnMerge: true`, `worktreeOnDelete: true`; `worktreeKeepWhen` left at its default,
  `uncommitted-changes`). Both rules default to `false` (`StorageCleanupSettings` in
  `packages/contracts/src/settings.ts`); on 2026-12-07 the laptop's `settings.json` had only
  `worktreeOnDelete: true`, and the user turned `worktreeOnMerge` on the same day. Hourly, at startup and on a settings change, it removes a worktree in
  its managed folder (`~/.t3/worktrees/<project>/`) once the thread's PR merges into the default
  branch or its last thread is deleted, archived threads included (pingdotgg/t3code#16473, since
  0.1.1-nightly.20261020.3386), keeps one with uncommitted changes, an open terminal, a running
  or queued thread or an open provider session, or, since pingdotgg/t3code#24689 (0.1.6-nightly.20261031.3973), a thread held
  for its usage-limit reset (since pingdotgg/t3code#35397, 0.1.10-nightly.20261112.4603, no longer
  one whose unarmed reset is more than 24 h overdue), and reports why it kept each one under Settings →
  Maintenance → Cleanup → Last run; its rules sit under Settings → Worktrees → Cleanup (both were
  Settings → Storage until pingdotgg/t3code#25651, 0.1.3-nightly.20261027.3748, which redirects
  the old page). A worktree other threads share is
  kept, unless every one of them is a subagent of the same parent, whose rules then decide
  (pingdotgg/t3code#19748, since 0.1.1-nightly.20261016.3203): that is what lets a thread whose
  reviewers ran through `delegate_task` in its checkout be removed. Since pingdotgg/t3code#26901
  (0.1.6-nightly.20261031.3969) a side chat counts in that chain too (`worktreeOwner`). Since
  0.1.3-nightly.20261023.3592 a deleted thread still owns a worktree its remaining subagents share,
  so `worktreeOnDelete` removes it too (pingdotgg/t3code#23900). Deleting a thread always
  requests a sweep; since pingdotgg/t3code#26038 (0.1.6-nightly.20261029.3892) a provider session
  stop requests one only while a deleted thread's worktree waits on it, and the other worktree
  rules run on the hourly sweep; since 0.1.8-nightly.20261106.4262 a provider session's error
  requests one only once that session is no longer live. Last run also lists folders
  in the managed folder no thread uses (pingdotgg/t3code#19749), which T3 never removes. It keeps
  the branch on purpose, runs no script on removal, and has no MCP tool to trigger or read it
  (`apps/server/src/storageCleanup.ts`; `packages/contracts/src/settings.ts`;
  `docs/user/project-settings.md` § Storage cleanup). Since pingdotgg/t3code#27175
  (0.1.7-nightly.20261102.4061) a repository with no remote is judged against its checked-out
  branch; every project here has a remote, so its path is unchanged. Since
  pingdotgg/t3code#30026 (0.1.7-nightly.20261104.4151) `worktreeSettledAfterDays` also removes a
  subagent's own worktree (a `delegate_task` child's `isolation: worktree` checkout), aged from
  the nearest settled ancestor through subagent lineage, every ancestor on the way idle and
  rechecked before removal (`worktreeSettlementChain`); a pinned or explicitly active thread stops
  the chain. Before, such a worktree was kept forever. Since pingdotgg/t3code#41694
  (0.1.12-nightly.20261123.5165) a finished subagent's worktree also goes once a parent's merged
  PR head contains its commits ("Squash and rebase merges leave a subagent's commits off the
  default branch, so its work counts as shipped when a parent's merged pull request head contains
  it", `shippedThroughParent` in `storageCleanup.ts`); the branch is kept, so `implement-spec`
  § 3 step 4's own removal is optional. Since
  pingdotgg/t3code#32933 (0.1.8-nightly.20261109.4392) a sweep checks age before any Git read and
  measures a worktree's size outside its checkout lease, then rechecks path, activity, branch,
  commit, changes and settings inside the lease before removing; with `worktreeOnMerge` on, as
  here, every worktree still gets the Git checks, and the keep reasons read as before. Since
  pingdotgg/t3code#31069 (0.1.10-nightly.20261112.4564) a worktree with an edit git status hides
  (an `assume-unchanged` or `skip-worktree` file whose content differs) is kept, as "has
  uncommitted changes hidden from git status (<file>)"; since #26593 (0.1.10-nightly.20261111.4529)
  one whose status or ignored-file listing outgrows the inspection limit is kept too. Since
  pingdotgg/t3code#19665 (0.1.10-nightly.20261111.4544) a subagent thread settles with its
  parent, once idle, instead of on its own inactivity or PR rules; that settlement is what
  `worktreeSettledAfterDays` ages a child's own worktree from, as above. Since
  pingdotgg/t3code#35941 (0.1.10-nightly.20261113.4630) `worktreeUnchanged` applies only once the
  thread is settled (through its settlement chain) or archived: before, every idle worktree with
  no commits yet (a review, an investigation, a plan) went at the next sweep. Since
  pingdotgg/t3code#25241 (0.1.10-nightly.20261113.4616) a worktree holding a nested Git
  repository that is not a registered submodule is kept ("contains a nested Git repository"), and
  one that could not be fully walked is kept too; since #25735 symlinked spellings of one checkout
  count as one; since #33902 a dev-home T3 server run from a worktree cleans only its own folder.
  Since pingdotgg/t3code#36369 (0.1.10-nightly.20261114.4669) the inactive and settled retention
  also deletes the folders of "No project" threads under `~/.t3/scratch` (unrecoverable: not
  Git), keeping one with a Git repository inside, with an enabled scheduled task on its thread, or
  holding anything but `node_modules` unless `worktreeKeepWhen` is `tracked-changes`; no workflow
  here keeps files in a scratch folder. Since pingdotgg/t3code#33586 (0.1.10-nightly.20261114.4709)
  a worktree is removed through the repository that registered it (`git rev-parse
  --git-common-dir`), not the project's current checkout; since #36649 (20261114.4695) a deleted
  project keeps its cleanup policy; since #29027 (20261114.4695) an idle thread on a branchless
  checkout is kept as "thread has no branch", not as busy. Since #24140 (20261114.4709) each sweep
  deletes the checkpoint refs (`refs/t3/checkpoints/…`) of deleted threads, and since #30829
  (20261115.4723) the unpushed-commit check skips `refs/t3/*`, so checkpoints alone no longer hold a
  worktree; every thread deletion requests a sweep, whatever the rules. Since #38174
  (0.1.11-nightly.20261117.4851) the merge check's fetch of a PR's tracking branch waits up to 5
  minutes, not 30 s, and passes `--no-auto-gc`, so a slow fetch no longer keeps a merged worktree.
  In 0.1.16–0.1.17 (reviewed 2026-12-14) cleanup removes more and loses less. It now removes a
  branch landed by rebase or cherry-pick, every commit patch-equivalent on the default branch,
  with no PR needed (pingdotgg/t3code#51445, 0.1.16-nightly.20261208.5941); a detached review
  checkout whose PR merged at that head (#51541, 20261209.5954), which was kept as "Repository
  or branch changed"; and a squash-merged fork PR checkout, `t3code/pr-<n>/…` (#51671,
  20261209.5967). It keeps a paused rebase, merge or bisect and a merge autostash (#54284), files
  inside uninitialized gitlinks (#54312), and a worktree another thread reaches through a
  symlink (#53454). The pre-removal `git clean -ffdx` is gone (#54304, 0.1.17-nightly.20261213.6145);
  removal goes through `git worktree remove` (`apps/server/src/vcs/worktreeRemoval.ts`), which
  unlinks a symlink without following it; a removal that fails partway moves everything back
  (#53508, 0.1.16-nightly.20261211.6068), and a large worktree no longer fails with "Git output
  exceeded 1000000 bytes" (#52078, 20261212.6091). The merge rule still needs
  `baseRef === defaultBranch` (`storage-cleanup-stack-layers`).
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): a worktree
  whose branch ref was deleted (HEAD left unborn) is kept with "branch ref is missing" instead of
  failing every run (pingdotgg/t3code#58037, 20261217.6360); `git branch -d`, which THREADS.md
  uses, refuses a checked-out branch, so our flow never gets there. A manual `/compact` on a
  thread whose worktree was removed no longer recreates it: the run fails until a message is sent
  (#57791, #58922; `ProviderTurnStartService.ts`), and a normal message still recreates it from
  the branch (`restoreMissingWorktree.ts`, unchanged). Manual removal refuses a checkout a live or
  archived thread still uses (#59129; automatic cleanup keeps its rules), a task folder whose PR
  merged in a tracked repository is removed (#57513), and a nested bare-repository fixture tracked
  in the checkout no longer blocks removal (#58525).
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): a worktree due
  under a rule but kept for its local changes now loses what can be rebuilt: Git-ignored
  `node_modules` (50 MB or more; pnpm's hard-linked installs measure near zero and stay) and folders
  tagged `CACHEDIR.TAG` (Cargo's `target`, uv) (pingdotgg/t3code#64547;
  `docs/user/project-settings.md`: "Your setup script does not run again, so reinstall before you
  continue"); the thread gets a notice. With `worktreeAfterDays` that reaches a paused thread's
  dirty worktree, so a resumed thread in a Node or Rust project can find its dependencies or build
  output gone; symlinks are never candidates (`cleanup-unlinks-env` holds). Cleanup now also keeps a
  worktree whose project folder is missing (#65376), one with a paused cherry-pick, revert or
  submodule rebase (#65736, #66636), rechecks under its lease before deleting packages (#66880),
  restores the files of a killed removal (#65303, #65192), removes worktrees when the disk is full
  (#65276, #66957), and skips a path that is not there (#63885). Restore checks the branch has
  commits before using it as base (#62016) and only restores managed paths (`isManagedWorktreePath`
  in `restoreMissingWorktree.ts`).
- **Used by:** `skills/implement/THREADS.md` ("Leaving a worktree behind is fine");
  `skills/implement-spec/SKILL.md` § 3 step 4 (the optional removal)
  Since 2026-10-16 the user also runs `worktreeAfterDays: 5`, `worktreeSettledAfterDays: 5`,
  `worktreeUnchanged: true` and `browserArtifactsAfterDays: 5`. The first removes a paused
  thread's worktree (the third did too until #35941, above), and T3 recreates it from the kept
  branch on resume, with setup since #30773 (`worktree-per-thread`). Since pingdotgg/t3code#20449 (0.1.1-nightly.20261017.3272) T3
  recreates a missing worktree only at `<managed folder>/<repo>/<folder>`, compared by real path
  (`makeIsManagedWorktreePath` in `apps/server/src/worktreesDirectory.ts`); a thread bound to a
  folder outside it fails its turn instead, and `t3_worktree_handoff` no longer takes `path`.
  Since pingdotgg/t3code#18359 (0.1.3-nightly.20261027.3748) a thread whose worktree and branch
  are both gone resumes too, on a branch recreated from the project's current named branch,
  without its old commits; before, it could never run another turn. Since
  pingdotgg/t3code#26758 (0.1.6-nightly.20261031.3969) recovery first restores the kept branch or its
  cached `origin/<branch>` tip, so pushed commits come back; with neither it takes the project
  branch, the cached remote default or a detached HEAD. So a live thread's branch is still never
  deleted. Since 0.1.10-nightly.20261113.4616 that recovery is one helper,
  `makeRestoreMissingWorktree` in `apps/server/src/workspace/restoreMissingWorktree.ts`, with the
  same managed-path test (since pingdotgg/t3code#35769, 0.1.10-nightly.20261113.4630, it looks for
  the pushed branch on the primary remote, `origin` when present, else the first), and runs before
  a turn and, since pingdotgg/t3code#24156, before a terminal opens on the thread; since pingdotgg/t3code#34894 (0.1.10-nightly.20261113.4656) it also
  rebuilds a folder that lost its `.git` and holds only `node_modules` or `.next`. Since #36251
  (same build) a `t3_thread_send` to a thread whose worktree cannot be rebuilt fails
  (`thread_not_sendable`) instead of reporting started. `t3_thread_list` pages 10 threads by default
  since #29268 (`own-thread-readable`), so the live-thread list takes every `nextCursor`.
- **Breaks if:** the settings are reset or the merge and delete rules turned off; T3 stops
  recreating a removed worktree from its branch on resume, or deletes the branch; T3 again keeps every worktree a subagent shares, so each reviewed thread's worktree stays;
  or the Last run report moves or stops giving a reason.

### thread-launch-workspace

- **Relies on:** `t3_thread_launch` with a `workspaceStrategy` (`worktree` with `baseRef`,
  `branch` and `startFromOrigin`; `existing_worktree`; `root`) creates or picks the checkout, binds
  the new thread to it and runs project setup before the agent starts, so a session never needs
  `git worktree add` (T3's orchestration instructions;
  `packages/provider-core/src/server/orchestrationInstructions.ts`). Since
  pingdotgg/t3code#21032 (0.1.1-nightly.20261020.3386) `startFromOrigin: true` fetches the base
  branch's own remote (`resolveWorktreeBaseRemote` in `ThreadLaunchService.ts`), not `origin` by
  name; every project here tracks `origin`, so nothing changes. Since pingdotgg/t3code#16654
  (0.1.4-nightly.20261027.3796) it takes an optional `clientRequestId`: a retry with the same key
  replays the accepted launch and returns the same thread, where before a lost reply meant
  checking `t3_thread_list` before launching again. Since pingdotgg/t3code#26682
  (0.1.6-nightly.20261031.3969) an inherited runtime mode steps down to one the provider offers, and an
  explicit unsupported one is refused, as `delegate_task` already did. Since
  pingdotgg/t3code#28582 (0.1.7-nightly.20261102.4061) the `startFromOrigin` fetch passes
  `--no-tags`, so a new thread's checkout can lag the remote's tags: read a tag from the remote.
  No project's `docs/agents/`, `.agents/`, `AGENTS.md` or `t3.json` runs `git describe`. Since
  pingdotgg/t3code#29781 (0.1.7-nightly.20261104.4151) a launch cancelled or failed before it
  records its workspace force-deletes the branch it created, renamed or not, with the worktree;
  since pingdotgg/t3code#28373 (0.1.7-nightly.20261103.4119) a failed `git worktree add` does too.
  A branch that existed before the call is never touched. Since pingdotgg/t3code#31819
  (0.1.8-nightly.20261106.4262) the `workspaceStrategy` description and T3's injected
  instructions give the base: honor a requested one, else independent work starts from the
  default branch as `origin/<default>` with `startFromOrigin: true`, and work that needs
  unpublished commits or depends on another branch starts from its local base with
  `startFromOrigin: false`. `THREADS.md` names no base, so it does not conflict. Since
  pingdotgg/t3code#32934 (0.1.8-nightly.20261109.4392) a generated worktree folder is a bounded
  prefix of the branch plus a digest of the shared git directory and branch (this review's own:
  `~/.t3/worktrees/agent-workflow/t3-b9f99963-6a1fe677a1bd3922`), still under
  `<managed folder>/<repo>/`; existing and explicit paths keep theirs. Folder names stay unique
  and keep their name on a branch rename, which rubens'
  `worktree-folder-names-unique` relies on. Since pingdotgg/t3code#34781 (0.1.10-nightly.20261112.4580)
  a new worktree thread's agent starts only once T3's branch rename has landed, so
  `git branch --show-current` gives the final name from the first command; a rename that fails
  leaves the temporary `t3/<id>` name and, since #34813 (same build), a "Branch not renamed"
  notice in the thread. Since #29328 (0.1.10-nightly.20261111.4544) a launch is refused up front
  when an existing branch blocks the requested `branch` (`docs` against `docs/x`, or the
  reverse), with a sibling name to use; since #34279 (same build) a `worktree` launch in a
  project that is not a Git repository is refused; since #26625 (same build) a `modelSelection`
  the provider does not advertise is refused (aliases match). A `root` launch with no `branch`
  records the checkout's branch since #34812 (0.1.10-nightly.20261112.4580). Since #30226
  (0.1.10-nightly.20261114.4709) an omitted `startFromOrigin` follows the project's
  `newWorktreesStartFromOrigin` setting (on here), where it used to mean `false`; T3's injected
  instructions already pass `true` for independent work, so those launches are unchanged. Since #31747 (0.1.10-nightly.20261115.4723) a recorded
  base that no longer resolves falls back to the remote's default branch, then the checked-out
  branch; since #31662 (same build) parallel worktree launches each get their branch renamed off
  `t3/<id>`, where all but one kept it; since #36760 (20261114.4695) cancelling worktree setup
  removes its unclaimed worktree and branch. Since pingdotgg/t3code#31279 (0.1.11-nightly.20261117.4814) a `worktree` launch whose explicit `branch` already exists locally (exact name, `t3/…` included) is refused up front with "Pass a branch name that does not exist yet, or omit branch", where it used to return a thread that then failed with `branch_already_exists`; so a launch cannot check out an existing branch such as `prototype/<n>`: it takes it as `baseRef` and gets a new branch. Since #37538 (0.1.10-nightly.20261116.4800) branch-name generation gives up after 20 s. In this range a launch's first message is refused (`runtime_mode_escalation_denied`, `interaction_mode_escalation_denied`) when it would run above the launching thread's modes (`OrchestratorMcpService.ts`); every thread here runs in Full access. Since #38261 (0.1.11-nightly.20261117.4851) a launch with no `workspaceStrategy` from outside any thread follows the project's `defaultThreadEnvMode` (a worktree from the checkout's current branch); a launch from inside a thread, as every one here is, is unchanged.
  The setup it runs is gated on the launching thread's modes since #42386 (`worktree-per-thread`).
  Since pingdotgg/t3code#53649 (0.1.17-nightly.20261213.6158) `baseRef` is optional in a `worktree`
  strategy ("omit for project default branch"): omitted, it resolves to `<remote>/<default
  branch>`, then the project's default strategy, then `HEAD`. Since #54929
  (0.1.17-nightly.20261213.6171) a launch from the app's composer in New worktree mode with no base
  is refused ("Select a base branch before sending in New worktree mode."); agents' launches keep
  `checkWorktreeBase`. Since #53369 (0.1.16-nightly.20261211.6068) a failed worktree launch with no
  first message refuses later messages instead of running them in the project root. Since #52562
  a `modelSelection` override must carry `instanceId` with `model`. Since #53290
  (0.1.16-nightly.20261211.6068) `notifyOnCompletion: true` queues one message to the caller when
  the launched thread's first run and its delegated work end (`thread-output-schema`).
- **Used by:** `skills/implement/THREADS.md` ("Work where you started", "A launched thread
  reports to its own inbox"); `skills/fan-out/SKILL.md` § 3
- **Breaks if:** the tool or its `workspaceStrategy` shape changes, or a launched thread stops
  getting a worktree of its own.

### renamed-branch-in-thread

- **Relies on:** a thread keeps working after its worktree's branch is renamed with
  `git branch -m`, and a PR linked by URL or number keeps its status. The link carries no branch
  name (`PullRequestTargetInput` in `apps/server/src/mcp/toolkits/pullRequests/tools.ts`). Only
  T3's automatic branch association follows the branch: since pingdotgg/t3code#20223
  (0.1.1-nightly.20261018.3331) a merged or closed PR it found is dropped once its head branch is
  no longer the thread's; explicit links keep theirs (`ThreadPullRequestService.ts`). Since
  pingdotgg/t3code#31599 (0.1.8-nightly.20261106.4247) the thread's recorded `branch` follows its
  worktree: when T3's VCS status cache sees the checked-out branch change, every thread on that
  worktree, archived ones too, gets the new name
  (`apps/server/src/orchestration-v2/WorktreeBranchSync.ts`, fed by
  `VcsStatusBroadcaster.streamBranchChanges`); a detached HEAD or a root checkout keeps the old
  one. So automatic association now follows the new branch. Since pingdotgg/t3code#32042
  (0.1.10-nightly.20261115.4723) the thread shows the new branch's PR right after a switch.
- **Used by:** `skills/implement/THREADS.md` ("Branch names")
- **Breaks if:** T3 starts resolving a thread's PR, or its state, from the branch name recorded
  when the thread started.

### pr-linked-by-tool

- **Relies on:** `link_pull_request` accepts a PR URL, or repository and number; a repeat call
  returns `alreadyLinked`; the linked PR's status shows beside the thread, and the thread settles
  when the PR merges (`apps/server/src/mcp/toolkits/pullRequests/tools.ts`). Since
  0.1.3-nightly.20261027.3748 a delegated child's call also returns `next` ("End your reply with:
  PR <full URL>, head <SHA>, checks and reviews <state>.", pingdotgg/t3code#25423). Since
  pingdotgg/t3code#26983 (0.1.6-nightly.20261029.3892) the one-minute PR sweep skips subagent and
  delegate children: a child's PR is looked up only after its own run, checkpoint, metadata
  update, unsettle or unarchive, so a merge after that doesn't reach the child. `implement-spec`
  children open no PR, and storage cleanup asks the host itself
  (`gitManager.branchPullRequest` in `storageCleanup.ts`). Since 0.1.7-nightly.20261101.4016
  `link_pull_requests` takes `urls` and links several in one call (pingdotgg/t3code#27994), and
  `unlink_pull_requests` drops every PR in the given `states` (pingdotgg/t3code#27925); no skill
  uses either. T3's runtime instructions (`packages/provider-core/src/server/runtimeInstructions.ts`)
  still say "Host tools do not link for you", beside the auto-link `pr-auto-link` records; the
  extra call returns `alreadyLinked`. Since pingdotgg/t3code#32162 (0.1.8-nightly.20261106.4288)
  the PR sync's git reads run as background git work, so they no longer delay git status after a
  restart; what it links and reports is unchanged. Since pingdotgg/t3code#30071 (0.1.7-nightly.20261104.4151)
  the sync stops polling a link whose PR closed over a day ago; a requested sync or a seen state
  change still reads it, so a reopened PR is picked up. Since pingdotgg/t3code#33474
  (0.1.10-nightly.20261112.4564) `gh pr new` is auto-linked like `gh pr create`; since #34218
  (0.1.10-nightly.20261111.4544) automatic association no longer gives a new thread a PR that
  merged or closed before it was created, unless that PR is checked out; since #33095
  (0.1.10-nightly.20261112.4564) settling a thread refreshes its PR status once. Since
  pingdotgg/t3code#26751 (0.1.11-nightly.20261119.4928) `pull_request_create` links the PR it opens
  (`t3-pr-tools`), and T3's injected `<pull_request_linking>` block says "pull_request_create links
  for you"; since 2026-12-07 `THREADS.md` links any PR opened another way, `gh pr create`
  included. Since #48739 the thread settles on merge only when "Auto-settle merged threads"
  (`sidebarAutoSettleOnMerge`, default on) is on; the laptop keeps it `false` on purpose (the user,
  2026-12-07), so a merged PR does not settle its thread here.
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): merging an
  unrelated PR no longer settles a thread: only PRs created in the thread, linked by the user, or
  matched to the checkout by PR identity settle it (pingdotgg/t3code#55550, 20261214.6214);
  relinking an already-linked PR refreshes its state on a settled thread (#59244), and snoozed
  threads settle when their PR merges or closes (#58669). Auto-settle stays off here, so nothing
  changes today.
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): "Host tools do
  not link for you" is gone from the runtime instructions; the block now reads "If the user wants no
  PR links, or this thread open after merges: unlink_pull_request each PR you open, even via CLI (T3
  links it), never link it; watch only if asked; to keep it open, t3_thread_organize unsettle before
  merging" and "pull_request_create links for you" (pingdotgg/t3code#65881). `pull_request_create`
  returns a `next` saying not to call `link_pull_request`, and `unlink_pull_request` one saying not
  to link it again. The merged or closed wake and `pull_request_merge`'s result tell the agent to
  call `unsettle` first if it leaves work open (#64594, `PULL_REQUEST_ENDED_CLOSING` in
  `pullRequestWatch.ts`); auto-settle stays off here. Automatic linking now skips shared project
  checkouts and converts an unlinked PR into a `stack-dismissed` tombstone, which an explicit relink
  undoes (#62097).
- **Used by:** `skills/implement/THREADS.md` ("One thread, one branch, one PR");
  `skills/implement/FINISH.md` § 7; `skills/implement-spec/SKILL.md` § 3 step 3
- **Breaks if:** the tool is renamed or removed, stops taking a URL, or stops showing status or
  settling the thread on merge.

### own-thread-readable

- **Relies on:** `t3_thread_list` returns the caller's `currentThreadId`, and `t3_thread_read` on
  it returns the thread's user and assistant messages, including those from before a compaction,
  and `pullRequests`, every linked PR with its `url`, `source` and `state` (null until read from
  the host; pingdotgg/t3code#17454, since 0.1.1-nightly.20261018.3331). `linkedPullRequest` is the
  legacy single link and can be null meanwhile (`OrchestratorMcpThreadPullRequest` in
  `packages/contracts/src/orchestratorMcp.ts`). Since pingdotgg/t3code#26442
  (0.1.4-nightly.20261028.3824) `t3_thread_list` also takes `allProjects: true`, each item has its
  `projectId`, and the result's top-level `projectId` is `null` for an all-projects list; a call
  without the flag still lists the caller's project and returns `currentThreadId`. Since
  pingdotgg/t3code#34895 (0.1.10-nightly.20261112.4580) `pullRequests` holds only the links not yet
  merged or closed (a link whose state is still unread stays in), each with `watching` and
  `watchStartedAt`, and `pullRequestCount` counts every link; `t3_thread_read` carries them on
  the first page only (no `afterPosition` or `itemId`), and `list_thread_pull_requests` still
  lists every link with its state. So a thread whose PR merged reads an empty `pullRequests`
  with `pullRequestCount: 1`; `THREADS.md` reads the rest from `list_thread_pull_requests` since
  2026-11-12. Since #34674 (0.1.10-nightly.20261112.4564) `t3_thread_list` gives `status: waiting`
  for a thread whose turn ended on awaited background work, and since #36610
  (0.1.10-nightly.20261114.4682) `t3_thread_read` does too; both carry `pendingBackgroundTasks`
  and `blockedOnThreadWait` (#33858, 0.1.10-nightly.20261113.4616). Since #29268 and #33428
  (0.1.10-nightly.20261113.4616) and #33455 (20261113.4630) the defaults are small and a read
  from a thread runs **newest first**: `t3_thread_list` returns 10 threads a page (was 50),
  `t3_thread_read` 10 items (was 50) of at most 500 chars each (was 20,000; `maxCharsPerItem`
  now takes up to 20,000, was 50,000), and the whole result is cut to 30,000 bytes, dropping the oldest items of the page.
  Older items come with `beforePosition=earlierPosition`; `afterPosition=-1`, then
  `nextPosition`, reads from the start; `itemId` with `textOffset` pages a cut item. So a
  cursorless read gives the newest reports, not the user's first request. Since #35858
  (0.1.10-nightly.20261113.4643) the first page's and the list's `pullRequests` preview at most 5
  open PRs, watched first, then the most recently updated, with `openPullRequestCount` for how
  many are open; `list_thread_pull_requests` pages 50 at a time (`cursor`, `nextCursor`) and takes
  `states`. A `pullRequestCount` above the preview's length no longer means the rest merged or
  closed; since 2026-11-14 `THREADS.md` reads its thread from the start (`afterPosition: -1`) and
  takes every linked PR from `list_thread_pull_requests`. `t3_thread_search` returns `currentThreadId` too (`apps/server/src/mcp/toolkits/thread/handlers.ts`). Since pingdotgg/t3code#37915 (0.1.11-nightly.20261117.4825) `t3_thread_read` loads only the recent runs (`runLimit`) and the active ones, with `runCount` counted apart; the timeline of messages is read as before.
  Since pingdotgg/t3code#52143 (0.1.16-nightly.20261212.6091) `t3_thread_read` trims its result:
  `recentRuns` holds 1 run on a first page and none on a paged or `itemId` read unless `runLimit`
  is passed (was 10); null `executedModel`, `earlierPosition`, `nextTextOffset` and
  `lastTitleRegeneration`, and false `pinned`, are omitted rather than given; a thread with no
  linked PR has no `pullRequests` or counts, and a thread whose PRs are all closed or merged reads
  only `pullRequestCount` (`threadDetailPullRequests`), no empty `pullRequests`. Since #52350
  (0.1.16-nightly.20261211.6042) list and read mark a provider-run subagent `readOnly: true`, and
  a `t3_thread_send` to it fails `thread_not_sendable`; since #52085 (20261210.5992) a send to a
  thread waiting on a question is refused with the request id to answer through
  `t3_pending_request`. Threads also gain `waitingForInput` and `pendingQuestionRequestIds`.
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): a
  `t3_thread_list` page stops before 30,000 bytes of JSON and `nextCursor` points at the first
  thread left out, so a page can hold fewer than `limit` rows (pingdotgg/t3code#58240,
  20261217.6373); THREADS.md reads only `currentThreadId`, and en-escena's sweep already follows `nextCursor`. The list takes `archived: true`
  (rows then carry `archivedAt`; #61511, 0.1.18-nightly.20261221.6559) and `clientRequestId` to
  find one's own launch (#57518, 20261218.6418).
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): an agent's
  `t3_thread_list` rows drop `latestRunId`, `settled`, `snoozed`, a `default` `interactionMode`,
  empty fields, and a `projectId` the list already names; `currentThreadId` and the `settled` filter
  stay (pingdotgg/t3code#64640). Read items leave out unset and default fields, and later pages and
  single-item reads carry only the thread's id, title and link; a cursorless read and
  `afterPosition: -1` keep the full thread (#65856, `threadReadPageFor`). Reads also return
  `lastErrorClass` and `usageLimitResetAt` (#65497). The instructions add "To look back past a
  compaction, `t3_thread_read` this thread (id: `t3_thread_list`), never a transcript file, even if
  the summary names it" (#63242). Labs "Delete old tool calls" (off by default) keeps messages
  (#63120). `THREADS.md` also reads `list_thread_issues`, the issues the thread works on (no entry
  named it before this review).
- **Used by:** `skills/implement/THREADS.md` ("A lost context is recovered from T3", "One thread,
  one branch, one PR")
- **Breaks if:** `currentThreadId` is dropped from the list result, a thread's timeline stops
  holding messages from before a compaction, `t3_thread_read` stops returning the open
  `pullRequests`, or `list_thread_pull_requests` stops listing merged and closed links.

### pr-watch-is-native

- **Relies on:** `watch_pull_request` links the PR if needed, has T3 check it about every two
  minutes, and wakes the thread on a failed check, passed required checks, a new or edited
  comment or review, or a conflict with the base. Since 0.1.3-nightly.20261023.3566 it also wakes once the other checks
  finish after the required ones passed early (`owedChecks`, pingdotgg/t3code#23904), and, on
  GitHub, once when a head has had no checks for 15 minutes or more (`checksAwaitedSince`,
  pingdotgg/t3code#23863; `packages/contracts/src/threadPullRequest.ts`), within one 2-minute
  sweep of the deadline since pingdotgg/t3code#25437 (0.1.6-nightly.20261031.3973). Only comments posted
  after the call wake the thread. Watching a PR again starts from the check and conflict state the last watch reported,
  so it does not repeat news the thread already got (`endedWatch`, pingdotgg/t3code#21155, since
  0.1.1-nightly.20261018.3331). A subagent thread cannot call it: since
  0.1.3-nightly.20261025.3669 a `delegate_task` child no longer even sees the watch tools
  (pingdotgg/t3code#24808), and each wake says the PR stays linked and watched, so the session
  never calls the tool again on a wake (pingdotgg/t3code#24781). A watched PR keeps the thread in
  Working (pingdotgg/t3code#24610). `unwatch_pull_request` ends the watch and returns the
  thread to the user's inbox; it wakes no other thread. Since pingdotgg/t3code#26395
  (0.1.4-nightly.20261028.3822) a watch whose PR is already merged no longer counts as pending
  work, so the thread settles when the turn that merged ends, not on the watch's next 2-minute
  sweep; a closed PR still holds the thread, since its wake is still owed. Since
  pingdotgg/t3code#22022 (0.1.7-nightly.20261101.4048) T3 keeps a GitHub PR's last known
  mergeability while GitHub reports `unknown` and the PR's `updatedAt` is unchanged, so T3's
  stored state can differ from the `UNKNOWN` that `babysit-pr` reads from GitHub itself. Since
  pingdotgg/t3code#29767 (0.1.7-nightly.20261104.4151) a reported conflict belongs to one head, so
  a push that leaves the branch conflicting wakes the thread again. Since pingdotgg/t3code#30291
  (0.1.8-nightly.20261106.4262) a slow host no longer delays other watched PRs' wakes.
  `list_thread_pull_requests` with another thread's `threadId` lists that thread's PRs; since
  pingdotgg/t3code#30375 (same build) the PR tools fail a missing thread with `thread_not_found`,
  pointing a bare uuid at its `mcp:` thread. Since pingdotgg/t3code#32325
  (0.1.8-nightly.20261107.4314) inactivity auto-settle defaults to 7 days instead of 3; settings
  are stored sparse, so only a user on the default moves. This machine stores
  `sidebarAutoSettleAfterDays: null` (off), an explicit value the change keeps. Since
  pingdotgg/t3code#33134 (0.1.8-nightly.20261109.4392) T3 leaves out GitHub comments, reviews and
  inline comments a maintainer hid (`isMinimized`), so a hidden one wakes no watch and a hidden
  review no longer sets the review state; `babysit-pr` reads the round from GitHub itself and,
  since 2026-11-09, leaves them out too (`triage.md` § Reading the round). Since pingdotgg/t3code#32395 (0.1.8-nightly.20261107.4327) T3's review state
  follows GitHub's `reviewDecision` when GitHub gives one. Since pingdotgg/t3code#24599
  (0.1.9-nightly.20261110.4465) checks waiting on a maintainer's workflow approval wake the
  thread once per head ("checks await approval", `awaitingApproval` and `approvalAnnounced` in
  `threadPullRequest.ts`) instead of flapping between failed and passed; the projects here run
  no fork workflows. Since pingdotgg/t3code#33548 (0.1.9-nightly.20261111.4515) a watched
  github.com PR also re-reads on GitHub's event stream (push, review, merge, conflict), but only
  for a user signed in through T3's GitHub app, which is opt-in; checks have no events, so they
  still waited on the 2-minute sweep until pingdotgg/t3code#35709 (0.1.10-nightly.20261113.4616)
  added an event when a check suite on the head completes, on the same opt-in. This machine has no app sign-in in `settings.json`, so it
  still polls. Since pingdotgg/t3code#34624 (0.1.10-nightly.20261112.4564) a GitHub workflow run
  still queued with no jobs counts as a pending check, so a lone finished check (a skipped
  CodeRabbit) no longer wakes "checks passed" while CI waits to start. Since #21239
  (0.1.10-nightly.20261111.4529) a stale queued watch wake is dropped; since #27953
  (0.1.10-nightly.20261111.4544) a closed PR's watch ends even when the activity read fails; since
  #34884 (0.1.10-nightly.20261112.4580) a watch started after a pending self-settle survives the
  turn's end. `t3_thread_read` now shows each open PR's `watching` (`own-thread-readable`).
  Since pingdotgg/t3code#23522 (0.1.10-nightly.20261113.4616) a fresh watch's first read that has
  a head records the checks and conflict state already there as its baseline and wakes for none
  of it; later pushes, reruns, new failures and new comments still wake. So a check that finishes
  between `babysit-pr`'s own read of the round and its `watch_pull_request` call wakes nobody,
  and the backstop re-read (`pr-watch-unreported-checks`) is what catches it. Since
  pingdotgg/t3code#33214 (0.1.10-nightly.20261113.4630) a watch holds its thread in Working only
  while a check on the head is still running (`checksPending`), or while a fresh watch or a new
  head has no checks yet: that wait ends 15 minutes on, at the first full read, and a read with
  unread checks extends it (`checksAwaitedSince`, `evaluatePullRequestWatch` in
  `apps/server/src/orchestration-v2/pullRequestWatch.ts`); the watch itself, and its wakes
  on comments, reviews, conflicts and new heads, stay until `unwatch_pull_request` or the merge.
  A watched thread whose checks are done is therefore idle, not pending work, for storage
  cleanup's idle test too. Since pingdotgg/t3code#24141 (same build) GitHub's merge queue dropping
  a PR wakes the watch (no project here uses a merge queue); since #35109
  (0.1.10-nightly.20261112.4603) one sweep that changes several watched PRs wakes their thread
  once; since #33389 (0.1.10-nightly.20261113.4616) a watch is refused when the host's
  dependencies are unavailable, instead of starting one that never reads. Since pingdotgg/t3code#37741 (0.1.10-nightly.20261116.4800) a new watch reads its PR at once instead of at the next 2-minute sweep, so its silent baseline no longer swallows a CI pass that lands in the first minutes (seen upstream on 9 PRs in a row whose CI took about 40 s); a check that finishes before the `watch_pull_request` call is still baseline. Since
  pingdotgg/t3code#40866 the call's result carries `checksState`, and for a head whose checks
  already pass, `next`: "Checks already pass on this head, so no wake will come for them. Act on
  that now" (`pullRequests/tools.ts`); `babysit-pr` § 2 acts on it in the same turn since
  2026-12-07. Since #39596 a watch wakes once every check has finished ("Every check has
  finished…: N passed, M still failing", `pullRequestWatch.ts`). Since #38926 the call takes
  `until`: `"checks"` (the default) holds the thread in Working until checks finish, `"merged"`
  until the PR merges or closes or is unwatched, "when you act on it yourself"; `babysit-pr`
  passes `"merged"` when the merge is the agent's. Since #39739 and #39899 the merge or close
  wake comes "unless you did it via CLI": a `gh pr merge` wakes nobody, and `babysit-pr` reads
  the round after its merge anyway. The "this machine" settings readings above were the old T3
  box's; the laptop's `settings.json` is unread.
  Since pingdotgg/t3code#50303 (0.1.15-nightly.20261207.5851) a watch result reaches a running
  native goal in the same turn instead of queueing for a later one; no skill runs as a goal.
  In 0.1.16–0.1.17 (reviewed 2026-12-14): a PR the agent merged with `pull_request_merge` no longer
  wakes it; the watch ends quietly, as after `gh pr merge`, while an `auto: true` merge or one by
  someone else still wakes (pingdotgg/t3code#53373, 0.1.16-nightly.20261211.6068); a queued wake
  for a head the agent already pushed over is skipped (#55184, 0.1.17-nightly.20261214.6195);
  keep-awake holds while a watch waits on running checks, so a laptop no longer sleeps through
  them (#53574, 0.1.16-nightly.20261211.6068); `unwatch_pull_request` returns `snoozedUntil` and
  a `next` hint when the thread stays snoozed (#52266, 20261210.6004).
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): for 30 s
  after a push a watch that still sees the previous commit keeps waiting instead of waking on its
  stale result (pingdotgg/t3code#57390, 20261216.6329). when Stop ends the thread's PR watches, the next turn is now told which ones (#57713, 20261216.6339; `stoppedPullRequestWatchesNote` in
  `ProviderTurnStartService.ts`). Watch dispatch is serialized and settle-after-run checks new watches atomically
  (#59534, #59553).
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): held checks
  wake per newly held run or job, and queued approval notices merge, rather than once per head
  (`approvalAnnounced` removed; pingdotgg/t3code#63747, #45210); with nothing required, held checks
  no longer block the passed wake. Routine bot comments no longer wake: Codex review progress
  without findings (#62603), CodeRabbit's "Review limit reached" (#64000) and walkthrough mentions
  of failed checks (#66106), Vercel deployment comments (#66704). A new head with no checks after
  checks ran reports after 15 minutes on every host (#64989, #66860). Turning a watch off and on
  keeps news a busy agent has not heard (#66115). A required GitHub check not created yet now counts
  as pending, so the passed and finished wakes wait for it (#67143; `pr-watch-unreported-checks`).
- **Used by:** `skills/babysit-pr/SKILL.md` § 2 and § 5; `skills/implement/FINISH.md` § 7;
  `skills/implement/THREADS.md` ("A launched thread reports to its own inbox");
  `skills/fan-out/SKILL.md` § 4
- **Breaks if:** a wake event is dropped, or a wake no longer ends the turn, so the session has to
  poll or sleep to wait; `unwatch_pull_request` stops returning the thread to the inbox;
  `list_thread_pull_requests` stops taking another thread's id; or inactivity auto-settle is
  turned on without "Keep threads with a PR" (pingdotgg/t3code#14642), which settles a thread
  while it babysits and ends its watch.

### delegate-task-reviews

- **Relies on:** `delegate_task` takes `task`, `target` (`providerInstanceId`, `model`,
  `options.reasoningEffort`), `role`, `mode`, `title` and `clientRequestId`. It runs the child in
  the parent's checkout by default (`isolation: shared`) and inherits the parent's `runtimeMode`.
  The child's report comes back as `summary`, on the call result and on `task_status`. A child
  that asks a question wakes the parent, and the result carries `hasPendingQuestion`
  (pingdotgg/t3code#19521, #19538); `t3_pending_request` with `action: "read"`, then
  `"respond"`, answers it (one tool since 0.1.3-nightly.20261027.3748, pingdotgg/t3code#25423;
  `t3_pending_request_read` and `_respond` before). Since 0.1.1-nightly.20261018.3331 `summary`
  is the child's newest assistant message (pingdotgg/t3code#19058). `task_cancel` stops a child, and the tasks it delegated, and since
  0.1.1-nightly.20261019.3348 also cancels the task's own queued turn (pingdotgg/t3code#21487).
  Since 0.1.1-nightly.20261020.3386 the result also carries the child's `options` and a
  `pendingApproval`, which ends a `mode: wait` early like a question. `orchestrator_capabilities`
  lists the live provider instances and model ids, from the composer's catalog: a model hidden in
  Settings (`providerModelPreferences.<instance>.hiddenModels`) is absent from it, yet
  `delegate_task` still runs it (checked 2026-10-21 with Sonnet, then hidden). Since
  0.1.2-nightly.20261021.3486 it lists a short set (pingdotgg/t3code#22889): every current
  Codex and Claude model (`FULL_CATALOG_DRIVERS`), plus favorites, custom models and the
  caller's own; a legacy model is found with `search`, and "delegate_task accepts any catalog
  model, listed or not". Since pingdotgg/t3code#26448 (0.1.4-nightly.20261028.3824) search words
  that name the provider are dropped before matching (`listCapabilityModels` in
  `OrchestratorMcpService.ts`), so they no longer narrow the list to a few stale models; since pingdotgg/t3code#26502
  (0.1.6-nightly.20261031.3969) only whole provider words are dropped, and part of one stays when a model
  matches it. Each model's options are `{id, values, default}`, and `label` is
  omitted when it restates the id. Every id in `agents/models.md` was listed on 2026-10-23. A Claude subagent can call `delegate_task`
  too, but only while the parent's run is active: unlike the other T3 tools, it is still refused
  (`parent_not_active`) to a background subagent once the parent's turn ended
  (pingdotgg/t3code#19751). Since 0.1.3-nightly.20261025.3669 a result for a task still running
  carries `next` ("Completion wakes this thread, so end your turn", pingdotgg/t3code#24782) and
  every result carries the child's thread `link` (pingdotgg/t3code#24784). Since
  0.1.4-nightly.20261027.3796 `childThreadId` is null for a task delegated to a linked
  environment (`target.environmentId`, then `remoteChild` names its thread there;
  pingdotgg/t3code#16719), and a local `target.projectId` other than the parent's is refused; a
  task in this environment still has its `childThreadId`. A child's question survives a server
  restart (pingdotgg/t3code#19229), and no longer flags the parent as waiting on the user
  (pingdotgg/t3code#26367). Since pingdotgg/t3code#27222 (0.1.6-nightly.20261030.3904) a restart
  continuation that fails before the provider took its prompt retries after 1 and 3 minutes, and
  a child's continuation stands down when the parent's run was stopped. Since
  pingdotgg/t3code#27252 (0.1.6-nightly.20261030.3917) a Stop is bounded at 15 s and Claude's and
  ACP's fallbacks no longer mark a turn stopped while the agent runs on: an agent that ignores it
  shows "Agent not responding to Stop" until the user presses Force stop, which is not an MCP
  tool. `task_cancel` dispatches that same `thread.stop`; what `task_status` shows for such a
  child was not checked. Since pingdotgg/t3code#16419 (0.1.7-nightly.20261101.4016) Claude's wait for the
  interrupt acknowledgement is bounded at 10 s, after which the query is closed. Since
  pingdotgg/t3code#28133 (same build) `inheritedOptions`, and an inherited selection, keep only
  options the model defines, so copying them into `target.options` is no longer refused. Since
  pingdotgg/t3code#22579 (same build) a queued child completion starts on the thread's current
  model instead of reverting it. Since pingdotgg/t3code#27836 (same build) a restart
  continuation tells the agent to confirm a state-changing action did not take effect before
  repeating it. Since pingdotgg/t3code#27468 (0.1.7-nightly.20261102.4061) a background command
  or Monitor the child left unawaited no longer holds its completion; awaited ones, background
  subagents and opaque background tasks still do. Since pingdotgg/t3code#28520 (0.1.7-nightly.20261102.4066)
  Stop and Force stop end a run whose provider turn had already finished, which used to stay
  `running` and hold every later message until a restart; `task_cancel` dispatches that Stop.
  Since pingdotgg/t3code#28516 (0.1.7-nightly.20261101.4035) a child's pending approval also shows
  in the parent thread for the user to answer, and in Full access Claude's dangerous-removal check
  rejects the command with its warning instead of asking; the agent uses a safe rewrite the
  warning supplies, or goes on without the removal and reports it (`docs/user/permission-modes.md`).
  Skills name only `git worktree remove`. Since pingdotgg/t3code#29842 (0.1.7-nightly.20261104.4151)
  `orchestrator_capabilities` reports a provider that is off for the caller's project as disabled,
  the check `delegate_task` already applied. Since pingdotgg/t3code#29909 (0.1.7-nightly.20261103.4119)
  a child's question steers into a busy parent's running turn when the provider steers without
  interrupting tools (Codex); a Claude parent still gets it queued behind the turn.
  Since pingdotgg/t3code#30257 (0.1.8-nightly.20261104.4179) the tool description ends "No secrets
  in `task`"; no skill or brief here puts one there. Since pingdotgg/t3code#27034
  (0.1.8-nightly.20261106.4247) Ultracode is a Claude on/off option of its own, and a
  `reasoningEffort: "ultracode"` in `target.options` reads as Extra High with it on
  (`withLegacyUltracodeEffort`); `agents/models.md` names no Ultracode. Since
  pingdotgg/t3code#28204 (0.1.8-nightly.20261105.4205) interrupting one child's completion wake
  keeps its siblings' wakes, and since pingdotgg/t3code#26435 (same build) an older pending
  question stays answerable. `t3_thread_send` takes `freshContext` (pingdotgg/t3code#30323), but
  a re-check is a new `delegate_task`, so no skill uses it. Since pingdotgg/t3code#32573
  (0.1.8-nightly.20261109.4392) a result read after the parent's run ended (a `mode: wait` call
  returning late) no longer marks the completion observed, so the idle parent still gets its wake;
  an in-turn read picks the calling provider's active run (`OrchestratorMcpService.ts`).
  Since pingdotgg/t3code#27753 (0.1.8-nightly.20261109.4429) `task_status` and a thread's
  `recentRuns` carry `executedModel`, the model the provider reported running (null when
  unknown; only the Claude adapter records it), and when it differs from the requested `model`
  the child's `summary` starts with "Requested model X; the provider reported running Y."
  (adopted as `reviewer-executed-model`, under Resolved). Since pingdotgg/t3code#33255 (same
  build) every thread `link` the MCP tools return carries the thread's title as its label; skills
  quote a link verbatim and parse none. Since pingdotgg/t3code#32504 (0.1.9-nightly.20261111.4515)
  a follow-up task whose child queues a run on its own thread settles on that run's reply, not on
  the turn that queued it (`delegatedTaskResultRun`), as the original task already did; since
  pingdotgg/t3code#32815 (0.1.9-nightly.20261110.4478) removing one queued completion keeps its
  siblings' wakes; since pingdotgg/t3code#33446 (0.1.9-nightly.20261111.4501) a send to a finished
  child from an MCP client with no thread scope (`t3 thread send`) wakes the parent too, a path no
  skill uses. Since pingdotgg/t3code#33295 (0.1.9-nightly.20261110.4478) a call reads only the
  caller's active runs and `task_status` reads the result from the child's records; the result
  fields are unchanged. Fable (pingdotgg/t3code#33500, 0.1.8-nightly.20261109.4433)
  was listed on 2026-11-11; `agents/models.md` names it nowhere. Since pingdotgg/t3code#35032
  (0.1.10-nightly.20261112.4580) a `mode: wait` call returns its task handle (`waitTimedOut`)
  after 4 minutes by default instead of 10, before Node fetch drops a silent call at 300 s; the
  skills here delegate with `mode: async`. Since #34489 (0.1.10-nightly.20261112.4564) Codex and
  Pi runs report `executedModel` too, so a Codex reviewer's model is no longer null. Since #26721
  (0.1.10-nightly.20261111.4544) every MCP tool rejects a top-level argument it does not declare
  ("Unknown argument"), where it used to drop it; every argument the skills and briefs name was
  in the tools' schemas on 2026-11-12. Since #33426 (0.1.10-nightly.20261112.4564) a model the
  catalog lacks is refused only after the provider's catalog is refreshed, and since #26625 an
  alias matches. A failed task keeps its child's final report as `summary` (#34915,
  0.1.10-nightly.20261112.4580); results survive the parent's wake turns (#34568, same build) and
  a steer during a `mode: wait` (#27387, 0.1.10-nightly.20261111.4544); cancelling a task whose
  child had only background work left reports `interrupted` (#21676). Since #34924
  (0.1.10-nightly.20261113.4656) a running task's `next` reads "Completion wakes this thread. Do
  not wait on it or poll it. Continue other work, and end your turn when none is left.", and is a
  plain string in the schema, so a linked environment may word it differently. Since #15622
  (0.1.10-nightly.20261114.4709) a `mode: wait` call returns its handle after 30 s by default and
  45 s at most (was 4 minutes, up to 60), before common MCP client timeouts; the skills here still
  use `mode: async`. Since #37332 (0.1.10-nightly.20261116.4761) a task delegated to a linked
  environment reports its `executedModel` too, where it was always null. Since #31905 and #37214
  (20261115.4723, 20261115.4749) a refused model names the advertised slugs to retry with, or
  the CLI version that hides it. Since #32764 (20261115.4736) `delegate_task`, `task_status`,
  `task_cancel`, `t3_background_wait`, `request_secret`, `create_threads`, the preview, device,
  HTML and worktree tools are offered only to a thread's own session, not to an outside MCP client;
  every caller here is a thread. Since #24475
  (0.1.10-nightly.20261114.4682) `status` is `starting` until the child's provider starts its
  turn ("no work has begun"), then `running`; `workState` is unchanged. Since #34958 and #36411
  (0.1.10-nightly.20261113.4656, 20261114.4669) a follow-up task to a child reports
  `waiting_for_children` while that child's own subagents or awaited background work run.
  Source: `packages/contracts/src/orchestratorMcp.ts`. Read-only review
  is a prompt rule (`agents/reviewer.md`), not something T3 enforces. Since pingdotgg/t3code#37901 (0.1.11-nightly.20261117.4825) a child's answer given after an awaited Monitor ends reaches the parent as the result, and since #37942 (same build) a later run that ends without text keeps the earlier report as `summary`. Since #37728 (0.1.11-nightly.20261117.4814) a Claude request that gets no answer fails the turn after 10 minutes (`claude_request_unanswered`) instead of hanging the child, and since #37943 (0.1.11-nightly.20261117.4825) a fresh Claude session that times out at startup or MCP registration is retried once. Since #38436 (0.1.11-nightly.20261118.4877) a `target` sent as JSON text is parsed as the object, and since #38112 (0.1.11-nightly.20261117.4838) a child run that waits on a question marks its parent's task card `waiting`.
  In 0.1.16–0.1.17 (reviewed 2026-12-14): a `delegate_task` to another provider instance with no
  `model` starts on the user's top starred model, else the top visible one (pingdotgg/t3code#53966,
  0.1.16-nightly.20261212.6091); an explicit `model`, as every call here passes, is unchanged.
  `t3_thread_wait` refuses a `timeoutMs` above 45000 or below 1 with `invalid_request` where it
  clamped (#52143, same build); no skill here passes one. A delegated result Claude queued but
  never read is delivered again (#51994, 20261210.5992). For a task on a linked environment
  `latestTerminalSummary` is null, the answer only in `summary` (#54321), and the result carries
  its `options` (#53983).
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): T3's
  injected rule no longer forbids `t3_thread_send` for re-checks: "Start a new `delegate_task` by
  default for reviews and re-checks", and a reviewer may be continued with `t3_thread_send` when
  the user wants to keep it (pingdotgg/t3code#54356, 20261218.6431;
  `orchestrationInstructions.ts`). The default matches `skills/implement/REVIEW.md`'s new reviewer
  per fix round, which stays. A Claude child's task now waits for its wake after a background
  Agent ends, so `summary` is the final report, not an interim one (#57071, 20261216.6303), and a
  completion wake that fails before delivery is retried instead of leaving the parent waiting
  (#59705, 20261218.6444).
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): the reviewer
  rule now reads "Reviews and re-checks: a new `delegate_task` by default, with original brief,
  prior findings and objections" and the instructions add "Send async `delegate_task`s before any
  blocking `Agent`" (pingdotgg/t3code#64007). A task on a model other than the inherited one starts
  with the options saved with that default or fallback model, unless `target.options` say otherwise
  (#64766); unknown `target` keys are refused (#63651); a retry with the same `clientRequestId`
  returns its task even after the model is delisted (#66237); pending questions survive a restart
  (#61344, #65877); a delegated result survives a restart before the parent reads it (#66786), a
  failed steer (#66800) and background work blocking the parent (#66328); a peer's follow-up to a
  finished child wakes the parent only once the parent or the user wrote into its runs (#66661); a
  remote task can report `queued`.
- **Used by:** `agents/models.md` § Reaching each model; `skills/code-review/SKILL.md` § Spawning
  a reviewer; `skills/lifetime-audit/SKILL.md` steps 3 and 5 (one judge per slice, one prover per
  ask); `agents/reviewer.md`;
  `agents/research.md`
- **Breaks if:** `summary` stops carrying the child's report, a child's question stops waking
  the parent (it would wait forever), `clientRequestId` stops
  deduplicating a retry, the `target` shape or live model ids change, or children stop sharing
  the parent's checkout by default.
- **Observed flake:** a Codex Luna child at low effort, `role: "review"`, sometimes starts
  with no file or shell tools and replies that it cannot read `agents/reviewer.md`: 5 replies in
  about 290 Luna spawns across 3 sessions, 2026-11-10 to 2026-11-13 (retro of 2026-11-13, finding
  3); no `gpt-6.1-sol` child spawned the same way did. A re-spawn with the reviewer brief pasted
  inline worked. Workaround: `skills/code-review/SKILL.md` § Spawning a reviewer. Worth raising
  upstream when the inline retry fails too, when another model shows it, or when a retro counts
  more than 1 in 20 spawns of the readback's model.

### delegate-task-worktrees

- **Relies on:** a `delegate_task` child with `isolation: worktree` gets a checkout in T3's
  managed folder at the parent's local commit, on a branch of its own, with the project's setup
  run before it starts (uncommitted edits stay out; refused when the repo lacks that commit,
  pingdotgg/t3code#20213). T3 may rename that branch, so the child reads it rather than assume
  it. With `mode: async` the call returns at once with `next` (since pingdotgg/t3code#34924,
  0.1.10-nightly.20261113.4656: "Completion wakes this thread. Do not wait on it or poll it.
  Continue other work, and end your turn when none is left."), and the child's completion wakes the parent with its `summary`
  (`apps/server/src/mcp/toolkits/orchestrator/tools.ts`,
  `packages/contracts/src/orchestratorMcp.ts`). The result has no branch field, so the child's
  report names it. Tried 2026-10-26; the trial is under `implementer-worktrees`. Since
  pingdotgg/t3code#25700 (0.1.4-nightly.20261027.3796) several children launched at once no
  longer race on `.git/config.lock`, which could leave a branch without its worktree or a renamed
  branch the thread no longer matched; `implement-spec` § 2 launches them in parallel. Since
  pingdotgg/t3code#27221 (0.1.6-nightly.20261030.3904) a queue held by a provider failure, a
  restart or a Stop releases messages from agents, the server and scheduled tasks once the
  thread's newest run completes; a user's held messages still wait for that user. By that rule a
  child's completion held on the parent gets through (read from the PR, not tried here). Since
  #42386 the setup runs only when the parent is in Full access and default mode
  (`worktree-per-thread`).
- **Used by:** `skills/implement-spec/SKILL.md` § 2, § 3, § Route change (`task_cancel`, under
  `delegate-task-reviews`) and § 4 step 3; `agents/implementer.md`;
  `agents/models.md` (Reaching each model); `skills/implement/THREADS.md` ("Work where you
  started"); `skills/implement/CHECK.md` § 4 (the approved variant, captured by a child that
  checks out its `prototype/<n>` branch detached); `skills/lifetime-audit/SKILL.md` step 5 (each
  prover writes its test in a checkout of the audited commit)
- **Breaks if:** the checkout stops starting at the parent's local commit or skips setup for a
  parent in Full access and default mode, an async child's completion stops waking the parent, or storage cleanup starts removing a child's
  checkout before the orchestrator merged its branch.

### background-command-wait

- **Relies on:** a Bash command started with `run_in_background: true` keeps running across
  turns, and `t3_background_wait` with its task ID holds the turn until it exits; T3's injected
  instructions name it the way to wait for a background command (0.1.8-nightly.20261109.4399).
  Since pingdotgg/t3code#34343 (0.1.10-nightly.20261112.4564) the tool is marked read-only, so
  Claude's Plan mode runs it without asking. Since pingdotgg/t3code#31840 (0.1.11-nightly.20261117.4814) a failed Claude turn on a live process keeps its background tasks, so `t3_background_wait` still finds them and their completion still wakes the thread.
  Since pingdotgg/t3code#47243 and #29773 it takes `taskIds`, an array of 1 to 20, and a call
  fails when none of them exist; `HEAVY.md` passes `taskIds: [<id>]` since 2026-12-07.
  Since pingdotgg/t3code#50390 (0.1.15-nightly.20261207.5851) a native Claude subagent's finished
  background command leaves `pendingBackgroundTasks` once Claude drops it, instead of staying
  listed until the root wakes.
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): the injected
  line is now "To wait for background work (not dev servers), call `t3_background_wait` before your
  turn ends" (pingdotgg/t3code#63219); a call no longer times out while the session is busy but
  answers from the roster (#66425); a command a steer moved to the background is waited on (#66329);
  waits on tasks that stop with their foreground subagent are refused (#64575).
- **Used by:** `skills/implement/HEAVY.md` § 3 (`gh run watch` on the § Heavy CI run), `hooks/block-sleep-poll.sh` (its
  message names the tool)
- **Breaks if:** `t3_background_wait` goes away or stops returning when the command exits, so the
  session has to poll the run.

### background-subagents-keep-t3-tools

- **Relies on:** a Claude subagent started with the Agent tool runs in the background by default,
  and keeps calling T3 tools (the preview tools, `html_render`, `t3_thread_send`) with its
  parent thread's credential after the parent's turn ended, for as long as T3 lists it as a
  running background subagent of the same provider instance (pingdotgg/t3code#19751, since
  0.1.1-nightly.20261017.3238; `isLiveCallerShell` and `assertLiveCaller` in
  `apps/server/src/mcp/threadAccess.ts`, where `isLiveCallerShell` moved from
  `OrchestratorMcpService.ts` in 0.1.4-nightly.20261027.3796 unchanged). Before that build, such
  a call failed with `parent_not_active`. Still refused: `delegate_task`, `create_threads` and `request_secret`,
  and any call from a subagent that finished and was resumed by its own background task. After
  a restart, T3 now wakes a thread whose subagent's background work the restart cut
  (pingdotgg/t3code#19750). The mechanism is unchanged in 0.1.4-nightly.20261028.3822, but since
  0.1.3-nightly.20261025.3669 T3's injected instructions steer away from it
  (pingdotgg/t3code#24850, `orchestrationInstructions.ts`), and since pingdotgg/t3code#27139
  (0.1.7-nightly.20261102.4093) they say it outright: "Claude `Agent`, `run_in_background:false`
  ... Background agent: `delegate_task`, never a background `Agent`". The mechanism is unchanged
  in 0.1.8-nightly.20261104.4165 (`threadAccess.ts` changed only its imports). Since pingdotgg/t3code#30257
  (0.1.8-nightly.20261104.4179) `request_secret` takes a pasted `value` and saves it to a file with
  no card, but that path runs after the active-run check, so a background subagent is still
  refused. `implement-spec` moved its background implementers
  to `delegate_task` on 2026-10-26 (`implementer-worktrees`).
- **Used by:** `skills/implement/PREVIEW.md` § The loop step 1 (parallel subagents each open their
  own tab)
- **Breaks if:** T3 again ties a caller's tools to the parent's active run, so a background
  subagent's preview calls fail once the parent's turn ends.

### login-shell-path

- **Relies on:** T3, and the Claude Code and Codex sessions it starts, inherit PATH from the
  desktop login session, so a line in `~/.profile` reaches the agent's shell. Since
  pingdotgg/t3code#28556 (0.1.7-nightly.20261101.4035) the desktop starts on a cached PATH merged
  with the inherited one (`shell-environment-cache.json`), probes the login shell in the
  background and passes the result to the server, so a PATH change reaches only sessions started
  after that probe finishes (5 s timeout per shell;
  `apps/desktop/src/shell/DesktopShellEnvironment.ts`). A provider process started earlier keeps
  the PATH it started with until it restarts. Unchanged in 0.1.8-nightly.20261109.4399:
  pingdotgg/t3code#33153 only adds `awaitUserShellDiscovery`, which tells whether the user's own
  login shell or a fallback gave the PATH, for setting up the `t3` command. Since
  pingdotgg/t3code#35033 (0.1.10-nightly.20261112.4580) the first shell that times out at 5 s is
  read once more with 20 s, for a profile slow only while the machine boots.
  Since pingdotgg/t3code#35617 (0.1.10-nightly.20261114.4682) the desktop's login-shell probe
  keeps a profile's own `PATH` even when that `PATH` drops `printenv`;
  `~/.profile` still reaches the sessions, so the hook's check stands.
- **Used by:** `hooks/check-tool-path.sh` (the SessionStart warning)
- **Breaks if:** T3 starts agent sessions with a shell environment of its own, so `~/.profile` no
  longer reaches them.

### session-hooks-loaded

- **Relies on:** the Claude Code and Codex sessions T3 starts load the user-level hooks
  (`~/.claude/settings.json`, `~/.codex/hooks.json`) as well as the project's. Not checked in T3
  source.
- **Used by:** `hooks/`; `install.sh`
- **Breaks if:** T3 starts sessions with a settings or config home of its own, so the user-level
  hooks no longer load.

### fan-out-other-projects

- **Relies on:** `t3_project_list` returns every project with its `id`, `workspaceRoot` and
  `repositoryIdentity` (null for "No project"; else `canonicalKey`, the same for two entries of one
  repo). The list can hold stale entries beside current ones (seen 2026-11-11), so match a project by
  `canonicalKey` and `workspaceRoot`, never by a similar title. `t3_thread_launch` with another project's `projectId` and a `worktree`
  `workspaceStrategy` creates that project's checkout and runs its setup, which `delegate_task`
  refuses for a local `target.projectId` other than the parent's (`delegate-task-reviews`). The
  launch itself is `thread-launch-workspace`; a child's PR comes from `list_thread_pull_requests`
  (`pr-watch-is-native`). Since pingdotgg/t3code#35005 (0.1.10-nightly.20261112.4580) a project's
  identity follows `gh repo set-default`, and since #35080 (same build) an origin URL with a space
  gets one; since #29109 and #29187 (0.1.10-nightly.20261112.4564) `t3_thread_launch` and
  `t3_thread_list` say when the `projectId` names no project.
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): a calling
  thread's `t3_project_list` rows keep only `id`, `title`, `workspaceRoot`,
  `repositoryIdentity.canonicalKey`, `trackedFolders`, `pinnedAt` and `archivedAt`, and a missing
  identity is omitted rather than null (pingdotgg/t3code#64640); `fan-out` § 1's "is null" should
  read "is null or absent" (proposed).
- **Used by:** `skills/fan-out/SKILL.md` §§ 1 and 3
- **Breaks if:** `repositoryIdentity.canonicalKey` or `workspaceRoot` leave the project list, or
  `t3_thread_launch` stops accepting a `projectId` other than the caller's.

### update-review-reads-t3

- **Relies on:** `t3_environment_read` returns the installed build as `serverVersion`, a nightly
  tag that is also a release name on pingdotgg/t3code, and `t3_project_list` returns each
  project's `workspaceRoot`, a git checkout whose `origin` is the project's repo.
- **Used by:** `skills/t3-update-review/SKILL.md` steps 1 and 3;
  `skills/t3-update-review/scripts/changes.py`
- **Breaks if:** `serverVersion` stops matching a release tag, so `changes.py` finds no range, or
  the project list stops giving a checkout path.

### preview-tab-review

- **Relies on:** an agent's `preview_open` with `open: true` shows a dev server's page in the
  thread's preview pane, where the user drives it live, and the user's preview annotations on an
  element reach the agent as `t3-context://v1/preview-annotation/…` links in their message.
  Measured on 0.1.10-nightly.20261114.4682: rubens #256's prototype pilot on 2026-11-15 (one round
  of annotated changes, then the pick), and a page served on a linked machine showed and clicked
  in a delegated child's pane opened from this machine (`runtime: "server"`, headless, reporting
  `visible: false`). Only the live view is relied on: captures stay with the browser CLI
  (`preview-tools-verification`). Since pingdotgg/t3code#49230 `preview_open` and
  `preview_status` return `notVisibleReason` when no client has the tab on screen ("If the user
  should see it, tell them to open it there; opening it again will not show it",
  `NOT_VISIBLE_REASON` in `apps/server/src/preview/ServerBrowser.ts`); both skills tell the user
  to open it in the thread's browser panel and never reopen it.
  Since pingdotgg/t3code#50155 (0.1.15-nightly.20261207.5851) a tab that a connected desktop did
  not take runs in the headless browser, without the user's sign-ins, and its status carries a
  `profileWarning` saying to ask the user to open the T3 Code window and reopen the page in a new
  tab (seen on macOS with the window closed); both skills ask for that on a page behind a sign-in.
- **Used by:** `skills/prototype/UI.md` § 6 (the hand-over); `skills/implement/PREVIEW.md` step 1
- **Breaks if:** the preview pane stops showing an agent's tab to the user, or annotations stop
  reaching the agent; then the hand-over gives the URL, as it does outside T3.

### t3-pr-tools

- **Relies on:** T3's PR toolkit (pingdotgg/t3code#26751, 0.1.11-nightly.20261119.4928;
  `apps/server/src/mcp/toolkits/pullRequests/tools.ts`), hidden from a thread with no forge:
  `pull_request_create` (`title`, `body`, `base`, `draft`, `head`, `labels`) pushes the thread's
  branch, or `head` from another worktree, opens the PR and links it, or returns the open one
  (`created: false`; #45533, #39903, #46233); `pull_request_update` (`number`, `repository`,
  `title`, `body`, `ready`, `state`, labels, reviewers) edits it or sets ready; `pull_request_read`
  with `include: ["threads", "comments", "checks"]` returns the unresolved `reviewThreads` with
  their ids, `comments` with `kind: "review"` and `reviewState` for review bodies, and
  `checkRuns[].required`, hidden comments left out (`gitHubPullRequestJson.ts`), but no
  `mergeStateStatus` or `reviewDecision`; `pull_request_respond` (`reviewThreadId`, `body`,
  `resolved`) replies and resolves in one call, or comments on the PR without a thread id;
  `pull_request_merge` (`expectedHeadSha`, `method`) "Refuses if the head moved from
  expectedHeadSha". T3's injected `<pull_request_linking>` block says "For PRs and their checks,
  prefer pull_request_* tools, ci_logs and ci_rerun over forge CLIs" (#26752, #49008). Below Full
  access, `pull_request_create` asks a person before running the repository's push hooks
  (`projectCommandsForAgent` in `handlers.ts`); every agent thread here runs in Full access.
  Claude Code and Codex name the tools `mcp__<server>__<tool>`; T3's server name is not read here.
  In 0.1.16–0.1.17 (reviewed 2026-12-14): the injected line is now "When pull_request_* tools are
  listed, use them, ci_logs and ci_rerun for PRs and checks, not forge CLIs, unless the user asks"
  (pingdotgg/t3code#50336, 0.1.16-nightly.20261209.5980). `pull_request_create` with a `base`
  returns only an open PR into that same base; an open PR into another base is left alone and a
  new one opened (#53814, 0.1.16-nightly.20261211.6081). `pull_request_merge` intersects the
  repo's merge methods with the target branch's rules (#54922, 0.1.17-nightly.20261213.6171) and,
  on a merge-queue branch, enqueues the PR (#53898, 0.1.16-nightly.20261212.6091). The PR and CI
  tools work in a thread whose project has no recognised remote, through the thread's linked PR
  (#55398, 0.1.17-nightly.20261214.6195); `pull_request_read` comments carry `editedAt` (#54708).
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21):
  `pull_request_create` links a layer into a native GitHub stack by default when its base is
  another open PR's branch, with the same stacks endpoints `gh stack link` calls; `stack: false`
  opts out, and the result carries `stack` (`number`, `url`, `numbers` bottom to top)
  (pingdotgg/t3code#57042, 20261216.6303). `pull_request_merge stack: true` links a plain chain
  first, then merges every layer in one call. `pull_request_read`'s `checks.passed` counts only
  `success`; `skipped` and `neutral` come apart when nonzero (#60199,
  0.1.18-nightly.20261219.6478). `watch_pull_request`, `unwatch_pull_request` and
  `unlink_pull_request` take a bare PR number (#56341). A push stopped by a pre-push hook says so
  (`push_hook_failed`; #56389).
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28):
  `pull_request_read`'s `checkRuns` lists only runs that have not passed (failing, cancelled,
  pending, action-required, placeholders) and, on github.com open PRs, each required check not
  reported yet as pending and required (#67143); passed, skipped and neutral runs are counted in
  `checks` and listed in full only through `passedAndSkippedRunsCursor` (pingdotgg/t3code#64637,
  `isOpenCheck` in `handlers.ts`). `triage.md` § Reading the round still says it returns "each check
  run", so a passed required check reads as missing (proposed fix in the 2026-12-28 report). The
  same PR shortens bots' top-level comments (`<details>` to its summary and size; the original at
  `fullTextCursor`); review bodies and threads are unchanged. A diff over 16,000 characters comes as
  `files` and a `patchFile` (#64705). `watch_pull_request`, `unwatch_pull_request` and
  `read_pull_request_guide` default to the branch's PR (#64638). The injected line now reads "Use
  listed pull_request_* tools, ci_logs and ci_rerun, not forge CLIs, unless asked.
  pull_request_create links for you."; `pull_request_create`'s description adds "First check `head`
  out in a worktree" (#66087) and it skips stack linking into the default branch. GitHub requests
  per PR read, open and merge drop by up to 8× (#62368, #62395).
- **Used by:** `skills/implement/FINISH.md` § 7; `skills/pr/SKILL.md`;
  `skills/implement-spec/SKILL.md` § 3 step 3 and § 4 step 6; `skills/babysit-pr/SKILL.md` §§ 2,
  4 and 4c and `triage.md`; `hooks/check-review-record.sh` and `install.sh` (the PreToolUse
  matcher `mcp__.*__pull_request_(create|update)`, reading `title`, `body`, `base`, `draft`,
  `head`, `ready`, `number` and `repository` from `tool_input`)
- **Breaks if:** a tool is renamed or loses one of those fields, `pull_request_create` stops
  linking, `pull_request_merge` stops refusing a moved head, or the server's tool names stop
  ending in `pull_request_create` and `pull_request_update`, so the hook no longer runs. For a
  stack (`pr` § Stacked PRs, adopted 2026-12-21): `pull_request_create` stops linking a layer
  whose base is an open PR's branch into that stack, or stops reporting a failed link as a `note`,
  or `pull_request_merge`'s `stack: true` stops merging every layer below the given one in one
  operation. Untried: whether `stack: true` refuses a non-linear stack as `gh stack merge` does,
  and whether `gh stack link` on layers T3 already linked is a no-op.

### t3-ci-tools

- **Relies on:** `ci_logs` "Read the tail of a PR's failing check logs, or one named check's"
  (`check`, `tailLines` 1 to 2000, default 200), and `ci_rerun` "Re-run a PR's failing checks, or
  one named check" (pingdotgg/t3code#26752, 0.1.11-nightly.20261119.4928;
  `pullRequests/tools.ts`). `ci_rerun` re-runs failed jobs and "keeps the thread working until a
  read sees them run" (`handlers.ts`); whether a wake follows the rerun is untested, so
  `babysit-pr` keeps its rule for a rerun that leaves only optional checks.
- **Used by:** `skills/babysit-pr/SKILL.md` §§ 2 and 3; `skills/implement/HEAVY.md` § 4 (on an
  open PR)
- **Breaks if:** either tool is renamed, `ci_logs` stops returning failing checks' logs, or
  `ci_rerun` stops re-running only the failed jobs.

### link-issue

- **Relies on:** `link_issue` "Link an issue to a thread so T3 Code shows it beside the thread.
  Link every issue you work on or file", by its `url` or `key`
  (`apps/server/src/mcp/toolkits/issues/tools.ts`, pingdotgg/t3code#19270). Since #49703 a link
  is no longer stored under the wrong project.
- **Used by:** `skills/implement/THREADS.md` ("One thread, one branch, one PR")
- **Breaks if:** the tool is renamed or stops taking an issue URL.

### machine-pressure

- **Relies on:** `t3_environment_read` returns `machine.pressure` with `memory`, `cpu`, `io` and
  `disk`: "`none` is fine even when busy; `elevated` slows agents; `severe` stalls or fails them"
  (`apps/server/src/mcp/toolkits/environment/tools.ts`, a sibling of pingdotgg/t3code#45175).
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): `cpu`
  follows CPU pressure only and `io` disk waits; on Linux a mild memory stall no longer counts
  while the host has at least 10% RAM available and agents use under 90% of their limit
  (pingdotgg/t3code#58649, 20261217.6386). "Severe warnings … unchanged"; the field and its levels
  are unchanged.
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): stalls count
  as a memory shortage only when the host or the agents are within 10% of a memory limit, so
  `severe` is reported less often (pingdotgg/t3code#65118); the CPU figure counts work done between
  readings (#62884).
- **Used by:** `skills/implement-spec/SKILL.md` § 2 (holds the frontier while memory is
  `severe`)
- **Breaks if:** the field moves or its levels change; unmeasured whether `severe` is reached
  before children stall.

### thread-output-schema

- **Relies on:** `t3_thread_launch` and `t3_thread_send` take an `outputSchema` (a JSON Schema;
  the launch needs a `message`), the child returns its result with `t3_submit_output` (`json`,
  checked against the schema, a rejection saying what did not fit), and `t3_thread_wait` with
  `untilOutput: true` returns it as `output`, each call holding at most 45 s
  (pingdotgg/t3code#38874; `packages/contracts/src/orchestratorMcp.ts`,
  `apps/server/src/mcp/toolkits/project/tools.ts`, `thread/tools.ts`). `delegate_task` has no
  `outputSchema`. Since pingdotgg/t3code#53290 (0.1.16-nightly.20261211.6068) a launch with
  `notifyOnCompletion: true` queues one message to the caller once the launched thread's first
  run and the work it delegated end, naming the thread and its outcome, not its reply; so the
  coordinator ends its turn after launching and reads `output` on each wake. The wake is best
  effort: nothing is stored, so a restart or a lost link drops it, it gives up after 24 hours,
  and an archived caller is not woken; fan-out reads every child before its last report.
  In 0.1.17-nightly.20261214.6195 → 0.1.18-nightly.20261221.6559 (reviewed 2026-12-21): with
  `notifyOnCompletion`, the notice is steered into a caller that stays in its turn when the
  provider can take it (Claude and Codex), instead of waiting for the turn to end
  (pingdotgg/t3code#60353, 0.1.18-nightly.20261219.6491); it carries `launchedThreadId` in its
  source.
  In 0.1.18-nightly.20261221.6559 → 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28): launch
  completion notices are stored and survive a restart (pingdotgg/t3code#67080, `LaunchNotices`), so
  "nothing is stored" above no longer holds for a restart; a lost link and the 24-hour limit are
  unchecked. `t3_thread_send` refuses a reused `clientRequestId` for a different message (#62198), a
  `queue` send returns `next` (#66559), and a `steer` to an idle thread starts a turn (#64639).
- **Used by:** `skills/fan-out/SKILL.md` §§ 2, 3 and 4
- **Breaks if:** `outputSchema` or `untilOutput` is dropped, or `t3_submit_output` is renamed;
  then fan-out reads the child's reply with `t3_thread_read`. `notifyOnCompletion` is dropped or
  stops waking the caller: then the coordinator holds its turn on `t3_thread_wait` again.

### thread-search-in-retro

- **Relies on:** `t3_thread_search` matches active threads by title, branch, PR and project, then
  message text, and skips subagent threads; T3 calls it "not exhaustive"
  (`apps/server/src/mcp/toolkits/thread/tools.ts`).
- **Used by:** `skills/retro/SKILL.md` step 6 (a second occurrence of a root cause)
- **Breaks if:** the tool is renamed or stops searching message text; then a root cause seen once
  in the window stays a one-off.

### eval-charts

- **Relies on:** `html_render` takes `path`, a full HTML document, and a `height` of 80 to 2000
  px, and themes the page through CSS variables (`--chart-1` to `--chart-6`, `--muted`,
  `--muted-foreground`, `--radius`, `--font-sans`, `--font-mono`)
  (`apps/server/src/mcp/toolkits/html/tools.ts`). `html_preview`, which measures a page, is
  blocked on this laptop (`## Tools considered`), so `lib/chart.py` computes the height.
- **Used by:** `lib/chart.py`; `evals/reviewer-recall/README.md`, `evals/ask-triage/README.md`
- **Breaks if:** `path` or `height` leave the tool, or the theme variables are renamed (the bars
  lose their colour).

### fan-out-thread-group

- **Relies on:** `t3_thread_group` (pingdotgg/t3code#51000, 0.1.16) puts a thread in a group
  `{id, name}` shared across projects; it is listed only while Settings → Labs → Thread groups
  is on, and `t3_thread_launch` takes no group, so each thread is grouped after its launch.
- **Used by:** `skills/fan-out/SKILL.md` § 3
- **Breaks if:** the tool keeps its name but changes its input; fan-out skips the step whenever
  the tool is not listed, so Labs turning it off breaks nothing.

### thread-read-error-class

- **Relies on:** `t3_thread_read` returns `lastErrorClass` (`usage_limit`, or `provider_error`,
  `transport_error`, `permission_error`, `validation_error`, `unknown`) and `usageLimitResetAt` for
  a thread whose last run failed, and leaves each out otherwise (pingdotgg/t3code#65497,
  0.1.19-nightly.20261227.6898; `OrchestratorMcpThreadDetail` in
  `packages/contracts/src/orchestratorMcp.ts`). At the reset T3 sends the thread "Continue where you
  left off." only with `autoResumeLimitedThreads` on (off by default, on on this laptop;
  `apps/server/src/orchestration-v2/usageLimitRecovery.ts`), and retries a refused one after 2, 5
  and 15 minutes, which the wake 30 minutes after the reset leaves room for. `notifyOnCompletion` sends its one
  message when the limit ends the first run and follows no continuation after it
  (`apps/server/src/mcp/LaunchNotices.ts`), so the coordinator schedules its own wake. Read in the
  source; not yet met on a real limit.
- **Used by:** `skills/fan-out/SKILL.md` §§ 3 and 4
- **Breaks if:** either field or the `usage_limit` value is renamed; a limited child then reads as a
  real failure. If the launch notice starts following the continuation, the scheduled wake can go.

### labs-workflows

- **Relies on:** T3 Labs → Workflows is on (`workflowsEnabled`, off by default) and runs every
  `.ts` file in `~/.t3/workflows` (`docs/user/workflows.md`; T3's own `t3-workflows` skill documents
  the API). `install.sh` links each skill's `workflow.ts` there: `t3-update-review` (Mondays from
  10:00), `upstream-review` and `test-audit` (from 11:00). stack's `weekly-update.ts`, linked from
  its main checkout, updates the dependencies of stack, ringmaster, clockwerk, mirana and
  underthing. The three here share [`lib/weekly.ts`](lib/weekly.ts), which relies on:
  - `every("1 hour")` firing after the laptop sleeps, downtime collapsed into one run. `daily` skips
    a slot missed by more than 10 minutes, as a `fixed_time` scheduled task does. The `claim` step
    lets one tick a week through, in a `store.transaction` on `<name>/claimed-week`, and `skip`
    keeps the others out of run lists.
  - a relative import resolving from the linked file's real path, and an edited import
    loading with the workflow (`reloadImports` in `apps/server/src/workflows/WorkflowRuntime.ts`).
    T3 watches the folder, not what its links point at, so a release reaches a linked file at the
    next rescan or restart;
    Node built-ins import normally, which is how the gate scripts run.
  - an `agent` step in a fresh worktree from `origin/main`, waiting across turns with `quiet`, whose
    `returns` it submits with `t3_submit_output`. A review that dies, times out or gives no result
    pauses its run under Needs you, resumed by hand; one that could not start (no network after a
    wake) is tried again after 5, 20 and 80 minutes. A paused run gives its `concurrency` place back
    (`placesFreed` in `WorkflowEngine.ts`), so it holds up no later week.
  - the T3 gate reading `t3 --version` as `t3 vX.Y.Z`.

  A run's agent thread is hidden from the sidebar: the PR and `t3 workflow show <run>` carry the
  report. The two reviews were `fixed_time` scheduled tasks until 2026-12-28, which lost a week the
  laptop slept through and recorded `succeeded` for a run with no report.
- **Used by:** `skills/t3-update-review/SKILL.md`, `skills/upstream-review/SKILL.md` and
  `skills/test-audit/SKILL.md` § Cadence, with the `workflow.ts` beside each; `lib/weekly.ts`;
  `install.sh`
- **Breaks if:** Labs workflows are turned off or removed, an `every` tick stops firing after a
  sleep, a workflow file reached through a link stops loading or stops importing from its real path,
  a paused run keeps its `concurrency` place, or a member `lib/weekly.ts` takes from `T3` is renamed.
  The weekly reviews then stop, and nothing else says so.

## Watching

### t3json-manual-import

- **Workaround:** T3 runs no setup, in a thread's worktree or an implementer's checkout, until its
  own copy of a project's scripts holds `t3.json`'s, and a `t3.json` change reaches that copy only
  through an import. Each session checks the copy with `t3_project_read` and writes `t3.json`'s
  scripts into it with `t3_project_update` when it lacks the setup or its command differs; with
  folded project settings that write reaches new threads since pingdotgg/t3code#42128
  (0.1.12-nightly.20261124.5204; used for four projects on 2026-12-07, after a fresh install ran
  without setup unnoticed). The app's import (project settings → Actions → Import from t3.json)
  does the same.
- **Used by:** `skills/implement/THREADS.md` ("Check the install first"); `agents/implementer.md`
  step 1 (reports `blocked` when the setup did not run)
- **Would improve if:** T3 reads `runOnWorktreeCreate` from the checked-in `t3.json` without an
  import (`setupProjectScript` in `packages/shared/src/projectScripts.ts` sees only imported
  scripts).
- **Watch:** pingdotgg/t3code#5063 (closed 2026-08-15, yet the runner still reads only imported
  scripts)

### storage-cleanup-stack-layers

- **Workaround:** none: a worktree whose PR merged into
  another PR's branch stays until the user removes it, since T3 counts only merges into the
  default branch (`storageCleanupPullRequestMerged`).
- **Used by:** nothing; kept to see when T3 closes the gap
- **Would improve if:** T3's merged-worktree cleanup accepts a PR merged into a stack parent.
- **Watch:** pingdotgg/t3code discussions/24108 (open; posted 2026-10-23 after #14758 closed
  `not_planned` with feature requests sent to Ideas); `storageCleanupPullRequestMerged` in
  `apps/server/src/storageCleanup.ts` (its `baseRef === defaultBranch` condition)

### storage-cleanup-orphan-folders

- **Workaround:** none: a folder in T3's managed folder
  that no thread uses stays until the user removes it. T3 lists such folders, with
  their sizes, under Settings → Maintenance → Last run (pingdotgg/t3code#19749), but never removes
  them, and the report has no MCP tool. `t3_worktree_list` cannot find them either: it lists
  git's branch refs and the checkout each one is in, with no thread and no detached worktree
  (seen on 2026-10-17), so an orphan on a branch is listed like any other. An orphan is a folder
  no live thread's `worktreePath` (from `t3_thread_read`) names. Since pingdotgg/t3code#25883
  (0.1.8-nightly.20261108.4353) the report also finds a project worktree nested deeper in a plain
  folder (`<repo>/replay/<n>`), from each project's `git worktree list`, and lists it as "No thread
  uses this worktree" instead of listing its holding folder; still not removed.
- **Used by:** nothing; kept to see when T3 closes the gap
- **Would improve if:** T3's cleanup removes an orphan folder by the same rules as a thread's
  worktree, or offers it to the user to remove.
- **Watch:** `apps/server/src/storageCleanup.ts`; no upstream issue found yet

### worktree-remove-hook

- **Workaround:** none: a project's per-worktree
  resources (a database) outlive the worktree, because T3 runs no script when it removes one:
  `t3.json` has `runOnWorktreeCreate` and `runOnSettle`, and nothing on removal for a
  single-repository project.
- **Used by:** nothing; kept to see when T3 closes the gap
- **Would improve if:** `t3.json` gains a script T3 runs in or for a worktree it is about to
  remove, in a single-repository project; then each project moves its teardown there.
- **Watch:** `packages/contracts/src/t3ProjectFile.ts`; pingdotgg/t3code#35925 added
  `worktreeLayout.remove`, but only for "a project tracking several repositories", and it
  replaces T3's own removal there, so it does not meet the condition

### pr-watch-unreported-checks

- **Workaround:** `babysit-pr` reads the round on every wake and treats a required check not
  reported yet, a check still running or `mergeStateStatus` `UNKNOWN` as not ready. In T3 it ends
  the turn on the watch and waits on nothing else, as T3's runtime instructions require: "For PR
  waits, no sleep, loops, gh --watch, Monitor or ScheduleWakeup" (`runtimeInstructions.ts`;
  unscoped since pingdotgg/t3code#24850, scoped to PRs by pingdotgg/t3code#26681,
  0.1.6-nightly.20261031.3969). Where no wake will come it acts on the wake it has: a red check
  or an open finding goes to triage at once, so one push may not answer a whole round, and a
  required check unreported once every other check has finished is reported as BLOCKED. One gap
  stays: a required check that never reports while another still runs ends the turn, and no wake
  follows. That gap, and a wake the watch misses outright (rubens #79 and en-escena #1752, seen
  2026-11-02 and 2026-11-03: every check passed and no wake came), are covered by a one-time
  `schedule_task` (`{type: "once", runAt}`, bound to the thread by default), the **backstop**:
  `babysit-pr` makes one per PR on its first wait and moves it 20 minutes out (`schedule_task`
  with its `scheduledTaskId`, found again with `list_scheduled_tasks` by its title, `Backstop PR #<n>` (the list leaves out
  prompts since #52386), when the
  session lost the id) before each later turn it ends on the watch; its run re-reads the
  round (rubens #220, 2026-11-09: the watch missed a wake and the backstop's run merged it).
  Since pingdotgg/t3code#37991 and #38463 (0.1.11-nightly.20261117.4838, 20261118.4877) T3
  deletes a backstop once its run completes at or after its `runAt`; then `schedule_task` with
  its `scheduledTaskId`, and `delete_scheduled_task`, fail with `task_not_found` ("Scheduled task
  <id> was not found.", `loadScheduledTask` in `OrchestratorMcpService.ts`), and `babysit-pr`
  § 2 still says to move it "even after it has run". Until that build T3
  never removed it by itself: a `once` task that ran stayed listed with `nextRunAt` null
  (`nextRunAfterRun`; `nextScheduledRunAt` in `apps/server/src/scheduledTasks/Schedule.ts`),
  `enabled: false` keeps the row, and `ScheduledTaskService.deleteForThread`
  (`apps/server/src/scheduledTasks/ScheduledTaskService.ts`) runs only when its thread is deleted
  (`apps/server/src/orchestration-v2/ThreadDeletion.ts`, through the `scheduled-tasks.cleanup`
  effect and `ResourceCleanupService.cleanupScheduledTasks`), never when it is settled or
  archived. So `babysit-pr` § 5 deletes it with `delete_scheduled_task`; nothing sweeps one left
  behind (over 14 days to 2026-11-12, 4 of 59 babysat sessions only disabled
  it, 4 more left it, and one thread made 7 by scheduling on every wait). Until
  pingdotgg/t3code#29450 (0.1.7-nightly.20261103.4106) a watch stopped for good after eight failed
  host reads, so a network outage ended it silently; it now keeps reading through `failed` host
  errors. That may explain the missed wakes above (not checked against their logs); the one-time
  re-read stays for the never-reporting check. pingdotgg/t3code#37741 (0.1.10-nightly.20261116.4800) is a likely cause of the missed wakes above (every check passed, no wake): a pass before the watch's first sweep was taken as its baseline. A watch now reads at once; the backstop stays for the never-reporting check. Outside T3 the background
  `gh pr checks --watch` loop stays. Chosen by the user on 2026-11-01.
- **Used by:** `skills/babysit-pr/SKILL.md` § 2 (the T3 and outside-T3 waits and the state table)
  and § 5 (deleting the backstop)
- **Would improve if:** `watch_pull_request` wakes the thread when a required check has not
  reported, and once every check has finished rather than only on a failure or on all required
  checks passing; then those two cases need no handling of their own. It would also improve if
  T3 deletes a `once` task after it runs, or deletes a thread's bound tasks when the thread is
  settled or archived; then the § 5 delete is not needed.
  Deletion after a completed run is met (above); a backstop whose run failed or was stopped, one
  disabled before it ran, and one still due on a settled or archived thread are still left.
- **Partly met in:** 0.1.3-nightly.20261023.3566. T3 now wakes once the other checks finish after
  the required ones passed early (pingdotgg/t3code#23904), and once when a GitHub head has had no
  checks for 15 minutes or more (pingdotgg/t3code#23863; on time since #25437). Still no wake
  while a required check has not reported and others have, nor when the rest finish after a red
  check woke the thread. Since pingdotgg/t3code#34624 (0.1.10-nightly.20261112.4564) a workflow run
  still queued with no jobs counts as pending, so a skipped advisory check no longer wakes "checks
  passed" before CI starts; a required check GitHub has not created yet was PR #28200's (closed unmerged 2026-12-28; #67143 below).
  Partly met again in pingdotgg/t3code#39596: a watch wakes once every check has finished
  ("Every check has finished…: N passed, M still failing", `checks-finished` in
  `pullRequestWatch.ts`), so the rest finishing after a red check now wakes the thread, and
  `babysit-pr` § 2 no longer gives that as its reason to triage at once (2026-12-07). Since
  #40866 a watch whose checks already pass says so in its result (`pr-watch-is-native`), which
  closes the baseline gap the backstop covered. A required check that never reports while
  another runs still wakes nothing, so the backstop stays.
  Partly met again in pingdotgg/t3code#67143 (merged 2026-12-27, in 0.1.19-nightly.20261227.6898;
  reviewed 2026-12-28): on an open github.com PR, each required check of the base's protection
  or rulesets that no reported check carries (on the test merge commit when it has a status,
  else the head) is added once as pending and required
  ("Waiting for this required check to report a status."), in `pull_request_read`, linked
  summaries and the watch, so a passed wake no longer comes before an aggregate `needs:` job
  exists. The watch's passed and finished wakes both wait while it is pending, so a required
  check that never reports now wakes nothing even once every other check has finished:
  `babysit-pr` § 2's "other checks finished and a required one unreported" row is reached only
  through the backstop. The backstop stays. Since pingdotgg/t3code#64804 the `schedule_task`
  description opens "Only if the user asks to schedule; to watch and report back, wait in this
  session", which an agent may read against the backstop the user chose on 2026-11-01
  (proposed: `babysit-pr` § 2 says so).
- **Watch:** pingdotgg/t3code#28200 (closed unmerged 2026-12-28, superseded by #67143); discussions/18047 (open); discussions/23245 (open; #16924, converted
  2026-10-22); #17831 (closed without merging on 2026-10-14)

### pr-watch-behind-base

- **Workaround:** `babysit-pr` sees `BEHIND` only when it reads the round on another wake, then
  updates once (§ 4b). A PR handed back READY that falls behind later is the user's to update, or
  the launcher's when it holds the merge.
- **Used by:** `skills/babysit-pr/SKILL.md` § 2 (the `BEHIND` row) and § 4b
- **Would improve if:** `watch_pull_request` wakes the thread when the PR's merge state becomes
  `BEHIND`.
- **Partly built in:** 0.1.10-nightly.20261115.4723 (pingdotgg/t3code#30312): a watch wakes with
  "The branch requires a rebase onto <base>." when the PR's snapshot carries `rebaseRequired`
  (`needs-rebase` in `apps/server/src/orchestration-v2/pullRequestWatch.ts`). Only the GitLab
  adapter sets it (`detailed_merge_status: need_rebase`); GitHub leaves it absent, so a GitHub
  `BEHIND` still wakes nothing. A GitHub adapter setting the same field meets this entry.
- **Watch:** pingdotgg/t3code discussions/18047, the same proposal as `pr-watch-unreported-checks`

### pr-watch-unresolved-threads

- **Workaround:** `babysit-pr` reads the round itself before the first `watch_pull_request` call
  and on every wake: unresolved threads, review-body findings and red checks.
- **Used by:** `skills/babysit-pr/SKILL.md` § 2
- **Would improve if:** `watch_pull_request` wakes on unresolved review threads that the branch's
  resolution rules hold open.
- **Watch:** pingdotgg/t3code discussions/23305 (open; #17703, converted 2026-10-22)

### remote-child-files

- **Workaround:** a reply's image renders from a path on the machine the thread runs on. A child
  delegated to a linked environment (`target.environmentId`) saves its captures on that machine,
  so the same path shows "Image unavailable" in the parent's thread (rubens #105's browser check
  on 2026-11-03). The parent copies each file to its own machine first, with the access the
  user's instructions give for that machine, and lists the path when it has none. No T3 tool
  reads or moves a file between environments (0.1.7-nightly.20261103.4138):
  `t3_attachment_prepare_upload` uploads to the caller's own server, and
  `t3_thread_send_attachments` sends to a thread there.
- **Used by:** `skills/implement/FINISH.md` § 7
- **Would improve if:** T3 renders a remote child's file in the parent's thread, or a tool fetches a
  file from a linked environment; then the copy step goes away.
- **Watch:** no upstream issue yet; check each update's MCP tool list for a cross-environment file
  tool

### preview-tools-verification

- **Workaround:** projects drove UI verification with a browser CLI (`playwright-cli`) because
  T3's preview screenshots blurred mid-animation, the viewport resized itself and clicks failed
  when a menu closed in between. On trial since 2026-10-15: in a T3 thread, `implement` step 4
  drives with the preview tools (`skills/implement/PREVIEW.md`), and the final report notes where
  they fell short. en-escena's probe on 2026-10-16 found the three old faults gone (no viewport
  drift in 10 reads, 6 of 6 menu clicks landed, no capture caught mid-transition) and two
  capture faults in their place, both from one cause. `preview_snapshot` caps the PNG at
  1280 px wide (`MAX_SCREENSHOT_WIDTH`, hardcoded, no option), so any viewport wider than
  640 CSS px is captured through a scaled CDP clip: a 1440 design width comes out shrunk, and a
  `backdrop-filter` blur renders as mirrored tiles of the page's top-left corner (checked
  2026-10-17: tiled at the default 1280×800, correct at 640×400). So a project whose dialogs blur
  their backdrop, or whose design width is over 1280, takes its images with its browser CLI (its
  `verification.md` § Evidence says so). Recordings capture unscaled: a frame from one is
  full-size (2×) and renders the blur correctly, but extracting it needs an MP4 decoder (no
  system `ffmpeg`; Playwright's bundled one reads no MP4) and is lossy, so the browser CLI stays.
  The tools need "Agent browser access" on in Settings and, on Ubuntu 23.10+, a one-time
  `sudo t3 browser setup`; both were missing until 2026-10-16, so no thread used them before.
  Rubens' PRD #16 run on 2026-10-27 (desktop 0.1.4-nightly.20261027.3783) met three faults,
  each worked around in `PREVIEW.md`: a tab the preview pane does not show runs no
  `requestAnimationFrame`, so clicks time out waiting for stable frames (with `open: true` too);
  after `preview_resize` to 1440×900 the response always said 1280x800 and the page laid out at
  either width; and mid-session captures came out blurred on a page with no CSS filters, where
  `playwright-cli` took the same screens sharp at 1440×900. pingdotgg/t3code#22877
  (0.1.4-nightly.20261027.3796) may explain the resize fault: when the desktop attached its page
  more than 10 s late, the agent drove a headless page while the panel showed another; now the
  panel streams the server's page. Rubens' drives on 2026-10-27 to 2026-10-29 (PRs #20, #29, #36,
  #43, #53) answer part of it. The 1280×800 report was the capture cap: Spec 16 later read
  `innerWidth` 1440 the whole time. One thread still saw the layout flip ("1280 px after a resize
  to 1440, then 1440 after a resize to 1280", #36), so `preview_resize` is still unsettled. Snapshot
  timeouts became the blocker. "Later snapshots timed out every time" (#43), and #53 found them
  "still timing out, even with the tab shown", which leaves the snapshot-paints-a-frame workaround
  nothing to work with. A fresh tab cleared it once (#20). #36 and #53 took every capture with
  `playwright-cli`. Smaller gaps, now in `PREVIEW.md` step 4: `type` appends to a filled field;
  a date input takes only ISO text (the browser's locale is en-US); `press Tab` moves no focus; a
  loose CSS selector (`main button`) caught the wrong button. Since pingdotgg/t3code#28027
  (0.1.7-nightly.20261101.4035) `preview_open` also takes the dev-server `target`
  of `preview_navigate`, which wins over `url`; `PREVIEW.md`'s URL still works. Since
  pingdotgg/t3code#23489 (0.1.7-nightly.20261103.4119) a timed-out click names its target and
  says "The click may have happened; check the page before retrying", with whether the target
  still matches (`namedTargetTimeout` in `ServerBrowserPage.ts`), so some of the trial's lost
  clicks may have been dispatched clicks whose wait timed out. Since pingdotgg/t3code#60681
  (reviewed 2026-12-28) it says "Click dispatch is unknown. Check the page before retrying."
  with how many elements matched after the timeout, `hover` too. A failed `preview_open` no longer
  leaves a hidden tab (pingdotgg/t3code#29865, #29885). Snapshot capture is unchanged through
  0.1.8-nightly.20261107.4314 (`ServerBrowserPage.ts` only moved its errors to a tagged class), so
  no snapshot fault moved. Since pingdotgg/t3code#30306 (same build) the server's headless browser
  closes after five idle minutes, and the next agent tab starts it cold (about 190 ms); since
  pingdotgg/t3code#24186 (0.1.8-nightly.20261105.4205) idle agent tabs free a slot when the
  32-tab limit is full. Since pingdotgg/t3code#28255 (0.1.8-nightly.20261108.4353)
  `preview_snapshot` with `save: true` also keeps the uncapped capture and writes that to disk;
  the agent's image stays 1280 px wide, and capture and timing are unchanged. Since
  pingdotgg/t3code#32861 (0.1.9-nightly.20261110.4478; closes #32848) a fresh desktop tab is
  announced only once its first page is up: before, 11 of 30 new `about:blank` tabs (16 of 30
  under load) lost every `preview_wait_for`, locator `preview_act` and `preview_snapshot` for
  good while `preview_evaluate` still worked, which matches the trial's lost clicks and the
  agent's turn to `preview_evaluate` from rubens #72 on (not checked against their logs). Since
  pingdotgg/t3code#23589 (0.1.9-nightly.20261110.4452) a tab the desktop shows reads
  `visible: true` and is the default for a call without `tabId`; since pingdotgg/t3code#33745
  (0.1.9-nightly.20261111.4515) a snapshot of a page with a large accessibility tree keeps 2,000
  characters of `visibleText` instead of none; since pingdotgg/t3code#31925
  (0.1.9-nightly.20261110.4465) `preview_evaluate` accepts top-level `await`. `t3_preview_close`,
  `PREVIEW.md` step 7's close, is unchanged. Since pingdotgg/t3code#24829
  (0.1.10-nightly.20261112.4564; closes #24812) desktop snapshots work again after the CDP relay
  reconnects. #23936 stays open, so **Retry when** is still not met. In the same builds: a
  locator that matches several elements is reported as ambiguous, no longer as an invalid
  selector (#34205); `preview_wait_for` stops at its timeout when the page stops answering
  (#32846); `preview_open` reports a tab it shows as visible (#26055); a desktop tab detached
  during setup no longer blocks later tabs (#34252); `preview_evaluate` always returns by value
  (#22948); and a recording keeps the page's last state (#33931) and stays decodable after a
  resize (#10495). Since 0.1.6-nightly.20261030.3904
  the preview browser runs in an agent scope, with the agents' +800 OOM score, low CPU weight and
  memory limits (pingdotgg/t3code#27239, #27176): "under agent memory pressure the preview
  browser is throttled too". Whether that bears on the snapshot timeouts is untested; a preview
  run's notes on memory pressure would settle it.
  Recordings are made with `preview_recording_start` and `preview_recording_stop`
  (`skills/implement/PREVIEW.md` step 6; en-escena's and pcp's `docs/agents/verification.md`).
- **Used by:** `skills/implement/PREVIEW.md`; `skills/implement/CHECK.md` § 4; `contract.md`
  (the `verification.md` row)
- **Would improve if:** both hold, in the installed T3: a snapshot renders `backdrop-filter`
  correctly at a desktop viewport (pingdotgg/t3code#20899), and it saves at the viewport's size
  or the user accepts images 1280 px wide; and Rubens' three faults are gone (a hidden tab draws
  frames, `preview_resize` holds and reports the width the page gets, captures stay sharp). A fix to #20899 alone leaves this entry
  **watching** while the cap stands; ask the user about the 1280 px images. **Ready** only once
  en-escena's dialog probe passes (`/administracion/resultados`, Acciones → Descargar,
  1440×900). Adoption is then two steps: first each project's § Evidence
  takes its images with `preview_snapshot`, keeping the browser CLI installed; once ten PRs
  verified that way had no lost click, each `verification.md` drops the browser CLI and its
  install, and this entry is resolved.
- **Partly met in:** 0.1.3-nightly.20261026.3717. pingdotgg/t3code#24618 (closes #20899)
  captures at full scale and shrinks the finished PNG in the page, since Chromium "mirrors the
  top-left of the page into a `backdrop-filter` in any capture it shrinks"
  (`shrinkPng` in `ServerBrowserPage.ts`). The 1280 px cap stands (`MAX_SCREENSHOT_WIDTH`), so
  en-escena's dialog probe remains: the user accepted images 1280 px wide on 2026-10-26. The same build's injected
  instructions add a hurdle (pingdotgg/t3code#24850): "Never use `preview_*` to verify or show
  your own edit, even a frontend edit ... Use them only when the current request asks for browser
  work", and the browser section dropped its exception for "a skill or documented repository
  workflow that names one". Since 2026-10-26 `PREVIEW.md` says why its use is asked for: step 4
  and the project's `verification.md` require the drive. Since pingdotgg/t3code#26503
  (0.1.6-nightly.20261031.3969) the rule reads "Never use `preview_*` unasked to verify or show your own
  edit. Use them when the current request asks for browser work, including recording edits", the
  reading `PREVIEW.md` already gives it.
- **Probe:** passed 2026-10-26 in en-escena (`/administracion/resultados`, Acciones → Descargar
  resultados, 1440×900, demo data): the `preview_snapshot` capture, saved at 1280×800, shows the
  dialog's `backdrop-filter: blur(4px)` as an even blur with no tiles, matching a `playwright-cli`
  reference at 1440×900, and the dialog is legible. No capture mid-animation, no viewport drift.
  Faults seen: a role-locator click timed out twice on a visible button ("Ingresar", "Acciones")
  where an `aria-ref` or coordinate click worked; a background tab (`open: false`) drew no focus
  ring; `preview_resize` reports the capture size (1280×800), not the page's.
- **Tools renamed:** since 0.1.3-nightly.20261027.3748 one `preview_act` tool takes `action`
  (`click`, `type`, `hover`, `select`, `drag`, `upload`, `press`, `scroll`) and that action's
  fields, replacing the eight tools of those names (pingdotgg/t3code#25423).
- **Trial result:** decided by the user on 2026-11-02: the browser CLI clicks and takes the
  evidence, and `PREVIEW.md` covers a look at a page and a project whose § Drive names no CLI. Step
  one of **Would improve if** ran from 2026-10-26 and is undone. Counted from T3's store for
  2026-10-26 to 2026-11-02, every project: 28 of 125 `preview_act` clicks and 23 of 213
  `preview_snapshot` calls failed. Eleven merged PRs took
  captures with `preview_snapshot`: rubens #20, #29, #43, #69, #72, #73, #74, #75, #76, #81, #83.
  None counts toward step two: #20, #29, #43, #69, #72 and #83 lost clicks; #74 and #76 had
  timed-out snapshots; #75 and #76 report blurred captures; #73 and #81 made no `preview_act` click.
  From #72 on the agent clicked through `preview_evaluate` instead (61 calls with a JavaScript
  click, a dispatched event or a `fetch`, #72 to #83), which skips what a real click checks. Clicks
  failed 23 of 81 times in `open: false` tabs and 3 of 40 in `open: true` ones, unevenly spread
  across threads; snapshots failed 14 of 131 and 9 of 63, so the tab's state does not explain them.
- **Retry when:** #23936 and #24812 are fixed, or #25862 merges. Then one real drive with
  `preview_act` clicks on the current build decides whether step one runs again. A PR counts toward
  step two only with real `preview_act` clicks, none lost, no timed-out snapshot and sharp captures.
- **Met in:** 0.1.10-nightly.20261114.4682, for **Retry when**. Since pingdotgg/t3code#32854
  (0.1.10-nightly.20261113.4630) `preview_resize` waits for a desktop tab to draw and then reports
  its measured size (or omits `viewport` when it cannot measure), the fault "the response always
  said 1280x800" above. pingdotgg/t3code#25862 merged
  2026-11-13 (`fec3b3a227`, in the installed build): a CDP screenshot that gets no frame within
  3 s fails with "The browser is not producing screenshot frames. For a desktop tab, show or
  restore the T3 Code window and try again." instead of holding the snapshot
  (`captureViewport` in `apps/server/src/preview/ServerBrowserPage.ts`). #23936 closed as
  completed on 2026-11-14 with #24130 (`089318005d`, in the build): a timed-out snapshot now names
  its real 10 s deadline and the stages still pending (`pendingStages`: metrics, frames, page
  state, screenshot, accessibility tree). The same diff makes a timed-out click name what
  Playwright last saw ("Playwright last saw: element is ..."), keeps one deadline across a
  click's scroll, box and click, retries a scroll whose element the page replaced, and drags in 5
  steps. Adopting means the one real drive **Retry when** names: a session on a project whose
  `verification.md` § Drive allows it drives a page with `preview_act` clicks (no
  `preview_evaluate` clicks) and `preview_snapshot` captures on this build, and the user decides
  from it whether step one of **Would improve if** runs again. Later builds fix more of the
  drive's faults: hover and drag fail within their own timeout (pingdotgg/t3code#33550,
  0.1.10-nightly.20261114.4695), typing after a coordinate click no longer hangs a tab (#32845,
  20261115.4723), and a `preview_snapshot` without `includeImage` or `save` skips the PNG encode
  (#30305, 20261115.4723), so a snapshot taken for refs is cheaper.
- **Watch:** pingdotgg/t3code#23936 (closed 2026-11-14 with #24130); #24812 (closed 2026-11-12 by
  #24829: snapshots timed out after the CDP relay reconnected); #25862 (merged 2026-11-13: bounds a
  stalled screenshot capture; it replaced #23515); #24130 (merged 2026-11-14: reports the actual
  snapshot timeout); #35160 (closed unmerged 2026-12-07: a hidden agent browser keeps painting
  while the agent drives it); #20899 (the blur, fixed; no issue asks to lift the size
  cap, and #10141, which tried, closed unmerged); `apps/server/src/preview/ServerBrowserPage.ts`
  (`MAX_SCREENSHOT_WIDTH`, `captureViewport`); `apps/server/src/mcp/toolkits/preview/tools.ts`;
  the trial's notes in the final reports of en-escena's and rubens' PRs
  Since #50365 (0.1.16-nightly.20261211.6055) a repeated `preview_snapshot` of the same tab returns
  a diff against the previous one, with `full` to get the whole tree.
- **Retry result** (0.1.10-nightly.20261114.4682, rubens, 2026-11-14): the drive **Retry when**
  names. Clicks held: 14 of 14 in an `open: false` tab, 13 of 15 in an `open: true` one, both
  losses stale refs; 23 snapshots, none timed out. Captures fell short: an `open: true` tab's are
  blurred and upscaled at any size, `fill` included, and the saved size varies (1280×800,
  1440×900, 1600×1000); in an `open: false` tab `preview_resize` reports 1280×800 while the page
  lays out at 1440. A full-page snapshot costs about 6k tokens against about 2k for
  `playwright-cli`, so a flow costs about three times as much, and runs slower.
- **Decided** by the user on 2026-11-16: the browser CLI drives and takes the evidence wherever
  § Drive names one, whatever this entry's faults become. The preview tools' job is the live
  review (`preview-tab-review`). The entry moved from **ready** to **watching**.
- **Would improve if** (replaces the condition above): captures from an `open: true` tab come out
  sharp at the size requested, and `preview_resize` reports the page's width in either tab. This
  now matters only to `PREVIEW.md`'s fallback for a project whose § Drive names no browser CLI
  (pcp today).
- **Since 0.1.12** (pingdotgg/t3code#40081): a fixed-size `preview_resize` the desktop never draws
  fails with "The desktop did not draw the page at the new size. Show or restore the T3 Code
  window and try again." (`ServerBrowser.ts`), where it used to report a false success; `fill`
  never fails this way, and `PREVIEW.md` step 2 asks the user or falls back to `fill` since
  2026-12-07. #39269 resizes a hidden desktop tab at once instead of at the next snapshot, and
  #45961 sizes a desktop-hosted tab for the client watching it: the `open: false` width fault may
  be gone, unverified until a drive confirms it.

### ephemeral-environments

- **Workaround:** threads and their agents run on the laptop. The user wants Capy's model inside T3:
  threads start on an always-on T3 server, and each long task gets a disposable cloud VM. Tried
  from 2026-11-18 to 2026-11-25 by hand (a coordinator VM, cloud VMs linked and delegated to,
  a script to create and wake them) and taken down; on 2026-12-08 the user chose to wait for T3
  rather than build it again. What T3 lacks for it:
  - A child delegated to a linked machine keeps its transcript there only, so a deleted VM takes
    it along, and `retro`, which reads `~/.claude/projects` and `~/.codex/sessions` on its own
    machine, never sees it.
  - Nothing wakes a stopped VM, and linking a new one and refreshing its sign-ins after a resume
    is script work.
  - `delegate_task` over a link refuses `isolation: "worktree"`, so a VM holds one task per repo.
  - Untested: whether element picking and annotations work on a dev server on another machine,
    which 0.1.11 tunnels to the desktop app (`docs/user/remote-access.md` § Browser on a remote
    environment). Prototypes stay on the laptop until that is tried.
- **Used by:** nothing yet
- **Would improve if:** T3 creates, stops, resumes and deletes machines through a provider, keeps
  the transcript of a thread on such a machine on the server that links it, wakes the machine when
  a thread there continues, and handles the link and sign-ins itself: points 1 to 5 of
  pingdotgg/t3code#47266. Point 2 alone fixes `retro`.
- **Watch:** pingdotgg/t3code#47266 (open; filed 2026-12-02 by a maintainer, whose own workflows run
  each on a Boat VM through a 540-line script). Sandbox-provider PRs #27950, #28238, #33116 and
  #27122 were closed for lacking maintainer approval (discussion #27949). Outside T3, read
  2026-12-08: `OmarAlex24/t3-boat-sentinel` (MIT, one maintainer) shows one T3 environment
  that gives each chat its own Boat VM, keeps an asleep chat readable and renders its previews on
  the desktop, but it proxies T3's RPC, so a nightly can break it, and needs a Cloudflare Tunnel;
  exe.dev's t3exe (MIT) is an MCP server that creates a VM, links it, delegates and deletes it
  after 15 idle minutes. Boat (docs.boat.dev/limits): billed per second, a $20 monthly minimum
  covering about 555 hours of 4 vCPU / 8 GB, no compute charge while stopped but no pause
  (memory survives a stop for 10 minutes), disks kept 14 days, 200 starts a day on that plan.

## Ready

None.

## Tools considered`), so `lib/chart.py` computes the height.
- **Used by:** `lib/chart.py`; `evals/reviewer-recall/README.md`, `evals/ask-triage/README.md`
- **Breaks if:** `path` or `height` leave the tool, or the theme variables are renamed (the bars
  lose their colour).

### fan-out-thread-group

- **Relies on:** `t3_thread_group` (pingdotgg/t3code#51000, 0.1.16) puts a thread in a group
  `{id, name}` shared across projects; it is listed only while Settings → Labs → Thread groups
  is on, and `t3_thread_launch` takes no group, so each thread is grouped after its launch.
- **Used by:** `skills/fan-out/SKILL.md` § 3
- **Breaks if:** the tool keeps its name but changes its input; fan-out skips the step whenever
  the tool is not listed, so Labs turning it off breaks nothing.

### labs-workflows

- **Relies on:** T3 Labs → Workflows is on (`workflowsEnabled`, off by default) and runs every
  `.ts` file in `~/.t3/workflows` (`docs/user/workflows.md`; T3's own `t3-workflows` skill documents
  the API). `install.sh` links each skill's `workflow.ts` there: `t3-update-review` (Mondays from
  10:00), `upstream-review` and `test-audit` (from 11:00). stack's `weekly-update.ts`, linked from
  its main checkout, updates the dependencies of stack, ringmaster, clockwerk, mirana and
  underthing. The three here share [`lib/weekly.ts`](lib/weekly.ts), which relies on:
  - `every("1 hour")` firing after the laptop sleeps, downtime collapsed into one run. `daily` skips
    a slot missed by more than 10 minutes, as a `fixed_time` scheduled task does. The `claim` step
    lets one tick a week through, in a `store.transaction` on `<name>/claimed-week`, and `skip`
    keeps the others out of run lists.
  - a relative import resolving from the linked file's real path, and an edited import
    loading with the workflow (`reloadImports` in `apps/server/src/workflows/WorkflowRuntime.ts`).
    T3 watches the folder, not what its links point at, so a release reaches a linked file at the
    next rescan or restart;
    Node built-ins import normally, which is how the gate scripts run.
  - an `agent` step in a fresh worktree from `origin/main`, waiting across turns with `quiet`, whose
    `returns` it submits with `t3_submit_output`. A review that dies, times out or gives no result
    pauses its run under Needs you, resumed by hand; one that could not start (no network after a
    wake) is tried again after 5, 20 and 80 minutes. A paused run gives its `concurrency` place back
    (`placesFreed` in `WorkflowEngine.ts`), so it holds up no later week.
  - the T3 gate reading `t3 --version` as `t3 vX.Y.Z`.

  A run's agent thread is hidden from the sidebar: the PR and `t3 workflow show <run>` carry the
  report. The two reviews were `fixed_time` scheduled tasks until 2026-12-28, which lost a week the
  laptop slept through and recorded `succeeded` for a run with no report.
- **Used by:** `skills/t3-update-review/SKILL.md`, `skills/upstream-review/SKILL.md` and
  `skills/test-audit/SKILL.md` § Cadence, with the `workflow.ts` beside each; `lib/weekly.ts`;
  `install.sh`
- **Breaks if:** Labs workflows are turned off or removed, an `every` tick stops firing after a
  sleep, a workflow file reached through a link stops loading or stops importing from its real path,
  a paused run keeps its `concurrency` place, or a member `lib/weekly.ts` takes from `T3` is renamed.
  The weekly reviews then stop, and nothing else says so.

## Watching

### t3json-manual-import

- **Workaround:** T3 runs no setup, in a thread's worktree or an implementer's checkout, until its
  own copy of a project's scripts holds `t3.json`'s, and a `t3.json` change reaches that copy only
  through an import. Each session checks the copy with `t3_project_read` and writes `t3.json`'s
  scripts into it with `t3_project_update` when it lacks the setup or its command differs; with
  folded project settings that write reaches new threads since pingdotgg/t3code#42128
  (0.1.12-nightly.20261124.5204; used for four projects on 2026-12-07, after a fresh install ran
  without setup unnoticed). The app's import (project settings → Actions → Import from t3.json)
  does the same.
- **Used by:** `skills/implement/THREADS.md` ("Check the install first"); `agents/implementer.md`
  step 1 (reports `blocked` when the setup did not run)
- **Would improve if:** T3 reads `runOnWorktreeCreate` from the checked-in `t3.json` without an
  import (`setupProjectScript` in `packages/shared/src/projectScripts.ts` sees only imported
  scripts).
- **Watch:** pingdotgg/t3code#5063 (closed 2026-08-15, yet the runner still reads only imported
  scripts)

### storage-cleanup-stack-layers

- **Workaround:** none: a worktree whose PR merged into
  another PR's branch stays until the user removes it, since T3 counts only merges into the
  default branch (`storageCleanupPullRequestMerged`).
- **Used by:** nothing; kept to see when T3 closes the gap
- **Would improve if:** T3's merged-worktree cleanup accepts a PR merged into a stack parent.
- **Watch:** pingdotgg/t3code discussions/24108 (open; posted 2026-10-23 after #14758 closed
  `not_planned` with feature requests sent to Ideas); `storageCleanupPullRequestMerged` in
  `apps/server/src/storageCleanup.ts` (its `baseRef === defaultBranch` condition)

### storage-cleanup-orphan-folders

- **Workaround:** none: a folder in T3's managed folder
  that no thread uses stays until the user removes it. T3 lists such folders, with
  their sizes, under Settings → Maintenance → Last run (pingdotgg/t3code#19749), but never removes
  them, and the report has no MCP tool. `t3_worktree_list` cannot find them either: it lists
  git's branch refs and the checkout each one is in, with no thread and no detached worktree
  (seen on 2026-10-17), so an orphan on a branch is listed like any other. An orphan is a folder
  no live thread's `worktreePath` (from `t3_thread_read`) names. Since pingdotgg/t3code#25883
  (0.1.8-nightly.20261108.4353) the report also finds a project worktree nested deeper in a plain
  folder (`<repo>/replay/<n>`), from each project's `git worktree list`, and lists it as "No thread
  uses this worktree" instead of listing its holding folder; still not removed.
- **Used by:** nothing; kept to see when T3 closes the gap
- **Would improve if:** T3's cleanup removes an orphan folder by the same rules as a thread's
  worktree, or offers it to the user to remove.
- **Watch:** `apps/server/src/storageCleanup.ts`; no upstream issue found yet

### worktree-remove-hook

- **Workaround:** none: a project's per-worktree
  resources (a database) outlive the worktree, because T3 runs no script when it removes one:
  `t3.json` has `runOnWorktreeCreate` and `runOnSettle`, and nothing on removal for a
  single-repository project.
- **Used by:** nothing; kept to see when T3 closes the gap
- **Would improve if:** `t3.json` gains a script T3 runs in or for a worktree it is about to
  remove, in a single-repository project; then each project moves its teardown there.
- **Watch:** `packages/contracts/src/t3ProjectFile.ts`; pingdotgg/t3code#35925 added
  `worktreeLayout.remove`, but only for "a project tracking several repositories", and it
  replaces T3's own removal there, so it does not meet the condition

### pr-watch-unreported-checks

- **Workaround:** `babysit-pr` reads the round on every wake and treats a required check not
  reported yet, a check still running or `mergeStateStatus` `UNKNOWN` as not ready. In T3 it ends
  the turn on the watch and waits on nothing else, as T3's runtime instructions require: "For PR
  waits, no sleep, loops, gh --watch, Monitor or ScheduleWakeup" (`runtimeInstructions.ts`;
  unscoped since pingdotgg/t3code#24850, scoped to PRs by pingdotgg/t3code#26681,
  0.1.6-nightly.20261031.3969). Where no wake will come it acts on the wake it has: a red check
  or an open finding goes to triage at once, so one push may not answer a whole round, and a
  required check unreported once every other check has finished is reported as BLOCKED. One gap
  stays: a required check that never reports while another still runs ends the turn, and no wake
  follows. That gap, and a wake the watch misses outright (rubens #79 and en-escena #1752, seen
  2026-11-02 and 2026-11-03: every check passed and no wake came), are covered by a one-time
  `schedule_task` (`{type: "once", runAt}`, bound to the thread by default), the **backstop**:
  `babysit-pr` makes one per PR on its first wait and moves it 20 minutes out (`schedule_task`
  with its `scheduledTaskId`, found again with `list_scheduled_tasks` by its title, `Backstop PR #<n>` (the list leaves out
  prompts since #52386), when the
  session lost the id) before each later turn it ends on the watch; its run re-reads the
  round (rubens #220, 2026-11-09: the watch missed a wake and the backstop's run merged it).
  Since pingdotgg/t3code#37991 and #38463 (0.1.11-nightly.20261117.4838, 20261118.4877) T3
  deletes a backstop once its run completes at or after its `runAt`; then `schedule_task` with
  its `scheduledTaskId`, and `delete_scheduled_task`, fail with `task_not_found` ("Scheduled task
  <id> was not found.", `loadScheduledTask` in `OrchestratorMcpService.ts`), and `babysit-pr`
  § 2 still says to move it "even after it has run". Until that build T3
  never removed it by itself: a `once` task that ran stayed listed with `nextRunAt` null
  (`nextRunAfterRun`; `nextScheduledRunAt` in `apps/server/src/scheduledTasks/Schedule.ts`),
  `enabled: false` keeps the row, and `ScheduledTaskService.deleteForThread`
  (`apps/server/src/scheduledTasks/ScheduledTaskService.ts`) runs only when its thread is deleted
  (`apps/server/src/orchestration-v2/ThreadDeletion.ts`, through the `scheduled-tasks.cleanup`
  effect and `ResourceCleanupService.cleanupScheduledTasks`), never when it is settled or
  archived. So `babysit-pr` § 5 deletes it with `delete_scheduled_task`; nothing sweeps one left
  behind (over 14 days to 2026-11-12, 4 of 59 babysat sessions only disabled
  it, 4 more left it, and one thread made 7 by scheduling on every wait). Until
  pingdotgg/t3code#29450 (0.1.7-nightly.20261103.4106) a watch stopped for good after eight failed
  host reads, so a network outage ended it silently; it now keeps reading through `failed` host
  errors. That may explain the missed wakes above (not checked against their logs); the one-time
  re-read stays for the never-reporting check. pingdotgg/t3code#37741 (0.1.10-nightly.20261116.4800) is a likely cause of the missed wakes above (every check passed, no wake): a pass before the watch's first sweep was taken as its baseline. A watch now reads at once; the backstop stays for the never-reporting check. Outside T3 the background
  `gh pr checks --watch` loop stays. Chosen by the user on 2026-11-01.
- **Used by:** `skills/babysit-pr/SKILL.md` § 2 (the T3 and outside-T3 waits and the state table)
  and § 5 (deleting the backstop)
- **Would improve if:** `watch_pull_request` wakes the thread when a required check has not
  reported, and once every check has finished rather than only on a failure or on all required
  checks passing; then those two cases need no handling of their own. It would also improve if
  T3 deletes a `once` task after it runs, or deletes a thread's bound tasks when the thread is
  settled or archived; then the § 5 delete is not needed.
  Deletion after a completed run is met (above); a backstop whose run failed or was stopped, one
  disabled before it ran, and one still due on a settled or archived thread are still left.
- **Partly met in:** 0.1.3-nightly.20261023.3566. T3 now wakes once the other checks finish after
  the required ones passed early (pingdotgg/t3code#23904), and once when a GitHub head has had no
  checks for 15 minutes or more (pingdotgg/t3code#23863; on time since #25437). Still no wake
  while a required check has not reported and others have, nor when the rest finish after a red
  check woke the thread. Since pingdotgg/t3code#34624 (0.1.10-nightly.20261112.4564) a workflow run
  still queued with no jobs counts as pending, so a skipped advisory check no longer wakes "checks
  passed" before CI starts; a required check GitHub has not created yet was PR #28200's (closed unmerged 2026-12-28; #67143 below).
  Partly met again in pingdotgg/t3code#39596: a watch wakes once every check has finished
  ("Every check has finished…: N passed, M still failing", `checks-finished` in
  `pullRequestWatch.ts`), so the rest finishing after a red check now wakes the thread, and
  `babysit-pr` § 2 no longer gives that as its reason to triage at once (2026-12-07). Since
  #40866 a watch whose checks already pass says so in its result (`pr-watch-is-native`), which
  closes the baseline gap the backstop covered. A required check that never reports while
  another runs still wakes nothing, so the backstop stays.
  Partly met again in pingdotgg/t3code#67143 (merged 2026-12-27, in 0.1.19-nightly.20261227.6898;
  reviewed 2026-12-28): on an open github.com PR, each required check of the base's protection
  or rulesets that no reported check carries (on the test merge commit when it has a status,
  else the head) is added once as pending and required
  ("Waiting for this required check to report a status."), in `pull_request_read`, linked
  summaries and the watch, so a passed wake no longer comes before an aggregate `needs:` job
  exists. The watch's passed and finished wakes both wait while it is pending, so a required
  check that never reports now wakes nothing even once every other check has finished:
  `babysit-pr` § 2's "other checks finished and a required one unreported" row is reached only
  through the backstop. The backstop stays. Since pingdotgg/t3code#64804 the `schedule_task`
  description opens "Only if the user asks to schedule; to watch and report back, wait in this
  session", which an agent may read against the backstop the user chose on 2026-11-01
  (proposed: `babysit-pr` § 2 says so).
- **Watch:** pingdotgg/t3code#28200 (closed unmerged 2026-12-28, superseded by #67143); discussions/18047 (open); discussions/23245 (open; #16924, converted
  2026-10-22); #17831 (closed without merging on 2026-10-14)

### pr-watch-behind-base

- **Workaround:** `babysit-pr` sees `BEHIND` only when it reads the round on another wake, then
  updates once (§ 4b). A PR handed back READY that falls behind later is the user's to update, or
  the launcher's when it holds the merge.
- **Used by:** `skills/babysit-pr/SKILL.md` § 2 (the `BEHIND` row) and § 4b
- **Would improve if:** `watch_pull_request` wakes the thread when the PR's merge state becomes
  `BEHIND`.
- **Partly built in:** 0.1.10-nightly.20261115.4723 (pingdotgg/t3code#30312): a watch wakes with
  "The branch requires a rebase onto <base>." when the PR's snapshot carries `rebaseRequired`
  (`needs-rebase` in `apps/server/src/orchestration-v2/pullRequestWatch.ts`). Only the GitLab
  adapter sets it (`detailed_merge_status: need_rebase`); GitHub leaves it absent, so a GitHub
  `BEHIND` still wakes nothing. A GitHub adapter setting the same field meets this entry.
- **Watch:** pingdotgg/t3code discussions/18047, the same proposal as `pr-watch-unreported-checks`

### pr-watch-unresolved-threads

- **Workaround:** `babysit-pr` reads the round itself before the first `watch_pull_request` call
  and on every wake: unresolved threads, review-body findings and red checks.
- **Used by:** `skills/babysit-pr/SKILL.md` § 2
- **Would improve if:** `watch_pull_request` wakes on unresolved review threads that the branch's
  resolution rules hold open.
- **Watch:** pingdotgg/t3code discussions/23305 (open; #17703, converted 2026-10-22)

### remote-child-files

- **Workaround:** a reply's image renders from a path on the machine the thread runs on. A child
  delegated to a linked environment (`target.environmentId`) saves its captures on that machine,
  so the same path shows "Image unavailable" in the parent's thread (rubens #105's browser check
  on 2026-11-03). The parent copies each file to its own machine first, with the access the
  user's instructions give for that machine, and lists the path when it has none. No T3 tool
  reads or moves a file between environments (0.1.7-nightly.20261103.4138):
  `t3_attachment_prepare_upload` uploads to the caller's own server, and
  `t3_thread_send_attachments` sends to a thread there.
- **Used by:** `skills/implement/FINISH.md` § 7
- **Would improve if:** T3 renders a remote child's file in the parent's thread, or a tool fetches a
  file from a linked environment; then the copy step goes away.
- **Watch:** no upstream issue yet; check each update's MCP tool list for a cross-environment file
  tool

### preview-tools-verification

- **Workaround:** projects drove UI verification with a browser CLI (`playwright-cli`) because
  T3's preview screenshots blurred mid-animation, the viewport resized itself and clicks failed
  when a menu closed in between. On trial since 2026-10-15: in a T3 thread, `implement` step 4
  drives with the preview tools (`skills/implement/PREVIEW.md`), and the final report notes where
  they fell short. en-escena's probe on 2026-10-16 found the three old faults gone (no viewport
  drift in 10 reads, 6 of 6 menu clicks landed, no capture caught mid-transition) and two
  capture faults in their place, both from one cause. `preview_snapshot` caps the PNG at
  1280 px wide (`MAX_SCREENSHOT_WIDTH`, hardcoded, no option), so any viewport wider than
  640 CSS px is captured through a scaled CDP clip: a 1440 design width comes out shrunk, and a
  `backdrop-filter` blur renders as mirrored tiles of the page's top-left corner (checked
  2026-10-17: tiled at the default 1280×800, correct at 640×400). So a project whose dialogs blur
  their backdrop, or whose design width is over 1280, takes its images with its browser CLI (its
  `verification.md` § Evidence says so). Recordings capture unscaled: a frame from one is
  full-size (2×) and renders the blur correctly, but extracting it needs an MP4 decoder (no
  system `ffmpeg`; Playwright's bundled one reads no MP4) and is lossy, so the browser CLI stays.
  The tools need "Agent browser access" on in Settings and, on Ubuntu 23.10+, a one-time
  `sudo t3 browser setup`; both were missing until 2026-10-16, so no thread used them before.
  Rubens' PRD #16 run on 2026-10-27 (desktop 0.1.4-nightly.20261027.3783) met three faults,
  each worked around in `PREVIEW.md`: a tab the preview pane does not show runs no
  `requestAnimationFrame`, so clicks time out waiting for stable frames (with `open: true` too);
  after `preview_resize` to 1440×900 the response always said 1280x800 and the page laid out at
  either width; and mid-session captures came out blurred on a page with no CSS filters, where
  `playwright-cli` took the same screens sharp at 1440×900. pingdotgg/t3code#22877
  (0.1.4-nightly.20261027.3796) may explain the resize fault: when the desktop attached its page
  more than 10 s late, the agent drove a headless page while the panel showed another; now the
  panel streams the server's page. Rubens' drives on 2026-10-27 to 2026-10-29 (PRs #20, #29, #36,
  #43, #53) answer part of it. The 1280×800 report was the capture cap: Spec 16 later read
  `innerWidth` 1440 the whole time. One thread still saw the layout flip ("1280 px after a resize
  to 1440, then 1440 after a resize to 1280", #36), so `preview_resize` is still unsettled. Snapshot
  timeouts became the blocker. "Later snapshots timed out every time" (#43), and #53 found them
  "still timing out, even with the tab shown", which leaves the snapshot-paints-a-frame workaround
  nothing to work with. A fresh tab cleared it once (#20). #36 and #53 took every capture with
  `playwright-cli`. Smaller gaps, now in `PREVIEW.md` step 4: `type` appends to a filled field;
  a date input takes only ISO text (the browser's locale is en-US); `press Tab` moves no focus; a
  loose CSS selector (`main button`) caught the wrong button. Since pingdotgg/t3code#28027
  (0.1.7-nightly.20261101.4035) `preview_open` also takes the dev-server `target`
  of `preview_navigate`, which wins over `url`; `PREVIEW.md`'s URL still works. Since
  pingdotgg/t3code#23489 (0.1.7-nightly.20261103.4119) a timed-out click names its target and
  says "The click may have happened; check the page before retrying", with whether the target
  still matches (`namedTargetTimeout` in `ServerBrowserPage.ts`), so some of the trial's lost
  clicks may have been dispatched clicks whose wait timed out. Since pingdotgg/t3code#60681
  (reviewed 2026-12-28) it says "Click dispatch is unknown. Check the page before retrying."
  with how many elements matched after the timeout, `hover` too. A failed `preview_open` no longer
  leaves a hidden tab (pingdotgg/t3code#29865, #29885). Snapshot capture is unchanged through
  0.1.8-nightly.20261107.4314 (`ServerBrowserPage.ts` only moved its errors to a tagged class), so
  no snapshot fault moved. Since pingdotgg/t3code#30306 (same build) the server's headless browser
  closes after five idle minutes, and the next agent tab starts it cold (about 190 ms); since
  pingdotgg/t3code#24186 (0.1.8-nightly.20261105.4205) idle agent tabs free a slot when the
  32-tab limit is full. Since pingdotgg/t3code#28255 (0.1.8-nightly.20261108.4353)
  `preview_snapshot` with `save: true` also keeps the uncapped capture and writes that to disk;
  the agent's image stays 1280 px wide, and capture and timing are unchanged. Since
  pingdotgg/t3code#32861 (0.1.9-nightly.20261110.4478; closes #32848) a fresh desktop tab is
  announced only once its first page is up: before, 11 of 30 new `about:blank` tabs (16 of 30
  under load) lost every `preview_wait_for`, locator `preview_act` and `preview_snapshot` for
  good while `preview_evaluate` still worked, which matches the trial's lost clicks and the
  agent's turn to `preview_evaluate` from rubens #72 on (not checked against their logs). Since
  pingdotgg/t3code#23589 (0.1.9-nightly.20261110.4452) a tab the desktop shows reads
  `visible: true` and is the default for a call without `tabId`; since pingdotgg/t3code#33745
  (0.1.9-nightly.20261111.4515) a snapshot of a page with a large accessibility tree keeps 2,000
  characters of `visibleText` instead of none; since pingdotgg/t3code#31925
  (0.1.9-nightly.20261110.4465) `preview_evaluate` accepts top-level `await`. `t3_preview_close`,
  `PREVIEW.md` step 7's close, is unchanged. Since pingdotgg/t3code#24829
  (0.1.10-nightly.20261112.4564; closes #24812) desktop snapshots work again after the CDP relay
  reconnects. #23936 stays open, so **Retry when** is still not met. In the same builds: a
  locator that matches several elements is reported as ambiguous, no longer as an invalid
  selector (#34205); `preview_wait_for` stops at its timeout when the page stops answering
  (#32846); `preview_open` reports a tab it shows as visible (#26055); a desktop tab detached
  during setup no longer blocks later tabs (#34252); `preview_evaluate` always returns by value
  (#22948); and a recording keeps the page's last state (#33931) and stays decodable after a
  resize (#10495). Since 0.1.6-nightly.20261030.3904
  the preview browser runs in an agent scope, with the agents' +800 OOM score, low CPU weight and
  memory limits (pingdotgg/t3code#27239, #27176): "under agent memory pressure the preview
  browser is throttled too". Whether that bears on the snapshot timeouts is untested; a preview
  run's notes on memory pressure would settle it.
  Recordings are made with `preview_recording_start` and `preview_recording_stop`
  (`skills/implement/PREVIEW.md` step 6; en-escena's and pcp's `docs/agents/verification.md`).
- **Used by:** `skills/implement/PREVIEW.md`; `skills/implement/CHECK.md` § 4; `contract.md`
  (the `verification.md` row)
- **Would improve if:** both hold, in the installed T3: a snapshot renders `backdrop-filter`
  correctly at a desktop viewport (pingdotgg/t3code#20899), and it saves at the viewport's size
  or the user accepts images 1280 px wide; and Rubens' three faults are gone (a hidden tab draws
  frames, `preview_resize` holds and reports the width the page gets, captures stay sharp). A fix to #20899 alone leaves this entry
  **watching** while the cap stands; ask the user about the 1280 px images. **Ready** only once
  en-escena's dialog probe passes (`/administracion/resultados`, Acciones → Descargar,
  1440×900). Adoption is then two steps: first each project's § Evidence
  takes its images with `preview_snapshot`, keeping the browser CLI installed; once ten PRs
  verified that way had no lost click, each `verification.md` drops the browser CLI and its
  install, and this entry is resolved.
- **Partly met in:** 0.1.3-nightly.20261026.3717. pingdotgg/t3code#24618 (closes #20899)
  captures at full scale and shrinks the finished PNG in the page, since Chromium "mirrors the
  top-left of the page into a `backdrop-filter` in any capture it shrinks"
  (`shrinkPng` in `ServerBrowserPage.ts`). The 1280 px cap stands (`MAX_SCREENSHOT_WIDTH`), so
  en-escena's dialog probe remains: the user accepted images 1280 px wide on 2026-10-26. The same build's injected
  instructions add a hurdle (pingdotgg/t3code#24850): "Never use `preview_*` to verify or show
  your own edit, even a frontend edit ... Use them only when the current request asks for browser
  work", and the browser section dropped its exception for "a skill or documented repository
  workflow that names one". Since 2026-10-26 `PREVIEW.md` says why its use is asked for: step 4
  and the project's `verification.md` require the drive. Since pingdotgg/t3code#26503
  (0.1.6-nightly.20261031.3969) the rule reads "Never use `preview_*` unasked to verify or show your own
  edit. Use them when the current request asks for browser work, including recording edits", the
  reading `PREVIEW.md` already gives it.
- **Probe:** passed 2026-10-26 in en-escena (`/administracion/resultados`, Acciones → Descargar
  resultados, 1440×900, demo data): the `preview_snapshot` capture, saved at 1280×800, shows the
  dialog's `backdrop-filter: blur(4px)` as an even blur with no tiles, matching a `playwright-cli`
  reference at 1440×900, and the dialog is legible. No capture mid-animation, no viewport drift.
  Faults seen: a role-locator click timed out twice on a visible button ("Ingresar", "Acciones")
  where an `aria-ref` or coordinate click worked; a background tab (`open: false`) drew no focus
  ring; `preview_resize` reports the capture size (1280×800), not the page's.
- **Tools renamed:** since 0.1.3-nightly.20261027.3748 one `preview_act` tool takes `action`
  (`click`, `type`, `hover`, `select`, `drag`, `upload`, `press`, `scroll`) and that action's
  fields, replacing the eight tools of those names (pingdotgg/t3code#25423).
- **Trial result:** decided by the user on 2026-11-02: the browser CLI clicks and takes the
  evidence, and `PREVIEW.md` covers a look at a page and a project whose § Drive names no CLI. Step
  one of **Would improve if** ran from 2026-10-26 and is undone. Counted from T3's store for
  2026-10-26 to 2026-11-02, every project: 28 of 125 `preview_act` clicks and 23 of 213
  `preview_snapshot` calls failed. Eleven merged PRs took
  captures with `preview_snapshot`: rubens #20, #29, #43, #69, #72, #73, #74, #75, #76, #81, #83.
  None counts toward step two: #20, #29, #43, #69, #72 and #83 lost clicks; #74 and #76 had
  timed-out snapshots; #75 and #76 report blurred captures; #73 and #81 made no `preview_act` click.
  From #72 on the agent clicked through `preview_evaluate` instead (61 calls with a JavaScript
  click, a dispatched event or a `fetch`, #72 to #83), which skips what a real click checks. Clicks
  failed 23 of 81 times in `open: false` tabs and 3 of 40 in `open: true` ones, unevenly spread
  across threads; snapshots failed 14 of 131 and 9 of 63, so the tab's state does not explain them.
- **Retry when:** #23936 and #24812 are fixed, or #25862 merges. Then one real drive with
  `preview_act` clicks on the current build decides whether step one runs again. A PR counts toward
  step two only with real `preview_act` clicks, none lost, no timed-out snapshot and sharp captures.
- **Met in:** 0.1.10-nightly.20261114.4682, for **Retry when**. Since pingdotgg/t3code#32854
  (0.1.10-nightly.20261113.4630) `preview_resize` waits for a desktop tab to draw and then reports
  its measured size (or omits `viewport` when it cannot measure), the fault "the response always
  said 1280x800" above. pingdotgg/t3code#25862 merged
  2026-11-13 (`fec3b3a227`, in the installed build): a CDP screenshot that gets no frame within
  3 s fails with "The browser is not producing screenshot frames. For a desktop tab, show or
  restore the T3 Code window and try again." instead of holding the snapshot
  (`captureViewport` in `apps/server/src/preview/ServerBrowserPage.ts`). #23936 closed as
  completed on 2026-11-14 with #24130 (`089318005d`, in the build): a timed-out snapshot now names
  its real 10 s deadline and the stages still pending (`pendingStages`: metrics, frames, page
  state, screenshot, accessibility tree). The same diff makes a timed-out click name what
  Playwright last saw ("Playwright last saw: element is ..."), keeps one deadline across a
  click's scroll, box and click, retries a scroll whose element the page replaced, and drags in 5
  steps. Adopting means the one real drive **Retry when** names: a session on a project whose
  `verification.md` § Drive allows it drives a page with `preview_act` clicks (no
  `preview_evaluate` clicks) and `preview_snapshot` captures on this build, and the user decides
  from it whether step one of **Would improve if** runs again. Later builds fix more of the
  drive's faults: hover and drag fail within their own timeout (pingdotgg/t3code#33550,
  0.1.10-nightly.20261114.4695), typing after a coordinate click no longer hangs a tab (#32845,
  20261115.4723), and a `preview_snapshot` without `includeImage` or `save` skips the PNG encode
  (#30305, 20261115.4723), so a snapshot taken for refs is cheaper.
- **Watch:** pingdotgg/t3code#23936 (closed 2026-11-14 with #24130); #24812 (closed 2026-11-12 by
  #24829: snapshots timed out after the CDP relay reconnected); #25862 (merged 2026-11-13: bounds a
  stalled screenshot capture; it replaced #23515); #24130 (merged 2026-11-14: reports the actual
  snapshot timeout); #35160 (closed unmerged 2026-12-07: a hidden agent browser keeps painting
  while the agent drives it); #20899 (the blur, fixed; no issue asks to lift the size
  cap, and #10141, which tried, closed unmerged); `apps/server/src/preview/ServerBrowserPage.ts`
  (`MAX_SCREENSHOT_WIDTH`, `captureViewport`); `apps/server/src/mcp/toolkits/preview/tools.ts`;
  the trial's notes in the final reports of en-escena's and rubens' PRs
  Since #50365 (0.1.16-nightly.20261211.6055) a repeated `preview_snapshot` of the same tab returns
  a diff against the previous one, with `full` to get the whole tree.
- **Retry result** (0.1.10-nightly.20261114.4682, rubens, 2026-11-14): the drive **Retry when**
  names. Clicks held: 14 of 14 in an `open: false` tab, 13 of 15 in an `open: true` one, both
  losses stale refs; 23 snapshots, none timed out. Captures fell short: an `open: true` tab's are
  blurred and upscaled at any size, `fill` included, and the saved size varies (1280×800,
  1440×900, 1600×1000); in an `open: false` tab `preview_resize` reports 1280×800 while the page
  lays out at 1440. A full-page snapshot costs about 6k tokens against about 2k for
  `playwright-cli`, so a flow costs about three times as much, and runs slower.
- **Decided** by the user on 2026-11-16: the browser CLI drives and takes the evidence wherever
  § Drive names one, whatever this entry's faults become. The preview tools' job is the live
  review (`preview-tab-review`). The entry moved from **ready** to **watching**.
- **Would improve if** (replaces the condition above): captures from an `open: true` tab come out
  sharp at the size requested, and `preview_resize` reports the page's width in either tab. This
  now matters only to `PREVIEW.md`'s fallback for a project whose § Drive names no browser CLI
  (pcp today).
- **Since 0.1.12** (pingdotgg/t3code#40081): a fixed-size `preview_resize` the desktop never draws
  fails with "The desktop did not draw the page at the new size. Show or restore the T3 Code
  window and try again." (`ServerBrowser.ts`), where it used to report a false success; `fill`
  never fails this way, and `PREVIEW.md` step 2 asks the user or falls back to `fill` since
  2026-12-07. #39269 resizes a hidden desktop tab at once instead of at the next snapshot, and
  #45961 sizes a desktop-hosted tab for the client watching it: the `open: false` width fault may
  be gone, unverified until a drive confirms it.

### ephemeral-environments

- **Workaround:** threads and their agents run on the laptop. The user wants Capy's model inside T3:
  threads start on an always-on T3 server, and each long task gets a disposable cloud VM. Tried
  from 2026-11-18 to 2026-11-25 by hand (a coordinator VM, cloud VMs linked and delegated to,
  a script to create and wake them) and taken down; on 2026-12-08 the user chose to wait for T3
  rather than build it again. What T3 lacks for it:
  - A child delegated to a linked machine keeps its transcript there only, so a deleted VM takes
    it along, and `retro`, which reads `~/.claude/projects` and `~/.codex/sessions` on its own
    machine, never sees it.
  - Nothing wakes a stopped VM, and linking a new one and refreshing its sign-ins after a resume
    is script work.
  - `delegate_task` over a link refuses `isolation: "worktree"`, so a VM holds one task per repo.
  - Untested: whether element picking and annotations work on a dev server on another machine,
    which 0.1.11 tunnels to the desktop app (`docs/user/remote-access.md` § Browser on a remote
    environment). Prototypes stay on the laptop until that is tried.
- **Used by:** nothing yet
- **Would improve if:** T3 creates, stops, resumes and deletes machines through a provider, keeps
  the transcript of a thread on such a machine on the server that links it, wakes the machine when
  a thread there continues, and handles the link and sign-ins itself: points 1 to 5 of
  pingdotgg/t3code#47266. Point 2 alone fixes `retro`.
- **Watch:** pingdotgg/t3code#47266 (open; filed 2026-12-02 by a maintainer, whose own workflows run
  each on a Boat VM through a 540-line script). Sandbox-provider PRs #27950, #28238, #33116 and
  #27122 were closed for lacking maintainer approval (discussion #27949). Outside T3, read
  2026-12-08: `OmarAlex24/t3-boat-sentinel` (MIT, one maintainer) shows one T3 environment
  that gives each chat its own Boat VM, keeps an asleep chat readable and renders its previews on
  the desktop, but it proxies T3's RPC, so a nightly can break it, and needs a Cloudflare Tunnel;
  exe.dev's t3exe (MIT) is an MCP server that creates a VM, links it, delegates and deletes it
  after 15 idle minutes. Boat (docs.boat.dev/limits): billed per second, a $20 monthly minimum
  covering about 555 hours of 4 vCPU / 8 GB, no compute charge while stopped but no pause
  (memory survives a stop for 10 minutes), disks kept 14 days, 200 starts a day on that plan.

## Ready

### thread-read-error-class

- **Ready since:** 0.1.19-nightly.20261227.6898 (reviewed 2026-12-28). `t3_thread_read` returns
  `lastErrorClass` and `usageLimitResetAt` for a thread whose last run failed
  (pingdotgg/t3code#65497), so a reader can tell a usage limit, which T3 resumes at its reset,
  from a real failure.
- **Used by:** nothing yet. `skills/fan-out/SKILL.md` §§ 3 and 4 read each child's thread and
  have no rule for a child stopped at a usage limit.
- **Adopting means:** where those skills read a failed child, a `lastErrorClass` naming a usage
  limit with a `usageLimitResetAt` is reported as waiting until that time, not relaunched or
  counted as failed. Field values unverified against a real limit.

## Tools considered

T3 tools no skill uses, each judged once by the update review (step 7): the reason it stays
unused. A tool listed here leaves `unused-tools.md`; reopen one by deleting its line.

- `device_open`, `device_list`, `device_screenshot`, `device_close`: no project ships a device
  or simulator app.
- `html_preview`: blocked on this laptop until `t3 browser setup` runs once with sudo; the eval
  reports print the height `html_render` needs instead.
- `preview_dialog`, `preview_set_appearance`, `t3_preview_list`: a page that needs them is driven
  by `implement/PREVIEW.md`'s tools as it goes; no step depends on them.
- `pull_request_list`: a session knows its PR from its branch and `list_thread_pull_requests`.
- `pull_request_review`: reviews stay in the thread and the PR body's record, not GitHub reviews.
- `read_pull_request_guide`, `write_pull_request_guides`: the `pr` skill's template writes bodies.
- `t3_attachment_discard`: no skill uploads an attachment.
- `t3_environment_link`, `t3_environment_links`, `t3_environment_unlink`,
  `t3_environment_preferences_update`, `t3_thread_handoff`, `t3_thread_transfer`,
  `t3_thread_import`: one laptop, no linked environment (#212).
- `t3_feedback`: T3's injected instructions say when to send it.
- `t3_mcp_server_update`, `t3_mcp_servers_read`: MCP servers change on the user's request only.
- `t3_project_clone`, `t3_project_create`, `t3_project_delete`: the user adds projects.
- `run_scheduled_task_now`: the scheduled tasks left are one-time wakes (`babysit-pr`'s backstop,
  `fan-out`'s after a usage limit), which run themselves.
- `t3_queue`, `t3_thread_update`, `t3_thread_configure`: a launch sets the title, model and
  message; nothing reorders or edits a thread after.
- `t3_theme_read`, `t3_theme_set`: appearance only.
- `t3_thread_force_stop`: for external MCP clients; refused inside a thread.
- `t3_thread_interrupt`: `task_cancel` stops a delegate.
- `t3_thread_organize`: T3 settles a thread when its PR merges; settling another is the user's call.
- `t3_workflow_stop`: a run is stopped from T3's own screen (`labs-workflows`); mirana's ends its
  own runs with `stop` and `skip`.
- `t3_worktree_status`: `git` in the worktree gives the same branch and state.
- `tool_search`: T3's deferred-tool loader for providers that defer MCP tools (pingdotgg/t3code#50365:
  Kiro, fx, ACP Registry); Claude Code and Codex load deferred tools themselves.
- `read_issue`, `set_issue_state`, `comment_on_issue`, `create_issue`, `list_issues`: declined
  2026-12-14; each project's `docs/agents/issue-tracker.md` names its tracker's commands, and
  `gh` also does the sub-issues, blockers, body edits and close reasons these lack.
- `unlink_issue`, `unlink_pull_request`: no skill undoes a link.
- `t3_widget_set`, `t3_widget_list`, `t3_widget_delete`: the user's phone Home Screen widget
  (new in 0.1.18, behind the `home_widgets` flag); no workflow shows anything there.
