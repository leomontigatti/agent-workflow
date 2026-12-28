---
name: retro
description: "Retrospective over a repo's recent agent sessions: find recurring friction and propose environment fixes."
disable-model-invocation: true
---

The user has asked for a **retrospective**: read what agent sessions in this repo went through, and propose changes to the agent's **environment** (docs, skills, checks, hooks, tools) so future runs go better.

You propose; you change nothing. The user picks what to act on, and that work goes through the repo's normal implementation workflow.

## Steps

1. If a `writing-for-agents` skill is available, load it: its levers (context pointers, no-ops, leading words, the two loads) are how you judge steering files and word your proposals.

2. **Scope.** Run, from the repo:

   ```
   python3 -I <this-skill-dir>/scripts/sessions.py
   ```

   It prints the repo, the window (since the last retro's `retro-window:` line, in a session of the repo or in a retro record under `~/.local/state/retro/`, else 14 days) and one row per session with friction counters (errors, interrupts, oversized outputs, slow shell commands and their minutes, compactions). For a pass over several repos, or one run from outside the repo, repeat the flag, `--repo PATH --repo PATH`: it prints one table per repo. The user's own scope wins: pass `--since DATE` or `--days N`, or, when they name a single session ("this session"), read that one directly and skip step 3. State the scope back in one line per repo (repo, window and where it came from, sessions found, noise and copied forks skipped). Continue.

3. **Fan out.** Hand the sessions to parallel subagents in the **Miners** role of `~/.agents/workflow/agents/models.md`, each with [`MINING.md`](MINING.md) as its brief, the path to `scripts/sessions.py`, and its slice: about 4 sessions or 200 KB each by `skeleton_kb`, one subagent per session over 200 KB, at most 8 subagents, the doc sweep of step 8 included. A fork (`fork_of`) with a `skeleton_kb` of 0 only copies another session: skip it. One that went on is still read. Each miner also reports which routed docs its sessions opened and which went unopened with their trigger met (`MINING.md` § Docs). A thread goes to its miner as its code, about 4 to a slice, and its miner shares this machine: step 5 opens the file it saves. When the window holds more than that, take the sessions with the most user turns and errors and say how many went unread. The transcripts stay with the subagents; you work from their returns. Done when every session in scope has a returned block.

4. **PR record**, only when the user asks for it: for PRs merged in the window, `gh` their bot review comments and failed checks. A review finding or CI failure that recurs is a check that could have run before the push.

5. **Spot-check** the miners before using them: for every block, open the transcript at one cited line and confirm the quote is there and says what the block claims; for every doc return of step 8, open one cited file and line and confirm it says what the claim names. A block that fails is re-mined or dropped, and the report says which.

6. **Cluster** the returned friction into **findings**: one finding per root cause, however many sessions show it. Rank by recurrence first (sessions affected), then cost (a lost session or a shipped bug outranks a slow search). A root cause becomes a finding once it has happened **twice**, in two sessions or two PRs: one weird session is an anecdote, and goes to one-offs. Before setting one aside, in T3, `t3_thread_search` its error text or the command that failed: open each match, and one in another thread where the same root cause happened again, not a quote of this one, is its second time, outside the window included, cited by the thread's `link`. The exception is a single event that lost data, shipped a bug or reached outside the repo, which is a finding at once. Done when every friction event sits in a finding or is set aside as a one-off with no environment cause.

7. **Verify** each finding against the environment before proposing anything. Read the repo's always-loaded files (`AGENTS.md`/`CLAUDE.md`, skill descriptions), its check commands (package scripts, lint config, hooks, CI), and the user's global ones. Classify the finding as **missing**, **unwired** (exists, nothing runs it), **weak** (exists, worded so it does not fire), or **ignored** (exists, fires, broken anyway). Check `git log` on the files involved: a fix landed inside the window is **holding** if later sessions are clean, **recurring** if they are not.

8. **Sweep** the always-loaded files for **no-ops** (instructions the current model already follows without being told), stale lines, and meaning duplicated across files. Everything there costs context on every turn. A line no session broke is only a **candidate**: a rule every session obeyed because the line is there looks the same as one the model obeys by default, and cutting it removes the rule that works. Propose a cut only with evidence the default already matches: a session where the line was not loaded and the behaviour held, or a run of the task without the line. Otherwise list the line as a candidate to test, with how to run it without the line.

   **Routed docs.** Then sweep the docs `AGENTS.md` routes to, those changed since an earlier record swept them, by [`DOC-SWEEP.md`](DOC-SWEEP.md) § Running it.

9. **Report** to the contract below, write it to a new **retro record** `~/.local/state/retro/<YYYY-MM-DD>.md`, one per retro whatever repos it covered (when that file exists, from an earlier retro the same day, name it `<YYYY-MM-DD>-2.md`, `-3`, and so on), and stop. The record ends with one `retro-swept: <repo> <HEAD sha> <doc>` line per doc swept. The record's `retro-window:` lines are how the next retro of each repo finds its start, wherever this one ran.

10. **On approval**, route each finding the user accepts by where its fix lives and how big it is:
    - A change to a shared skill, brief, hook or the contract goes to the shared-workflow repo (the checkout `~/.agents/workflow` links to), since it reaches every project; a project fact, check or doc goes to that project.
    - A trivial edit (a sharper line, a deletion) is made in this session, on a branch of the repo it belongs to, one PR per repo. A substantive one (a new check, a new skill section, a script) becomes one issue there, with the finding's evidence pasted in as its spec, for `implement` to build.

    Done when the retro record's `## Outcomes` section gives every finding what it became: its PR or issue link, or declined.

## Categories

Every finding gets one.

- **Navigation**: the agent searched long for a file or fact. Fix with a pointer where the agent will look, worded with the trigger it needed.
- **Checks**: a mistake a lint rule, type, test, or hook could have caught. Look for the existing check first: one that exists but sits unwired or broken is the finding.
- **Standards**: a judgement-call mistake review should have caught. Rules belong to the reviewer, who has a diff and no context pressure; the implementing agent carries only what it needs to write the code.
- **Steering**: a skill or `AGENTS.md` line that is missing, weak, in the wrong place, or bloated; an instruction the user keeps repeating.
- **Tool economy**: oversized outputs, wasteful reads, slow commands, a CLI or MCP whose output is mostly noise.
- **Harness**: permission prompts, hooks, or sandboxing that stalled legitimate work, or let through what they should block.
- **Information access**: something the agent needed and could not reach (logs, a service, prod state).

## Fix ladder

Propose each fix at the highest level that makes it durable, highest first:

1. Architecture: change the code or the tooling so the mistake cannot be written (a type that cannot hold the bad value, a module that owns the only path).
2. A type or lint rule whose message names the fix, or a hook. Every **mechanical** finding (a fixed pattern, a banned call, a file-location rule) lands here or above. A rule the code already breaks lands as a **ratchet**: the existing breaks go in a per-file allowlist of counts, and one check fails when a file's count differs from its entry, when the list has a new file or a higher entry than the base branch's, and on a disable comment naming the rule, so the list only shrinks.
3. A test or CI job that goes red on the mistake.
4. A tool or script change: better output, a missing command.
5. Sharper wording on an existing pointer or rule.
6. New doc or skill content, reached by a pointer.
7. A new always-loaded line, only for what every task needs.

Every rule a finding touches gets its **enforcer**: the check, hook or test that catches a break, or "none". A rule with no enforcer whose break recurs counts as a recurring finding even when the wording was sharpened in between; the report's proposal is the enforcer.

A proposed check names the past mistake it would have caught (the session or PR, and the line), and the change that builds it proves it: the check fails on that mistake, replayed, before it passes on the fix. A check that never failed on a real mistake is a guess at one. A lint rule or hook keeps that proof: the replayed mistake stays in a **canary** file inside the rule's glob that the normal run skips, and one check runs the normal configuration with only that skip lifted and goes red the day the rule stops reporting the canary, as it does when the rule stops loading or its glob stops matching.

A speed fix states the measured time before, and the change that builds it reports the time after with every check still run.

## Report contract

```
# Retro <YYYY-MM-DD>: <repo>[, <repo>...]
Sessions: <N read> of <N found> (<M noise skipped>, <F copied forks skipped>, <K unread>) · sources: transcripts[, PR record]

## Findings
### 1. <title>
<category> · <missing|unwired|weak|ignored> · <n sessions>, <cost>
Evidence: <session ids with dates>; "<one short quote>"
Proposal: <file, and the change drafted at its ladder level>
Proof: <for a check: the past mistake it must fail on>

## Enforcers
| Rule (file) | Enforcer | Broken in window |
| <rule> | <check, hook, test or none> | <n sessions> |

## Earlier fixes
- <fix, commit or PR> · holding | recurring (<sessions>)

## Deletions
- <file:line> · no-op (<session or run without the line, where the behaviour held>) | stale | duplicate of <file:line>

## No-op candidates
- <file:line> · <the run without the line that would settle it>

## One-offs
- <one line each, no proposal>

## Outcomes
- <finding #> · <PR or issue link> | declined | pending

retro-window: <repo> <from>..<to>
```

The Enforcers table lists every rule a finding touched; a "none" row whose rule broke in the window is the strongest proposal there is. Up to 10 findings; the rest go to one-offs as single lines. Leave a section out when it is empty. A line no session broke goes to No-op candidates, never to Deletions. End on one `retro-window:` line per repo, named by the last part of the `repo` path step 2 prints and the exact ISO timestamps of its window: the next retro of that repo starts its window from it. `## Outcomes` reads `pending` for every finding until step 10 fills it in.
