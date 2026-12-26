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
Sol) at the implementer's effort, medium. `--models` picks them, in `plan`, `run` and `report`
alike: `report --models opus` leaves another model's runs on disk and out of the verdict.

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
| mirana-433 | fix, `tdd` | +98/-19, 5 files | `check-type-assertions.test.ts`, unit; added 2026-12-26, outside the pilot |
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

### Pilot, 2026-12-21: Opus only

5 cases, 2 arms, 3 repeats: 30 Opus runs, `report --models opus`. **Sol was dropped from this
pilot to save the Codex quota**; it can run later with the same harness (`run --models sol`). Its
6 finished runs (en-escena-1363, both arms) stay in the directory, outside the verdict.

| skill | arm | pass | per-repeat | mean cost | mean tokens | mean wall | mean tool calls | added a test |
| -- | -- | -- | -- | -- | -- | -- | -- | -- |
| `tdd` | none | 9/9 | 100%, 100%, 100% | $0.30 | 0.38M | 637s | 11 | 100% |
| `tdd` | skill | 9/9 | 100%, 100%, 100% | $0.31 (+4%) | 0.37M | 410s | 10 | 100% |
| `diagnosing-bugs` | none | 6/6 | 100%, 100%, 100% | $0.56 | 0.68M | 900s | 15 | 100% |
| `diagnosing-bugs` | skill | 6/6 | 100%, 100%, 100% | $0.64 (+13%) | 0.82M | 615s | 18 | 100% |

Every case passed 3 of 3 in both arms. No run timed out or touched the test harness, and every
agent's own tests passed. Verdict by the rule: **inconclusive** for both. The pass rate sits at the
ceiling, so no gap can clear a spread, and neither skill's cost rose past the 25% bar.

- **`tdd`: keep for now.** It changed nothing measurable, at +4% cost. The no-skill arm already
  wrote a regression test in every run, so the skill's main ask is something Opus does unprompted on
  these issues.
- **`diagnosing-bugs`: keep for now, a trim candidate.** It changed no pass, at +13% cost and +21%
  tokens: under the bar, but the largest cost of the two.
- **Wall time is not evidence.** The skill arms ran faster (410s against 637s, 615s against 900s),
  but runs shared the laptop 3 at a time, so their load differed. Each arm's spread (64 to 812s)
  dwarfs the gap.

**What the pilot says about the eval**: these 5 cases are too easy for Opus to tell the arms
apart. The `fix` issues name the file, the function and often the fix; even the two `symptom` cases
fell every time. A verdict needs cases where the no-skill arm fails some of the time: larger fixes,
symptom reports with no file named, bugs whose first plausible fix is wrong. Pick them with one
no-skill repeat per candidate before spending 3 repeats on both arms.

Spent: 30 Opus runs, $12.74 at list price, 15.7M tokens, 308 agent-minutes. Sol: 6 finished runs,
8.5M tokens, plus whatever the runs killed in flight had used. One run
(en-escena-990.none.opus.3) was first flagged as a leak and then cleared: it had read back a tool
output that Claude saved under `~/.claude/projects/<its own run>/`, inside its own tmpfs. The
detector now ignores that folder. The first 3 runs predate the final grader and were regraded from
their diffs.

### Harder candidates, 2026-12-26: one of five kept

Five mirana fixes picked for looking hard (races, lost answers, stale pages), written as a user would
report them, one no-skill Opus run each. A candidate is kept only when that run fails. Each grader was red on the
parent and green on the fix.

| candidate | bug | Opus, no skill |
| -- | -- | -- |
| mirana-503 | aftercare sent twice when attended is undone and marked again mid-send | pass, 426s, $1.03 |
| mirana-502 | a late reply shown as not delivered when Meta's answer is lost | pass, 510s, $1.86 |
| mirana-404 | Whisper's made-up credit lines stored as the patient's words | interrupted; its saved patch passed |
| mirana-624 | search results and notifications go stale | interrupted; its saved patch passed |
| mirana-433 | the type-assertion ratchet misses multi-line disable comments | **fail**, 259s, $0.90 |

- **Interrupted**: both runs were stopped at the 30-minute limit (each transcript was saved 30
  minutes after its first event), on a laptop so short of memory that the kernel was killing
  processes. The harness counts such a run as a fail. The question here was only whether the case is
  too easy, so each saved patch was graded alone: both passed the hidden tests, and one of
  mirana-624's own tests failed. Neither is a completed pass.
- **mirana-433 fails on one test of 21**, on a completed run: the request asks for the line the
  directive starts on, and the run returned the line its comment opens on.
- **What it says**: one run per case, so no pass rate and no cause. One failing case gives no verdict
  on `tdd`, and nothing in § Pilot changes. Four more merged fixes gave no failing patch, so before
  trying more of them, try another source: sessions in our own history (`retro`) where the request
  was vague or the agent stopped early.

### What relai's agent-eval-loop does that this does not

It runs each attempt in a container ([Harbor](https://www.harborframework.com/)), not in
bubblewrap. It has every eval checked before use, where wrong solutions must fail as well as the
fix pass, and it freezes the eval after an independent reviewer signs off. A pass there also needs
the existing tests to still pass. On top of the deterministic pass it scores "merge-ready" (build
and lint clean, plus a code-review judge), "codebase fit" and "trustworthy" (the final report
matches what the agent did) with LLM judges. This eval grades the hidden test alone: it runs
neither the full suite nor lint, and no judge. Both treat a gap within run-to-run noise as none.
