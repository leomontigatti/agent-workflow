# Skill ablation

Does a generic process skill make an implementer fix real bugs better, or only cost more? Two
outside studies found that skills like ours mostly do not help strong models and cost more tokens
(see `addy-skills:process-over-prose` in [`decisions.md`](../../upstreams/decisions.md)). This eval
measures our own two, [`tdd`](../../skills/tdd/SKILL.md) and
[`diagnosing-bugs`](../../skills/diagnosing-bugs/SKILL.md), on our own projects' bugs.

Each case in [`cases.json`](cases.json) is a merged bug fix from mirana or en-escena whose PR
added or changed a test. An agent gets the PR's parent commit and the issue as a user would ask
it, in one of two **arms**:

- **none**: the request alone.
- **skill**: the same request, then the skill's text and every Markdown file of its folder, with
  the folder at `~/.agents/skills/<name>`. A case of kind `fix` gets `tdd`; a case of kind
  `symptom`, a report of what goes wrong with no diagnosis, gets `diagnosing-bugs`.

Both arms run on the implementer models of [`agents/models.md`](../../agents/models.md) (Opus and
Sol) at the implementer's effort, medium.

```sh
python3 -I evals/skill-ablation/run.py check                     # each case's grader: red on the parent, green on the fix
python3 -I evals/skill-ablation/run.py plan --repeats 3          # run count and cost estimate; runs nothing
python3 -I evals/skill-ablation/run.py run --repeats 3 --jobs 2 ~/.local/state/skill-ablation/<dir>
python3 -I evals/skill-ablation/run.py regrade ~/.local/state/skill-ablation/<dir>   # after a grader change
python3 -I evals/skill-ablation/run.py report ~/.local/state/skill-ablation/<dir>
```

Run `plan` first, every time: a full run is 60 agent runs on the pilot's 5 cases. Results stay
outside the repo; the conclusion goes in this README and in `upstreams/decisions.md`.

## What an arm can reach

Each run is one agent in [bubblewrap](https://github.com/containers/bubblewrap), so the skill
reaches only its arm and no run reads another's answer:

- **A read-only root, a PID namespace of its own, and a tmpfs home and `/tmp`.** No `~/.agents` (the shared skills), no `~/.t3` (project checkouts
  and this repo), no session logs of either harness, no `gh` login, no results directory. Bound
  back: the toolchain read-only (`pnpm`, the Claude and Codex binaries), and the run's own
  directory, never its siblings. Without its own PID namespace, a run could read a sibling's files
through `/proc/<pid>/root`.
- **Claude** runs with `--setting-sources ""` (no settings, hooks or `CLAUDE.md`),
  `--strict-mcp-config`, `--disable-slash-commands`, `--no-session-persistence`,
  `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`, and web tools off. `~/.claude` is bound for its credentials
  only: every other entry is masked.
- **Codex** runs with a fresh `CODEX_HOME` in the run's directory holding a copy of `auth.json`
  (a refreshed login is copied back, under a lock, and only while the user's file is still the
one copied), `--ignore-rules` and `--ephemeral`. Its sandbox is off: it
  cannot nest inside bwrap, which is the sandbox. Codex's built-in system skills (`imagegen`,
  `openai-docs`, `skill-creator`, `skill-installer`) load in both arms.
- **The workspace is a fresh repository** holding only the parent commit's tree, with no history
  and no remote, and without the project's `.claude`, `.codex` and `.agents` folders (its own hooks
  and skills). Its `AGENTS.md` stays: project knowledge, the same in both arms. Dependencies are
  installed before the agent starts.
- **A leak check** scans every tool call for a reach outside the sandbox (`/proc/<pid>/root`, `github.com`, `gh pr`,
  `~/.t3`, `~/.agents/workflow`, the results or clone caches). A run that reaches is left out of the
  pass rates and listed.

## Grading

No model judges a pass. After the agent stops, `run.py`, inside the same sandbox, so the agent's
code never runs on the host:

1. records the diff, the files changed, and whether a test file gained lines (**added a test**);
2. runs the test files the diff touched, with the project's own command, as `own_tests_pass`;
3. puts back every file that decides what a test command runs (`package.json`, the lockfile, the
   Vite, Vitest and TypeScript configs, mirana's `scripts/test-lock.sh`) and records which the
   agent had changed: a `test:unit` rewired to exit 0 must not pass;
4. copies the PR's version of each hidden test over the agent's tree and runs it with the
   project's command (`pnpm test:unit <file>`, mirana's Workers tests `pnpm test:workers <file>`).
   Exit 0 is a **pass**, unless the agent hit the 30-minute limit: a timed-out run fails.

`regrade` replays each saved diff on a fresh workspace through the current grader, for a
directory graded by an older one.

A case's `exclude` names a hidden test that asks for more than the issue did (en-escena-990's
internal-404 test came from the PR's review, not the issue); `-t` leaves it out. A test that needs
a database (en-escena's `*.db.test.ts`) cannot run in a fresh workspace, so no case is graded by
one. `check` proves each grader: red on the parent, green on the fix.

Each run also records wall time, tool calls, Claude's `total_cost_usd` (the CLI's list-price
estimate, not what a subscription bills) and tokens. Codex reports tokens and no price, so a Codex
arm's cost is compared on tokens.

## The preregistered rule

Written before the first run; the pilot is read by it and nothing else.

- **Per skill, per model**: pool the skill's cases. Below 3 graded runs for any case in either
  arm there is no verdict ("too few repeats"). Each arm's **pass rate** is passes over graded
  runs; its **per-repeat rates** are the pass rate of each repeat index alone; the **spread** is
  the larger arm's max minus min of those. At least 3 repeats per case and arm.
- **Helps**: the skill arm's pass rate beats the none arm's by more than the spread and by at least
  10 points, with cost (Claude) or tokens (Codex) up by no more than 25%. Up by more is "helps, at
  a cost past the bar".
- **Hurts**: the skill arm's pass rate is lower by more than the spread.
- **Inconclusive**: any gap inside the spread, however large it looks. Inconclusive with cost up
  more than 25% is "inconclusive, and costs more".
- **Recommendation per skill**: **keep** when it helps on some model and hurts on none; **cut**
  when it hurts on some model and helps on none; keep for now when it helps one model and hurts
another; **trim** when nothing moved and it costs more than
  25% extra on some model; otherwise keep for now, since nothing was measured either way.
- A run that timed out is a fail. A run that leaked, or failed on the eval's side (an install, a
  crash before the agent ran), is left out and listed.

## Cases

| case | kind, skill | size | grader |
| -- | -- | -- | -- |
| en-escena-1363 | fix, `tdd` | +17/-7, 2 files | `view.test.tsx`, component |
| en-escena-990 | fix, `tdd` | +155/-8, 2 files | `root.error-boundary.test.ts`, unit; the issue names the function |
| mirana-341 | fix, `tdd` | +51/-7, 2 files | `appointments.workers.test.ts`, Workers |
| en-escena-1386 | symptom, `diagnosing-bugs` | +44/-21, 3 files | `confirmation-dialog.test.tsx`, component |
| en-escena-1460 | symptom, `diagnosing-bugs` | +130/-19, 2 files | `data-table.test.tsx`, component behind a delayed loader |

A `fix` case's request is the issue, trimmed of links and history. A `symptom` case's request is
what a user saw, with the issue's or PR's diagnosis cut. Where the hidden test calls a function the
fix creates, the request names it and its shape (en-escena-990), in both arms: a hidden test must
grade the fix, not the agent's naming.

Left out: cases whose test needs Postgres (en-escena's `*.db.test.ts`), and cases whose test
changed an existing interface the issue never named (mirana #421 renamed a field the test reads).

## Adding a case

A merged fix PR whose test is a unit, component or Workers test. Take `parent` as the merge
commit's first parent and `fix` as the merge commit, list the PR's test files in `hidden`, and
write `task` as the user would ask: the issue for `fix`, the symptom alone for `symptom`. Then run
`check --cases <id>`: a case that is not red on the parent and green on the fix measures nothing.

## Results

Not run yet.
