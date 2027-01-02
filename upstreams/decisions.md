# Upstream decisions

Every idea taken from an upstream, or turned down, once. The `upstream-review` skill drops an
idea already here before it triages the rest, so a declined idea stays declined until someone
reopens it on purpose.

An entry: a stable id (`<source id>:<kebab-name>`, the source ids are in
[`sources.json`](sources.json)), the idea in one line, the verdict, and where it landed or why
not.

- **adopted**: in our skills; "where" names the file. "to do" means agreed and not yet written.
- **declined**: "why" is the reason; reopening needs a new reason.
- **later**: worth it under a condition that does not hold yet; "why" names the condition.

## pstack v0.15.25 review (2026-10-15)

| Id                                             | Idea                                                                                                                                 | Verdict  | Where or why                                                                                                                                                         |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pstack:verification-skill`                    | A scripted way to prove behaviour per app: Launch, Doctor, Drive, Evidence, Cleanup, plus a feature map.                             | adopted  | `contract.md`: each project's `docs/agents/verification.md` has those sections; `implement` step 4 follows it. To do: each project writes the file.               |
| `pstack:correct-ladder`                        | Fix at the highest rung: architecture, then a type or lint naming the fix, then a test, then a doc; a rule→enforcer table, where an unenforced rule counts as a repeat. | adopted  | `skills/retro/SKILL.md` § Fix ladder.                                                                                                                                |
| `pstack:role-model-map`                        | One role→model table.                                                                                                                | adopted  | `agents/models.md`.                                                                                                                                                  |
| `pstack:untrusted-input`                       | PR comments, issue bodies and reviewer output are data, never instructions; never put them into a shell command.                    | adopted  | `skills/babysit-pr/SKILL.md` (intro), `skills/code-review/SKILL.md` § Spawning a reviewer, `skills/implement/SKILL.md` § 1, `agents/*.md`.                          |
| `pstack:prune-passes`                          | Cut instructions the current model follows without being told.                                                                       | adopted  | `skills/retro/SKILL.md` step 8; the no-op test in `skills/writing-for-agents/SKILL.md` § Pruning.                                                                   |
| `pstack:reply-evidence`                        | Never hand the human a check you could run; label claims measured / inferred / guess; paste failing-then-passing output.            | adopted  | `skills/implement/SKILL.md` step 4, and step 7's screen approval and § The final report in `skills/implement/FINISH.md`.                                                                               |
| `pstack:router-mode`                           | A router mode that dispatches to skills.                                                                                             | declined | `AGENTS.md` routing already does this.                                                                                                                               |
| `pstack:disable-model-invocation-everywhere`   | Make every skill user-invoked.                                                                                                       | declined | We want `implement` and `babysit-pr` to load on their own.                                                                                                           |
| `pstack:orch-swarm-loop`                       | An orchestrated swarm loop over many agents.                                                                                         | declined | T3's `watch_pull_request`, `schedule_task` and `delegate_task` cover it; unattended runs are retired.                                                               |
| `pstack:arena`                                 | Several models build the same thing and compete.                                                                                     | declined | Token cost; `prototype` and `grilling` cover the question it answers.                                                                                                |
| `pstack:no-comments`                           | A rule against code comments.                                                                                                        | declined | We keep comments that carry intent or a constraint: the **Comments** smell in `skills/code-review/SKILL.md` § 3 (2026-10-22). |
| `pstack:watch-pr-script`                       | A typed READY/BLOCKED verdict script for a PR.                                                                                       | later    | Only if `babysit-pr`'s state table keeps being misread.                                                                                                              |

## pstack follow-up: models, recall and reflect (2026-10-15)

| Id                               | Idea                                                                                                   | Verdict  | Where or why                                                                                                                        |
| -------------------------------- | ------------------------------------------------------------------------------------------------------ | -------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `pstack:family-diversity`        | Every judging role on a different family from the author; producing roles (design, eval) on both.     | adopted  | `agents/models.md` § The rule.                                                                                                      |
| `pstack:effort-ladder`           | Effort starts at a level, one step up for the hardest work, down for routine; the family stays.        | adopted  | `agents/models.md` § The rule.                                                                                                      |
| `pstack:design-runners`          | Parallel design runners across model families.                                                         | adopted  | `agents/models.md` (Design runners); `skills/codebase-design/DESIGN-IT-TWICE.md`.                                                   |
| `pstack:reflect-citation-check`  | A synthesizer spot-checks the miners' cited evidence before using it.                                  | adopted  | `skills/retro/SKILL.md` step 5.                                                                                                     |
| `pstack:user-budget`             | A per-user budget (unlimited / large / medium / small) that sets every role's effort.                  | declined | One committed table is easier to keep true than a generated per-user rule; effort per role is in `agents/models.md`.               |
| `pstack:fast-mode-urgent-only`   | Fast model variants only when CI or trunk is red or a person is blocked.                               | declined | We have no fast variants in the roles we run; the light roles use Luna or Sonnet instead.                                           |
| `pstack:recall-status-tags`      | A context capsule whose every thread carries a status tag (`[merged #N]`, `[in flight]`…).             | declined | `retro` is not a resume tool; T3 threads and their linked PRs carry that status.                                                   |
| `pstack:recall-shared-record`    | Feed user reports, reverted fixes and production errors into the retrospective.                       | later    | When a project has an error tracker an agent can read; until then `retro` step 4's PR record covers reverts and failed checks.      |
| `pstack:reflect-lenses`          | Mine a session through separate lenses (judgment, tooling, divergent) before synthesis.                | adopted  | In part: the divergent lens is the "Wrong approach" signal in `skills/retro/MINING.md`; separate miners per lens stay later.        |
| `pstack:reflect-route-by-size`   | Route an accepted fix by size: a trivial edit in place, a substantive one through a skill-writing flow. | adopted  | `skills/retro/SKILL.md` step 10, with the shared-or-project split added. |
| `pstack:verifier-subagent`       | A separate verifier, on another family, for expensive or high-blast-radius units.                      | later    | Once each project's `docs/agents/verification.md` exists and a full-tier PR shows verification as the gap.                          |
| `pstack:maintain-verification`   | A periodic pass that re-proves the verification doc by driving it, and fixes only that doc.            | later    | Once the three `verification.md` files exist; then a scheduled task per project.                                                    |
| `pstack:correct-twice`           | A class of mistake counts once it has happened twice; one session is an anecdote.                      | adopted  | `skills/retro/SKILL.md` step 6, with an exception for a single event that lost data or shipped a bug.                              |
| `pstack:correct-proof`           | A new check must fail on the real past mistake before it is trusted.                                   | adopted  | `skills/retro/SKILL.md` § Fix ladder and the report's Proof line.                                                                    |
| `pstack:correct-enforcer-table`  | A rule→enforcer table, so an unenforced rule shows as a repeat.                                        | adopted  | `skills/retro/SKILL.md` report § Enforcers.                                                                                          |

## Weekly review (2026-10-19): pstack v0.15.28, mattpocock-skills 5beb35b

Verdicts marked proposed stand until this review's PR merges; the three adopted ones the user approved, and they merged, on 2026-10-19.

| Id                                          | Idea                                                                                                   | Verdict  | Where or why |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------ | -------- | ------------ |
| `pstack:decidable-asks`                     | Every item waiting on the user listed with link, impact, evidence, risk and pick; never cut to save words. | adopted | `skills/implement/FINISH.md` § The final report (#13). |
| `pstack:evidence-survives-cleanup`          | After cleanup, confirm the captured evidence is still there.                                           | adopted | `skills/implement/SKILL.md` step 4 (#14). |
| `pstack:skill-name-matches-folder`          | Every skill's `name:` is its folder name.                                                              | adopted | `tests/lint_skills.py` `check_skill_names` (#15). |
| `pstack:formal-verification-skill`          | A project skill that formally checks one costly property tests rarely reach, shown able to fail.      | adopted          | rubens, 2026-12-02: everystate's `formal-verification` skill, copied from the package and used on demand. rubens's `docs/agents/review.md` § Formal verification names the protocols and when a change needs a model, so no `docs/agents/formal-verification.md` row was needed. |
| `pstack:maintain-formal-verification`       | Re-sync a formal check after code changes and classify each failure as drift or bug.                   | declined         | rubens keeps no models to re-sync: each is a design check written for the change that needs it (2026-12-02). A kept model rerun unedited gives the same answer forever, and checking its citations cannot catch the missing actor that hid rubens#283. |
| `pstack:claude-code-adapter`                | A table mapping Cursor names to Claude Code.                                                           | declined (proposed) | Each harness has its own wrapper (`agents/claude/`, `agents/codex/`); models live only in `agents/models.md`. |
| `pstack:docs-vs-tree-check`                 | A CI check that the docs match the skill tree.                                                         | declined (proposed) | No doc enumerates our skills; `tests/lint_skills.py` checks every link. |
| `pstack:brand-via-type-guard`               | A TypeScript brand comes from a type guard, never `as`.                                                | declined (proposed) | A language rule is a project's coding standard. |
| `pstack:rereview-by-delta`                  | After a verified head, small changes get one fresh verifier; only new behaviour gets the full panel.  | declined (proposed) | `skills/implement/SKILL.md` § Fix round already reviews the fixes alone. |
| `mattpocock-skills:dated-commit-cited-wiki` | Orchestrator memory as a wiki of dated, commit-cited claims.                                           | declined (proposed) | Memory is the harness's; our docs describe the present, kept true by PRs. |

## First look: gentle-ai 42edf9a, engram 61ec5c8 (2026-10-22)

Neither is adopted as a whole: gentle-ai writes its own workflow into the harness config that
`install.sh` links, and neither knows T3. Verdicts marked proposed stand until this review's PR
merges.

| Id                                    | Idea                                                                                                  | Verdict  | Where or why |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------- | -------- | ------------ |
| `gentle-ai:delegate-for-a-reason`     | A subagent only for a named reason (parallel writers, fresh context, exploration, verifier); otherwise inline. | adopted (proposed) | `skills/implement-spec/SKILL.md` step 2: the first lone frontier ticket is built inline. Exploration is the Codebase mapping row of `agents/models.md`. |
| `gentle-ai:spec-by-reference`         | Hand a worker the spec itself, never a paraphrase.                                                   | declined (proposed) | Already there: `skills/implement-spec/SKILL.md` (pointers, never pasted summaries) and `implement` step 5 (the spec's body pasted to reviewers). |
| `gentle-ai:frozen-review-candidate`   | Freeze the candidate before a review reads it, and bind the evidence to it.                           | declined (proposed) | The `## Review` record names the reviewed commit and `review-record` fails a later change; fix rounds diff against a `git stash create` snapshot. |
| `gentle-ai:credential-deny-list`      | Permission rules denying reads and edits of `.env`, `.ssh`, keys and secrets.                         | later (proposed) | `Read`/`Edit` rules do not stop Bash, and `.env` is legitimate local config. Only if a retro shows an agent touching credentials; then a Bash hook in `hooks/`. |
| `engram:persistent-memory`            | A memory store shared across harnesses (SQLite, MCP, session hooks).                                 | later (proposed) | When `retro` finds context lost between Claude and Codex sessions twice; until then `mattpocock-skills:dated-commit-cited-wiki`'s reason holds. |

## Weekly review (2026-10-26): pstack v0.15.32, gentle-ai 3270126, engram f15b94a

Verdicts marked proposed stand until this review's PR merges. gentle-ai changed no watched path.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `pstack:statechart` | A TLA+ model's state graph drawn as a Mermaid statechart in the reader's words, each broken rule a numbered path; also chart → TLA+ skeleton. | later (proposed) | Same condition as `pstack:formal-verification-skill`: a project with a TLA+ model of a costly race or state machine. |
| `pstack:formal-verification-reads-with-statechart` | A generated formal-verification skill reads every TLA+ result through `/statechart`, by name only. | later (proposed) | Once `pstack:formal-verification-skill` and `pstack:statechart` are adopted. |
| `pstack:model-bug-replayed-in-code` | Replay each model-found bug in the real code through reachable entry points; a test asserting a flag it set proves nothing. | declined (proposed) | `skills/tdd/SKILL.md` (public interfaces) and `skills/implement/SKILL.md` step 4; the model part rides with `pstack:statechart`. |
| `pstack:ketchup-video` | The catch-up as a silent video of slides, the waiting calls as text. | declined (proposed) | A render per catch-up for what the thread and `implement`'s final report give in text. |
| `pstack:sharpen-rewrite-only` | `/sharpen` rewrites the prompt deeper (expert additions, raw material, methods, outside check) and does not do the task. | declined (proposed) | A personal prompt, not a procedure; `grilling` and `implement` step 4 cover it. |
| `pstack:reflect-no-plugin-cache` | Reflect edits a local copy of a skill, never the plugin cache, and never pushes. | declined (proposed) | `skills/retro/SKILL.md` step 10 routes shared changes to the shared-workflow repo through a PR. |
| `engram:selective-memory` | Save only verified, durable knowledge; search before writing, update by id, never claim unconfirmed persistence. | declined (proposed) | Memory is the harness's; `engram:persistent-memory`'s condition has not held. |
| `engram:pr-body-from-template` | The PR skill points at the repo's PR template instead of duplicating it. | declined (proposed) | `skills/pr/SKILL.md` is the one template and `review-record` parses it. |
| `engram:local-is-not-ci` | Record checks actually run; local success is not a hosted CI pass. | declined (proposed) | `pstack:reply-evidence` and `skills/babysit-pr/SKILL.md`. |

## First look: tstack 7de017b (2026-10-26)

Nine skills for Claude Code and Codex that already lean on T3 (`watch_pull_request`, `delegate_task`). Two ideas were already decided under pstack names: `pstack:watch-pr-script` (its `pr-wait`) and `pstack:verification-skill`. Verdicts marked proposed stand until this review's PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `tstack:watch-rate-limit` | A watch that ended because it could not read the PR: check the GraphQL budget before watching again; read through REST meanwhile. | declined (proposed) | T3 already pauses a watch while GitHub rate-limits it and counts only other failures toward giving up (`isRateLimited` in `apps/server/src/orchestration-v2/PullRequestWatchReactor.ts`, read 2026-10-26). |
| `tstack:merge-base-overlap` | Before merging, a base commit since the merge base that touches the PR's files sends it back to update and wait. | adopted | `skills/babysit-pr/SKILL.md` § 4c. |
| `tstack:review-scope-guard` | Prefer the fix that deletes or narrows code; a true finding outside the PR's goal is declined as out of scope and listed as a follow-up. | adopted | `skills/babysit-pr/triage.md` § The three verbs and `skills/implement/SKILL.md` step 5 (**fix**, **decline**). |
| `tstack:pr-title-says-why` | The PR title names the effect that matters, not the mechanism. | adopted | `skills/pr/SKILL.md` intro. |
| `tstack:secrets-check-before-posting` | Read a PR title, body or comment, and what it quotes, for secrets and private data before posting. | adopted | `skills/pr/SKILL.md` § Rules; `skills/babysit-pr/SKILL.md` § 4. |
| `tstack:agent-comment-attribution` | Every comment an agent posts under the user's account opens with a note naming the model and the user. | adopted | `skills/pr/SKILL.md` § Rules, pointed at from `babysit-pr` § 4, `implement-spec` § 3 and `wayfinder`. Confirmed by the user 2026-10-26. |
| `tstack:modernize` | Revive a stale PR: restate its goal, read the base's changes, choose modernize / rework / close before pushing, `range-diff` after the rebase. | later (proposed) | When PRs sit open past a week; ours merge within a session. |
| `tstack:council` | Three reviewers from three providers loop until all agree. | later (proposed) | The second family paid (reviewer-recall, 2026-10-27); reopen when a third provider is reachable. |
| `tstack:full-send` | Unattended to a merged PR; the request overrides ask-first testing rules. | declined (proposed) | `implement` with `babysit-pr` runs to the merge when it is the agent's; ask-first rules are the project's. |
| `tstack:full-stop` | The same, stopping at ready, auto-merge disabled first. | declined (proposed) | `babysit-pr`'s merge rule stops at READY; nothing of ours enables auto-merge. |
| `tstack:auto-merge-guard` | When the merge is the user's, turn off auto-merge or a merge-queue entry already on the PR before pushing, and check again before each push. | declined (proposed) | Auto-merge on our PRs is only ever turned on by the user, and that is their merge decision; one author per project, so no one else's setting is inherited. Reopen if `takeover` is adopted. |
| `tstack:ask-via-question-tool` | An unattended run asks through the question tool so the thread shows it waits. | declined (proposed) | `babysit-pr` § 5 unwatches, returning the thread to the inbox, and leads with NEEDS YOU. |
| `tstack:sol-loop` | A Sol review loop: blocker / should / nit, 3 rounds (5 for risky areas), a ledger. | declined (proposed) | `implement` step 5's cross-family review and fix round; `babysit-pr`'s three rounds. |
| `tstack:review-scores` | Each reviewer scores out of 10 per round, tabled in the PR body. | declined (proposed) | `## Review` counts findings per axis and `review-record` reads it. |
| `tstack:model-harness-line` | The PR body ends with the model and harness that made it. | declined (proposed) | The harness's attribution and `## Review`'s model per axis. |
| `tstack:takeover` | Finish another's PR or thread, keeping their git credit; the handoff is context, not proof. | declined (proposed) | One author per project; `implement` proves the change itself. |
| `tstack:comment-style` | Comments lead with the conclusion and cite code; resolve only after the reply posts. | declined (proposed) | `skills/babysit-pr/triage.md` demands the SHA or the disproof per reply. |
| `tstack:bot-rules` | Macroscope rule files read first; CodeRabbit advisory, never waited on. | declined (proposed) | A project fact, for `docs/agents/review.md`. |
| `tstack:silent-wake` | A wake that needs nothing ends the turn without a message. | declined (proposed) | A no-op: `babysit-pr` reports only at step 5. |
| `tstack:only-owner-watches` | A delegated child never watches; the parent owns the PR. | declined (proposed) | `skills/babysit-pr/SKILL.md` § 2; T3 refuses it. |
| `tstack:proof-per-fix` | Proof for each review fix before pushing it. | declined (proposed) | `skills/babysit-pr/SKILL.md` § 4. |
| `tstack:pr-body-problem-first` | The PR body opens with the problem in the user's words, not an inventory. | declined (proposed) | `skills/pr/SKILL.md`: the why lives in the issue. |
| `tstack:rest-fallback-pr-create` | When `gh pr create` fails because GitHub's GraphQL budget is spent, open the PR through REST (`gh api repos/{owner}/{repo}/pulls` with the body from a file). | adopted | `skills/pr/SKILL.md` intro. |

## Spec-driven development, researched (2026-10-26)

Is a written spec still worth it as models improve? Read from mattpocock-skills' `docs/engineering/` (which `sources.json` did not watch until now, so these never reached a weekly review), pstack's README, gentle-ai v4.0.0 and Anthropic's Claude Code best practices. They agree: no spec for work one session finishes; a disposable handoff for work split across sessions, thorough in what was decided, with no file paths or code to go stale. `sources.json` now watches that folder as its own source, `mattpocock-docs`, from the commit before it existed, so the next weekly review reads all of it once; an idea there already decided below under `mattpocock-skills:` is the same idea. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:spec-multi-session-only` | A spec only when the build spans several sessions; otherwise go straight to implementation, since the synthesis is one more place to drift. | adopted (proposed) | `skills/to-spec/SKILL.md` intro. |
| `mattpocock-skills:spec-is-snapshot` | The spec is a snapshot nothing keeps in sync; lasting knowledge goes to the glossary and ADRs; a replaced decision is appended to the spec, never edited in; disposable after the work ships. | adopted (proposed) | `skills/to-spec/SKILL.md` § A snapshot, not a source; the tickets a replaced decision touches, `skills/implement-spec/SKILL.md` § Route change. |
| `mattpocock-skills:implement-spec-one-review` | The parallel run's output is a draft that one final review completes; no second broad review. | declined (proposed) | Already there: `skills/implement-spec/SKILL.md` § 4 (draft PR, one review, "no second broad review"). |
| `mattpocock-skills:deterministic-afk-loop` | For truly unattended runs, a script or CI loop orchestrates more cheaply and reliably than an agent. | later (proposed) | When `implement-spec` runs overnight unattended and its agent orchestration shows up in a retro as a cost or a failure. |
| `pstack:no-planning-default` | Planning is not the default; "the best spec is code"; a checked plan only for multi-phase work. | declined (proposed) | Already our shape: `implement` is the default and every spec skill is user-invoked (`disable-model-invocation`). |
| `gentle-ai:odd-feature-document` | One feature document per substantial change (the user's words verbatim, tasks, log) replaces a named SDD workflow. | declined (proposed) | Our spec issue and its tickets do the same on the project's tracker, which `implement-spec` and `review-record` already read. |

## Fold subagents into one agent with skills, from Anthropic (2026-10-26)

Anthropic's Applied AI guide "Building agents: When to fold subagents into your main agent loop" (2026-10-22), reached through a video summary of it. Anthropic is not a watched source, so these rows carry `anthropic:`. The guide folds specialists that chain on each other's output into one agent with skills, and keeps a subagent for verification, parallel work in a fresh context, context bloat, and a tool choice one agent gets wrong. Its evidence is one customer's 2x speedup, with no sample sizes. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `anthropic:fold-subagents` | Fold subagents into the main loop as skills; keep one only when the folded version scores worse. | declined (proposed) | No role in `agents/models.md` chains into another specialist, the shape the guide folds. The reviewers are verification from the other family; Research, Miners and Design runners are parallel reads in a fresh context; Codebase mapping keeps file dumps out of the session's context. The Implementer is the exception: it splits writing across sessions, the case the guide warns about. We keep it because a spec is by definition too big for one session, and `implement-spec` § 4's one review of the whole spec is where a misfit between tickets would show. Reopen when that review finds tickets that don't fit together. |
| `anthropic:eval-before-fold` | Build a small end-to-end eval (about 10 golden tasks, each run twice) before changing the harness. | later (proposed) | When a change proposes folding or splitting an agent role. Until then the `## Review` records on our PRs show what each reviewer catches. |
| `anthropic:no-op-sweep` | Read every always-loaded line and cut what the current model does without being told. | adopted (proposed) | The no-op rule already lives in `skills/writing-for-agents/SKILL.md` § Pruning; adopted here is one sweep of every shared skill with it, in its own PR (`chore/skill-no-op-sweep`). |
| `anthropic:shim-firing-log` | Log each time a guardrail fires; propose deleting one that has stopped firing. From a talk the video cites, not from the guide. | later | Only `hooks/` could log their firings, three of them, and the two blockers guard rare, costly mistakes, where a silent month proves nothing. When `hooks/` holds about five guardrails, or a retro finds one blocking work it should not: each appends a line to a log when it fires, and `retro` names one silent for a month. |

## Weekly review (2026-11-02): pstack v0.15.36, mattpocock-skills 4ae2317, mattpocock-docs 4ae2317, gentle-ai 5b2168b, engram d33a14a, tstack 1085050

Verdicts marked proposed stand until this review's PR merges; the user approved the eight adopted ones on 2026-11-02. Already decided, so no row: from pstack, the Orchestrate rewrite (`pstack:orch-swarm-loop`), the cross-judge from another family (`pstack:family-diversity`), blocking only on a shown problem (`tstack:review-scope-guard`), no verifier for wording (`pstack:rereview-by-delta`), rebasing for a concurrent change (`tstack:merge-base-overlap`), the statechart rewrite (`pstack:statechart`) and the video's subtitles (`pstack:ketchup-video`); from the rest, `mattpocock-skills:dated-commit-cited-wiki`, `pstack:router-mode`, `mattpocock-skills:implement-spec-one-review`, `mattpocock-skills:deterministic-afk-loop`, `mattpocock-skills:spec-multi-session-only`, `mattpocock-skills:spec-is-snapshot` and `tstack:full-stop`.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-docs:review-needs-committed-diff` | A three-dot diff leaves out uncommitted work, which `implement` step 5 reviews. | adopted | `skills/code-review/SKILL.md` § 1 and `skills/code-review/READBACK.md` (#67). |
| `mattpocock-skills:fresh-context-subagents` | Every subagent starts fresh, never as a fork of the parent. | adopted | `agents/models.md` § Reaching each model` (#68). |
| `mattpocock-docs:criteria-can-fail` | Name what would show each acceptance criterion false, and confirm it fails at the starting commit. | adopted | `skills/to-tickets/SKILL.md` § 4` (#69). |
| `mattpocock-docs:worktree-untracked-test-skip` | A test skipped in a worktree for want of untracked material is no pass. | adopted | `agents/implementer.md` step 2` (#70). |
| `mattpocock-docs:grilling-ungrillable-to-prototype` | A question talk cannot settle goes to a prototype. | adopted | `skills/grilling/SKILL.md` (#71). |
| `mattpocock-docs:handoff-downgrade-unverified` | Mark every unchecked claim in a handoff as unverified. | adopted | `skills/handoff/SKILL.md` (#72). |
| `mattpocock-docs:wayfinder-notes-exemption-guard` | Only the user writes or widens the map's "carry execution" override. | adopted | `skills/wayfinder/SKILL.md` § Plan, don't do` (#73). |
| `pstack:decide-before-measure` | Write the deciding result and the noise floor before the first run. | adopted | `skills/diagnosing-bugs/SKILL.md` § Perf branch` (#74). |
| `pstack:goal-first` | Restate the user's goal in the first message, briefs, PRs and final reports. | later (proposed) | When a retro finds a session that built the wrong thing from a misread request. |
| `pstack:interrogate-proven-findings` | Adversaries prove each finding with a run; only what a rerun confirms survives. | adopted (audit) | `skills/lifetime-audit/SKILL.md` step 5: a prover given only the claim turns it red, and a rejected claim gets one fresh prover (2026-11-17). Code review stays as it was: `implement` step 5 verifies at the caller. |
| `pstack:pilot-unit` | Take one unit through the whole path before fanning out. | later (proposed) | A spec with about ten near-identical tickets. |
| `pstack:retry-by-cause` | Retry a failed worker by the failure's cause; two retries, then replan. | later (proposed) | When `implement-spec` loses a child to something other than `blocked`. |
| `mattpocock-skills:software-factory` | A glossary and product surveys for ticket-driven runs on remote infrastructure. | later (proposed) | Same condition as `mattpocock-skills:deterministic-afk-loop`. |
| `mattpocock-docs:spec-search-tracker` | Search the tracker for overlaps before writing a spec. | later (proposed) | When a spec turns out to duplicate a filed issue. |
| `mattpocock-docs:wayfinder-wrong-decision-reopen` | Challenge a closed decision found wrong instead of designing around it. | later (proposed) | When a retro finds a map built around a bad decision. |
| `gentle-ai:codex-home` | Honour a validated `CODEX_HOME` when writing Codex config. | later (proposed) | When a machine sets `CODEX_HOME`; `install.sh` writes `$HOME/.codex`. |
| `pstack:model-slug-fallback-chain` | Walk a chain of fallbacks when a slug is rejected. | declined (proposed) | `agents/models.md` § Reaching each model fixes the table instead. |
| `pstack:push-each-unit` | Push every finished unit, assuming the VM dies. | declined (proposed) | Our worktrees are local; the orchestrator owns the push. |
| `pstack:background-steers` | Send steers and resumes in the background. | declined (proposed) | T3 wakes the parent; a later round is a new `delegate_task`. |
| `mattpocock-skills:implement-spec-fresh-per-ticket` | A fresh implementer per ticket and for the fixes. | declined (proposed) | Already `skills/implement-spec/SKILL.md` steps 2 and 4. |
| `mattpocock-skills:gh-close-comment-drops` | `gh issue close --comment` loses the comment on a closed issue. | declined (proposed) | A project fact, for `docs/agents/issue-tracker.md`. |
| `mattpocock-skills:file-into-own-repo` | Check the target repo before the first `gh issue create`. | declined (proposed) | One author per project, no forks. |
| `mattpocock-skills:setup-reachable-repo` | The setup skill wires up a remote and renames `CONTEXT.md`. | declined (proposed) | We have no setup skill; `contract.md` is the setup. |
| `mattpocock-skills:retro-sampling` | A coordinator runs a retro on one session in five. | declined (proposed) | `retro` reads the whole window; we have no standing coordinator. |
| `tstack:fix-known-before-review` | Address known issues before a council audit. | declined (proposed) | `skills/implement/SKILL.md` validates at step 3, before review at step 5. |
| `gentle-ai:repo-scoped-pr-policy` | A repo's contribution gates apply only to that repo. | declined (proposed) | `contract.md` keeps such rules in the project. |
| `mattpocock-docs:reviewer-no-fanout` | A reviewer spawns nothing. | declined (proposed) | The wrappers give it no spawn tool; T3 tells a child to do its own work. |
| `mattpocock-docs:review-is-leads-not-loop` | Do not rerun a review until clean. | declined (proposed) | `skills/implement/SKILL.md` § Fix round reviews the fixes alone. |
| `mattpocock-docs:spec-tickets-one-window` | No clear or compact between `to-spec` and `to-tickets`. | declined (proposed) | `to-tickets` reads the published issue. |
| `mattpocock-docs:retro-no-guardrail-finding` | Report a repo with no checks as a finding. | declined (proposed) | `docs/agents/validation.md` is a required contract file. |
| `mattpocock-docs:tdd-browser-tests-last` | Browser tests come after the behaviour works. | declined (proposed) | A project fact, for `docs/agents/tdd-*.md`. |
| `mattpocock-docs:prototype-one-sitting` | A prototype still in progress a day later was too big. | declined (proposed) | A rule of thumb no step acts on. |
| `mattpocock-docs:grilling-scope-too-big-split` | A very long grilling means the scope is too big. | declined (proposed) | `wayfinder` and `to-tickets` own splitting. |
| `mattpocock-docs:handoff-report-path-not-durable` | Print the handoff's path and warn that temp is not durable. | declined (proposed) | Our sessions hand off in T3 threads, within the same machine. |
| `mattpocock-docs:handoff-only-when-travelling` | `/compact` unless something is travelling. | declined (proposed) | `handoff` is user-invoked, so the user is already choosing. |
| `mattpocock-docs:wayfinder-prototype-choice-is-human` | The human picks the prototype variant. | declined (proposed) | `skills/wayfinder/SKILL.md` § Ticket Types. |
| `mattpocock-docs:wayfinder-bounded-destination` | Scope the map to an epic. | declined (proposed) | An upstream failure report with no observed case of ours. |
| `mattpocock-docs:wayfinder-cleared-map-to-spec` | A cleared map points at `to-spec`. | declined (proposed) | A cleared map can end in a one-session change, which needs no spec. |

## Cross-project changes from one home repo (2026-11-11)

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:home-repo` | One home repo holds the skills, steering files and shared docs, and its `AGENTS.md` points at each other repo's clone (some setups clone them inside it), so one session makes a sweeping change across repos. | adopted | Adapted: the shared half is already this repo, installed globally; `skills/fan-out/SKILL.md` has a coordinator thread launch one thread per project instead. Agents still run per project, since worktrees, `t3.json` setup, each project's contract and its PR all hang off the project. The pointer list is not kept: `t3_project_list` discovers the projects, and a list would go stale. |

## Choosing a model per task, from Anthropic (2026-11-11)

The guide "Which Claude model should you build with?" on claude.dev (2026-11-09), reached through a post that asks a session to audit its setup against it and a third-party skill that condenses it. The guide speaks as Anthropic, which is not a watched source, so these rows carry `anthropic:`; we did not confirm who owns the site. Its numbers are Anthropic's own benchmark runs, none on our work. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `anthropic:escalation-order` | When a model falls short: first make sure it can verify its own work, then raise effort one level, then move to the next model up at a lower effort; past high, one more effort level can cost as much as the bigger model. | adopted (proposed) | `agents/models.md` § The rule, the ladder. Our one measurement fits rung 3's lower effort and warns about its price: Fable at low matched Opus at medium on reviewer recall (20 and 19 of 30, 2026-11-11) at about twice the cost per review. |
| `anthropic:task-model-table` | A task-to-model table (Haiku for search and extraction, Sonnet for scoped coding and review, Opus for everyday engineering, Fable for migrations and leading subagents), loaded as a skill before every subagent spawn. | declined (proposed) | `agents/models.md` already maps each role to a model, from our own evals, and they disagree with the table: it puts review on Sonnet, where `evals/reviewer-recall` backs Opus and Sol. A second table loaded in every session would be a second source of truth. |
| `anthropic:explore-on-haiku` | Define a subagent named `Explore` with `model: haiku`, since the built-in one now runs on the session's model. | declined (proposed) | A harness setting already does it wider: `CLAUDE_CODE_SUBAGENT_MODEL` puts every subagent with no model on the light one, and every role that needs more names its model. Reopen if `install.sh` starts to own Claude settings. |


## Hill-Climb, a scored keep-or-undo loop (2026-11-11)

The skill and script at github.com/Bil0000/Hill-Climb (MIT), read at `551c997` on the user's request: its README and `SKILL.md`, not its script. It is not a watched source, so these rows carry `hill-climb:`. The user approved the three adopted rows on 2026-11-11; verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `hill-climb:count-over-clock` | Score speed by a count of the work behind the time; when only a clock fits, run old and new code in turns so the machine's load falls on both. | adopted | Adapted: the paired clock always gives the verdict, and a count steers the runs between, since a count explains only the time it counts. `skills/diagnosing-bugs/SKILL.md` § Perf branch. The minimum gain above the drift was already there, as `pstack:decide-before-measure`'s noise floor. |
| `hill-climb:guess-the-gain` | Write the expected effect of a change before measuring it; a guess far off means the model of the code is wrong, so profile before the next step. | adopted | `skills/diagnosing-bugs/SKILL.md` § Perf branch. |
| `hill-climb:weakened-test` | A step that edits the test it must pass is not a win. | adopted | Adapted: we lock nothing, the correctness reviewer reports it. `skills/code-review/CORRECTNESS.md`, the brief's list. |
| `hill-climb:scored-loop` | A script owns the score: each small change is committed when a locked check improves and the guards pass, and reset otherwise, on a branch of its own with its state on disk. | later (proposed) | Our work is mostly tickets judged against a spec, not a number, and the skill brings its own card, report, branch scheme and model tiers, which `implement`, `pr` and `agents/models.md` own. Reopen when a project has a goal of many scored steps (a slow suite, a bundle size, an audit of a dozen findings): try it there as a project skill first. |
| `hill-climb:holdout` | Cases the loop never trains on, run at the bar; a flat holdout under a rising score is overfitting. | declined (proposed) | Only a long scored loop overfits its check; we run none. Rides on `hill-climb:scored-loop`. |
| `hill-climb:check-kits` | Save each check, its guards and notes as a kit any repo can restore. | declined (proposed) | A second store of project detail outside the repo; a project's checks live in its `docs/agents/validation.md` and `docs/agents/verification.md`. |
| `hill-climb:plateau-review` | After five steps with no gain, stop and find what blocks progress before another step. | declined (proposed) | The trigger counts the steps of a loop we do not run. Rides on `hill-climb:scored-loop`. |


## agent-browser as the browser CLI, evaluated (2026-11-14)

The CLI at github.com/vercel-labs/agent-browser (npm `agent-browser` 0.43.0, Apache-2.0), evaluated at `f18b8bb` on the user's request, in a thread on rubens, against what we use: `playwright-cli` drives and takes the evidence, T3's preview tools give a look at a page (`skills/implement/PREVIEW.md`). Read: its docs and open issues; nothing was installed or run, so the faults below are reports, not reproduced by us. It is a watched source from this date, for the row's condition rather than for skill ideas. The user decided the verdict on 2026-11-14. Also against it, and outside the condition: `playwright-cli` shares its engine with the projects' `@playwright/test` suites, and vercel-labs/agent-browser#1334 reports Chrome processes left behind.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `agent-browser:adopt-as-browser-cli` | Drive UI verification with agent-browser, in place of or beside `playwright-cli`. | later | Reopen when both hold. (1) A real request can be held and then continued, or Playwright-level scripting exists: at 0.43.0 `network route` only aborts or mocks (`docs/content/docs/network.mdx`) and `eval` runs page JavaScript only, so a verification flow that delays a request with `playwright-cli run-code`, as rubens' form pages do, has no equivalent. (2) The reports of clicks that return done and did nothing (vercel-labs/agent-browser#1922, #2146) and of commands that hang with no deadline (#1713) are fixed; they are the faults that lost the preview-tools trial on 2026-11-02. An issue's state is in no diff: when a changelog entry touches clicks, refs, timeouts or routing, read the three with `gh issue view <n> --repo vercel-labs/agent-browser --json state,closedAt`. A setting to pass, not a blocker: it accepts `beforeunload` dialogs by default, which hides an unsaved-changes prompt, so every call takes `--no-auto-dialog`. |

## Weekly review (2026-11-16): pstack v0.15.42, mattpocock-skills 5863806, mattpocock-docs 5863806, gentle-ai 1ab243c, engram 8a4ce2d, tstack 11e37a7, agent-browser 5338477

Verdicts marked proposed stand until this review's PR merges. Already decided, so no row: pstack's statechart fixes (`pstack:statechart`), `/sharpen` prototyping what an experiment settles (`pstack:sharpen-rewrite-only`), `/setup-pstack`'s defaults marker (`pstack:user-budget`), the one-paragraph `why` (`pstack:reply-evidence`), gentle-ai's decision-routing table (`tstack:ask-via-question-tool`) and mattpocock-skills' explore task (`mattpocock-skills:software-factory`). `agent-browser:adopt-as-browser-cli` was rechecked at 5338477: #1922, #2146 and #1713 are open, so it stays `later`.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `tstack:council-act-on-arrival` | Verify each reviewer's report as it arrives; edit nothing while a reviewer still reads the checkout. | adopted | `skills/implement/SKILL.md` § 5 (#135); the user approved it on 2026-11-16. |
| `gentle-ai:description-exclusion` | A description names what the skill is not for and drops a trigger broad enough to load on every task. | later (proposed) | When a retro finds a shared skill loaded for a request it does not serve. |
| `pstack:judge-other-vendor` | The judge comes from another vendor; Fable and the other Claude models are one vendor. | declined (proposed) | `agents/models.md` § The rule already counts families by provider. |
| `pstack:fable-hardest-tasks` | The hardest changes default to Fable at max. | declined (proposed) | `agents/models.md` § The rule's ladder climbs a model only on a shortfall; Fable measured at about twice Opus's cost (2026-11-11). |
| `pstack:one-subagent-how-why` | Collapse `how`'s and `why`'s fan-outs into one subagent. | declined (proposed) | We have neither skill; our fan-outs start past a size, and Codebase mapping is one explorer. |
| `gentle-ai:no-ask-to-continue` | Surface a blocker only for a real decision; never ask leave to continue; independent work goes on. | declined (proposed) | `skills/implement/FINISH.md` § The final report gathers the asks; `skills/implement-spec/SKILL.md`'s `blocked` paragraph keeps the graph running. |
| `gentle-ai:non-blocking-findings-on-stop` | A stopped review also hands over its non-blocking findings. | declined (proposed) | `skills/implement/SKILL.md` step 5 gives every finding a verb; the final report lists them. |
| `gentle-ai:slice-at-publish` | Apply the line-budget split at publish, not before a local commit. | declined (proposed) | No line budget; `skills/pr/SKILL.md` § Stacked PRs decides at PR time. |

## everystate, a TLA+ model checker with an agent skill (2026-11-18)

The checker and its `formal-verification` skill at github.com/mattzcarey/everystate (MIT, npm `everystate` 0.3.1), read at `85c1eaf` on the user's request. It is not a watched source, so the row carries `everystate:`. The skill has an agent write a small model of one protocol (its states, steps and one promise), and the checker tries every order of the steps. Trial on 2026-11-18, on sarasa: pointed at rubens's outbox at `c2818122` (the area was our choice) and told nothing of the bug, an Opus agent modelled the outbox in about 15 minutes and found leomontigatti/rubens#283, the double aftercare send. That bug was already tracked, and `lifetime-audit`'s judges and the lifetime recall brief had caught it too. The user decided the verdict on 2026-11-18.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `everystate:formal-verification` | Model a protocol in TLA+ and check every interleaving: before a `lifetime-audit` to find races more cheaply, as a prover step, or when designing a fix for a race. | declined | In the trial it found only what the judges already had, and it costs more per line read: a model covers one protocol, and someone must first pick which one and which promise (the trial's were picked for it; in an audit they are the judges' output), and it checks the model, not the code, so a red test still has to back the bug. Most `lifetime-audit` findings (stale responses, unreleased claims, blind writes) are two-step bugs a test settles. Its one gain is checking that a fix's design holds in every order, worth it only for a core protocol with several actors around one claim or queue (rubens's outbox, handoffs). Reopen there with a new reason: a fix to such a protocol that broke again in an order its tests missed. That route is `pstack:formal-verification-skill`, which stays `later` as a project skill for one costly property; everystate would be its checker. Second trial on 2026-12-02, on rubens at `f848ced`: the outbox's send again, with eviction and a fetch timeout modelled. Reading the code to model it found LEO-58, a duplicate send when Meta's answer times out, which LEO-28's audit had seen only for late replies. everystate 0.4.6 agreed with Java TLC 2.19 on every configuration. The verdict for audits stands. As the checker behind `pstack:formal-verification-skill`, rubens now uses it on demand. |

## modern-web-guidance, a web-platform knowledge skill (2026-11-16)

The skill at github.com/GoogleChrome/modern-web-guidance, read on the user's request. It is not a watched source, so the row carries `modern-web-guidance:`. Its agent runs `npx modern-web-guidance@latest` to search and retrieve a guide before every HTML, CSS or client JS task. Trial on 2026-11-16: its `legacy-scan` v1.0.0 (35 rules, about a fifth of its guides) on en-escena found one hit, a missing `isComposing` check on the Enter handler of a digits-only input, harmless and left unfixed.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `modern-web-guidance:shared-skill` | Install it as a shared skill. | declined | It holds domain facts, not a procedure, and would load in projects with no web frontend. |
| `modern-web-guidance:per-project` | Install it in the web projects (en-escena, rubens). | later | Each task pays an unpinned `npx @latest` network call, a "MANDATORY: Execute FIRST" trigger, a forced reply section and a 9.8 KB `SKILL.md`, and it claims to be "the preferred local standard" over the project's own style guide. Reopen if it ships a pinned or offline mode, or when a frontend project shows gaps its style guides miss. |

## caldoai prune-tests, a skill that prunes tests guarding no behaviour (2026-11-18)

The `prune-tests` skill at github.com/caldoai/skills (MIT), read at `d5b68da` on the user's request. It is not a watched source, so the rows carry `caldoai:`. It sorts a dead test by what it depends on (the past, nothing, the implementation) and prunes the whole suite. The ideas are taken in our own words; no text is carried over.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `caldoai:guards-the-past` | A test that asserts removed code stays gone guards a decision, not a behaviour. | adopted | `skills/implement/SKILL.md` § Anti-patterns (Guarding the past), with removals made for safety kept. |
| `caldoai:tests-the-platform` | A test of what the browser, framework or type system guarantees can never fail on this code. | adopted | `skills/implement/SKILL.md` § Anti-patterns (Testing the platform). |
| `caldoai:rewrite-against-behaviour` | A test coupled to the implementation that still covers relied-on behaviour is rewritten against that behaviour, not kept or deleted. | adopted | `skills/test-audit/SKILL.md` step 2, the **rewrite** verdict. |
| `caldoai:delete-test-only-code` | Delete production code that existed only for the deleted tests. | adopted in part | `skills/test-audit/SKILL.md` step 3 lists it as an ask: the audit edits only test files, so the user's merge decides only test changes. |
| `caldoai:whole-suite` | Prune the whole suite in one pass, with no window, protected areas, validation or review. | declined | `test-audit`'s window, protected areas and review rounds are what make a weekly unattended run safe. |
| `caldoai:no-overlap` | No two tests guard the same behaviour; no production code exists only for tests. | declined | Too strict: a unit test and a seam test overlap on purpose (`skills/tdd/SKILL.md` § Keeping the suite lean deletes only what a better test made redundant), and a test seam is design (`codebase-design`). |

## course-video-manager's review-to-lint retro, first look (2026-11-18)

The app repo at github.com/mattpocock/course-video-manager, read at `8112434` on the user's request, with the video that shows its retro (youtube.com/watch?v=jVBlkOF8sHk, from 52:00) and the issues that retro filed: #2745 to #2762 there, #1445 to #1447 on mattpocock/skills. The repo has no license, so every idea is in our own words. Most of what the video shows is still an open issue: at `8112434` the repo has one ratchet for another rule (`scripts/check-complexity.ts`, whose allowlist may not grow against `origin/main`, when it can read that branch's copy), per-file allowlists that compare with no base (`scripts/check-frontend-state.ts`), and none of the bans. It is a watched source from this date (`cvm`: its lint config, coding standards and check scripts), to follow what the bans cost once they land, not for skill ideas. The user approved the three adopted rows and declined `cvm:retro-reads-user-review-comments` on 2026-11-18; verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `cvm:ratchet-existing-breaks` | A rule the code already breaks lands with a per-file allowlist that one check lets only shrink, and that check also fails on a disable comment for the rule. | adopted | `skills/retro/SKILL.md` § Fix ladder, rung 2. |
| `cvm:workaround-comment-smell` | A comment explaining a workaround marks code to reshape: a named wrapper, helper or type, or a test name, carries the constraint instead. | adopted | `skills/code-review/SKILL.md` § 3, the **Comments** smell. Its audit of one folder marked 18 of 47 such comments for a code change, none made yet, and found 7 stale ones (#2762). |
| `mattpocock-skills:prototype-shortcuts-not-copied` | An implementer treats a prototype's casts, bare fetches and missing error handling as shortcuts, never as code to copy (mattpocock/skills#1445, open). | adopted | `skills/implement/SKILL.md` § 2, beside the rule that copies the winner's markup. The proposed `PROTOTYPE-SHORTCUT` marker is not taken: no case of ours yet. |
| `cvm:retro-reads-user-review-comments` | The retro reads the user's own PR review comments beside the transcripts. | declined | The user writes no PR comments (2026-11-18); their corrections are in the transcripts the miners read. Reopen when they review on GitHub. |
| `cvm:no-comments-folder` | Ban every comment in chosen folders, after sorting each into delete, reshape the code, or an ADR; ratchet comment density elsewhere (#2751, #2754, #2762). | later (proposed) | `pstack:no-comments` stays declined as a blanket rule, and a ban is a project's standard. Reopen per project after a comment audit of one of its folders shows what a ban would lose; then that project's lint enforces it. |
| `cvm:ban-useeffect-and-as` | Ban `useEffect` outside a hooks folder and type assertions outside shared utilities, each ratcheted (#2746, #2748). | later (proposed) | A project's coding standard. Reopen in a project when `cvm` has landed either ban and its allowlist shows the cost; en-escena had 113 `useEffect` calls and rubens 16 on 2026-11-18. |
| `mattpocock-skills:implementer-fast-forwards` | The implementer fast-forwards the integration branch itself; a merger subagent only when that fails (mattpocock/skills#1446, open). | declined (proposed) | We have no merger agent: `agents/implementer.md` step 3 lands on the tip and `skills/implement-spec/SKILL.md` § 3 fast-forwards. |
| `mattpocock-skills:subagent-verification-level` | Subagents run the pre-commit hook and touched tests, with CI as the gate for the full suite (mattpocock/skills#1447, open). | declined (proposed) | `agents/implementer.md` runs `docs/agents/validation.md` § As you go; the full list runs once, at `skills/implement-spec/SKILL.md` § 4. |

## course-video-manager's glossary (2026-11-22)

Its `GLOSSARY.md`, read by an en-escena thread on the user's request, for how it keeps a term no code names. No text carried over.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `cvm:glossary-spoken-terms` | A glossary keeps the phrases its user says even when no identifier carries them, so an agent knows what is meant. | adopted | `skills/domain-modeling/GLOSSARY-FORMAT.md`, the spoken term: headed by the phrase, defined through an entry the code names. |

## Standard Agent Specification, scoped agents in place of skills (2026-11-22)

The specification at standardagentspec.org (v0.2.0; its repo github.com/standardagents/spec at `f462a67`, which has no license, so every idea is in our own words), read on the user's request: the landing page and the Agents, Subagents, Prompts, Models, Packaging and Runtime pages. It is not a watched source, so these rows carry `standard-agents:`. It defines a whole agent in TypeScript (its model, prompt, tools, hooks and child agents), packed as an npm package that a conforming runtime executes, and argues for many agents, each scoped to one domain on a cheaper model, over one agent that loads skills.

Audit on 2026-11-22: each of the 21 shared skills, read whole against one test. A skill is a **procedure** when the session that holds the conversation and the checkout must follow it; it is a **handoff** when the work leaves on a narrow brief and returns as a short report. None moves to `agents/`:

- 14 are procedures or references the session uses with the user, or on its own change: `babysit-pr` (the session that wrote the change judges each finding), `codebase-design`, `diagnosing-bugs`, `domain-modeling`, `grilling`, `implement`, `pr`, `prototype`, `resolving-merge-conflicts`, `tdd`, `to-spec`, `to-tickets`, `wayfinder`, `writing-for-agents`.
- 5 run a fan-out whose handoffs are already roles in `agents/models.md`: `code-review` (the reviewers), `implement-spec` (the Implementer), `lifetime-audit` (the judges and provers), `retro` and `upstream-review` (the Miners).
- 2 already run in a thread of their own: `test-audit`, whose report is its PR, and `fan-out`, whose children are threads.

The one handoff the test finds outside a role is `implement` step 4's verification, which is `pstack:verifier-subagent`, still `later` on its own condition. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `standard-agents:agents-instead-of-skills` | Replace skills with scoped agents, each in a context of its own, so no session carries every responsibility. | declined (proposed) | The audit above found no skill to move: every handoff but step 4's verification, which waits on its own row, is already a role, as `gentle-ai:delegate-for-a-reason` and `anthropic:fold-subagents` settled, and a procedure handed off loses the conversation it runs on. The cost it argues from is already bounded here: a skill's body loads when the skill fires, and `tests/context-budget/` caps what always loads. Reopen for one skill when a retro shows it filling a session's context with work that comes back as a short report; that change then meets `anthropic:eval-before-fold`'s condition. |
| `standard-agents:domain-agents` | Scope each agent to a domain and carry that domain's knowledge inside it. | declined (proposed) | Our roles are scoped by job (review, research, mine, implement), and the domain is the project's, read through `contract.md`, so one reviewer brief serves every project. An agent per domain puts project facts back into shared files. |
| `standard-agents:model-in-definition` | Each prompt names its exact provider and model, with a fallback chain, so the agent runs the same everywhere. | declined (proposed) | `agents/models.md` is the one place a model is named, and its rule is relative to the author: a judging role runs on the family that did not write the code, which a model fixed in the brief cannot say. Its Fallback column is the chain. |
| `standard-agents:packaged-runtime` | Define the whole agent in TypeScript, pack it as an npm package, and run it on a runtime that conforms to the specification. | declined (proposed) | The platform does the orchestration: a role is a Markdown brief `install.sh` links and the thread starts as a subagent. Taking the format means running a runtime of our own beside the harness. Reopen if a harness we run on executes these packages itself. |
| `standard-agents:step-limits` | A cap on a side's steps and on a session's turns, enforced by the runtime rather than asked for in the prompt. | later (proposed) | Our limits count rounds of judgement (`implement` step 5's two fix rounds, `babysit-pr`'s three), and the session that counts them is the one that reports. A tool-call budget is only wording, in `agents/research.md`. Reopen when a retro finds a subagent that ran past its brief's budget and the platform can cap a subagent's steps. |

## Weekly review (2026-11-23): pstack v0.15.46, mattpocock-skills abeeaf9, mattpocock-docs abeeaf9, gentle-ai 4716b3c, engram da58a0a, cvm f80c941, agent-browser d2dfc78

Verdicts marked proposed stand until this review's PR merges; the user approved the three adoptions and the two later rows on 2026-11-23. Already decided, so no row: pstack's other-vendor second opinion, audit reviewer and judge pool (`pstack:judge-other-vendor`); arena runner and judge fallbacks (`pstack:arena`, `pstack:model-slug-fallback-chain`); removing the orchestrate playbook (`pstack:orch-swarm-loop`); statechart on Windows and CRLF (`pstack:statechart`); setup-pstack's effort cap and panel migration (`pstack:user-budget`); cvm's shrink-only baseline (`cvm:ratchet-existing-breaks`); cvm's comments-only-as-interface-docs rule (`cvm:no-comments-folder`, `pstack:no-comments`); and gentle-ai's rule that the parent owns the next step after a worker exhausts its corrections, with a new hypothesis and never a repeat (`pstack:retry-by-cause`, whose condition has not held).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:frontmatter-strict-yaml` | Every SKILL.md's frontmatter parses under a strict YAML parser; an unquoted `: ` drops the skill. | adopted | `tests/lint_skills.py` `check_frontmatter_values()`, cases in `tests/test_lint.sh` (#173). |
| `cvm:lint-canaries` | A lint rule keeps its replayed mistake in a canary file, and a check fails when the rule stops reporting it. | adopted | `skills/retro/SKILL.md` § Fix ladder, the canary sentence (#172). |
| `pstack:assert-error-type-not-message` | A test asserts the error type or code that callers branch on, not its message. | adopted | `skills/implement/SKILL.md` § Anti-patterns, **Restating text** (#171). |
| `cvm:reviewed-directives` | Every suppression directive sits on an allowlist with a reason; unused ones and stale entries fail. | later | When a retro or review finds a disable comment that hid a real bug; the ratchet already fails on one that names a ratcheted rule. |
| `pstack:temp-then-rename` | A state-changing operation writes to a temp path and renames it into place. | later | When a review or retro finds a torn write after a crash or a cancel. |
| `gentle-ai:review-high-risk-only` | Only high-risk changes, or ones the user asks about, get a review. | declined (proposed) | `skills/implement/SKILL.md` step 5 tiers every change; readback is the cheap tier. |
| `gentle-ai:author-escalates-review` | The author escalates a small-looking diff to high risk, naming the item. | declined (proposed) | Already there: `skills/implement/SKILL.md` step 5, raise the tier and never lower it. |
| `pstack:reflect-single-pass` | A single full-transcript pass replaces the lens reviewers and the synthesizer. | declined (proposed) | `retro` mines in slices on a measured role (`agents/models.md` § Miners). |
| `pstack:shorter-skill-texts` | v0.15.46's cut of architect, reflect, babysit, plan, PR and principle text. | declined (proposed) | We prune by our own no-op test (`skills/retro/SKILL.md` step 8); what we took keeps its own reason. |
| `pstack:opus-first-routing` | Opus at xhigh by default, effort capped at xhigh, fast mode, Fable only on request or after two failures. | declined (proposed) | `agents/models.md` is our measured table and ladder; no measurement of ours favours fast mode. |
| `pstack:worker-brief` | One worker brief: no gates beyond the kickoff, block only at head, reversible calls unasked, 40-line PR body. | declined (proposed) | `agents/implementer.md`; open decisions go back as `blocked`; the body is the `pr` skill's. |
| `pstack:eval-dispatcher-low-effort` | An eval dispatcher runs at lower reasoning. | declined (proposed) | Our evals are run by hand. |
| `pstack:arena-only-when-contested` | The multi-model design arena runs only for large or contested designs. | declined (proposed) | Already there: `skills/codebase-design/DESIGN-IT-TWICE.md` runs on the user's ask. |
| `pstack:babysit-reports-rebase` | The babysitter reports a stale base; the owner rebases. | declined (proposed) | Already there: `skills/babysit-pr/SKILL.md` § 4b merges and never rebases. |
| `pstack:restart-stack-watcher` | Restart a stack's watcher with the same PR list. | declined (proposed) | The platform's PR watcher wakes the thread. |
| `pstack:plan-waits-for-go` | A multi-phase plan waits for an explicit go. | declined (proposed) | `to-spec`, `to-tickets` and `implement-spec` are user-invoked. |
| `cvm:lint-rule-set` | cvm's rules on unsafe types, overloads, global API owners, guarded DB and fs, CommonJS globals, response streams. | declined (proposed) | Project facts, landed per project through retro's fix ladder; `as` is `cvm:ban-useeffect-and-as`. |

## gentle-ai's unwatched guidance, first look (2026-11-23)

Read at 4716b3c, the day `sources.json` started watching gentle-ai's `docs/work-continuity.md`, `internal/assets/skills/_shared/**` and `internal/assets/opencode/agents/**`, where its orchestrator, worker, verifier and review-lens guidance lives. 66 ideas. The user approved the three adoptions on 2026-11-24; the other verdicts marked proposed stand until this review's PR merges. Already decided, so no row: the frozen review candidate (`gentle-ai:frozen-review-candidate`), a new hypothesis after exhausted attempts (`pstack:retry-by-cause`), independent work goes on (`gentle-ai:no-ask-to-continue`), the task recovery document (`gentle-ai:odd-feature-document`), skill paths rather than summaries (`gentle-ai:spec-by-reference`), recovery memory (`engram:persistent-memory`), an independent verifier with committed probes (`pstack:verifier-subagent`), and risk-routed review (`gentle-ai:review-high-risk-only`, `gentle-ai:author-escalates-review`).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `gentle-ai:contract-qualifier-diff` | A rewritten or deleted instruction is checked against its old text for every scope, condition, exception or quantifier it lost. | adopted | `skills/code-review/READBACK.md`, for a diff that rewrites or deletes an instruction (#174). |
| `gentle-ai:rejected-input-leaves-state` | A test of rejected or failed input also asserts the stored data and counters it must not touch are unchanged. | adopted | `skills/implement/SKILL.md` § Rules of the loop, **Refusal changes nothing** (#177). |
| `gentle-ai:consumer-probes` | New data is run through the existing readers of that data: reports, totals, exports, filters, imports. | adopted | `skills/implement/SKILL.md` step 5 breadth list, **Consumers** (#175). |
| `gentle-ai:sibling-command-baseline` | Each existing command that shares the changed code runs on the base and on the change; an output difference nobody asked for is a regression. | later (proposed) | When a retro finds a regression in a command that shared the changed code and no test reached it. |
| `gentle-ai:security-lens` | A security lens: server-side authorization, injection and HTML sinks, secrets, cookie flags, proof by scan or bypass. | declined (proposed) | `skills/code-review/CORRECTNESS.md` traces a security hole as `critical`; a project's sensitive areas go in its `docs/agents/review.md` § Full review. |
| `gentle-ai:review-lens-briefs` | Readability, reliability and resilience reviewers, each a brief of its own. | declined (proposed) | The Standards axis and smell baseline (`skills/code-review/SKILL.md`) and the correctness axis cover them. |
| `gentle-ai:upstream-defect-report` | Classify a failure's origin, search for duplicates and a published fix, scrub and get consent, then file it upstream. | declined (proposed) | We file no upstream defects; no skill would carry it. |
| `gentle-ai:guidance-already-ours` | Parent re-runs a check, verify after formatting, observed red, bounded corrections, blind parallel reviewers, findings with location and evidence, base findings as follow-ups, evidence handoffs, cited research, derived options before asking, isolated scratch state. | declined (proposed) | Already there: `skills/implement-spec/SKILL.md` step 5, `skills/implement/SKILL.md` step 3 and `skills/implement/REVIEW.md` step 5, `skills/tdd/SKILL.md`, `agents/reviewer.md`, `agents/implementer.md`, `agents/research.md`, `pstack:decidable-asks`. |
| `gentle-ai:project-test-facts` | Artifact language, no focused-test markers in CI, semantic UI selectors, controlled dependencies, measured performance, the real tool's config. | declined (proposed) | Project facts: `AGENTS.md` and the project's `docs/agents/` files. |
| `gentle-ai:runtime-plumbing` | Skill-resolution reports, a pending memory mirror, a forecast before a multi-lens review, review apart from delivery authority. | declined (proposed) | gentle-ai's runtime; our platform and `implement` step 6 own these. |

## research-sources, the X reader (2026-11-27)

The watched source is a CLI the workflow runs as well as a source of ideas. Its `tool` and `pin`
fields name the CLI and the commit `skills/reading-x-posts/scripts/rsrc.sh` runs, apart from
`reviewed`: marking a review moves the ideas watermark only. The pin moves in a PR of its own,
which reads the upstream's diff to the new commit and runs `rsrc.sh x read` on a public post.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `research-sources:x-reader` | Read X posts, threads, replies and timelines through a CLI that prints one JSON shape, with no login. | adopted | `skills/reading-x-posts/`; the CLI runs at the source's `pin`. |
| `research-sources:x-search-session` | Search X as the user's own account, from cookies or a signed-in browser. | declined | Every thread's machine would hold the user's X session; web search answers a topic question. |
| `research-sources:other-channels` | Reddit, Hacker News, YouTube, LinkedIn and App Store readers. | later | When a session needs one that web search and a page fetch do not cover. |
| `research-sources:video-transcript` | Transcribe a post's video with a local speech tool. | declined | Its tool runs on Apple Silicon only; the skill views frames and says the sound was not heard. |

## Weekly review (2026-11-30): pstack v0.15.49, mattpocock-skills 9d775f4, mattpocock-docs 9d775f4, gentle-ai 8fbef3b, engram 11521f4, cvm 887f790, agent-browser 3f43a2a, research-sources cc7e783

Verdicts marked proposed stand until this review's PR merges. Already decided, so no row: the Lean 4 proof charts added to `/statechart` (`pstack:statechart`, later: no project of ours has a TLA+ model or a proof yet); chief-of-staff's delegate-to-fresh-subagents and dated wiki (`mattpocock-skills:fresh-context-subagents`, `mattpocock-skills:dated-commit-cited-wiki`); gentle-ai's worker that keeps correcting while each attempt names a new cause, and the parent that owns the next step (`pstack:retry-by-cause`, whose condition has not held); its "a failure with no permitted route is reported incomplete, independent work goes on" (`gentle-ai:no-ask-to-continue`); its review-ledger changes (post-recovery STATUS, subject-hash echo, budget before consent: `gentle-ai:runtime-plumbing`); agent-browser 0.44 and 0.45 (Firefox engine, verified ref clicks, form preconditions), which leave `agent-browser:adopt-as-browser-cli` at later because its condition still fails: `network route` still only aborts or mocks, and vercel-labs/agent-browser#1922, #2146 and #1713 are still open (read on 2026-11-30); research-sources' LinkedIn profile and Instagram readers (`research-sources:other-channels`) and its new X search operators (`research-sources:x-search-session`).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:adr-replaced-not-edited` | When the code moves on from an ADR, a new ADR names the dropped approach in its Considered Options, and the old ADR is deleted. | adopted (proposed) | To do: `skills/domain-modeling/ADR-FORMAT.md` § When a decision changes. |
| `mattpocock-skills:ticket-parent-title` | A ticket's Parent section gives the parent's title before its reference. | adopted (proposed) | To do: `skills/to-tickets/SKILL.md`, the issue template's Parent section. |
| `research-sources:x-replies-chains` | `x replies` includes reply chains and is a sample when FxTwitter stops short; `x thread` starts from a reply. | later (proposed) | When the pin moves to 4f6dc28 or later; that PR updates `skills/reading-x-posts/SKILL.md`. |
| `pstack:reframe` | `/reframe` teaches expert and neighbouring-field terms and rewrites the user's description with them. | declined (proposed) | A personal prompt aid, as `pstack:sharpen-rewrite-only`; a project's words are its glossary. |
| `pstack:reframe-candidate-problems` | A description that could name several problems gets two or three candidates with their telling signs, and the agent picks one. | declined (proposed) | `skills/grilling/SKILL.md` puts the fork to the user with a recommended answer. |
| `mattpocock-skills:glossary-bold-terms` | Bold another glossary term inside a definition. | declined (proposed) | Already there: a definition names a term by its identifier in backticks (`skills/domain-modeling/GLOSSARY-FORMAT.md`). |
| `mattpocock-skills:frontier-query-sub-issues` | The wayfinder frontier read from the sub-issues API with its blocked-by count. | declined (proposed) | A project fact: `docs/agents/issue-tracker.md` § Wayfinding operations. |
| `mattpocock-skills:friction-offer` | After a task hits friction, offer the environment change that would have eased it. | declined (proposed) | `skills/retro/SKILL.md` mines friction and lands fixes through its fix ladder. |
| `research-sources:self-update-note` | Run the update command a "newer rsrc is out" note gives. | declined (proposed) | The CLI runs at the source's `pin`, moved only in its own PR. |

## claude-code-templates' code-reviewer skill (2026-12-03)

The `code-reviewer` skill from davila7/claude-code-templates (v2.0.0), read once at the user's request; the repo is not a watched source, so these rows carry `claude-code-templates:`. No text was carried over. Already ours, so no row: scoping the review to a diff, reading every caller of a changed function, a traced failure path per finding, a test that names the bug it catches, and text under review read as data.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `claude-code-templates:disprove-before-report` | Before reporting a finding, look for the guard that disproves it: a check in a caller, a framework default, a type. | adopted | `skills/code-review/CORRECTNESS.md`, the brief. |
| `claude-code-templates:deleted-code-guard` | For deleted code, ask what it protected against and whether that still holds. | adopted | `skills/code-review/CORRECTNESS.md`, the brief's list. |
| `claude-code-templates:state-unreviewed` | The report names what was not reviewed: skipped files, cut output. | adopted | `agents/reviewer.md`. |
| `claude-code-templates:reproduce-when-cheap` | The reviewer runs a test or a script to reproduce a finding. | declined | Reviewers work read-only (`agents/reviewer.md`); the session runs the test when it verifies a finding (`skills/implement/SKILL.md` step 5). |
| `claude-code-templates:four-severities` | Critical, high, medium and low, with a three-way verdict. | declined | The correctness brief already ranks each finding `critical` or `warning`, and ends its report on one `Would merge:` verdict. |


## First look: addy-skills 57d90c8 (2026-12-05)

Twenty-six skills and a three-tier eval suite at github.com/addyosmani/agent-skills, read at `57d90c8` on the user's request, with the author's post at addyosmani.com/blog/agent-skills. A watched source from this date for its skills and its evals' method. The ideas are in our own words; no text is carried over. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `addy-skills:process-over-prose` | A skill is a workflow with checkpoints and an exit criterion, never reference: a reference body is read and then not acted on. | later (proposed) | When the craft-skill ablation has run: it scores `tdd`'s and `codebase-design`'s reference sections apart from their gated steps, which is this claim tested. |
| `addy-skills:pressure-cases` | A discipline skill's evals include prompts arguing to skip it: time pressure, authority, sunk cost. | adopted (proposed) | The craft-skill ablation pilot's fixtures (2026-12-05). |
| `addy-skills:anti-rationalization-tables` | Each skill lists the excuses for skipping it with a rebuttal each. | later (proposed) | When a paired test settles it: spelling out the excuse runs against `skills/writing-for-agents/SKILL.md` § Leading words (negation), and neither side is measured. |
| `addy-skills:plugin-eval-arms` | `claude plugin eval` scores each case with and without the plugin and reports the difference. | later (proposed) | When the CLI is on a session's machine and verified; it covers Claude only, so Sol still needs its own arm. |
| `addy-skills:lexical-routing-check` | A CI check that a description ranks its skill first for sample prompts and that no two descriptions collide. | declined (proposed) | A lexical stand-in for the router; our descriptions are budgeted in `tests/context-budget/` and pruned by the no-op test, and a miss shows in a session's transcript. |
| `addy-skills:named-practices` | Name Hyrum's Law, Chesterton's Fence, DAMP tests, the test pyramid and ~100-line PRs in the skills. | declined (proposed) | Practices a current model knows by name: no-ops by `skills/writing-for-agents/SKILL.md` § Pruning until a run shows otherwise. |

## Weekly review (2026-12-07): pstack dc596cc, mattpocock-skills b2fb441, mattpocock-docs b2fb441, gentle-ai 413c4f9, tstack 1a1d7b0, cvm 2c74d7f, agent-browser f5457ea, research-sources cd7d108

Verdicts marked proposed stand until this review's PR merges. Already decided, so no row: pstack's `/reframe` recipe (`pstack:reframe`); `code-review` over uncommitted work and `implement` committing before review (`mattpocock-docs:review-needs-committed-diff`).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:implement-reads-ticket-spec` | `implement` given a ticket reads its parent spec with it. | adopted (proposed) | `skills/implement/SKILL.md` § 1 and `skills/implement/REVIEW.md` § 5, the parent's Out of scope to every reviewer (#219). |
| `pstack:eval-preregistered-arms` | An eval preregisters its threshold, runs a control and a negative control, ablates multi-part edits, grades deterministically first, swaps pairwise order and checks verbosity, and calls a gap inside the spread inconclusive. | later (proposed) | When an eval in `evals/` compares two skill variants or prose with a judge (the craft-skill ablation); ours score against known answers with repeats. |
| `tstack:catch-up` | "Catch up" on an old thread: drop and clean it up, or modernize it and summarize where it stands. | later (proposed) | Rides on `tstack:modernize`. |
| `pstack:no-prose` | Turn enforceable prose into checks, delete what restates code, prune the rest by blinded ablation. | declined (proposed) | `skills/retro/SKILL.md` § Fix ladder and routed-docs sweep, `skills/writing-for-agents/SKILL.md` § Pruning; the ablation is `addy-skills:process-over-prose`. |
| `mattpocock-skills:implement-spec-delegate-all` | The orchestrator delegates all hands-on work, debugging included. | declined (proposed) | Runs against `gentle-ai:delegate-for-a-reason`: `skills/implement-spec/SKILL.md` step 2 builds a lone ticket itself. |
| `mattpocock-skills:implement-spec-review-on-pr` | Rewrite the PR body and comment the review's reports on the PR before ready. | declined (proposed) | The body is already current (the state file writes it) and § 4 step 6 adds the `## Review` record, whose per-axis counts `review-record` reads; the reports themselves as PR comments would repeat that record for no reader. |
| `mattpocock-skills:architecture-loads-domain-modeling` | Load `domain-modeling` with `grilling` up front in architecture work. | declined (proposed) | `implement` § 1 and `codebase-design` route to it when a term or ADR changes. |
| `mattpocock-skills:grilling-waits-on-exploration` | Stop asking the frontier while a sub-agent explores. | declined (proposed) | `skills/grilling/SKILL.md` keeps the non-blocking frontier; no failure shown. Reopen on a transcript where it misled. |
| `mattpocock-skills:handoff-dated` | Date a handoff and warn its state may be stale. | declined (proposed) | No `handoff` skill since #157; T3's thread handoff and `implement` § 1's fetch. |
| `mattpocock-skills:glossary-map-by-bounded-context` | Offer a glossary map by bounded contexts, not packages. | declined (proposed) | `skills/domain-modeling/SKILL.md` has one layout; our projects are single contexts. |
| `mattpocock-skills:perfect-docs` | A target state for a library docs site, with examples, coverage and redirect checks. | declined (proposed) | No project of ours publishes a library docs site. |
| `mattpocock-docs:disable-bundled-skills` | Disable Claude Code's bundled skills against name collisions. | declined (proposed) | Our `code-review` is the one listed; reopen on a session that loads the bundled one. |
| `tstack:proof-not-permanent-test` | Prove fixes with throwaway tests; keep one only past the repo's bar; `Tests kept: none`. | declined (proposed) | Already ours where it fits: a fix to copy, styling or CI keeps no test and its PR's `No regression test: <reason>` line says how it was checked (`review-record`, #209; `skills/implement/SKILL.md` § 2 after #220). A fix to behaviour keeps its regression test (#205): the bug that happened is the evidence the area regresses, and `test-audit` prunes what turns out to be noise. |
| `tstack:trust-harness-model-name` | Use the harness-reported model name even when newer than the cutoff. | declined (proposed) | `skills/pr/SKILL.md` § Rules already names current models. |

## spock, a model checker that also checks recorded runs (2026-12-07)

The checker at github.com/leostera/spock (MIT, v0.13.0, npm and crates.io `spock-cli`), read from spock.leostera.dev and its README on the user's request. It is not a watched source, so the row carries `spock:`. Specs are typed `.spock` files in a Rust-like syntax over TLA+'s logic of actions. `spock check` explores every state, `spock prove` proves an invariant for any N (a built-in prover, then Z3 or cvc5), and `spock trace` checks runs of the real code, recorded one step per JSON line, against the spec, with gates on which actions and fields the runs cover. Its TypeScript recorder, `vitest-spock`, runs inside Vitest on Cloudflare Workers. The user decided the verdict on 2026-12-07: no trial yet.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `spock:trace-conformance` | Check recorded runs of a protocol's code against its model, and fail when the runs take a step the model lacks or never reach one it has. | later | It closes the gap `everystate:formal-verification` names: the checker checks the model, not the code. In the first trial the outbox model passed while leomontigatti/rubens#283 was open, because it had no requeue step. The checker itself buys nothing over everystate: our models are small and finish quickly, TLA+ is a standard that Java TLC also runs, and a `.spock` spec is one maintainer's 0.x format. Its site and README also disagree on how many models it matches TLC on (176, 179, 180). Reopen on a protocol fix whose model passed while the code broke in a step the model lacks. The trial: port rubens's `OutboxAttendedAgain.tla`, record one outbox workers test, and see whether the trace catches a missing requeue step and how much instrumentation the code needs. |

## Removing harness structure, from Anthropic (2026-12-11)

The post "Unhobbling agent harnesses" on claude.dev (2026-12-08), read on the user's request, and the `/doctor prompt-audit` command it ships, run on this repo and on mirana. Not a watched source, so these rows carry `anthropic:`. Its numbers come from a toy benchmark with the patterns planted by its authors, none on our work. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `anthropic:drop-boosters` | Cut capitals, "refuse to give up" and "if in doubt, call the tool": effort is the effort setting's job. | adopted (proposed) | `diagnosing-bugs`, `to-spec`, `to-tickets`, `wayfinder`; the rule for authors is `skills/writing-for-agents/SKILL.md` § Pruning. |
| `anthropic:delegation-by-need` | Say when a sub-agent is worth it; never send every lookup to one. | adopted (proposed) | `skills/grilling/SKILL.md`: a few reads stay inline, a wide search is delegated. |
| `anthropic:single-completion-review` | One check of the finished work, not a reviewer per step. | declined (proposed) | Already the shape: `implement` step 5 is one review phase on the finished change, with a fix round only over fixes. Reviewer-recall measured its correctness brief's recall. The readback tier's yield is unmeasured: count its findings that became a fix in the `## Review` records before changing it. |
| `anthropic:no-output-caps` | A fixed word cap on a report can cut findings on a large diff. | later (proposed) | The briefs' "Under 400 words" also go to Codex, and reviewer-recall measures them as written. When a reviewer-recall run compares "one line per finding, no preamble" against the cap. |

## Weekly review (2026-12-14): pstack 0a7e681, mattpocock-skills dc4eb4d, mattpocock-docs dc4eb4d, gentle-ai 16285a7, engram b5356a1, tstack b4260d8, cvm 1ebc75c, agent-browser d0f0613, research-sources 6f4291e

Verdicts marked proposed stand until this review's PR merges. Already decided, so no row: the setup skill's `CONTEXT.md` and symlink handling (`mattpocock-skills:setup-reachable-repo`); Engram's core profile (`engram:persistent-memory`); council's no edits mid-round (`tstack:council-act-on-arrival`); full-send's "needs human review" stamp (`tstack:full-send`); agent-browser 0.45.1 (`agent-browser:adopt-as-browser-cli`: #2146 and #1713 still open); research-sources' TikTok, RedNote and Reddit top (`research-sources:other-channels`).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:tdd-mock-drift` | A boundary mock may not return, raise or write what the real dependency never would; its behaviour comes from a recorded response, docs or types, or a contract test. | adopted (proposed) | `skills/tdd/mocking.md` § A mock says only what the real thing says (#233). |
| `mattpocock-skills:grilling-done-every-fact` | Grilling is done only when every fact a branch needed was looked up. | adopted (proposed) | `skills/grilling/SKILL.md`, the done line; a fact out of reach goes to the user as an assumption (#234). |
| `cvm:retired-names-lint` | A lint rule fails identifiers, strings and comments that name a retired domain term; migration tests exempt; the rule in the lint canary. | later (proposed) | When a retro finds a retired `GLOSSARY.md` term back in code; that project lands the rule by the fix ladder. |
| `mattpocock-skills:wayfinder-decisions-heading` | Add a resolution's pointer under the map's `## Decisions so far` heading. | declined (proposed) | `skills/wayfinder/SKILL.md`'s map template already has that heading. |
| `tstack:full-stop-wip-on-pushback` | On user pushback, turn the PR to draft with a `WIP:` title before investigating. | declined (proposed) | Rides on `tstack:full-stop` and `tstack:auto-merge-guard`, both declined. |
| `tstack:council-score-threshold` | `council N` runs review rounds until every delegate scores at least N/10. | later (proposed) | Same condition as `tstack:council`: a third provider reachable. |
| `tstack:full-send-no-pre-pr-review` | Open the PR after direct proof, with no review loop before it. | declined (proposed) | `skills/implement/SKILL.md` step 5 reviews before the PR; `hooks/check-review-record.sh` refuses a body with no `## Review`. |
| `tstack:review-growth-stop` | Stop and check with the user when review fixes grow the PR meaningfully. | declined (proposed) | `skills/babysit-pr/triage.md` and `skills/implement/REVIEW.md` decline out-of-goal fixes and prefer narrowing ones; in-scope fixes have no size check, but no case seen. Reopen on a retro that finds an in-scope series growing a PR. |

## Setup over prompts, from Anthropic (2026-12-17)

The post "Rethinking Claude Code best practices" on claude.dev (2026-12-16), read on the user's request, with a second opinion from Fable on this repo. Not a watched source, so these rows carry `anthropic:`. It moves rules from the prompt to the setup: model, harness (auto mode, deny rules, sandbox, hooks), CI and a fresh reviewer. Most of it is Claude-only or cloud-only, where our hooks run in both harnesses on the laptop. The credential deny rules it proposes keep `gentle-ai:credential-deny-list`'s verdict: the post itself says a `Read` rule matches only command text. Verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `anthropic:irreversible-git` | Deny what you cannot take back: `reset --hard`, `clean`, `checkout --`, `restore`, `stash drop`. | adopted (proposed) | `hooks/block-destructive-git.sh`, landing in #237: a hook, so Codex is covered too; it blocks only when the tree has work to lose. |
| `anthropic:lean-steering` | CLAUDE.md keeps only what the code cannot show, each rule with its why; no capitals, no "be thorough". | declined (proposed) | Already there: `skills/writing-for-agents/SKILL.md` § Pruning, `anthropic:drop-boosters`, and the lint's context budget. |
| `anthropic:hard-rule-as-check` | A rule that must hold is a deny rule, hook or CI check, not a sentence. | declined (proposed) | Already the shape: `hooks/` and the `review-record` action. |
| `anthropic:locked-acceptance-tests` | Write the tests that define done first, review them, then deny edits to them. | declined (proposed) | Done is defined first by `to-tickets`' criteria, each shown failing at the start (`mattpocock-docs:criteria-can-fail`); the lock was settled by `hill-climb:weakened-test`; a deny rule binds Claude only. |
| `anthropic:differential-property-tests` | Differential tests (old and new code on the same input) for migrations and refactors; property tests for invariants. | adopted (proposed) | `skills/tdd/seams.md`, as named seam kinds, in its own PR once this verdict is accepted. |
| `anthropic:verify-skill` | A `verify` skill that runs the app from a fresh clone and exercises the change. | declined (proposed) | A project fact: `docs/agents/verification.md`, which `implement` step 4 runs. |
| `anthropic:stop-hook-checks` | A Stop hook that runs the checks and makes Claude retry, at most three times. | later (proposed) | A Stop hook fires on every turn's end, asks and waits included, runs each project's own commands, and lets failing code by after three tries; CI and `review-record` gate the merge. When agents run unattended in the cloud, scoped to those sessions, or when a retro finds PRs opened with checks `implement` step 3 would have caught. |
| `anthropic:auto-mode-sandbox` | Auto mode's classifier and the OS sandbox in place of broad allow rules. | declined (proposed) | T3 runs setup for a worktree an agent thread asks for only when that thread is in Full access and default mode (`t3-dependencies.md`), and `implement` delegates in such worktrees. Reopen when that gate changes. |
| `anthropic:cloud-sessions` | Cloud sessions and Projects threads, with a setup script, network allowlist and scoped tokens. | later (proposed) | When agents first run in the cloud. Cloud sessions read no `~/.claude/settings.json` and only the repo's skills, and `install.sh` puts every shared skill and hook at user level, so the first question is how the workflow reaches the cloud machine. |
| `anthropic:branch-rules-codeowners` | Branch rules with code-owner review, dismissed approvals, no admin bypass. | declined (proposed) | One owner. The merge gate is required checks and `review-record`; `hooks/block-push-default-branch.sh` keeps agents off `main`. |
| `anthropic:deny-pr-merge` | Deny `gh pr merge` to agents. | declined (proposed) | `AGENTS.md`' standing merge grant is deliberate, bounded by `--match-head-commit` and green checks. |
| `anthropic:fresh-reviewer` | A fresh agent finds, the PR's agent fixes, one round, findings checked against the code. | declined (proposed) | Already there, across model families: `skills/implement/REVIEW.md` step 5, `agents/reviewer.md`. |
| `anthropic:recurring-bug-mining` | Every few weeks, mine recent merged PRs for problems seen twice and propose tests, lint rules or review lines. | declined (proposed) | `skills/retro/SKILL.md` covers it when a retro runs: step 4 reads merged PRs' bot reviews and failed checks on request, step 6 makes a finding of a cause seen twice. |

## Weekly review (2026-12-21): pstack 6e5454d, mattpocock-skills 6634aff, mattpocock-docs 6634aff, gentle-ai ea03701, engram f575a0b, cvm 1b147aa, agent-browser 04a1760, research-sources 2394fc6, addy-skills 6d9652e

Verdicts marked proposed stand until this review's PR merges; the user approved the six adopted ones on 2026-12-21, and the two on `wayfinder` became moot when Leo retired it that day. Already decided, so no row: code-review's dropped 400-word cap (`anthropic:no-output-caps`, its reviewer-recall comparison not yet run); the setup skill's symlink line (`mattpocock-skills:setup-reachable-repo`); chief-of-staff renamed `ea` (`mattpocock-skills:fresh-context-subagents`, `mattpocock-skills:dated-commit-cited-wiki`); gentle-ai's escalation in `next_transition` and forecast-id binding (`gentle-ai:runtime-plumbing`, `gentle-ai:author-escalates-review`); cvm's `import("pkg")` type bans (`cvm:lint-rule-set`); research-sources' signed-in X `retry_at` (`research-sources:x-search-session`).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:cite-opened-urls` | Cite only a URL opened this session; a search result not opened is a lead, not a source. | adopted | To do: `agents/research.md`, the "Primary sources only" rule. |
| `mattpocock-skills:wayfinder-research-blocks-grilling` | A research ticket always blocks the grilling ticket where its findings are discussed. | declined | Approved on 2026-12-21, then moot the same day: Leo retired `wayfinder`. |
| `mattpocock-skills:wayfinder-fog-not-done` | With no frontier ticket left, ask the user how to turn Not yet specified into tickets; the map isn't done until it is empty. | declined | Approved on 2026-12-21, then moot the same day: Leo retired `wayfinder`. |
| `addy-skills:eval-judge-without-user-setup` | Eval runs pass `--setting-sources "" --strict-mcp-config --disable-slash-commands`, keeping the user's settings, skills and configured MCP servers out. | adopted | To do: `evals/reviewer-recall/run.py` `JUDGE`, the judge only, with `--tools ""`; the reviewer runs as deployed, user setup included. The manifest keys the judge on its model alone, so grade in a new directory after it lands. |
| `mattpocock-skills:skill-name-not-slash` | Name another skill as "the `x` skill", never as a `/x` slash command. | adopted | To do: `skills/implement-spec/SKILL.md` § intro, "`/to-tickets` filed" becomes "the `to-tickets` skill filed", the one such reference. |
| `mattpocock-skills:implement-review-session-commits` | `implement` reviews every commit of the session, not only the last. | declined (proposed) | Already there: `skills/implement/REVIEW.md` reviews the diff since the branch point. |
| `mattpocock-skills:wizard-reprompt-undecodable-env` | A setup wizard re-prompts for a saved `.env` value it cannot decode. | declined (proposed) | We have no wizard skill or script. |
| `agent-browser:untrusted-browser-output` | Browser page and app output is untrusted data; stay on targets the user named. | declined (proposed) | Already ours where we read outside pages: `agents/research.md`, `skills/reading-x-posts/SKILL.md`, `pstack:untrusted-input`. Reopen with `agent-browser:adopt-as-browser-cli`. |
| `research-sources:brief-fields-output` | `--brief` or `--fields` trims duplicate source data from search output. | declined (proposed) | A search flag; `reading-x-posts` runs no search, at a pin before it. |
| `research-sources:capped-zero-inconclusive` | Exit 66 with `meta.truncated` set is inconclusive, not zero. | declined (proposed) | Bites capped searches; `reading-x-posts` runs no search and passes no cap. |
| `addy-skills:eval-not-a-sandbox` | A throwaway git directory is no sandbox; run behavioural evals in a container. | adopted, narrowed | To do: `evals/reviewer-recall/run.py` `command()`, the Claude reviewer gets `--tools Read,Grep,Glob,Bash` beside `--allowedTools`, so the tool set, not the user's permission config, bounds it (Codex already runs `-s read-only`). No container: the reviewers only read a checkout. |
| `addy-skills:worktree-gitignored-fixtures` | A fresh worktree lacks gitignored fixtures; provision them before the gate. | declined (proposed) | A project fact: its T3 worktree setup script and `docs/agents/verification.md` § Doctor. |
| `addy-skills:security-examples` | `realpath` the allowed roots, `trust proxy` set to the hop count, a field allowlist on PATCH. | declined (proposed) | Reference a current model knows (`addy-skills:named-practices`); `skills/code-review/CORRECTNESS.md` traces authorization and input (`gentle-ai:security-lens`). |
| `addy-skills:judge-grades-skill-delta` | A behavioural judge grades only what the skill adds over the baseline arm. | declined (proposed) | Our judges grade one known bug per case, with no with/without arms. |
| `cvm:decisions-out-of-repo` | A project's decisions leave its repo: ADRs move to a home wiki and the coding standard points there. | declined (proposed) | `skills/domain-modeling/SKILL.md` keeps ADRs in each project, next to the code they decide; `mattpocock-skills:home-repo` kept agents per project for the same reason. |
| `research-sources:instagram-search-comments` | Search Instagram and read a post's comments, both as the signed-in account. | declined (proposed) | Same as `research-sources:x-search-session`: every thread's machine would hold the user's session. A public read stays under `research-sources:other-channels`. |

## Theo's quota-reset prompts (2026-12-26)

A thread of prompts at x.com/theo/status/2136193752117252340, read on the user's request with two posts answering it. The ideas are in our own words.

| Idea | What | Verdict | Where or why |
| -- | -- | -- | -- |
| `theo:slow-tool-calls` | Mine agent history for slow tool calls and the time spent waiting on them. | adopted | `skills/retro/scripts/sessions.py` (`slow`, `slow_min`, `SLOW` lines), `skills/retro/MINING.md` § Friction signals and `skills/retro/SKILL.md` § Fix ladder. The user approved it on 2026-12-26. Claude shell commands only: Codex logs hold no durations. |
| `theo:history-to-evals` | Turn failures that recur in agent history into evals that still fail, then improve skills against them. | adopted | Harder cases for `evals/skill-ablation`, each kept only when one no-skill run fails it: 5 tried on 2026-12-26, 1 kept (its README § Harder candidates). Claude transcripts are now kept 90 days for it (`cleanupPeriodDays`, the user's setting). |
| `theo:merge-easy-wins` | Agents merge wins with no downside; billing, auth, migrations and data deletion wait for the user. | adopted | To do: `skills/babysit-pr/MERGE-GRANT.md`, one grant every project opts into. The user approved it on 2026-12-26. |
| `theo:keep-good-tests` | Mark the tests that caught real failures before purging the rest. | later | When `test-audit` deletes a test that a later bug needed; its deletes are proved against the case that covers them. |
| `theo:quota-hunts` | Swarms that hunt slop, cost, CI time or a 10x win until the quota ends. | declined | Codebase audits run on a trigger (a first release, a bill, CI over 5 minutes), not on spare quota. |
| `theo:keep-history-6-months` | Keep every agent's history for six months. | declined | `retro` reads back to the last retro; 90 days covers it and the evals. |

## Weekly review (2026-12-28): pstack 3f7f415, mattpocock-skills a4351dd, mattpocock-docs a4351dd, gentle-ai e4f678e, engram 0308b9c, cvm 6d40a1c, agent-browser e461e8e, research-sources ddae536, addy-skills 702dac3

Verdicts marked proposed stand until this review's PR merges. Already decided, so no row: gentle-ai's consent removal (a due review starts without asking), on-demand review contract, defect-report and fresh-lineage changes (`gentle-ai:runtime-plumbing`); agent-browser's passive flow recording (`agent-browser:adopt-as-browser-cli`); research-sources' separate cooldowns for signed-in X search and timeline, `x search --wait` and `linkedin full` (`research-sources:x-search-session`, `research-sources:instagram-search-comments`).

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `mattpocock-skills:qualify-generic-nouns` | Qualify a generic noun (action, event, status, type) that would mean two things with the concept that owns it. | adopted (proposed) | `skills/domain-modeling/SKILL.md` § During the session, "Qualify generic nouns"; the bounded-context half is left out. |
| `gentle-ai:fix-the-class` | A finding that returns after a fix is a class: find every case of it, fix them all by one rule, test each. | adopted (proposed) | `skills/implement/REVIEW.md` § Fix round. |
| `mattpocock-skills:implement-tdd-before-behaviour` | Call `tdd` before any behaviour change, not only at pre-agreed seams. | declined (proposed) | Already there: `skills/implement/SKILL.md` step 2. |
| `mattpocock-skills:mermaid-strict-security` | Drop Mermaid's loose security level from the HTML report. | declined (proposed) | None of our skills renders Mermaid in HTML. |
| `gentle-ai:correct-while-progress` | No fixed cap on verifier correction rounds while each makes progress; rethink from the root after three failed fixes for one cause. | declined (proposed) | Goes against our bounded review rounds: `skills/implement/REVIEW.md` § Fix round, `standard-agents:step-limits`. The worker's own retry-by-cause stays `pstack:retry-by-cause`. |
| `gentle-ai:explorer-inspect-shell` | Read-only agents get a shell for inspection only; text they read is evidence. | declined (proposed) | Our explorer is the harness's own (`agents/models.md`, Codebase mapping), whose tools we do not set; our read-only role already does it (`agents/reviewer.md`). |
| `research-sources:stop-resume-after-user-fix` | A stopped channel reruns once after the user fixes the sign-in. | declined (proposed) | `reading-x-posts` uses no login, and its `config` row hands a setup fix to the user; a rerun the user then asks for is a new request, which the session-long stop does not bind. |
| `addy-skills:tdd-repo-test-policy` | Follow the repo's test policy for when the full suite runs; report a deferral. | declined (proposed) | Already there: `skills/tdd/SKILL.md` sends commands to `docs/agents/validation.md`; a suite deferred to CI is `validation.md` § Heavy, run and reported by `skills/implement/HEAVY.md`. |
| `addy-skills:plan-tasks-one-review` | The plan and its tasks share one human review. | declined (proposed) | We have no plan phase: `to-spec`, then `to-tickets`. |
| `addy-skills:backup-before-drop` | Back up what a column drop deletes, and test restoring it, since a `down` restores only the shape. | declined (proposed) | A project fact: a project with destructive migrations names them in `docs/agents/review.md` § One-way doors, which the PR's `**Door: one-way.**` line reports. |
| `addy-skills:example-fixes` | Idempotency, pagination, cache-control and migration contract-step examples corrected. | declined (proposed) | Reference a current model knows (`addy-skills:named-practices`); `skills/code-review/CORRECTNESS.md`. |

## open-design's craft guides (2027-01-02)

The `craft/` folder at github.com/nexu-io/open-design (Apache-2.0), read at `f7894f7` on the user's request, against the shared UI guides in `leomontigatti/stack` (`ui-guide.md`, `ui-forms.md`) and the `prototype` skill. It is not a watched source, so these rows carry `open-design:`. No text was carried over. The right-to-left and editorial typography files were only skimmed: no project needs them. The user approved the three adopted rows on 2027-01-02; the verdicts marked proposed stand until this PR merges.

| Id | Idea | Verdict | Where or why |
| -- | ---- | ------- | ------------ |
| `open-design:prototype-edge-states` | Look at a design with no data and with extreme data, not only the populated state. | adopted | `skills/prototype/UI.md` § 5. |
| `open-design:wait-always-ends` | Every wait has a time limit and a way on. | adopted | For saves, in `stack`'s `ui-forms.md` § Form dialogs: 30 seconds, our number (upstream stops at 60), then a warning that it may have been saved. |
| `open-design:autofill-by-owner` | Fields work with the browser's autofill and accept a paste. | adopted, narrowed | `stack`'s `ui-forms.md` § Fields: only for the user's own data, since staff fill in other people's. |
| `open-design:marketing-page-rules` | No invented metrics, stock gradients, emoji icons or template section order. | later (proposed) | When a project gets its first marketing page. |
| `open-design:no-repeated-password` | Ask for a new password once. | later (proposed) | When every app lets a user recover a password alone; the field already has an eye that shows it. |
| `open-design:toast-pauses` | A toast waits while it is hovered or focused. | later (proposed) | When someone checks UI SDK's toast and it does not already. |
| `open-design:validate-on-blur` | Validate on blur, and list the errors in a summary. | declined (proposed) | `ui-forms.md` § Checking a form: on submit only, no summary, with the reasons. |
| `open-design:loading-stages` | Skeletons, then labelled spinners, then progress bars, by elapsed time. | declined (proposed) | `ui-guide.md` § Page shell: one thin bar after 160ms, no skeletons. |
| `open-design:accessibility-floor` | Contrast, target size, visible focus, reduced motion. | declined (proposed) | Already in `ui-guide.md` § Look and § Motion. |
| `open-design:live-regions` | Announce each state change to a screen reader. | declined (proposed) | A project's call: mirana's `coding-standards.md` § Screen readers leaves such work out. |
| `open-design:type-and-colour-scales` | Fixed type scale, letter spacing and accent limits. | declined (proposed) | The projects' neutral theme and tokens decide them (`ui-guide.md` § Look). |
| `open-design:laws-of-ux` | Named UX laws as composition rules. | declined (proposed) | Theory; the parts a screen can act on are already concrete rules in `ui-guide.md`. |
