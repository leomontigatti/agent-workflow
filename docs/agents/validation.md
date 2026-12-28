# Validation: agent-workflow

What a session runs before it commits. CI (`.github/workflows/lint.yml`) runs the same commands
and is the merge gate.

## Before committing

```sh
python3 -I tests/lint_skills.py     # every skill, brief and doc; the context budget
tests/test_lint.sh                  # only when tests/lint_skills.py changed
shellcheck install.sh update.sh hooks/*.sh tests/*.sh skills/*/scripts/*.sh   # when a shell file changed
```

Then the test of each script the diff touches, and of each script that imports or calls it: a
changed signature breaks its callers' tests. The table names both; `tests/run.sh` runs every
script's test with the shellcheck and a syntax check, as CI's `scripts` job does, and a new
`tests/test_*.py` or `tests/test_*.sh` joins it by its name.

| Changed                                         | Run                                                      |
| ----------------------------------------------- | -------------------------------------------------------- |
| `skills/implement/scripts/review.py`            | `python3 -I tests/test_review.py` and `tests/test_hooks.sh` (the review-record hook calls it) |
| `lib/weekly.ts`, a `workflow.ts`, `tests/workflow_standins.mjs` | `tests/test_weekly_review_workflows.sh` and `tests/test_test_audit_workflow.sh` (Node) |
| `skills/upstream-review/scripts/`               | `python3 -I tests/test_upstreams.py`                     |
| `skills/t3-update-review/scripts/`              | `python3 -I tests/test_t3_changes.py`                    |
| `lib/parts.py`                                  | `python3 -I tests/test_parts.py` and its importers' tests |
| `lib/chart.py`                                  | `python3 -I tests/test_chart.py` and `tests/test_reviewer_recall.py` |
| `labels/`                                       | `python3 -I tests/test_labels.py`                        |
| `evals/reviewer-recall/`                        | `python3 -I tests/test_reviewer_recall.py`               |
| `evals/skill-ablation/`                         | `python3 -I tests/test_skill_ablation.py`                |
| `skills/retro/scripts/`                         | `python3 -I tests/test_retro_sessions.py`                |
| `skills/test-audit/`                             | `python3 -I tests/test_test_audit_window.py`, `tests/test_test_audit_workflow.sh` (Node) and `tests/test_install.sh` |
| `skills/domain-modeling/scripts/`               | `python3 -I tests/test_anchors.py`                       |
| `hooks/`, `lib/commands.py`, `lib/place.py`     | `tests/test_hooks.sh`                                    |
| `install.sh`, a skill, brief or hook added or removed | `tests/test_install.sh` (a throwaway `HOME`)       |
| `update.sh`                                     | `tests/test_update.sh` (a throwaway origin and `HOME`)   |

Use `python3`. A laptop without `shellcheck` cannot run the third
command; say so in the PR, since CI will be its first run.

When the lint reports the context budget, follow `AGENTS.md` § Every change: shorten first, and
run `--update-budget` only for growth that earns its load. It sets the budgets of the files the
branch changed (or the paths you name after it) and keeps every other one, so the diff under
`tests/context-budget/` holds only your files' budgets.
