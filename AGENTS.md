# agent-workflow: guide for coding agents

The one global copy of the agent workflow every project shares: its skills, agent briefs
and the contract between them and a project. A change here reaches every project at once, the
moment it is tagged, so each change goes through a PR and nothing is committed to `main` directly.

## What lives where

- `skills/<name>/`: the shared skills, one per folder. Each holds a procedure, never a project
  fact.
- [`contract.md`](contract.md): the project files a shared skill may read, and the question each
  answers. A skill reaches project detail only through it.
- `agents/`: the reviewer, research and implementer briefs, and [`models.md`](agents/models.md),
  the one table of which model each role runs on, with each model's id in its `model-ids` block.
- `lib/`: modules more than one skill's script or workflow imports, by its real path:
  [`parts.py`](lib/parts.py) cuts a review script's output into parts that each fit one Read,
  [`model_ids.py`](lib/model_ids.py) reads the `model-ids` block, [`chart.py`](lib/chart.py)
  draws an eval report's bars for `html_render`, [`weekly.ts`](lib/weekly.ts) runs a skill's
  `workflow.ts` once a week as a T3 Labs workflow.
- `labels/`: the labels every project's GitHub repo carries ([`labels.json`](labels/labels.json)),
  what they mean and how triage uses them ([README](labels/README.md)), and the
  [`sync.py`](labels/sync.py) that applies them plus a project's extras to a repo.
- `upstreams/`: the watched upstream repos, their watermarks, and every verdict on an idea from
  them ([`decisions.md`](upstreams/decisions.md)). Upstream URLs live there and in `NOTICE`
  only.
- `evals/`: measurements of the agents themselves, run by hand when a model changes;
  [`reviewer-recall`](evals/reviewer-recall/README.md) replays known bugs through each reviewer,
  [`ask-triage`](evals/ask-triage/README.md) the user's past rulings on found races and edge cases,
  [`skill-ablation`](evals/skill-ablation/README.md) whether a process skill helps an implementer
  fix real bugs.
- [`install.sh`](install.sh): run on the laptop, by the user. It links this repo at the stable path
  `~/.agents/workflow`, which is how a skill names a file here; each skill at
  `~/.agents/skills/<name>` (Codex) and `~/.claude/skills/<name>` (Claude Code); the harness
  wrappers under `agents/claude/` and `agents/codex/`; and the `hooks/` into both harnesses'
  settings. [`update.sh`](update.sh) checks out the newest release tag and runs it.
- `hooks/`: the user-level hooks both harnesses run, one rule each, with `tests/test_hooks.sh`.

## Every change

- **Branch and PR.** Work in the thread's own worktree, on a `feat/`, `fix/`, `docs/` or `chore/`
  branch, and open a PR against `main`. The PR body names the projects whose behaviour changes and
  what each must add or rename to keep meeting the contract.
- **Implementing** (any change to a skill, brief, hook or script): use the `implement` skill
  before editing. It runs the review this repo's `review-record` check holds the PR to.
- **Merging, standing permission from Leo**: you may merge a PR you opened without asking when
  it changes only `t3-dependencies.md`, files under `upstreams/` or files under `docs/` (records
  and this repo's own contract files, which no project's session runs), once every check
  passed, the review left no open finding or **ask**, and the branch merges clean (`gh pr merge
  <n> --squash --match-head-commit <head sha>`). This grant is the ask the `babysit-pr` skill
  and `THREADS.md` wait for. A PR that adds or changes a proposed verdict in
  `upstreams/decisions.md` is an **ask** however clean it is: Leo's merge accepts the verdicts.
  Every other PR's merge stays Leo's (skills, agents, hooks, actions,
  `contract.md`, `install.sh`, `update.sh`, tests), and so does every release tag: a merge ships
  to no session until a tag is on it.
- **Write for agents.** Every skill, brief and doc here is read by an agent: use the `writing-for-agents` skill
  before editing one.
- **Tag a release** to ship: the laptop takes the newest `vX.Y.Z` tag when `update.sh` runs, so a
  merge reaches no session until a tag is on it or after it. Tag
  the merge commit, or one tag over several merges: patch for a fix, minor for a new rule, major
  when a project must change something. Projects also pin the action to a tag
  ([its README](actions/review-record/README.md)).
- **Run the lint**: `python3 -I tests/lint_skills.py`, then the test of each script you changed
  ([`docs/agents/validation.md`](docs/agents/validation.md)). CI runs it with `tests/test_lint.sh` and
  `tests/test_install.sh`. Run `install.sh` only when the user asks; the install test uses a
  throwaway `HOME`.
- **Context is budgeted.** The lint fails when a skill description, a `SKILL.md` or a
  brief outgrows its size in `tests/context-budget/`, one file per budgeted path; descriptions
  load in every session of every project. When the growth earns its load, run `python3 -I
  tests/lint_skills.py --update-budget` and say in the PR what the added bytes buy. Two PRs that
  grow the same file conflict on its budget file: after merging `main` in, take its side of that
  file and run `--update-budget` again, never a hand merge.

## Changing a shared skill

- **A project fact goes to the project.** When a skill needs a command, a path, a domain area or
  a tool that differs between projects, point at the contract file that answers it
  (`docs/agents/validation.md` § Before committing), never name it. Name contract files in inline
  code, not as links: links resolve only inside this repo.
- **Detail some projects need is an extension point**: "if `docs/agents/<x>.md` exists, follow it
  too", added to `contract.md` as an optional row. A skill only one project uses lives in that
  project, under a name no shared skill has.
- **A new required contract file is a breaking change**: the PR lists the file every project must
  write, and lands with the lint's view of the contract (the table in `contract.md`) updated.
  The projects' own PRs come from the user-invoked [`fan-out`](skills/fan-out/SKILL.md) skill.
- **A check that gets stricter is fanned out before it is tagged.** Run the branch's
  copy of the check on a clone of each project's default branch, list each project's new
  failures in the PR, and tag only when the user has seen them: once `update.sh` takes the tag,
  a check a project runs from `~/.agents/workflow` turns red on its `main`.
- **A model changes in `agents/models.md`**, its `model-ids` block for an id; nothing else
  names one.
- **An idea taken from an upstream** gets its row in `upstreams/decisions.md`, and its license
  entry in `NOTICE` when text is carried over. The skill itself never names the upstream.
