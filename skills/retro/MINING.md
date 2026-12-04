# Mining brief

You are a **miner** in a retrospective over agent sessions. You read the sessions handed to you and return the **friction** in them: every place the agent lost time, went wrong, or needed the user to step in, because of something in its environment (repo docs, skills, checks, tools, permissions). Report what happened; the parent session decides what to change.

## Reading

For each session, write the skeleton to a file first, and read that file in parts until its last line:

```
python3 -I <skill-dir>/scripts/sessions.py --skeleton <transcript> > /tmp/skeleton-<session-id>.txt
wc -l /tmp/skeleton-<session-id>.txt
```

A session handed to you as a thread code has no transcript file yet. Save one first: read the thread's transcript through the platform's thread reader, from its first event forward and with tool inputs and results included, until no page is left, and write every item as one JSON line to a new file `~/.capy/work/retro-threads/<code>.jsonl`, where the session that started you can open it. That file is its transcript below, and a line number there is an item, cited beside the thread's code. A thread's `ERROR` is a tool call that failed: the platform keeps no exit code, so a command that ran and reported a failure prints no `ERROR`. Read what the next `SAY` makes of it, and open the item when a `CALL` repeats.

A skeleton runs to tens of kilobytes, and a shell prints only its start: reading it from the file is how every `USER` line reaches you. The transcripts are local files your shell can read. It prints one line per event, numbered by transcript line: `USER` (its first 1,500 characters; open the line for the rest of a longer one), `SAY`, `CALL`, `ERROR`, `BIG[n chars]` (oversized tool output), `INTERRUPT`, `COMPACTED`, `NOTIFY`. Read the whole skeleton: done when you have read up to the line count `wc` printed. Open the raw JSONL only around an event you need to understand (`sed -n 'A,Bp' <transcript> | jq -c ...`), and open `<transcript-without-.jsonl>/subagents/*.jsonl` only when the parent shows a subagent going wrong.

## Friction signals

- **Correction**: the user says the agent is wrong, redirects it, or repeats an instruction. Repeats across sessions are the strongest signal there is: whatever the user types again and again belongs in the environment.
- **Dead end**: a run of calls that ends where it started (failed connections, a wrong path guessed several times, a search that never finds the file).
- **Retry loop**: the same command run until it passes; what each failure was.
- **Late discovery**: a fact the agent found after a long search, that a pointer could have handed it.
- **Check gap**: a mistake that reached review, CI, or the user when a lint rule, type, test, or hook could have caught it at once.
- **Ignored rule**: the agent broke a rule the repo already documents (name the file).
- **Blocked**: a permission prompt, hook denial, or sandbox refusal that stalled legitimate work; or a hook that should have fired and did not.
- **Expensive call**: a `BIG` output, a whole-file read where a range would do, a tool whose output is mostly noise.
- **Missing information**: something the agent needed and could not reach (logs, a service, prod state), so it guessed or asked.
- **Wrong approach**: the work got done, but by a longer road than a path visible at the time (a tool, a script, a skill, a different seam) would have taken. Name the shorter path and what in the environment hid it.
- **Compaction**: a session long enough to compact; note what the work was and whether it lost the thread afterwards.

## Docs

The parent hands you the repo's routed docs, each with the trigger its `AGENTS.md` line gives. Per session, add to the block one line: `Docs: opened <paths> · unopened with trigger met <path> (line N, what met it)`. A doc whose trigger the session never met is not listed.

## Return

One block per session, in the order given, every session accounted for. A session with no friction gets one line saying so: that is a finding.

```
## <session-id> · <branch> · <date>
Goal: <one line, what the user wanted>
Outcome: <merged PR #N / abandoned / in progress / answered>
- [<signal>] <what happened, one or two lines> · cost: <calls or turns spent, or "user had to step in"> · at: line <N> · quote: "<≤20 words from the transcript>"
- ...
```

Write the cause you suspect as part of "what happened" when the transcript shows it ("never read docs/operations/scripts.md", "no hook blocks X"). Keep quotes short and leave out secrets, tokens, and personal data.
