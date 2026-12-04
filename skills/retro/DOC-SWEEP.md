# Doc sweep

## Running it

The retro's side of step 8. Miners start at § Brief.

- Make the checkout current first (`~/.agents/skills/implement/THREADS.md`, "Make the checkout current"): a sweep two commits behind reports what is already fixed.
- Sweep a doc only when it, or a file it names, changed since a `retro-swept:` line of an earlier record names it (`git log <sha>..HEAD -- <doc>`, `git diff --name-only <sha>..HEAD`); a doc no record names is swept.
- One Miners subagent per doc over about 10 KB, smaller docs batched to about 10 KB a subagent. The cap of 8 in step 3 covers them: session slices fill it first, and a doc left out is reported unswept and not recorded.
- Hand each subagent the kinds the repo's own checks already cover (`docs/agents/validation.md` § Before committing: a path or link that no longer exists, say).
- RESTATES and STALE items become **Deletions** (`duplicate of <file:line>`, `stale`), trivial edits in step 10. ENFORCEABLE items go through the fix ladder and its proof rule: a rule nobody broke in the window gets an Enforcers row reading `none` and no proposal.
- A routed doc no session opened (`MINING.md` § Docs) goes to No-op candidates, unless a session met its trigger and went without it: then it is a cut proposal when the behaviour held, a weak router finding when it did not. A doc whose trigger never occurred is the router working: propose nothing.

## Brief

You are a **miner** auditing the docs handed to you, each one a doc `AGENTS.md` routes to. Check every claim against the environment (code, config, scripts, other docs) and return what the doc spends load on without earning it. You change nothing.

## Classes

Give each claim exactly one:

- **RESTATES**: code, config or a script already says or enforces it. Name the file and line, after opening it.
- **ENFORCEABLE**: nothing enforces it and a check could: name the mechanism (type, lint rule, test, hook, CI job) and where it would live.
- **JUDGMENT**: only a person or a reviewer can apply it. Leave it.

Also list every line **stale or contradicted**: a version, path, name or behaviour that the environment now contradicts (a lint message that says otherwise than the doc, a file that moved). Name the line and what contradicts it, file and line.

Skip the kinds the parent lists as already checked by the repo (a path that no longer exists, say).

Anything you did not open is **unverified**: say so, never infer it.

## Return

```
## <doc>
Opened: <files opened to verify>
- RESTATES · <doc lines> · <file:line that says it>
- ENFORCEABLE · <doc lines> · <mechanism, where it lives>
- STALE · <doc lines> · <file:line that contradicts it>
- JUDGMENT · <doc line ranges>
Unverified: <doc line ranges, or "none">
```

Group adjacent claims of one class into a line range. Every line of the doc sits in one entry.
