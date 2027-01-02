# Roles and models

The one place that says which model each agent role runs on. A skill names a role; this table
names its model, and nothing else names one.

## The rule

**A different family from the author, whenever both are reachable.** The author is the family of
the session that wrote the code or the text being judged: Claude when the thread runs on Claude Code, Codex when it runs on Codex. A role that judges, reviews or hunts runs on the other family, so it
does not share the author's blind spots. A role that produces alternatives runs on both, so the
panel is diverse. Only a role that does the author's own work (implementing, mapping the codebase
for it) stays on the author's family. When only one family is reachable, the role runs on its
fallback, and the report says the role ran same-family.

Effort starts at the row's level. Raise it one step for the hardest work (a migration, a
concurrency bug, a design nobody has settled); lower it for routine reading. A change of effort
keeps the family, so a diverse panel stays diverse.

When a role's result falls short, climb this **ladder** and stop at the first rung that fixes it:

1. Give the role a check it can run on its own work: a test, a build, a script.
2. Raise effort one step, up to high.
3. Move to the next model up in the same family, one effort step below what the smaller model
   ran. Past high, one more effort step costs about as much as that model.

With no rung left, stop and report the shortfall and the rungs tried.

A task can run on a different model than its row names when that model fits it better (a
judgment too hard for the light model, say). The family rule still holds, and the report names
the model and why, as it does for a fallback.

A provider can run another model than the one asked for. When the harness reports the model
that ran, the report names it, and its tier and family are the review's; otherwise the requested
model stands.

| Role                  | What it does                                              | Model                                                    | Effort  | Fallback                                     |
| --------------------- | --------------------------------------------------------- | -------------------------------------------------------- | ------- | -------------------------------------------- |
| Intent | Full Claude changes and their fixes, including handoffs | Astra | high | report unavailable |
| Standards, Spec       | `code-review`'s two axes                                  | the other family: Sol, or Opus when Codex wrote it       | medium  | the author's family, recorded                |
| Correctness           | the bug hunt, `code-review`'s correctness brief          | full tier: both, Opus and Sol; else the other family: Sol, or Opus when Codex wrote it | medium  | one family, recorded                         |
| Lifetime judges       | one candidate area each (`lifetime-audit`)                | the other family: Sol, or Opus when Codex runs the audit | medium  | the author's family, recorded                |
| Lifetime provers      | one claim each, a failing test (`lifetime-audit`)         | the audit's own family: Opus or Sol                       | medium  | inline                                       |
| Readback              | restates a diff                                           | Terra, or Sonnet when Codex wrote it                     | low     | same-family, recorded                        |
| Design runners        | `codebase-design`'s design-it-twice, `prototype` variants | both families, alternating: Opus, Sol, Opus…             | high    | one family, at the same count                |
| Research              | primary sources outside the repo ([`research.md`](research.md)) | Terra                                              | low     | Sonnet                                       |
| Miners                | slices of transcripts or diffs (`retro`, `upstream-review`) | Sonnet                                 | medium  | Terra, low; Claude Code outside T3 reaches no Terra and stays on Sonnet |
| Implementer           | one ticket (`implement-spec`)                             | the author's family: Opus or Sol                          | medium  | none                     |
| Codebase mapping      | a narrow read of 4+ files for the session                 | the harness's own explorer (Claude's `Explore`, Codex's default agent) | default | inline              |

Sol, Terra and Luna are the Codex family; Opus and Sonnet the Claude family. Fable is a Claude model no role runs on: its id is there for the reviewer-recall eval. Their ids are in
the `model-ids` block under [Reaching each model](#reaching-each-model).

Why each effort:

- **Standards, Spec**: breadth. Every hunk is matched against a list (the documented rules, the
  spec's lines); tracing one path in depth is the correctness axis's job.
- **Correctness**: depth on a traced path; raise it for a migration or concurrency diff. High
  effort elsewhere buys little: it turned 1 of 11 bugs a model missed at medium into a catch.
- **Lifetime judges**: depth on one slice's async starts, traced through its history. On rubens
  (2026-11-17), Sol at medium traced 15 bugs in 10 areas, 5 of them already tracked; provers
  turned all 10 new ones red. Opus at low, reading the same files as a general bug hunt, flagged
  none of the 15.
- **Lifetime provers**: a test written from the claim alone, by the family that did not make the
  claim, so the judge's reasoning reaches it only through the code.
- **Readback**: restating a diff needs little reasoning, and the light model spares the heavy
  one's quota. On #119 and #92, read twice each (2026-11-13), Terra named the change the
  commit title left out in 4 of 4 runs and Luna in none, for 1.4 times the tokens.
- **Miners**: sorting needs little reasoning, but a slice is tens of kilobytes to read to the end.
  On the same two slices (retro, 2026-11-09), Luna dropped a session and missed the main
  friction of another, Haiku cited wrong transcript lines, and Terra matched Sonnet's blocks.
  In the 2026-12-18 retro all 8 Terra miners returned incomplete; the Sonnet re-runs read every
  session to its end, and 35 of 35 spot-checked quotes held. Terra, the fallback, is unmeasured
  on the retro brief's later one-session-at-a-time reading.
- **Design runners**: each must find a radically different design, the costliest thinking here.
- **Research**: reading and citing sources, not reasoning across them. A source is long input
  like a miner's slice, where Luna dropped content; research itself is unmeasured on either.

Why correctness runs on both families in the full tier: on 15 known bugs
([reviewer-recall](../evals/reviewer-recall/README.md), 2026-10-27), Opus caught 63% of its
reviews' bugs and Sol 40% (Opus 5.5, Sol 6.1; newer unmeasured), each finding bugs the other missed, and the two together caught 14
of 15. A diff outside the full tier keeps one reviewer, to spare the quota.

## Reaching each model

Every role starts fresh, from its brief alone, never as a fork of this session: a fork inherits the
author's reasoning, the blind spot a judging role exists to escape.

Sessions run in T3 Code threads, on Claude Code or Codex, and the author's family is the family of
the thread's harness. Each model's id is its line below: the provider, a slash, then the model.
This block is the one place a role's id is written; `review.py tier` reads it, one
`<Name>: <id>` per line, and the wrappers under `agents/codex/` are checked against it.

```model-ids
Astra: openai/gpt-6.3-astra
Sol: openai/gpt-6.2-sol
Terra: openai/gpt-6.1-terra
Luna: openai/gpt-6-luna
Opus: anthropic/claude-opus-5-6
Sonnet: anthropic/claude-sonnet-5-6
Fable: anthropic/claude-fable-5-2
```

- **Claude Code in a T3 thread**: the main session calls `delegate_task` once per Codex role,
  with `target: {providerInstanceId: "codex", model, options: {reasoningEffort}}`, `model` being
  the id after the slash. A Claude role is the Agent tool: `reviewer-opus` for a review, the
  general agent with the model set for the rest.
- **Codex**: a Claude role goes through T3's `delegate_task` with
  `target: {providerInstanceId: "claudeAgent", model, options: {effort}}`; a Codex role is a
  native agent (`reviewer`, `reviewer-terra`, `research`).
- **A judging role shares the thread's worktree** and writes nothing. **The Implementer**, and
  any role that writes, is a `delegate_task` child with `isolation: "worktree"`, for the checkout
  T3 prepares, so two writers never share a checkout. T3 runs setup for a worktree child (this
  and `t3_thread_launch`) only because the starting thread runs in Full access and default mode,
  as every agent thread does; a thread below it would start its children without setup.
- **Outside T3** (no `delegate_task`): the fallback column.
- **Work in another project** on this laptop is a `t3_thread_launch` in that project;
  `delegate_task` runs a child only in this thread's project.
- **A refused start** (a model id, an effort, an exhausted subscription) is reported with its
  exact error, then the role runs on the fallback column and the report says so. When a call
  refuses a model id, `orchestrator_capabilities` with `search: <id>` finds the live ones: fix this block and the
  wrappers together.
- **Size a fan-out before starting it.** Count the children and their rounds first. More than 8
  on one family run in batches of 8, each batch read before the next starts, so a subscription
  limit stops a batch and not the whole run.

The table's effort goes in `target.options` under the provider's own name: `reasoningEffort` for
Codex, `effort` for Claude. A wrapper pins its row's model and effort. A role run above them (the
ladder, the hardest work) is a `delegate_task` with the model and effort in `target`, on the
role's own provider, and its task opens with the brief line below. In Claude Code the Agent tool's
`model` and `effort` do the same. Outside T3, a harness with no such override ends the ladder at
rung 1.

## The briefs

Each role's instructions are one file here, read by every way the role runs:
[`reviewer.md`](reviewer.md), [`research.md`](research.md), [`implementer.md`](implementer.md).
A role's task opens by telling it to read the brief at its installed path,
`~/.agents/workflow/agents/<brief>.md`, before anything else.
