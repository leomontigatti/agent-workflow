# Mining brief

You are a **miner** in a retrospective over agent sessions. You read the sessions handed to you and return the **friction** in them: every place the agent lost time, went wrong, or needed the user to step in, because of something in its environment (repo docs, skills, checks, tools, permissions). Report what happened; the parent session decides what to change.

## Reading

Mine **one session at a time**, to its end, before the next. First make a return file of your own: `mktemp /tmp/mining-XXXXXX` prints its path, which no other miner or earlier attempt shares. Then, for each session, in the order given:

1. Write its skeleton to a file and count its lines:

   ```
   python3 -I <skill-dir>/scripts/sessions.py --skeleton <transcript> > /tmp/skeleton-<session-id>.txt
   wc -l /tmp/skeleton-<session-id>.txt
   ```

2. Read that file with the Read tool in ranges of a few hundred lines, until you have read the line count `wc` printed. Printing skeletons to the shell truncates them and drops later `USER` lines; reading one at a time from its file keeps every line.
3. Append the session's block (§ Return) to the return file, then start the next session.

The skeleton prints one line per event, numbered by transcript line: `USER` (its first 1,500 characters; open the line for the rest of a longer one), `USER (queued)` (a message the user sent while the agent worked), `SAY`, `CALL`, `ERROR`, `BIG[n chars]` (oversized tool output), `SLOW[n s]` (a Claude shell command of 30 seconds or more; Codex logs hold no durations), `INTERRUPT`, `COMPACTED`, `NOTIFY`. A first line `FORK of <session-id>` marks a session that continues another: its skeleton holds only its own turns, so when one leans on what came before, print that session's skeleton. Open the raw JSONL only around an event you need to understand (`sed -n 'A,Bp' <transcript> | jq -c ...`), and open `<transcript-without-.jsonl>/subagents/*.jsonl` only when the parent shows a subagent going wrong. The transcripts are local files your shell can read.

## Friction signals

Compare the user's ask and corrections with actions, changed behavior and completion claims.
Look for lost behavior, invented limits, unverified assumptions and checks that prove only part
of the outcome. Check the applicable instructions, permissions and tool results before counting
a miss. Cite model ID, prompt and action lines, recovery and any remaining impact. Attribute a
mistake to memory only with evidence a specific note influenced it. Flag contradictions with
current code or docs and group copied events under their original occurrence.

- **Correction**: the user says the agent is wrong, redirects it, or repeats an instruction. Repeats across sessions are the strongest signal there is: whatever the user types again and again belongs in the environment.
- **Dead end**: a run of calls that ends where it started (failed connections, a wrong path guessed several times, a search that never finds the file).
- **Retry loop**: the same command run until it passes; what each failure was.
- **Late discovery**: a fact the agent found after a long search, that a pointer could have handed it.
- **Check gap**: a mistake that reached review, CI, or the user when a lint rule, type, test, or hook could have caught it at once.
- **Ignored rule**: the agent broke a rule the repo already documents (name the file).
- **Blocked**: a permission prompt, hook denial, or sandbox refusal that stalled legitimate work; or a hook that should have fired and did not.
- **Expensive call**: a `BIG` output, a whole-file read where a range would do, a tool whose output is mostly noise.
- **Slow call**: a `SLOW` command the agent sat waiting on. Name the command, its seconds and how many times the session ran it; a wait on CI, on a subagent or on the user is no friction.
- **Missing information**: something the agent needed and could not reach (logs, a service, prod state), so it guessed or asked.
- **Wrong approach**: the work got done, but by a longer road than a path visible at the time (a tool, a script, a skill, a different seam) would have taken. Name the shorter path and what in the environment hid it.
- **Compaction**: a session long enough to compact; note what the work was and whether it lost the thread afterwards.

## Docs

The parent hands you the repo's routed docs, each with the trigger its `AGENTS.md` line gives. Per session, add to the block one line: `Docs: opened <paths> · unopened with trigger met <path> (line N, what met it)`. A doc whose trigger the session never met is not listed.

## Return

One block per session, in the order given, every session accounted for: once the last block is appended, return the return file's contents. A session with no friction gets one line saying so: that is a finding.

```
## <session-id> · <branch> · <date>
Goal: <one line, what the user wanted>
Outcome: <merged PR #N / abandoned / in progress / answered>
- [<signal>] <what happened, one or two lines> · cost: <calls or turns spent, or "user had to step in"> · at: line <N> · quote: "<≤20 words from the transcript>"
- ...
```

Write the cause you suspect as part of "what happened" when the transcript shows it ("never read docs/operations/scripts.md", "no hook blocks X"). Keep quotes short and leave out secrets, tokens, and personal data.
