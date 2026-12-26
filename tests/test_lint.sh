#!/usr/bin/env bash
#
# Proves tests/lint_skills.py fails on each rule it enforces: for every case, a copy of the repo
# gets one bad line, and the lint must exit 1 naming it.

# The cases below write Markdown backticks literally, on purpose.
# shellcheck disable=SC2016

set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fail=0

expect_failure() {
  local name="$1" file="$2" line="$3" want="$4" work
  work="$(mktemp -d)"
  cp -r "$repo/." "$work"
  rm -rf "$work/.git"
  printf '\n%s\n' "$line" >>"$work/$file"
  if out="$(python3 -I "$work/tests/lint_skills.py" 2>&1)"; then
    echo "FAIL $name: the lint passed"; fail=1
  elif ! grep -q -- "$want" <<<"$out"; then
    echo "FAIL $name: expected '$want' in:"; echo "$out"; fail=1
  else
    echo "ok   $name"
  fi
  rm -rf "$work"
}

sol_id="$(sed -n 's/^Sol: openai\///p' "$repo/agents/models.md")"
opus_full="$(sed -n 's/^Opus: //p' "$repo/agents/models.md")"

expect_failure "command in inline code" skills/tdd/SKILL.md 'Run `pnpm test` first.' "project command in inline code: pnpm"
expect_failure "command in a code block" skills/tdd/SKILL.md $'```sh\nuv run just test mod\n```' "project command in a code block"
expect_failure "command in prose" skills/tdd/SKILL.md 'Then pnpm builds it.' "project command in prose: pnpm"
expect_failure "file outside contract" skills/tdd/SKILL.md 'Read `docs/agents/coding-standards.md`.' "outside contract.md: docs/agents/coding-standards.md"
expect_failure "root doc outside contract" skills/tdd/SKILL.md 'Read `CONTEXT.md`.' "outside contract.md: CONTEXT.md"
expect_failure "contract file as a link" skills/tdd/SKILL.md 'Read [the glossary](GLOSSARY.md).' "contract file written as a link, name it in inline code: GLOSSARY.md"
expect_failure "broken link" skills/tdd/SKILL.md 'See [this](missing.md).' "broken link: missing.md"
expect_failure "broken anchor" skills/tdd/SKILL.md 'See [this](tests.md#no-such-heading).' "broken anchor"
expect_failure "upstream mention" skills/tdd/SKILL.md 'Taken from mattpocock/skills.' "mentions an upstream"
expect_failure "former upstream" agents/reviewer.md 'Adapted from show-me.' "mentions an upstream: show-me"
expect_failure "model id without its provider" skills/tdd/SKILL.md "Run it on $sol_id." "model id outside agents/models.md: $sol_id"
expect_failure "model id with its provider" evals/reviewer-recall/README.md "Use $opus_full here." "model id outside agents/models.md: $opus_full"
expect_failure "model id in a dot directory" .github/workflows/lint.yml "# $sol_id" "model id outside agents/models.md: $sol_id"

expect_wrapper() {
  local name="$1" file="$2" model="$3" want="$4" work
  work="$(mktemp -d)"
  cp -r "$repo/." "$work"
  rm -rf "$work/.git"
  sed -i "s/^model = .*/model = \"$model\"/" "$work/agents/codex/$file"
  if out="$(python3 -I "$work/tests/lint_skills.py" 2>&1)"; then
    echo "FAIL $name: the lint passed"; fail=1
  elif ! grep -q -- "$want" <<<"$out"; then
    echo "FAIL $name: expected '$want' in:"; echo "$out"; fail=1
  else
    echo "ok   $name"
  fi
  rm -rf "$work"
}

terra_id="$(sed -n 's/^Terra: openai\///p' "$repo/agents/models.md")"
expect_wrapper "wrapper on another listed model" reviewer.toml "$terra_id" "is not Sol's id"
expect_wrapper "suffixed wrapper on another listed model" reviewer-terra.toml "$sol_id" "is not Terra's id"
expect_wrapper "wrapper on an unlisted model" research.toml "gpt-0-none" "is not an id in the model-ids block"

# The name cases edit the frontmatter in place: appending a line cannot reach it.
expect_name() {
  local name="$1" script="$2" want="$3" work
  work="$(mktemp -d)"
  cp -r "$repo/." "$work"
  rm -rf "$work/.git"
  sed -i "$script" "$work/skills/tdd/SKILL.md"
  if [[ -z "$want" ]]; then
    # A pass case may grow the file: the budget is not what it tests.
    python3 -I "$work/tests/lint_skills.py" --update-budget >/dev/null
    if python3 -I "$work/tests/lint_skills.py" >/dev/null; then echo "ok   $name"
    else echo "FAIL $name: the lint failed"; fail=1; fi
  elif out="$(python3 -I "$work/tests/lint_skills.py" 2>&1)"; then
    echo "FAIL $name: the lint passed"; fail=1
  elif ! grep -q -- "$want" <<<"$out"; then
    echo "FAIL $name: expected '$want' in:"; echo "$out"; fail=1
  else
    echo "ok   $name"
  fi
  rm -rf "$work"
}

expect_name "skill name off its folder" 's/^name: tdd$/name: test-driven/' 'does not match its folder "tdd"'
expect_name "skill name only in the body" 's/^name: tdd$/title: tdd/; $a name: tdd' "no name: line in its frontmatter"
expect_name "quoted skill name with a comment" 's/^name: tdd$/name: "tdd" # the folder/' ""
expect_name "a hash inside a bare name" 's/^name: tdd$/name: tdd#other/' 'skill name "tdd#other"'
expect_name "unclosed frontmatter" '0,/^---$/!{0,/^---$/s/^---$/title: open/}' "no name: line in its frontmatter"

expect_name "a colon in a plain description" 's/^description: Test-driven development\./description: Test-driven development: red, green, refactor./' "frontmatter description: quote the value"
expect_name "a hash in a plain description" 's/^description: Test-driven development\./description: Test-driven development #1./' "frontmatter description: quote the value"
expect_name "a plain description opens with a dash" 's/^description: Test-driven/description: - Test-driven/' "frontmatter description: quote the value"
expect_name "a plain description ends in a colon" 's/^description: Test-driven development\./description: Test-driven development:/' "frontmatter description: quote the value"
expect_name "a colon on a plain continuation line" 's/^description: Test-driven development\./description: Test-driven development.\n  Steps: red, green./' "frontmatter description: quote the value"
expect_name "a comment line after a plain description" 's/^description: Test-driven development\./description: Test-driven development.\n  # a comment/' ""
expect_name "a no-break space beside a colon" $'s/^description: Test-driven development\\./description: Test-driven development:\u00a0red\u00a0#1./' ""
expect_name "a colon in a quoted description" 's/^description: Test-driven development\.\(.*\)$/description: "Test-driven development: red, green.\1"/' ""
expect_name "a colon in a folded description" 's/^description: Test-driven development\./description: >-\n  Test-driven development: red, green #1./' ""

expect_name "description grows past its budget" 's/^description: Test-driven/description: Strict test-driven/' "always context grew past its budget"
expect_failure "skill body grows past its budget" skills/tdd/SKILL.md 'One more line.' "on-load context grew past its budget"

# expect_tree <name> <want> <command>: run a command in a copy of the repo, then lint it.
expect_tree() {
  local name="$1" want="$2" cmd="$3" work
  work="$(mktemp -d)"
  cp -r "$repo/." "$work"
  rm -rf "$work/.git"
  if ! (cd "$work" && eval "$cmd") >/dev/null 2>&1; then
    echo "FAIL $name: the command failed"; fail=1
  elif [[ -z "$want" ]]; then
    if python3 -I "$work/tests/lint_skills.py" >/dev/null; then echo "ok   $name"
    else echo "FAIL $name: the lint failed"; fail=1; fi
  elif out="$(python3 -I "$work/tests/lint_skills.py" 2>&1)"; then
    echo "FAIL $name: the lint passed"; fail=1
  elif ! grep -q -- "$want" <<<"$out"; then
    echo "FAIL $name: expected '$want' in:"; echo "$out"; fail=1
  else
    echo "ok   $name"
  fi
  rm -rf "$work"
}

expect_tree "new skill with no budget" "always skills/new/SKILL.md: .* no budget" \
  'mkdir skills/new && printf -- "---\nname: new\ndescription: New.\n---\n" >skills/new/SKILL.md'
expect_tree "budget for a deleted skill" "budget for a file that is gone" 'rm -r skills/grilling'
expect_tree "a folded description grows past a blank line" "always context grew past its budget" \
  'sed -i "s/^description: .*/description: >\\n  First.\\n\\n  Second./" skills/grilling/SKILL.md &&
   python3 -I tests/lint_skills.py --update-budget >/dev/null &&
   sed -i "s/^  Second\\./  Second, and much longer now./" skills/grilling/SKILL.md'
expect_tree "a model id in tests/ passes" "" "echo '$sol_id' >>tests/test_review.py"
expect_tree "a model id in the decisions log passes" "" "echo '$sol_id' >>upstreams/decisions.md"
expect_tree "a contract file linked inside inline code passes" "" \
  'echo "Write \`[the glossary](GLOSSARY.md)\`." >>skills/tdd/SKILL.md && python3 -I tests/lint_skills.py --update-budget >/dev/null'
expect_tree "a shrink passes" "" "sed -i '\$d' skills/tdd/SKILL.md"
expect_tree "a full update-budget repairs a malformed budget file" "" \
  'echo "{" >tests/context-budget/skills/grilling/SKILL.md.json && python3 -I tests/lint_skills.py --update-budget'
expect_tree "update-budget accepts growth" "" \
  'echo more >>skills/tdd/SKILL.md && python3 -I tests/lint_skills.py --update-budget >/dev/null'


# --update-budget sets only the budgets of the files the branch changed: in AGEN-18 a full
# rewrite lowered two skills that had shrunk on main, whose budgets main had kept, inside an
# unrelated PR.
budget_of() { python3 -I -c 'import json,sys; print(json.load(open(f"{sys.argv[1]}/{sys.argv[2]}.json"))["on-load"])' "$@"; }
work="$(mktemp -d)"
cp -r "$repo/." "$work"
rm -rf "$work/.git"
(
  cd "$work" &&
    git init -q -b main && git -c user.email=t@t -c user.name=t add -A &&
    git -c user.email=t@t -c user.name=t commit -q -m base &&
    git update-ref refs/remotes/origin/main HEAD &&
    git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/main &&
    sed -i '$d' skills/grilling/SKILL.md &&
    tr -d ' \n' <tests/context-budget/skills/grilling/SKILL.md.json >budget.tmp &&
    mv budget.tmp tests/context-budget/skills/grilling/SKILL.md.json &&
    git -c user.email=t@t -c user.name=t commit -q -am "shrink grilling on main; a budget file in another layout" &&
    git update-ref refs/remotes/origin/main HEAD &&
    git checkout -q -b feat && echo more >>skills/tdd/SKILL.md &&
    python3 -I tests/lint_skills.py --update-budget >/dev/null
) || { echo "FAIL scoped update-budget: the setup failed"; fail=1; }
grilling_before="$(cd "$repo" && budget_of tests/context-budget skills/grilling/SKILL.md)"
if [[ "$(budget_of "$work/tests/context-budget" skills/grilling/SKILL.md)" != "$grilling_before" ]]; then
  echo "FAIL scoped update-budget: an unchanged file's budget moved"; fail=1
elif [[ "$(budget_of "$work/tests/context-budget" skills/tdd/SKILL.md)" != "$(wc -c <"$work/skills/tdd/SKILL.md" | tr -d ' ')" ]]; then
  echo "FAIL scoped update-budget: the changed file's budget did not move"; fail=1
elif [[ "$(cd "$work" && git status --porcelain -- tests/context-budget)" != " M tests/context-budget/skills/tdd/SKILL.md.json" ]]; then
  echo "FAIL scoped update-budget: budget files other than the changed file's were rewritten:"
  (cd "$work" && git status --porcelain -- tests/context-budget); fail=1
else
  echo "ok   scoped update-budget"
fi
(cd "$work" && python3 -I tests/lint_skills.py --update-budget skills/grilling/SKILL.md >/dev/null)
if [[ "$(budget_of "$work/tests/context-budget" skills/grilling/SKILL.md)" == "$(wc -c <"$work/skills/grilling/SKILL.md" | tr -d ' ')" ]]; then
  echo "ok   update-budget on a named path"
else
  echo "FAIL update-budget on a named path: its budget did not move"; fail=1
fi
if (cd "$work" && python3 -I tests/lint_skills.py --update-budget ./skills/nope/SKILL.md 2>/dev/null); then
  echo "FAIL update-budget on an unknown path: it passed"; fail=1
else
  echo "ok   update-budget refuses an unknown path"
fi
# The conflict rule in AGENTS.md runs --update-budget with a merge from main still in progress.
(
  cd "$work" && git checkout -q -- . &&
    git checkout -q -b behind main~1 && echo more >>skills/tdd/SKILL.md &&
    git -c user.email=t@t -c user.name=t commit -q -am "grow tdd" &&
    git -c user.email=t@t -c user.name=t merge -q --no-commit --no-ff origin/main >/dev/null &&
    python3 -I tests/lint_skills.py --update-budget >/dev/null
) || { echo "FAIL update-budget mid-merge: the setup failed"; fail=1; }
if [[ "$(budget_of "$work/tests/context-budget" skills/grilling/SKILL.md)" != "$grilling_before" ]]; then
  echo "FAIL update-budget mid-merge: a file only main changed had its budget moved"; fail=1
elif [[ "$(budget_of "$work/tests/context-budget" skills/tdd/SKILL.md)" != "$(wc -c <"$work/skills/tdd/SKILL.md" | tr -d ' ')" ]]; then
  echo "FAIL update-budget mid-merge: the branch's own file kept its old budget"; fail=1
else
  echo "ok   update-budget mid-merge keeps main's files"
fi
rm -rf "$work"

# Two PRs that each grow a different skill merge clean: before #156 every budget sat in one file,
# so neighbouring entries conflicted (tdd and test-audit sort next to each other).
work="$(mktemp -d)"
cp -r "$repo/." "$work"
rm -rf "$work/.git"
if (
  cd "$work" && export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t &&
    git init -q -b main && git add -A && git commit -q -m base &&
    git update-ref refs/remotes/origin/main HEAD &&
    git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/main &&
    git checkout -q -b grow-tdd && echo more >>skills/tdd/SKILL.md &&
    python3 -I tests/lint_skills.py --update-budget >/dev/null && git add -A && git commit -q -m tdd &&
    git checkout -q -b grow-test-audit main && echo more >>skills/test-audit/SKILL.md &&
    python3 -I tests/lint_skills.py --update-budget >/dev/null && git add -A && git commit -q -m test-audit &&
    git merge -q --no-edit grow-tdd >/dev/null 2>&1 &&
    python3 -I tests/lint_skills.py >/dev/null
); then
  echo "ok   two branches growing different skills merge clean"
else
  echo "FAIL two branches growing different skills: the merge conflicted or the merged tree fails the lint"; fail=1
fi
rm -rf "$work"

# The implement route (contract.md, the AGENTS.md row): a project whose AGENTS.md drops it
# loads `implement` for no code change.
expect_tree "this repo's AGENTS.md without its implement route" "AGENTS.md: no implement route" \
  "sed -i '/^- \*\*Implementing\*\*/,/^- /{/^- \*\*Implementing\*\*/d;/^  /d}' AGENTS.md"

# expect_project <name> <want> <AGENTS.md text>: --project on a dir holding that AGENTS.md;
# an empty <want> expects a pass, and no text means no AGENTS.md.
expect_project() {
  local name="$1" want="$2" text="$3" dir out
  dir="$(mktemp -d)"
  [[ -n "$text" ]] && printf '%s\n' "$text" >"$dir/AGENTS.md"
  if out="$(python3 -I "$repo/tests/lint_skills.py" --project "$dir" 2>&1)"; then
    if [[ -z "$want" ]]; then echo "ok   $name"; else echo "FAIL $name: the check passed"; fail=1; fi
  elif [[ -z "$want" ]]; then
    echo "FAIL $name: the check failed:"; echo "$out"; fail=1
  elif ! grep -q -- "$want" <<<"$out"; then
    echo "FAIL $name: expected '$want' in:"; echo "$out"; fail=1
  else
    echo "ok   $name"
  fi
  rm -r "$dir"
}

expect_project "a route wrapped inside its list item passes" "" \
  $'# P\n\n- **Implementing** (a feature, a fix, any code change): use the `implement`\n  skill before editing.\n- **Validation**: run the checks.'
expect_project "a route through the Skill tool passes" "" \
  $'- **Implementing** (a feature, a fix, any code change): call the Skill tool with\n  "implement" before editing.'
expect_project "only the skill's THREADS.md, beside a change, fails" "no implement route" \
  $'- A contract change needs care: read the `implement` skill\'s `THREADS.md`.'
expect_project "the skill named with no code change fails" "no implement route" \
  $'- **Reviews**: use the `implement` skill\'s review step.\n- Use the `implement` skill.'
expect_project "a route naming the shared skill passes" "" \
  $'- For any code change, invoke the shared `implement` skill before editing.'
expect_project "a route that forbids the skill fails" "no implement route" \
  $'- For any code change, do not use the `implement` skill.'
expect_project "a route that forbids the skill across two spaces fails" "no implement route" \
  $'- For any code change, do not  use the `implement` skill.'
expect_project "a comment opener inside a fence leaves the route standing" "" \
  $'```html\n<!--\n```\n\n- **Implementing** (any code change): use the `implement` skill.\n\n<!-- note -->'
expect_project "a route inside an HTML comment fails" "no implement route" \
  $'<!--\n- **Implementing** (any code change): use the `implement` skill.\n-->'
expect_project "a route only inside a code fence fails" "no implement route" \
  $'```\n- **Implementing** (any code change): use the `implement` skill.\n```'

# The merge grant (contract.md, the AGENTS.md row): a project that adopts it carries the line as is.
route=$'- **Implementing** (any code change): use the `implement` skill.\n'
grant='- **Merging** follows the shared merge grant, `~/.agents/workflow/skills/babysit-pr/MERGE-GRANT.md`; every other merge is the owner'"'s."
expect_project "the merge grant's line, wrapped, with an exception below it passes" "" \
  "$route${grant/ every other/$'\n  every other'}"$'\n  - A UI change waits for the owner.'
expect_project "the merge grant in other words fails" "merge grant" \
  "$route"$'- You may merge what `~/.agents/workflow/skills/babysit-pr/MERGE-GRANT.md` lists.'
expect_project "an exception inside the merge grant's line fails" "merge grant" \
  "$route$grant Docs too."

expect_project "a project with no AGENTS.md fails" "no AGENTS.md" ""

if python3 -I "$repo/tests/lint_skills.py" >/dev/null; then echo "ok   the repo itself passes"; else echo "FAIL the repo itself"; fail=1; fi
exit "$fail"
