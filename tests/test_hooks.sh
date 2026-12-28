#!/usr/bin/env bash
#
# Feeds each hook the JSON a harness sends and checks which commands it blocks (exit 2) and which
# it lets by: hooks/block-push-default-branch.sh from a throwaway repo whose origin's default
# branch is main, then the other hooks against the same repo.

set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
hook="$repo/hooks/block-push-default-branch.sh"
fail=0
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# The fixtures stand for real checkouts, so the temp folder the hooks spare is one beside them.
export HOME="$tmp/home" TMPDIR="$tmp/scratch"
mkdir -p "$HOME" "$TMPDIR"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init -q --bare -b main "$tmp/origin.git"
git clone -q "$tmp/origin.git" "$tmp/work" 2>/dev/null
git -C "$tmp/work" -c user.email=t@t -c user.name=t commit -q --allow-empty -m base
git -C "$tmp/work" push -q origin main
git -C "$tmp/work" remote set-head origin main
git -C "$tmp/work" switch -q -c feat/x

# check <blocked|allowed> <command> [cwd]
check() {
  local want="$1" command="$2" cwd="${3:-$tmp/work}" code=0
  printf '%s' "$command" >"$tmp/command"
  jq -n --rawfile c "$tmp/command" --arg d "$cwd" '{tool_input: {command: $c}, cwd: $d}' |
    "$hook" >/dev/null 2>&1 || code=$?
  local got="crashed"
  [ "$code" -eq 0 ] && got=allowed
  [ "$code" -eq 2 ] && got=blocked
  local shown="${command:0:80}"
  shown="${shown//$'\n'/\\n}"
  if [ "$got" = "$want" ]; then echo "ok   $want: $shown"; else echo "FAIL want $want, got $got (exit $code): $shown"; fail=1; fi
}

check blocked "git push origin main"
check blocked "git push -u origin HEAD:main"
check blocked "git push origin +HEAD:refs/heads/main"
check blocked "git push --force origin main"
check blocked "git fetch -q && git push origin main"
check blocked "git -C $tmp/work push origin main" /
check blocked "git push --all origin"
check blocked "git push --mirror origin"
check allowed "git push -u origin feat/x"
check allowed "git push origin HEAD:feat/x"
check allowed "git push origin v1.0.1"
check allowed "git push"
check allowed "git push --delete origin feat/x"
check blocked "git push --delete origin feat/x main"
check blocked "git push origin :main"
check allowed "git log --oneline main"
check allowed "echo 'git push origin main' > notes.md"
check blocked $'# Publish\ngit push origin HEAD:main'
check blocked "if true; then git push origin HEAD:main; fi"
check allowed $'cat <<\'EOF\' > notes.md\ngit push origin main\nEOF'
check blocked $'cat <<EOF > notes.md\nx\nEOF\ngit push origin main'
check blocked "$(head -c 200000 /dev/zero | tr '\0' 'x'); git push origin main"
git -C "$tmp/work" branch -q --track feat/up origin/main
git -C "$tmp/work" switch -q feat/up
git -C "$tmp/work" config push.default upstream
check blocked "git push"
git -C "$tmp/work" config --unset push.default
git -C "$tmp/work" switch -q feat/x

git -C "$tmp/work" switch -q main
check blocked "git push"
check blocked "git push origin"
check blocked "git push origin HEAD"
check allowed "git push origin v1.0.1"
check allowed "git push --tags origin"

git -C "$tmp/work" switch -q feat/x
check blocked $'cat <<<EOF\ngit push origin HEAD:main'
check allowed $'cat <<\'123\' > notes.md\ngit push origin main\n123'
check blocked $'git push \\\n  origin HEAD:main'
check blocked "git push --repo origin HEAD:main"
check blocked "env -i PATH=/usr/bin git push origin HEAD:main"
check blocked "command -- git push origin HEAD:main"
git -C "$tmp/work" config push.default matching
check blocked "git push"
git -C "$tmp/work" config --unset push.default
git -C "$tmp/work" config remote.origin.push HEAD:main
check blocked "git push"
git -C "$tmp/work" config --unset remote.origin.push
check allowed "git push"
git -C "$tmp/work" config remote.origin.push 'refs/heads/*:refs/heads/*'
check blocked "git push"
git -C "$tmp/work" config --unset remote.origin.push
git -C "$tmp/work" remote add publish "$tmp/origin.git"
git -C "$tmp/work" config remote.pushDefault publish
git -C "$tmp/work" config remote.publish.push HEAD:main
check blocked "git push"
git -C "$tmp/work" config --unset remote.pushDefault
check allowed "git push"
check blocked $'cat <<\\EOF > notes.md\nx\nEOF\ngit push origin HEAD:main'
check allowed $'cat <<\'END OF FILE\' > notes.md\ngit push origin main\nEND OF FILE'

hook="$repo/hooks/block-pkill-f.sh"
check blocked "pkill -f node"
check blocked "pkill -fx node"
check blocked "pkill --full node"
check blocked "pkill -9 -f node"
check blocked "pkill -u t3 -f node"
check blocked "pkill --signal TERM -f node"
check blocked "pkill -u t3 --full node"
check blocked "sleep 1; pkill -u t3 -f node"
check blocked $'echo hi\npkill -u t3 -f node'
# shellcheck disable=SC2016 # the hook must see the literal `$(...)`, unexpanded
check blocked 'pkill -u "$(id -u)" -f node'
check allowed "pkill node"
check allowed "pkill -u t3 node"
check allowed "pgrep -f node"
check allowed "echo never run pkill -f in a hook"
check allowed "pkill node; grep -f x y"
check allowed "pkill -u t3 node && grep -f x y"
check allowed "pkill node | grep -f x"
check allowed $'pkill node\ngrep -f x y'
check allowed "pkill -u t3 node # inspect with pgrep -f node"

hook="$repo/hooks/block-no-verify.sh"
check blocked "git commit --no-verify -m x"
check blocked "git commit -nm x"
check blocked "git commit -a -n"
check blocked "git -C sub commit -n"
check blocked "git push --no-verify origin feat/x"
check blocked "echo ok && git commit --no-verify -m x"
check allowed "git commit -m 'skip with -n or --no-verify? never'"
check allowed "git commit -m -n"
check allowed "git commit -am x"
check allowed "git push -n origin feat/x"
check allowed "echo git commit --no-verify"
check allowed "git commit --message --no-verify"
check allowed "git push -o --no-verify origin feat/x"
check blocked $'echo start # a comment\ngit commit --no-verify -m x'
check blocked $'git commit \\\n  --no-verify -m x'
check allowed $'cat <<\'EOF\' | jq .\n{"run": "git commit --no-verify"}\nEOF'
check blocked $'cat <<EOF >notes\ndata\nEOF\ngit push --no-verify'
check blocked $'cat <<< note\ngit commit --no-verify'
check blocked $'echo $((1 << 2))\ngit push --no-verify'
check blocked $'echo $(( ((1 << 2)) + (1 << 3) ))\ngit push --no-verify'
check blocked $'echo $((1 << shift))\ngit push --no-verify'
check allowed $'cat <<.END\ngit push --no-verify\n.END'
check blocked $'(( mask = 1 << 2 ))\ngit push --no-verify'
check blocked $'n=$(( $(grep -c x <<< "a\\"x") + 2 ))\ngit push --no-verify'
check blocked $'echo \'open\ngit push --no-verify'
check allowed $'cat <<\'EOF\' >body.md\ngit push --no-verify\nEOF\nprintf \'%s\\n\' $\'It\\\'s ready\''
check blocked $'cat <<\'EOF\' >body.md\ndata\nEOF\necho \'open\ngit push --no-verify'
check blocked $'echo "open\ngit push --no-verify'
check blocked $'echo "Status: $(jq .s s.json | tr -d \'"\')"\ngit push --no-verify'
check allowed "printf '%s\\n' \$';' git push --no-verify"
check allowed "echo ';' git push --no-verify"
check blocked $'x="$(cat <<\'EOF\'\nnote (\nEOF\n)"\ngit commit --no-verify -m \'a )\''
check allowed $'git commit -m "$(cat <<\'EOF\'\nfix: a (b, not git push --no-verify\nEOF\n)"'
check blocked $'echo "$(echo x # (\n)" && git commit -n'
# shellcheck disable=SC2016
check blocked 'git commit -m "$(echo "fix(api):" ${TITLE:-fix #123})" -n'
# shellcheck disable=SC2016
check blocked "git commit -m \${TITLE:-'fix: handle } in JSON'} -n"
# shellcheck disable=SC2016
check allowed "printf '%s' \${X:-'a; git push --no-verify'}"
# shellcheck disable=SC2016
check blocked 'prefix=${json%%{*}; git commit -n -m update'
# shellcheck disable=SC2016
check blocked "git commit -m \${TITLE:-\$'It\\'s ready'} -n"
# shellcheck disable=SC2016
check blocked 'git commit -m ${TITLE:-"$(printf "%s" "Handle { in JSON")"} -n'
check blocked $'echo $(( $(printf \'%s\' 1; : \'(\') + 2 ))\ngit push --no-verify'
check allowed $'cat <<END\\ MARK\nEND\ngit commit --no-verify\nEND MARK'
check blocked $'cat <<"END MARK"\nx\nEND MARK\ngit commit --no-verify'

hook="$repo/hooks/block-destructive-git.sh"
w="$tmp/work"
git -C "$w" switch -q -c feat/destructive feat/x
printf 'a\n' >"$w/kept.txt" && printf 'a\n' >"$w/clean.txt"
git -C "$w" add kept.txt clean.txt
git -C "$w" -c user.email=t@t -c user.name=t commit -q -m kept
git -C "$w" switch -q -c feat/target
printf 'o\n' >"$w/only.txt" && printf 'c\n' >"$w/collision"
git -C "$w" add only.txt collision
git -C "$w" -c user.email=t@t -c user.name=t commit -q -m only
git -C "$w" switch -q feat/destructive
check allowed "git reset --hard origin/main"
check allowed "git checkout -- kept.txt"
check allowed "git checkout ."
check allowed "git restore kept.txt"
check allowed "git switch -f main"
check allowed "git checkout -b feat/y"
check blocked "git stash drop"
check blocked "git stash clear"
check blocked "git --no-pager stash clear"
check blocked "git worktree remove --force ../other"
check allowed "git worktree remove ../other"
check allowed "git stash list"
mkdir -p "$w/scratch" && printf 'u\n' >"$w/scratch/u.txt"
check allowed "git clean -f"
check blocked "git clean -fd"
check blocked "git clean -fqd"
check allowed "git clean -nd"
check allowed "git clean -d"
rm -r "$w/scratch"
printf 'o\n' >"$w/only.txt"
check blocked "git reset --hard feat/target"
check blocked "git checkout -f feat/target"
check blocked "git restore --source feat/target only.txt"
check allowed "git reset --hard"
rm "$w/only.txt"
mkdir -p "$w/collision" && printf 'n\n' >"$w/collision/nested"
check blocked "git reset --hard feat/target"
rm -r "$w/collision"
printf 'secret\n' >"$w/.env" && printf '.env\n' >"$w/.git/info/exclude"
check allowed "git clean -fd"
check blocked "git clean -fdx"
check blocked "git clean -fX"
rm "$w/.env"
printf 'b\n' >"$w/kept.txt"
check blocked "git reset --hard"
check blocked "git -C $w reset --hard HEAD" /
check blocked "cd $w && git reset --hard" /
check blocked "cd $w/missing; git reset --hard"
check blocked "git --git-dir=$w/.git --work-tree=$w reset --hard" /
check allowed "git checkout -bfeat/new"
printf 'clean.txt\n' >"$tmp/clean-paths"
check allowed "git restore --pathspec-from-file=$tmp/clean-paths"
check blocked "git checkout -- kept.txt"
check blocked "git checkout kept.txt"
check blocked "git checkout ."
check blocked "git checkout -f main"
check blocked "git restore kept.txt"
check blocked "git restore ':(glob)*.txt'"
printf 'kept.txt\n' >"$tmp/paths"
check blocked "git restore --pathspec-from-file $tmp/paths"
check blocked "git restore --worktree --staged kept.txt"
check allowed "git restore --staged kept.txt"
check allowed "git checkout --theirs -- kept.txt"
check blocked "git switch --discard-changes main"
check allowed "git switch -c feat/z"
check allowed "git reset --soft HEAD~1"
check allowed "git clean -f"
check allowed "git status && echo 'git reset --hard' >notes.md"
check allowed $'cat <<\'EOF\' >notes.md\ngit reset --hard\nEOF'
git -C "$w" add kept.txt
check allowed "git restore kept.txt"
check blocked "git restore --source HEAD kept.txt"
check blocked "git restore -sHEAD kept.txt"
check blocked "git checkout HEAD -- kept.txt"
git -C "$w" reset -q --hard
rm "$w/kept.txt"
check blocked "git restore kept.txt"
git -C "$w" checkout -q -- kept.txt
odd=$'odd\xff.txt'
printf 'x\n' >"$w/$odd" && git -C "$w" add -- "$odd"
git -C "$w" config core.quotePath false
check blocked "git reset --hard"
git -C "$w" config --unset core.quotePath
git -C "$w" reset -q --hard
git -C "$w" switch -q feat/x
git -C "$w" branch -q -D feat/destructive feat/target

# Throwaway checkouts, for both hooks. $real is a checkout with changes and an unsafe place to run
# in; $TMPDIR and ~/.cache/agent-scratch are the scratch folders.
real="$tmp/real" agent="$HOME/.cache/agent-scratch"
mkdir -p "$agent" "$tmp/side"
git init -q -b main "$real"
printf 'a\n' >"$real/f" && mkdir "$real/sub" && printf 'a\n' >"$real/sub/f"
git -C "$real" add . && git -C "$real" -c user.email=t@t -c user.name=t commit -q -m base
git -C "$real" worktree add -q --detach "$TMPDIR/wt"
git -C "$real" worktree add -q --detach "$tmp/dirty"
git -C "$real" worktree add -q --detach "$tmp/untracked"
git -C "$real" worktree add -q --detach "$tmp/clean"
git -C "$real" worktree add -q --detach "$tmp/side/twin"
git clone -q "$real" "$TMPDIR/clone" && git clone -q "$real" "$agent/clone"
for d in "$real" "$TMPDIR/wt" "$tmp/dirty" "$TMPDIR/clone" "$agent/clone"; do printf 'b\n' >"$d/f"; done
printf 'b\n' >"$real/sub/f"
printf 'n\n' >"$tmp/untracked/new"
ln -s "$real" "$TMPDIR/link" && ln -s "$TMPDIR/clone" "$tmp/to-clone"
printf '%s' "$TMPDIR/clone" >"$tmp/where"

# says <text> <command> [cwd]: the command is blocked and the message holds the text.
says() {
  local code=0 out
  out="$(jq -n --arg c "$2" --arg d "${3:-$real}" '{tool_input: {command: $c}, cwd: $d}' | "$hook" 2>&1 >/dev/null)" || code=$?
  if [ "$code" -eq 2 ] && [[ "$out" == *"$1"* ]]; then echo "ok   says $1: ${2:0:60}"; else echo "FAIL (exit $code) no '$1' in: $out"; fail=1; fi
}

hook="$repo/hooks/block-destructive-git.sh"
# The refused calls of issue #273.
check allowed "git worktree remove --force $TMPDIR/wt; grep -rn x src | grep -v y" "$real"
check allowed "cd $real; git worktree remove --force $TMPDIR/wt && git worktree prune; git add -A; git commit -q -m x 2>&1 | tail -3" "$real"
check allowed "git -C $TMPDIR/wt checkout -- f sub/f && git -C $TMPDIR/wt status --short && git worktree remove $TMPDIR/wt" "$real"
check allowed "kill 1 2>/dev/null
(cd $TMPDIR/clone; git checkout -q .; sed -i s/a/b/ f; CI=1 pnpm update >/dev/null 2>&1; grep x f)" "$real"
says "literal path" "W=\$PWD; cd \$(cat $tmp/where); git checkout -q HEAD -- ." "$real"

check allowed "git checkout ." "$TMPDIR/clone"
check allowed "cd $agent/clone && git reset --hard" "$real"
# shellcheck disable=SC2088
check allowed "cd ~/.cache/agent-scratch/clone && git checkout ." "$real"
check allowed "git status && cd $TMPDIR/clone && git checkout ." "$real"
check allowed "cd $tmp/to-clone && git checkout ." "$real"
check allowed "cd $TMPDIR/clone || exit 1; git checkout ." "$real"
check allowed "cd $TMPDIR/clone && rm -rf sub && git checkout ." "$real"
check blocked "git checkout ." "$real"
check blocked "git checkout ." "$tmp/dirty"
# A path in a scratch folder that leads to the real checkout.
check blocked "cd $TMPDIR/link && git checkout ." /
check blocked "git -C $TMPDIR/link checkout ." /
check blocked "git --git-dir=$real/.git --work-tree=$real checkout ." "$TMPDIR/clone"
# The command may not run in the scratch checkout the line names.
check blocked "(cd $TMPDIR/clone && pnpm test); git checkout ." "$real"
check blocked "x=\$(cd $TMPDIR/clone && pwd); git checkout ." "$real"
check blocked "cd $TMPDIR/clone | cat; git checkout ." "$real"
check blocked "cd $TMPDIR/clone && pnpm dev & git checkout ." "$real"
check blocked "pushd $TMPDIR/clone; make; popd; git checkout ." "$real"
check blocked "cd $TMPDIR/clone; cd -; git checkout ." "$real"
check blocked "cd $TMPDIR/clone; cd \$REAL; git checkout ." "$real"
check blocked "cd $TMPDIR/clone; eval \"\$BACK\"; git checkout ." "$real"
check blocked "false && cd $TMPDIR/clone; git checkout ." "$real"
check blocked $'false &&\ncd '"$TMPDIR/clone"$'\ngit checkout .' "$real"
check blocked "true || cd $TMPDIR/clone; git checkout ." "$real"
check blocked "if false; then cd $TMPDIR/clone; fi; git checkout ." "$real"
check blocked "f() { cd $TMPDIR/clone; }; git checkout ." "$real"
check blocked "for i in 1 2; do git checkout .; cd $real; done" "$TMPDIR/clone"
check blocked "rm -rf $TMPDIR/clone; git clone -q x $TMPDIR/clone; cd $TMPDIR/clone; git checkout ." "$real"
check blocked "ln -sfn $real $TMPDIR/clone; git -C $TMPDIR/clone checkout ." "$real"
check blocked "cd '~/.cache/agent-scratch/clone'; git checkout ." "$real"
check blocked "cd $TMPDIR/clone extra; git checkout ." "$real"
check blocked "GIT_DIR=$real/.git GIT_WORK_TREE=$real git checkout ." "$TMPDIR/clone"
check blocked "echo \`true; cd $TMPDIR/clone; pwd\`; git checkout ." "$real"
check blocked "T=\$(mktemp -d); cd \$T; git checkout ." "$real"
# CDPATH sends a bare name to another folder than the one beside the session.
git clone -q "$real" "$TMPDIR/real" && printf 'b\n' >"$TMPDIR/real/f"
check blocked "CDPATH=$tmp; cd real && git checkout ." "$TMPDIR"
check allowed "cd real && git checkout ." "$TMPDIR"
git clone -q "$real" "$TMPDIR/.dot" && printf 'b\n' >"$TMPDIR/.dot/f"
check blocked "CDPATH=$tmp; cd .dot && git checkout ." "$TMPDIR"
check allowed "CDPATH=$tmp; cd ./.dot && git checkout ." "$TMPDIR"

# From a clean checkout, a command after a `cd` the hook cannot follow may run in a dirty one.
lost="cd \"\$(cat $tmp/where)\" &&"
for run in "checkout ." "checkout -- f" "checkout HEAD f" "checkout sub/f" "checkout f" "checkout gone.ts" \
  "checkout -f main" "checkout --pathspec-from-file=list" "reset --hard" "reset --hard origin/main" \
  "clean -fd" "restore f" "restore --staged --worktree f" "restore --source HEAD f" "switch -f main" \
  "switch --discard-changes main" "-C sub checkout ."; do
  says "literal path" "$lost git $run" "$tmp/clean"
done
for run in "status" "commit -qm x" "add ." "push" "pull --ff-only" "checkout main" "checkout -" "checkout feat/new" \
  "checkout v1.2.3" "checkout -b new main" "checkout --detach main" "checkout main --" "checkout --theirs f" \
  "checkout main 2>&1 | tail -1" "checkout main >/dev/null" \
  "switch main" "restore --staged f" "reset --soft HEAD~1" "reset f" "clean -nd" "stash list" \
  "-C $tmp/clean checkout ."; do
  check allowed "$lost git $run" "$tmp/clean"
done
check blocked "cd -; git checkout ." "$tmp/clean"
check blocked "$lost git -C $real checkout ." "$tmp/clean"
check allowed "cd $tmp/clean && git checkout ." /

# shellcheck disable=SC2016
# The same after a `-C`, a `--git-dir` or a `--work-tree` whose directory the hook cannot tell.
for at in '-C "$DIR"' '-C $DIR/sub' '-C "$(cat ../where)"' '-C $(cat ../where)' '-C $(cat ../where)/sub' \
  '-C $(dirname $(cat ../where) | head -1)' '-C $(cat ../a)/$(cat ../b)' '-C `cat ../where`' '-C ../missing' \
  "-C $tmp/clean -C \"\$DIR\"" '-C "$DIR" -C sub' '--git-dir="$DIR/.git"' '--git-dir "$DIR/.git"' \
  '--git-dir=$(cat ../where)/.git' '--work-tree="$DIR"' "--git-dir=$real/.git --work-tree=\$DIR" \
  "--git-dir=\$DIR/.git --work-tree=$tmp/clean" '-c a.b=c -C "$DIR"' \
  '-C $(cat ../a) -C $(cat ../b)' '-C $(cat ../a)/sub --work-tree=$(cat ../b)' \
  '-C $(cat ../a)repo -C $(cat ../b)' '-C $(cat ../a)"repo"' $'-C $(cat ../a)\\\n' '-c a.b=$(cat ../a) -C "$DIR"'; do
  says "literal path" "DIR=$real; git $at checkout ." "$tmp/clean"
done
for run in "checkout -- f" "checkout -f main" "reset --hard" "clean -fd" "restore f" "switch -f main"; do
  says "literal path" "git -C \"\$DIR\" $run" "$tmp/clean"
done
for run in "status" "commit -qm x" "checkout main" "checkout -b new" "switch main" "restore --staged f" "clean -nd" \
  "reset --soft HEAD~1" "stash list"; do
  check allowed "git -C \"\$DIR\" $run" "$tmp/clean"
  check allowed "git -C \$(cat ../where) $run" "$tmp/clean"
  check allowed "git --git-dir=\"\$DIR/.git\" $run" "$tmp/clean"
done
check allowed "git -C \"\$DIR\" -C $tmp/clean checkout ." "$tmp/clean"
check allowed "git -C $tmp/clean checkout ." /
check blocked "ln -sfn $real $tmp/clean; git -C $tmp/clean checkout ." /
check allowed "git --git-dir=.git --work-tree=. checkout ." "$tmp/clean"
git clone -q "$real" "$HOME/dirty" && printf 'b\n' >"$HOME/dirty/f"
check blocked "git -c a.b=\$(cat ../a) checkout ." "$real"
check allowed "git -c a.b=\$(cat ../a) status" "$real"
# shellcheck disable=SC2088
check blocked "git --git-dir ~/dirty/.git --work-tree ~/dirty checkout ." "$tmp/clean"
# A folder with the variable's own name does not say where the variable leads.
mkdir "$tmp/clean/\$DIR"
# shellcheck disable=SC2016
for at in '-C "$DIR"' '--git-dir="$DIR"' '--work-tree="$DIR"'; do
  says "literal path" "DIR=$real; git $at checkout ." "$tmp/clean"
done
rmdir "$tmp/clean/\$DIR"
# A checkout the line itself puts in a `mktemp -d` directory is scratch, unless the variable may be
# empty there, or git also works on a repo or files elsewhere.
check allowed "T=\$(mktemp -d); git clone -q x \$T/p; git -C \$T/p checkout ." "$real"
check allowed "T=\"\$(mktemp -d)\" && git clone -q x \"\$T\" && git -C \"\$T\" reset --hard" "$real"
check allowed "T=\$(mktemp -d); git --git-dir=\$T/p/.git --work-tree=\$T/p checkout ." "$real"
check allowed "set -e; T=\$(mktemp -d); git clone -q x \$T; git -C \"\$T\" checkout ." "$real"
# A failed mktemp leaves the variable empty, and git takes an empty -C for the current directory.
check blocked "T=\$(mktemp -d); git -C \"\$T\" checkout ." "$real"
check blocked "T=\$(mktemp -d); cd \"\$T\" && git checkout ." "$real"
check blocked "set -e; T=\$(mktemp -d) && make; git -C \"\$T\" checkout ." "$real"
check blocked "set -e; T=\$(mktemp -d) || true; git -C \"\$T\" checkout ." "$real"
check blocked "set -e & T=\$(mktemp -d); git -C \"\$T\" checkout ." "$real"
check blocked "set -e; (T=\$(mktemp -d); git -C \"\$T\" checkout .) || true" "$real"
check blocked "false && T=\$(mktemp -d); git -C \"\$T\" checkout ." "$real"
check blocked "(T=\$(mktemp -d)); git -C \"\$T\" checkout ." "$real"
check blocked "T=\$(mktemp -d) & git -C \"\$T\" checkout ." "$real"
check blocked "T=\$(mktemp -d) | cat; git -C \"\$T\" checkout ." "$real"
check blocked $'if false\nthen\nT=$(mktemp -d)\nfi\ngit -C "$T" checkout .' "$real"
check blocked "T=\$(mktemp -d); ln -s $real \$T/p; git -C \$T/p checkout ." "$real"
check blocked "T=\$(mktemp -d); git -C \$T/../x checkout ." "$real"
check blocked "T=\$(mktemp -d); GIT_WORK_TREE=$real git -C \$T/p checkout ." "$real"
check blocked "T=\$(mktemp -d); git -C \$T/p --work-tree=$real checkout ." "$tmp/clean"
check blocked "T=\$(mktemp -d); git --git-dir=$real/.git --work-tree=\$T checkout HEAD -- ." "$tmp/clean"
check blocked "T=\$(mktemp -d); git --git-dir=\$T/p/.git checkout ." "$real"

# The stash stack belongs to the repo, whose worktree may be scratch when the repo is not.
check allowed "git stash drop" "$TMPDIR/clone"
check blocked "git stash drop" "$TMPDIR/wt"
check blocked "git -C $TMPDIR/wt stash clear" "$real"

check allowed "git worktree remove --force $tmp/clean" "$real"
check allowed "git worktree remove --force ../clean 2>/dev/null" "$real"
check allowed "git status --short 2>/dev/null; git worktree remove --force -- $tmp/clean" "$real"
check blocked "git worktree remove --force $tmp/dirty" "$real"
check blocked "cp f $tmp/clean/f; git worktree remove --force $tmp/clean" "$real"
check blocked "git status >$tmp/clean/f; git worktree remove --force $tmp/clean" "$real"
check blocked "git log --output=$tmp/clean/f; git worktree remove --force $tmp/clean" "$real"
check blocked "git worktree add $tmp/clean/nested; git worktree remove --force $tmp/clean" "$real"
check allowed "git worktree list; git worktree remove --force $tmp/clean" "$real"
check blocked "x=\"\$(cp f $tmp/clean/f)\"; git worktree remove --force $tmp/clean" "$real"
check blocked "for i in 1 2; do git worktree remove --force $tmp/clean; make; done" "$real"
check blocked "git worktree remove -f $tmp/untracked" "$real"
git -C "$tmp/untracked" config status.showUntrackedFiles no
check blocked "git worktree remove --force $tmp/untracked" "$real"
git -C "$tmp/untracked" config --unset status.showUntrackedFiles
check blocked "git worktree remove --force $tmp/missing" "$real"
check blocked "git worktree remove --force \$W" "$real"
check blocked "mv notes $tmp/clean; git worktree remove --force $tmp/clean" "$real"
# git takes a name for the end of a worktree's path before it takes it for a path.
git clone -q "$real" "$TMPDIR/twin"
printf 'b\n' >"$tmp/side/twin/f"
check blocked "git worktree remove --force twin" "$TMPDIR/wt"
mkdir -p "$real/twin"
check blocked "git worktree remove --force twin" "$real"
rmdir "$real/twin"
# Once the worktree a name finds is gone, git takes the name for a path: here a link to a dirty one.
git -C "$real" worktree add -q --detach "$tmp/side/gone"
git -C "$real" worktree add -q --detach "$TMPDIR/gone2"
ln -s "$tmp/dirty" "$real/gone" && ln -s "$tmp/dirty" "$real/gone2"
check blocked "git worktree remove ../side/gone; git worktree remove --force gone" "$real"
check blocked "git worktree remove $TMPDIR/gone2; git worktree remove --force gone2" "$real"
check blocked "git -C $real worktree prune; git worktree remove --force gone2" "$real"
check blocked "for i in 1 2; do git worktree remove --force gone2; done" "$real"
check allowed "git worktree list; git worktree remove --force gone2" "$real"
# An alias, a script or a substitution may have removed the worktree the name found.
says "absolute path" "git wt-rm $TMPDIR/gone2; git worktree remove --force gone2" "$real"
says "absolute path" "make clean && git worktree remove --force gone2" "$real"
check blocked "git worktree prune; git worktree remove --force gone2" "$real"
check blocked "git worktree remove --force gone2 2>\"\$(git wt-rm $TMPDIR/gone2)\"" "$real"
check allowed "make clean && git worktree remove --force $TMPDIR/gone2" "$real"
check allowed "git worktree remove $tmp/side/gone; git worktree remove --force $TMPDIR/gone2" "$real"
check blocked "git worktree remove $tmp/side/gone; git worktree remove --force $tmp/clean" "$real"
rm "$real/gone" "$real/gone2"

hook="$repo/hooks/block-no-verify.sh"
check allowed "cd $TMPDIR/wt && git -c user.name=tmp commit -qam 'tmp: bisect' --no-verify && git status --short | head -3; cd $real && git worktree remove $TMPDIR/wt" "$real"
check allowed "set -e; S=$real; cd \$S
T=\$(mktemp -d ~/.cache/totest.XXXX); git clone -q \$S \$T/remote; cd \$T/remote; git commit -qm ok
git clone -q \$S \$T/p; cd \$T/p; cp $real/f f; git -c user.name=t commit -qam x --no-verify
set +e; rm -rf \$T" "$real"
check allowed "git -C $agent/clone commit -nm x" "$real"
check allowed "T=\$(mktemp -d); git clone -q x \$T/p; git -C \$T/p commit -nm x" "$real"
says "literal path" "git -C \"\$DIR\" commit -nm x" "$real"
check allowed "T=\"\$(mktemp -d)\" && git clone -q x \"\$T/p\" && cd \"\$T/p\" && git commit -nm x" "$real"
check blocked "git commit -nm x" "$real"
check blocked "git -C $TMPDIR/link commit -nm x" "$real"
check blocked "cd $TMPDIR/clone; cd $real; git commit -nm x" "$TMPDIR/clone"
check blocked "(cd $TMPDIR/clone); git push --no-verify" "$real"
# A clone that failed leaves the shell where it was.
check blocked "T=\$(mktemp -d); git clone -q x \$T/p; cd \$T/p; git commit -nm x" "$real"
check blocked "set -e; T=\$(mktemp -d); T=$real; cd \$T; git commit -nm x" "$real"
check blocked "set -e; T=\$(mktemp -d); read -r T <$tmp/where; cd \$T; git commit -nm x" "$real"
check blocked "set -e; T=\$(mktemp -d); cd \$T/../x; git commit -nm x" "$real"
check blocked "set -e; T=\$(mktemp -d $real/XXXX); cd \$T; git commit -nm x" "$real"
check blocked "set -e; T=\$(mktemp -d); ln -s $real \$T/p; cd \$T/p; git commit -nm x" "$real"
says "literal path" "cd \$(cat $tmp/where); git commit -nm x" "$real"
says "literal path" "cd \$(cat $tmp/where); git -C sub commit -nm x" "$real"

# T3's PR tools: the same check, on the MCP tool's own arguments.
# tcheck <blocked|allowed> <tool name> <tool_input JSON> [cwd]
tcheck() {
  local want="$1" name="$2" input="$3" cwd="${4:-$tmp/work}" code=0
  jq -n --arg n "$name" --argjson i "$input" --arg d "$cwd" '{tool_name: $n, tool_input: $i, cwd: $d}' |
    "$hook" >/dev/null 2>&1 || code=$?
  local got="crashed"
  [ "$code" -eq 0 ] && got=allowed
  [ "$code" -eq 2 ] && got=blocked
  if [ "$got" = "$want" ]; then echo "ok   $want: $name $input"; else echo "FAIL want $want, got $got (exit $code): $name $input"; fail=1; fi
}
# The review-record check, from a repo that follows the workflow and one that does not.
mkdir -p "$tmp/work/docs/agents"
printf '# Review\n' >"$tmp/work/docs/agents/review.md"
git -C "$tmp/work" add docs && git -C "$tmp/work" -c user.email=t@t -c user.name=t commit -q -m review
printf 'no record\n' >"$tmp/work/body.md"
hook="$repo/hooks/check-review-record.sh"
check blocked "gh pr create --title 'docs: x' --body-file body.md"
check blocked "gh pr create -t 'docs: x' -F body.md"
check blocked "gh pr create --title 'docs: x' --body 'no record'"
check blocked "gh pr create --fill"
check blocked "gh pr create --title '--draft' --body 'no record'"
check allowed $'cat <<\'EOF\'\ngh pr create --fill\nEOF'
check allowed "gh pr create --draft --title 'docs: x' --body-file body.md"
check allowed "gh pr create --draft=true --title 'docs: x'"
check allowed "gh pr create --draft<<<note --title 'docs: x'"
check allowed "gh pr create <<< \$((1+2)) --draft --title 'docs: x'"
check blocked "gh pr create --draft=false <<<--draft --title 'docs: x' --body-file body.md"
check blocked "gh pr create --draft=false --title 'docs: x' --body-file body.md"

# A stub gh that resolves any PR to 7 and fails the rest, so a check that runs ends blocked.
mkdir -p "$tmp/gh"
printf '#!/usr/bin/env bash\necho "$*" >>"%s/gh.log"\ncase "$*" in *".number"*) echo 7 ;; *) exit 1 ;; esac\n' "$tmp" >"$tmp/gh/gh"
chmod +x "$tmp/gh/gh"
PATH="$tmp/gh:$PATH" check blocked "gh pr ready --undo=f"
PATH="$tmp/gh:$PATH" check allowed "gh pr ready --undo"
: >"$tmp/gh.log"
GH_REPO='' PATH="$tmp/gh:$PATH" check blocked "gh pr ready release/README"
if grep -q "pr view release/README " "$tmp/gh.log"; then echo "ok   a ready looks up the branch it names"; else echo "FAIL a ready dropped its branch:"; cat "$tmp/gh.log"; fail=1; fi
: >"$tmp/gh.log"
PATH="$tmp/gh:$PATH" check allowed "gh pr ready 42 --repo other/project"
if [ -s "$tmp/gh.log" ]; then echo "FAIL a ready in another repo looked a PR up"; fail=1; else echo "ok   a ready in another repo is left to CI"; fi
origin_url="$(git -C "$tmp/work" remote get-url origin)"
git -C "$tmp/work" remote set-url origin https://github.com/owner/project.git
# The stub writes its own $GH_REPO when it runs.
# shellcheck disable=SC2016
printf '#!/usr/bin/env bash\necho "$GH_REPO $*" >>"%s/gh.log"\ncase "$*" in *".number"*) echo 7 ;; *) exit 1 ;; esac\n' "$tmp" >"$tmp/gh/gh"
: >"$tmp/gh.log"
GH_REPO=other/project PATH="$tmp/gh:$PATH" check blocked "gh pr ready 42 --repo Owner/Project"
if grep -v "^Owner/Project " "$tmp/gh.log" | grep -q .; then echo "FAIL a lookup left the --repo PR:"; cat "$tmp/gh.log"; fail=1; else echo "ok   both lookups target the --repo PR"; fi
# gh takes a PR URL's repo over --repo.
GH_REPO='' PATH="$tmp/gh:$PATH" check blocked "gh pr ready -Rother/project https://github.com/owner/project/pull/42"
GH_REPO='' PATH="$tmp/gh:$PATH" check blocked "gh pr ready --repo other/project https://github.com/owner/project/pull/42"
: >"$tmp/gh.log"
GH_REPO='' PATH="$tmp/gh:$PATH" check blocked "gh pr ready https://ghe.example.com:443/owner/project/pull/42"
if [ "$(grep -c "^ghe.example.com/owner/project " "$tmp/gh.log")" -eq 2 ] && [ "$(wc -l <"$tmp/gh.log")" -eq 2 ]; then echo "ok   both of a PR URL's lookups stay on its host"; else echo "FAIL a PR URL's lookups:"; cat "$tmp/gh.log"; fail=1; fi
: >"$tmp/gh.log"
GH_REPO='' PATH="$tmp/gh:$PATH" check allowed "gh pr ready https://github.com/other/project/pull/42"
if [ -s "$tmp/gh.log" ]; then echo "FAIL a ready of another repo's PR URL looked it up"; fail=1; else echo "ok   a ready of another repo's PR URL is left to CI"; fi
: >"$tmp/gh.log"
GH_REPO=other/project PATH="$tmp/gh:$PATH" check blocked "gh pr ready 42 -dRowner/project"
if grep -v '^ ' "$tmp/gh.log" | grep -q .; then echo "FAIL an unreadable repo was not looked up in the checkout's:"; cat "$tmp/gh.log"; fail=1; else echo "ok   an unreadable repo is looked up in the checkout's"; fi
# A PR opened in another repo is checked by that repo's CI, not against this checkout.
check allowed "gh pr create --repo other/project --title 'docs: x' --body-file body.md"
check allowed "gh pr create -R github.com/other/project --title 'docs: x' --body 'no record'"
check blocked "gh pr create --repo Owner/Project --title 'docs: x' --body-file body.md"
check allowed "gh pr create -Rother/project --title 'docs: x' --body-file body.md"
check allowed "gh pr create -R=other/project --title 'docs: x' --body-file body.md"
check blocked "gh pr create -Rowner/project --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo github.com/owner/project --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo https://github.com/owner/project --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo ghe.example.com/owner/project --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo 'https://github.com/owner/project#readme' --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo 'https://github.com/owner/project?tab=readme' --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo https://github.com/owner/projec%74 --title 'docs: x' --body-file body.md"
check blocked "gh pr create --repo other/project -fRowner/project --title 'docs: x' --body-file body.md"
# shellcheck disable=SC2016
check blocked 'gh pr create --repo "$target_repo" --title "docs: x" --body-file body.md'
git -C "$tmp/work" remote set-url origin ssh://git@ssh.github.com:443/owner/project.git
check blocked "gh pr create --repo github.com/owner/project --title 'docs: x' --body-file body.md"
git -C "$tmp/work" remote set-url origin https://github.com/owner/project.git
git -C "$tmp/work" remote remove origin
check blocked "gh pr create --repo other/project --title 'docs: x' --body-file body.md"
git -C "$tmp/work" remote add origin https://github.com/owner/project.git
git -C "$tmp/work" remote set-url origin "$origin_url"
check allowed "gh pr view"
sha="$(git -C "$tmp/work" rev-parse --short HEAD)"
printf '## Review\n\nTier: readback, reviewed %s\n\n- readback (terra): no findings\n' "$sha" >"$tmp/work/body.md"
check allowed "gh pr create --title 'docs: x' --body-file body.md"
# 6d7b5edf passed `--body-file ~/x.md`, and the check crashed on the unexpanded path.
mkdir -p "$tmp/home" && cp "$tmp/work/body.md" "$tmp/home/body.md"
HOME="$tmp/home" check allowed "gh pr create --title 'docs: x' --body-file ~/body.md"
check allowed "gh pr create --title=--draft --body-file body.md"
check allowed "gh pr create --title=--pr --body-file body.md"
check allowed "gh pr create --title=--base --body-file body.md"
mkdir -p "$tmp/plain" && git -C "$tmp/plain" init -q

record="$(cat "$tmp/work/body.md")"
tcheck allowed mcp__t3-code__pull_request_create "$(jq -cn --arg b "$record" '{title: "docs: x", body: $b}')"
tcheck blocked mcp__t3-code__pull_request_create '{"title": "docs: x", "body": "no record"}'
tcheck blocked mcp__t3-code__pull_request_create '{"title": "docs: x", "body": "no record", "draft": false}'
tcheck allowed mcp__t3-code__pull_request_create '{"title": "docs: x", "body": "no record", "draft": true}'
tcheck allowed mcp__other__pull_request_create '{"title": "docs: x"}'
tcheck blocked mcp__t3-code__pull_request_create "$(jq -cn --arg b "$record" '{title: "docs: x", body: $b, head: "feat/elsewhere"}')"
git -C "$tmp/work" worktree add -q -b feat/other "$tmp/other" 2>/dev/null
echo "x = 1" >"$tmp/other/other.py"
git -C "$tmp/other" add other.py && git -C "$tmp/other" -c user.email=t@t -c user.name=t commit -q -m other
tcheck blocked mcp__t3-code__pull_request_create "$(jq -cn --arg b "$record" '{title: "docs: x", body: $b, head: "feat/other"}')"
tcheck allowed mcp__t3-code__pull_request_create "$(jq -cn --arg b "$record" '{title: "docs: x", body: $b, head: "feat/x"}')" "$tmp/other"
tcheck allowed mcp__t3-code__pull_request_create '{"title": "docs: x", "body": "no record"}' "$tmp/plain"
tcheck allowed mcp__t3-code__pull_request_update '{"body": "no record"}'
tcheck allowed mcp__t3-code__pull_request_update '{"ready": false}'
tcheck blocked mcp__t3-code__pull_request_update '{"ready": true, "body": "a new body"}'
tcheck allowed mcp__t3-code__pull_request_read '{"ready": true}'
: >"$tmp/gh.log"
PATH="$tmp/gh:$PATH" tcheck blocked mcp__t3-code__pull_request_update '{"ready": true, "number": 42}'
if grep -q "pr view 42 " "$tmp/gh.log"; then echo "ok   a T3 ready looks its PR up by number"; else echo "FAIL a T3 ready lookup:"; cat "$tmp/gh.log"; fail=1; fi
: >"$tmp/gh.log"
PATH="$tmp/gh:$PATH" tcheck allowed mcp__t3-code__pull_request_update '{"ready": true, "number": 42, "repository": "other/project"}'
if [ -s "$tmp/gh.log" ]; then echo "FAIL a T3 ready in another repo looked a PR up"; fail=1; else echo "ok   a T3 ready in another repo is left to CI"; fi
check allowed "gh pr create --fill" "$tmp/plain"

# A `cd` earlier in the call moves the check to the repo it enters (ba325d52: `cd ~/.t3/projects/infra
# && gh pr create ...` was checked against the session's checkout, and git failed there).
printf 'no record\n' >"$tmp/work/bad-body.md"
check blocked "cd $tmp/work && gh pr create --title 'docs: x' --body-file bad-body.md" "$tmp/plain"
check allowed "cd $tmp/work && gh pr create --title 'docs: x' --body-file body.md" "$tmp/other"
check allowed "cd $tmp/plain && gh pr create --fill"
check blocked "cd $tmp/missing; gh pr create --title 'docs: x' --body-file bad-body.md"
check blocked "(cd $tmp/plain && pwd) && gh pr create --title 'docs: x' --body-file bad-body.md"
check allowed "(cd $tmp/work && gh pr create --title 'docs: x' --body-file body.md)" "$tmp/plain"
# A body file the same call writes with a heredoc is checked as the heredoc writes it (cb69d4a2,
# ba325d52: it did not exist yet when the hook ran, and the check crashed).
check allowed "cat > $tmp/new-body.md <<'EOF'"$'\n'"$record"$'\nEOF\n'"gh pr create --title 'docs: x' --body-file $tmp/new-body.md"
check allowed "cd $tmp/work && cat <<'EOF' >new-body.md && gh pr create --title 'docs: x' --body-file new-body.md"$'\n'"$record"$'\nEOF' "$tmp/plain"
check blocked $'cat > body.md <<\'EOF\'\nno record\nEOF\ngh pr create --title \'docs: x\' --body-file body.md'
check blocked $'cat > new-body.md <<EOF\n$(cat body.md)\nEOF\ngh pr create --title \'docs: x\' --body-file new-body.md'
check blocked "cp body.md new-body.md && gh pr create --title 'docs: x' --body-file new-body.md"
check blocked "cp bad-body.md body.md && gh pr create --title 'docs: x' --body-file body.md"
mkdir -p "$tmp/src" && printf 'no record\n' >"$tmp/src/body.md"
check blocked "cp $tmp/src/body.md . && gh pr create --title 'docs: x' --body-file body.md"
check blocked "gh pr create --title 'docs: x' --body-file nowhere.md"
# A stacked layer is checked at its own branch's tip, checked out or not (bb382d9e, 5af9f324).
git -C "$tmp/work" switch -q -c feat/layer
echo "y = 2" >"$tmp/work/layer.py"
git -C "$tmp/work" add layer.py && git -C "$tmp/work" -c user.email=t@t -c user.name=t commit -q -m layer
layer="$(printf '## Review\n\nTier: readback+correctness, reviewed %s\n\n- readback (terra): ok\n- correctness (sol): ok\n' "$(git -C "$tmp/work" rev-parse --short HEAD)")"
printf '%s\n' "$layer" >"$tmp/layer-body.md"
git -C "$tmp/work" switch -q feat/x
tcheck allowed mcp__t3-code__pull_request_create "$(jq -cn --arg b "$layer" '{title: "feat: x", body: $b, head: "feat/layer"}')"
tcheck blocked mcp__t3-code__pull_request_create "$(jq -cn --arg b "$record" '{title: "feat: x", body: $b, head: "feat/layer"}')"
check allowed "gh pr create --head feat/layer --title 'feat: x' --body-file $tmp/layer-body.md"
check blocked "gh pr create --head feat/layer --title 'feat: x' --body-file body.md"
check blocked "gh pr create -H feat/other --title 'docs: x' --body-file body.md"
check blocked "gh pr create --head feat/elsewhere --title 'docs: x' --body-file body.md"
# A ready in the same call as the create runs before the PR exists, so nothing could check it.
check blocked "gh pr create --draft --title 'docs: x' --body-file bad-body.md && gh pr ready"
check allowed "gh pr create --draft --title 'docs: x' --body-file bad-body.md && gh pr ready 42 --repo other/project"
check allowed "gh pr create --draft --title 'docs: x' --body-file bad-body.md && gh pr ready https://github.com/other/project/pull/42"
git -C "$tmp/work" remote set-url origin https://github.com/owner/project.git
check blocked "gh pr create --draft --title 'docs: x' --body-file bad-body.md && gh pr ready --repo other/project https://github.com/owner/project/pull/42"
git -C "$tmp/work" remote set-url origin "$origin_url"

# A push of a branch whose open PR's record would go stale is blocked before CI turns red.
# The stub gh answers `pr view` with $tmp/pr.json, and has no PR when that file is missing.
mkdir -p "$tmp/ghpr"
printf '#!/usr/bin/env bash\n[ -f "%s/pr.json" ] && cat "%s/pr.json" || exit 1\n' "$tmp" "$tmp" >"$tmp/ghpr/gh"
chmod +x "$tmp/ghpr/gh"
gitw() { git -C "$tmp/work" -c user.email=t@t -c user.name=t "$@"; }
gitw fetch -q origin && gitw remote set-head origin main
gitw switch -q -c feat/pushed origin/main
mkdir -p "$tmp/work/docs/agents" && printf '# Review\n' >"$tmp/work/docs/agents/review.md"
echo "x = 1" >"$tmp/work/app.py" && gitw add -A && gitw commit -q -m app
reviewed="$(gitw rev-parse --short HEAD)"
pr() {  # pr <state> <draft>: the PR gh reports, its record naming the reviewed commit
  jq -n --arg s "$1" --argjson d "$2" --arg b "$(printf '## Review\n\nTier: readback+correctness, reviewed %s\n\n- readback (terra): ok\n- correctness (sol): ok\n' "$reviewed")" \
    '{number: 7, state: $s, isDraft: $d, body: $b, baseRefName: "main", title: "feat: x"}' >"$tmp/pr.json"
}
pr OPEN false
PATH="$tmp/ghpr:$PATH" check allowed "git push"
echo "y = 2" >>"$tmp/work/app.py" && gitw commit -q -am "test after the review"
# 6ef6b7ea pushed a test commit after the reviewed 8ee5982, with the old body.
PATH="$tmp/ghpr:$PATH" check blocked "git push"
PATH="$tmp/ghpr:$PATH" check blocked "git push -u origin HEAD"
PATH="$tmp/ghpr:$PATH" check blocked "git push --force-with-lease origin feat/pushed"
PATH="$tmp/ghpr:$PATH" check blocked "git fetch -q && git push origin feat/pushed:feat/pushed"
PATH="$tmp/ghpr:$PATH" check blocked "git -C $tmp/work push" /
PATH="$tmp/ghpr:$PATH" check blocked "cd $tmp/work && git push" "$tmp/plain"
PATH="$tmp/ghpr:$PATH" check blocked "git push --all origin"
PATH="$tmp/ghpr:$PATH" check allowed "git push origin v1.0.1"
PATH="$tmp/ghpr:$PATH" check allowed "git push origin main:other"
PATH="$tmp/ghpr:$PATH" check allowed "git push --delete origin feat/pushed"
PATH="$tmp/ghpr:$PATH" check allowed "git push --dry-run"
PATH="$tmp/ghpr:$PATH" check allowed "git push --tags"
PATH="$tmp/ghpr:$PATH" check allowed "echo git push"
PATH="$tmp/ghpr:$PATH" check allowed "git push" "$tmp/plain"
pr OPEN true
PATH="$tmp/ghpr:$PATH" check allowed "git push"
pr MERGED false
PATH="$tmp/ghpr:$PATH" check allowed "git push"
rm "$tmp/pr.json"
PATH="$tmp/ghpr:$PATH" check allowed "git push"
reviewed="$(gitw rev-parse --short HEAD)" && pr OPEN false
# A commit in the same call lands after the hook ran, so the push it makes is never checked.
PATH="$tmp/ghpr:$PATH" check blocked "git commit -qam fix && git push"
# A refused call loses its edits and its commit too, so the message says so (5f35167e started two
# reviewers on a commit that did not exist).
says() {  # says <text> <command>: the call is blocked, and the message ends with the text
  local code=0 out
  out="$(jq -n --arg c "$2" --arg d "$tmp/work" '{tool_input: {command: $c}, cwd: $d}' | "$hook" 2>&1 >/dev/null)" || code=$?
  if [ "$code" -eq 2 ] && [[ "$out" == *"$1" ]]; then echo "ok   says: $1"; else echo "FAIL want exit 2 and '$1', got exit $code: $out"; fail=1; fi
}
lost="Nothing in this call ran: redo its edits and its commit first, then push alone."
PATH="$tmp/ghpr:$PATH" says "$lost" $'git add -A && git commit -qm "fix: keep a stop when its marker cannot be written\n\nCo-Authored-By: x" 2>&1 | grep -iE "leak|error"; git status --short; git push -q 2>&1 | tail -1; cat > round4.md <<\'EOF\'\nReview `git diff 7f43dab HEAD`.\nEOF'
gitw switch -q --detach
PATH="$tmp/ghpr:$PATH" says "$lost" "git switch feat/pushed && git push origin feat/pushed"
gitw switch -q feat/pushed
PATH="$tmp/ghpr:$PATH" says "Nothing in this call ran: redo its other commands first, then run \`gh pr ready\` alone." "gh pr create --draft --title 'docs: x' && gh pr ready"
says "Nothing in this call ran: write the file first, then open the PR." "cp body.md new-body.md && gh pr create --title 'docs: x' --body-file new-body.md"
PATH="$tmp/ghpr:$PATH" check allowed "git status && git push"
PATH="$tmp/ghpr:$PATH" check blocked "git -C . commit -qam fix; git push"
PATH="$tmp/ghpr:$PATH" check blocked "git -c user.name=t -c user.email=t@t commit -qam fix && git push origin feat/pushed"
PATH="$tmp/ghpr:$PATH" check blocked "git --config-env user.name=HOME commit -qam fix && git push origin feat/pushed"
gitw switch -q --detach
PATH="$tmp/ghpr:$PATH" check blocked "git switch feat/pushed && git push origin feat/pushed"
PATH="$tmp/ghpr:$PATH" check allowed "git push origin HEAD:other"
gitw switch -q feat/pushed
echo "notes" >"$tmp/work/notes.md" && gitw add notes.md && gitw commit -q -m "docs after the review"
PATH="$tmp/ghpr:$PATH" check allowed "git push"

hook="$repo/hooks/block-x-fetch.sh"
xcheck() {
  local want="$1" url="$2" code=0
  jq -n --arg u "$url" '{tool_input: {url: $u}}' | "$hook" >/dev/null 2>&1 || code=$?
  local got=crashed; [ "$code" -eq 0 ] && got=allowed; [ "$code" -eq 2 ] && got=blocked
  if [ "$got" = "$want" ]; then echo "ok   $want: $url"; else echo "FAIL want $want, got $got: $url"; fail=1; fi
}
xcheck blocked "https://x.com/poteto/status/1"
xcheck blocked "https://mobile.twitter.com/a/status/1"
xcheck allowed "https://example.com/x.com"
xcheck allowed "https://docs.x.company.com/"
xcheck blocked "https://x.com?lang=en"
xcheck blocked "https://twitter.com"

# Without gh on PATH, the review-record check lets a ready by rather than crash.
mkdir -p "$tmp/nogh"
for tool in bash python3 jq cat rm mktemp dirname readlink git; do ln -sf "$(command -v "$tool")" "$tmp/nogh/$tool"; done
code=0
jq -n --arg d "$tmp/work" '{tool_input: {command: "gh pr ready 123"}, cwd: $d}' |
  PATH="$tmp/nogh" "$repo/hooks/check-review-record.sh" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   check-review-record without gh"; else echo "FAIL check-review-record without gh: exit $code"; fail=1; fi

# Without python3 on PATH, the hooks that need it let a call by rather than crash.
mkdir -p "$tmp/nopy"
for tool in bash jq cat rm mktemp dirname readlink git; do ln -sf "$(command -v "$tool")" "$tmp/nopy/$tool"; done
for name in block-no-verify block-destructive-git block-push-default-branch check-review-record check-python-replace; do
  code=0
  jq -n '{tool_input: {command: "pwd"}}' | PATH="$tmp/nopy" "$repo/hooks/$name.sh" >/dev/null 2>&1 || code=$?
  if [ "$code" -eq 0 ]; then echo "ok   $name without python3"; else echo "FAIL $name without python3: exit $code"; fail=1; fi
done

# A crash inside the destructive-git check lets the call by: exit 0, never 1.
code=0
printf 'not json' | "$repo/hooks/block-destructive-git.sh" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   block-destructive-git lets a crash by"; else echo "FAIL block-destructive-git on a crash: exit $code"; fail=1; fi

# Without git on PATH, the destructive-git check lets a call by rather than crash.
mkdir -p "$tmp/nogit"
for tool in bash python3 jq cat rm mktemp dirname readlink; do ln -sf "$(command -v "$tool")" "$tmp/nogit/$tool"; done
code=0
jq -n --arg d "$tmp/work" '{tool_input: {command: "git reset --hard"}, cwd: $d}' |
  PATH="$tmp/nogit" "$repo/hooks/block-destructive-git.sh" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   block-destructive-git without git"; else echo "FAIL block-destructive-git without git: exit $code"; fail=1; fi
code=0
jq -n --arg d "$tmp/work" '{tool_input: {command: "git commit -nm x"}, cwd: $d}' |
  PATH="$tmp/nogit" "$repo/hooks/block-no-verify.sh" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 2 ]; then echo "ok   block-no-verify without git still blocks"; else echo "FAIL block-no-verify without git: exit $code"; fail=1; fi

hook="$repo/hooks/check-python-replace.sh"
# py <blocked|allowed> <invocation> <script>: runs the invocation with the script as its heredoc,
# from $tmp/edit, whose files hold none of the old texts the blocked scripts replace.
mkdir -p "$tmp/edit/src" "$tmp/edit/sub/test"
printf 'one\n' >"$tmp/edit/a.md"
printf 'const x = 1\n' >"$tmp/edit/a.ts"
printf 'export function g(\n' >"$tmp/edit/sub/test/meta.ts"
printf '  const byWeek = new Map(\n' >"$tmp/edit/src/picker.tsx"
py() { check "$1" "$2 <<'EOF'"$'\n'"$3"$'\nEOF' "$tmp/edit"; }
# The edit that silently matched nothing in a retro session (2026-12-07): no check, written back.
py blocked "python3 -" "p='src/picker.tsx'
s=open(p).read()
s=s.replace('''  const byDay = new Map(''','''  const upcoming = [];
  const byDay = new Map(''')
open(p,'w').write(s)"
# Chained replaces after a formatter rewrapped the lines (2026-12-10), behind a cd and a sed.
py blocked "cd sub && sed -n 1,2p x.ts && python3 -" "p='test/meta.ts'; s=open(p).read()
s=s.replace('export function f(\n','export function f<L>(\n',1).replace('  value: object,\n','  value: L,\n',1)
open(p,'w').write(s)"
py blocked "python3" "s = open('a.md').read(); open('a.md', 'w').write(s.replace('old', 'new'))"
py blocked "python3 -I -" "from pathlib import Path
p = Path('a.md')
p.write_text(p.read_text().replace('old', 'new'))"
py blocked "python3 -" "s = open('a.md').read()
assert 'one' in s
s = s.replace('one', '1').replace('two', '2')
open('a.md', 'w').write(s)"
py allowed "python3 -" "s = open('a.md').read()
for a, b in [('one', '1'), ('two', '2')]:
    s = s.replace(a, b)
open('a.md', 'w').write(s)"
check blocked "python3 -c \"s=open('a.md').read(); open('a.md','w').write(s.replace('old','new'))\"" "$tmp/edit"
py allowed "python3 -" "s = open('a.md').read()
assert 'old' in s
s = s.replace('old', 'new')
open('a.md', 'w').write(s)"
py allowed "python3 -" "p = 'a.md'; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
rep('one', '1')
open(p, 'w').write(s)"
py allowed "python3 -" "import sys
s = open('a.md').read()
old = 'one'
if old not in s:
    sys.exit('missing')
open('a.md', 'w').write(s.replace(old, '1'))"
py allowed "python3 -" "s = open('a.md').read()
new = s.replace('old', 'new')
assert new != s
open('a.md', 'w').write(new)"
py allowed "python3 -" "s = open('a.md').read()
old = s[s.index('<!-- a -->'):s.index('<!-- b -->')]
open('a.md', 'w').write(s.replace(old, ''))"
py allowed "python3 -" "import re
lines = open('a.ts').read().split('\n')
for i in range(len(lines)):
    line = lines[i]
    if re.search('const x', line):
        lines[i] = line.replace('const x', 'const y')
open('a.ts', 'w').write('\n'.join(lines))"
py allowed "python3 -" "name = 'my-skill'.replace('-', '_')
open('out.txt', 'w').write(name)"
py allowed "python3 -" "print(open('a.md').read().replace('old', 'new'))"
py allowed "python3 -" "s = open('a.md').read()
x = y = 'expected'
assert x == y
x = s.replace('old', 'new')
open('a.md', 'w').write(x)"
py allowed "python3 -" "s = open('a.md').read()
old = s.strip().lower()
open('a.md', 'w').write(s.replace(old, 'new'))"
py blocked "python3 -" "s = open('a.md').read()
if 'x' in s:
    pass
else:
    s = s.replace('old', 'new')
open('a.md', 'w').write(s)"
py blocked "python3 -" "s = open('a.md').read()
open('a.md', 'w').write(s.replace ('old', 'new'))"
py allowed "python3 -" "print(open('a.md').read().replace('old', 'new'))
open('status', 'w').write('done')"
py blocked "python3 -" "from pathlib import Path
p = Path('a.md')
p.write_text(data=p.read_text().replace('old', 'new'))"
py blocked "python3 -" "s = open('a.md').read()
def update():
    return s.replace('old', 'new')
open('a.md', 'w').write(update())"
py allowed "python3 -" "s = open('a.md').read()
x = s.replace('old', 'new'); assert x != s
open('a.md', 'w').write(x)"
py allowed "python3 -" "import re
s = open('a.md').read()
m = re.search('v[0-9]+', s)
open('a.md', 'w').write(s.replace(m.group(0), 'v2'))"
py allowed "python3 -" "s = open('a.md').read()
old = s.lower()[:3]
open('a.md', 'w').write(s.replace(old, 'new'))"
py allowed "cat >notes.py" "s = open('a.md').read()
open('a.md', 'w').write(s.replace('old', 'new'))"
py allowed "python3 edit.py" "s = open('a.md').read(); open('a.md', 'w').write(s.replace('old', 'new'))"
py allowed "python3 -" "s = open('a.md').read(
open('a.md', 'w').write(s.replace('old', 'new'))"
# Narrowed: an unchecked replace is let by unless its old text is surely missing.
py allowed "python3 -" "s = open('a.md').read()
open('a.md', 'w').write(s.replace('one', '1'))"
py allowed "python3 -" "s = open('later.md').read()
open('later.md', 'w').write(s.replace('old', 'new'))"
py allowed "(cd sub) && python3 -" "s = open('test/meta.ts').read()
open('test/meta.ts', 'w').write(s.replace('old', 'new'))"
py allowed "python3 -" "import sys
s = sys.stdin.read()
open('a.md', 'w').write(s.replace('old', 'new'))"
py allowed "python3 -" "s = open('a.md').read()
s = s.replace('one', 'two').replace('two', '2')
open('a.md', 'w').write(s)"
py blocked "python3 -" "with open('a.md') as f:
    s = f.read()
old = 'old'
open('a.md', 'w').write(s.replace(old, 'new'))"
py blocked "python3 -" "from pathlib import Path
p = Path('a.md')
s = p.read_text()
def rep(a, b):
    global s
    s = s.replace(a, b)
rep('one', '1')
rep(a='old', b='new')
p.write_text(s)"
py allowed "python3 -" "p = 'a.md'
s = open(p).read()
def rep(a, b):
    global s
    s = s.replace(a, b)
rep('one', '1')
open(p, 'w').write(s)"
py blocked "python3 -" "def edited():
    return open('a.md').read().replace('old', 'new')
def again():
    return edited()
open('a.md', 'w').write(again())"
# Never a false block: what an earlier replace, a transform, a helper's body or an earlier command
# makes, or a file decoded another way, is let by.
printf 'ab\n' >"$tmp/edit/ab"
printf 'caf\351\n' >"$tmp/edit/latin"
mkfifo "$tmp/edit/pipe"
py allowed "python3 -" "s = open('ab').read()
open('ab', 'w').write(s.replace('a', 'x').replace('xb', 'new'))"
py allowed "python3 -" "s = open('a.md').read().upper()
open('a.md', 'w').write(s.replace('ONE', 'new'))"
py allowed "python3 -" "s = open('a.md').read()
def fix(old):
    old = 'one'
    return s.replace(old, 'new')
open('a.md', 'w').write(fix('missing'))"
py allowed "python3 -" "s = open('a.md').read()
def fix(old, new):
    global s
    s = s.replace(old, new)
fix('one', 'middle')
fix('middle', 'new')
open('a.md', 'w').write(s)"
py allowed "pushd sub >/dev/null; popd >/dev/null; python3 -" "s = open('test/meta.ts').read()
open('test/meta.ts', 'w').write(s.replace('export function g', 'x'))"
py allowed "printf old >a.md; python3 -" "s = open('a.md').read()
open('a.md', 'w').write(s.replace('old', 'new'))"
py allowed "python3 -" "from pathlib import Path
p = Path('latin')
p.write_text(p.read_text(encoding='latin1').replace('café', 'new'), encoding='latin1')"
check allowed "python3 - <<EOF
s = open('a.md').read()
open('a.md', 'w').write(s.replace('\$OLD', 'new'))
EOF" "$tmp/edit"
code=0
jq -n --arg d "$tmp/edit" '{tool_input: {command: "python3 - <<'"'"'EOF'"'"'\ns = open(\"pipe\").read()\nopen(\"a.md\", \"w\").write(s.replace(\"x\", \"y\"))\nEOF"}, cwd: $d}' |
  timeout 5 "$hook" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   check-python-replace leaves a FIFO unread"; else echo "FAIL check-python-replace on a FIFO: exit $code"; fail=1; fi
py blocked "python3 -" "from pathlib import Path
p = Path('sub', 'test', 'meta.ts')
p.write_text(p.read_text().replace('old', 'new'))"
py allowed "python3 -" "s = open('a.md').read()
s = 'old'
open('a.md', 'w').write(s.replace('old', 'new'))"
py allowed "python3 -" "s = open('a.md').read()
for _ in range(2):
    s = s.replace('old', 'new')
    s = s.replace('one', 'old')
open('a.md', 'w').write(s)"
py allowed "python3 -" "from pathlib import Path
p = Path('a.md')
p.write_text('old')
s = p.read_text()
p.write_text(s.replace('old', 'new'))"
py allowed "sed -n 's/one/old/w a.md' ab; python3 -" "s = open('a.md').read()
open('a.md', 'w').write(s.replace('old', 'new'))"
py allowed "echo \"\$(printf old >a.md)\"; python3 -" "s = open('a.md').read()
open('a.md', 'w').write(s.replace('old', 'new'))"
check allowed "python3 -c \$'s=open(\"a.md\").read();open(\"a.md\",\"w\").write(s.replace(\"\\x6fne\",\"new\"))'" "$tmp/edit"
py blocked "python3 -" "from pathlib import Path
p = Path('a.md')
p.write_text(p.open('r').read().replace('missing', 'new'))"
mkdir -p "$tmp/edit/other/sub" && ln -s other/sub "$tmp/edit/link" && printf 'different\n' >"$tmp/edit/other/a.md"
py allowed "cd link && cd .. && python3 -" "from pathlib import Path
p = Path('a.md')
p.write_text(p.read_text().replace('one', 'new'))"
py allowed "python3 -" "from pathlib import Path
p = Path('\\ud800')
p.write_text(p.read_text().replace('old', 'new'))"
py blocked "sed -n 1p a.md && python3 -" "s = open('a.md').read()
s = s.replace('one', 'two')
s = s.replace('three', '3')
open('a.md', 'w').write(s)"
code=0
printf 'not json replace(' | "$hook" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   check-python-replace lets a crash by"; else echo "FAIL check-python-replace on a crash: exit $code"; fail=1; fi
code=0
jq -n '{tool_input: {command: "python3 - <<EOF\nreplace\nEOF"}}' | TMPDIR="$tmp/missing" "$hook" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   check-python-replace without a scratch file"; else echo "FAIL check-python-replace without a scratch file: exit $code"; fail=1; fi

# A check whose output is piped keeps its failure: the hook's own decision, then the rewritten call
# run for real, with a pnpm whose checks fail unless PASS is set.
hook="$repo/hooks/keep-check-exit.sh"
mkdir -p "$tmp/lock/scripts" "$tmp/lock/sub" "$tmp/bin"
git init -q "$tmp/lock" && : >"$tmp/lock/scripts/test-lock.sh"
echo '{"scripts":{"check":"x","test:unit":"x","test:workers":"x"}}' >"$tmp/lock/package.json"
# shellcheck disable=SC2016 # the stub expands it
printf '#!/bin/sh\necho out; [ -n "$PASS" ]\n' >"$tmp/bin/pnpm"
chmod +x "$tmp/bin/pnpm"

# rewritten <command> [extra JSON]: the command the harness would run, empty when left alone.
rewritten() {
  jq -n --arg c "$1" --arg d "$tmp/work" --argjson x "${2:-"{}"}" '{tool_input: {command: $c, timeout: 5}, cwd: $d} + $x' |
    "$hook" 2>/dev/null | jq -r '.hookSpecificOutput.updatedInput.command // empty'
}
# exits <status> <command>: what the rewritten command exits with.
exits() {
  local want="$1" new code=0
  new="$(rewritten "$2")"
  (cd "$tmp/work" && PATH="$tmp/bin:$PATH" bash -c "${new:-$2}" >/dev/null 2>&1) || code=$?
  if [ -n "$new" ] && [ "$code" -eq "$want" ]; then echo "ok   exit $want: $2"; else echo "FAIL want a rewrite exiting $want, got $code from '$new': $2"; fail=1; fi
}
alone() {
  local new; new="$(rewritten "$1")"
  if [ -z "$new" ]; then check allowed "$1"; else echo "FAIL rewrote: $1"; fail=1; fi
}
exits 1 "pnpm check | tail -2"
exits 1 "pnpm -s check:types 2>&1 | grep out | tail"
exits 1 "cd . && timeout 9 pnpm run test:unit |& tail -8"
exits 1 "(cd . && pnpm test) 2>&1 | tail"
exits 1 "for i in 1; do pnpm test &>/dev/stdout | cat; done"
PASS=1 exits 0 "pnpm check 2>&1 | tail -2"
for c in "cargo test --locked | tail" "cargo +nightly clippy -- -D warnings 2>&1 | tail" "npx vp check | head"; do
  if [ "$(rewritten "$c")" = "set -o pipefail; $c" ]; then echo "ok   rewritten: $c"; else echo "FAIL not rewritten: $c"; fail=1; fi
done
alone "ls | tail"
alone "pnpm check"
alone "pnpm check > log 2>&1; tail log"
alone "pnpm check && git log | head"
alone "set -o pipefail; pnpm check | tail"
alone "test -f a | tail"
alone "gh pr checks | tail"
alone "git commit -m 'pnpm check | tail; git commit'"
alone $'cat <<\'EOF\' >x\npnpm check | tail; git commit\nEOF'
alone "pnpm check | tail; echo 'open"

alone "! git diff | grep -q secret && pnpm check | tail"
alone "git log | head -3 && pnpm check | tail"
alone "set -e; git log | head -3; pnpm check | tail"
alone "git log | grep --max-count=1 x && pnpm check | tail"
alone $'git log |\n  head -1 && pnpm check | tail'
alone $'git log |\n\nhead -1 && pnpm check | tail'
exits 1 "git log | head -3; pnpm check | tail"
exits 1 "(set -o pipefail); pnpm check | tail"

# The other fields survive the rewrite, and only Codex, which demands it, is told to allow the call.
out="$(jq -n '{turn_id: "t", tool_input: {command: "pnpm check | tail", timeout: 5}}' | "$hook")"
if jq -e '.hookSpecificOutput | .permissionDecision == "allow" and .updatedInput.timeout == 5' <<<"$out" >/dev/null; then echo "ok   Codex rewrite"; else echo "FAIL Codex rewrite: $out"; fail=1; fi
out="$(jq -n '{prompt_id: "p", tool_input: {command: "pnpm check | tail", timeout: 5}}' | "$hook")"
if jq -e '.hookSpecificOutput | (has("permissionDecision") | not) and .updatedInput.timeout == 5' <<<"$out" >/dev/null; then echo "ok   Claude rewrite approves nothing"; else echo "FAIL Claude rewrite: $out"; fail=1; fi

# A commit, push or PR that runs whatever a piped check returned.
check blocked $'pnpm -s check 2>&1 | tail -2; pnpm -s test:unit a.test.ts 2>&1 | grep "Tests "; git add -A && git commit -q -F - <<\'EOF\'\nfix: x\nEOF\ngit log --oneline -1'
check blocked $'pnpm check | tail\ngit push'
check blocked "pnpm check | tail && echo ok; git -C . commit -m x"
check blocked "set -o pipefail; pnpm check | tail; gh pr merge 3"
check allowed "pnpm check | tail && git add -A && git commit -m x"
check allowed $'pnpm check | tail &&\n  git commit -m x'
check allowed $'pnpm check | tail &&\n\ngit commit -m x'
check allowed $'pnpm check | tail &&\n# note\n\n  # more\ngit commit -m x'
check blocked $'pnpm check | tail\n\n# note\ngit commit -m x'
check allowed "set -e; pnpm check | tail; git commit -m x"
check allowed "pnpm check | tail || exit 1; git commit -m x"
check allowed "pnpm check | tail; [ \${PIPESTATUS[0]} -eq 0 ] && git commit -m x"
check allowed "if pnpm check | tail; then git commit -m x; fi"
check allowed "git commit -m x; pnpm check | tail; git status"
check allowed "ls | tail; git commit -m x"
check allowed "pnpm check:fix | tail; pnpm check && git commit -m x"
# shellcheck disable=SC2016 # the hook must see the literal variable
check allowed 'pnpm check | tail; cd "$scratch" && git commit -m x'
check blocked "cd site && pnpm check | tail; cd .. && git commit -m x"

check blocked "set -e; pnpm check | tail && echo ok; git commit -m x"
check blocked "set -e; set +e; pnpm check | tail; git commit -m x"
check blocked "(set -e); pnpm check | tail; git commit -m x"
check allowed "pnpm check | tail; git commit --dry-run"
check allowed "pnpm check | tail; git push -vn"
check allowed "pnpm check | tail; git commit --short"
check allowed "set -e; set -- +e; pnpm check | tail; git commit -m x"
check blocked "pnpm check | tail; git commit -n -m x"

# The call that committed over a failing check, and the form its refusal asks for, run for real.
replay() {
  local before out code=0
  before="$(git -C "$tmp/work" rev-parse HEAD)"
  out="$(jq -n --arg c "$1" --arg d "$tmp/work" '{tool_input: {command: $c}, cwd: $d}' | "$hook" 2>/dev/null)" || code=$?
  if [ "$code" -ne 2 ]; then
    out="$(jq -r '.hookSpecificOutput.updatedInput.command' <<<"${out:-null}")"
    [ "$out" != null ] || out="$1"
    (cd "$tmp/work" && PATH="$tmp/bin:$PATH" bash -c "$out" >/dev/null 2>&1) || true
  fi
  if [ "$(git -C "$tmp/work" rev-parse HEAD)" = "$before" ]; then echo "ok   no commit: $1"; else echo "FAIL committed: $1"; fail=1; fi
}
replay "pnpm -s check 2>&1 | tail -2; pnpm -s test:unit a 2>&1 | grep out; git add -A && git -c user.email=t@t -c user.name=t commit -q --allow-empty -m x"
replay "pnpm -s check 2>&1 | tail -2 && git -c user.email=t@t -c user.name=t commit -q --allow-empty -m x"

# A direct `vp test` where the project queues its test runs on a lock.
check blocked "vp test --run a.test.ts" "$tmp/lock"
check blocked "CI=1 pnpm exec vp test" "$tmp/lock/sub"
check blocked "cd $tmp/lock && npx vp test | tail" /
check allowed "sh scripts/test-lock.sh vp test --run" "$tmp/lock"
check allowed "pnpm test:unit" "$tmp/lock"
check allowed "vp check" "$tmp/lock"
check allowed "vp test --help" "$tmp/lock"
check allowed "vp test --run" "$tmp/work"
check allowed "cd $tmp/lock || vp test" "$tmp/work"
check allowed "cd \$W && vp test" "$tmp/lock"
check allowed "(cd $tmp/work && vp test)" "$tmp/lock"
check allowed "echo 'vp test'; pgrep -af 'vp test'" "$tmp/lock"
code=0
printf 'not json: check' | "$hook" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   keep-check-exit lets a crash by"; else echo "FAIL keep-check-exit on a crash: exit $code"; fail=1; fi

hook="$repo/hooks/block-sleep-poll.sh"
task=/tmp/claude-1000/-home-u-work/5e55/tasks/b0a1c2d3e.output
check blocked "sleep 240; tail -5 /tmp/suite.log"
check blocked "sleep 240; cat $task; grep -c . /tmp/a.log /tmp/b.log; grep lock /tmp/*.log"
check blocked "sleep 1m && cat $task | tail -5"
check blocked "sleep 30; uptime; tail -n 5 /tmp/suite.log"
check blocked "cd /tmp; date; sleep 60; grep -c ok suite.log"
check blocked "until grep -q done /tmp/suite.log; do sleep 30; done; tail /tmp/suite.log"
check blocked "for i in 1 2 3; do sleep 60; tail -3 /tmp/suite.log; done"
check blocked "git push origin feat/x; sleep 40; cat $task"
check allowed "echo a; sleep 2; cat /tmp/suite.log"
check allowed "sleep 29; cat /tmp/suite.log"
check allowed "cat /tmp/suite.log; sleep 60"
check allowed "(node server.js > /tmp/dev.log 2>&1 &); sleep 35; tail -5 /tmp/dev.log"
check allowed "(sleep 60; tail -5 /tmp/suite.log > /tmp/end) &"
check allowed "sleep 60 & tail -5 /tmp/suite.log"
check allowed "sleep 60; gh run view 1 --log | grep FAIL | tail -5"
check allowed "sleep 45; gh run view \$(cat /tmp/run-id) --json status"
check allowed "sleep 45; id=\$(cat /tmp/run-id); echo \$id"
check allowed "sleep 60; sed -i s/a/b/ notes.md"
check allowed $'sleep 60; cat > notes.md <<EOF\nx\nEOF'
check allowed "echo 'sleep 240; tail -5 /tmp/suite.log'"
check allowed $'cat > wait.sh <<\'EOF\'\nsleep 240\ntail -5 /tmp/suite.log\nEOF\ncat wait.sh'
check blocked "ls /tmp 2>/dev/null; sleep 60; cat < /tmp/suite.log 2>&1"
check blocked "sleep 60; sed -n 1,5p /tmp/suite.log"
check blocked "sleep 60; grep -e FAIL /tmp/suite.log"
check blocked "echo hi 2>&1; sleep 60; cat 0< /tmp/suite.log"
check blocked "git push; sleep 60; grep < $task ready"
check blocked "sleep 60; tail $task 2> /tmp/errors"
check blocked "sleep 60; grep '> ready' suite.log"
check allowed "sleep 60; grep -q ready <<< \$state"
check allowed "sleep 60; grep -e ready <<< \$state 2> /tmp/errors"
check allowed "sleep 60; cat <&0"
check allowed "sleep 60; jq .status <<< \$state"
check allowed "printf x >& /tmp/request; sleep 60; cat /tmp/reply"
check allowed "sleep 60; cat a.md b.md > c.md"
check allowed "sleep 60; jq -n '{ready: true}'"
check allowed "echo go > /tmp/request; sleep 60; cat /tmp/reply"
check allowed "sleep \$N; tail -5 /tmp/suite.log"
code=0
jq -n '{tool_input: {command: "sleep 240; tail -5 /tmp/suite.log", run_in_background: true}}' | "$hook" >/dev/null 2>&1 || code=$?
if [ "$code" -eq 0 ]; then echo "ok   block-sleep-poll lets a background call by"; else echo "FAIL block-sleep-poll on a background call: exit $code"; fail=1; fi

hook="$repo/hooks/report-behind.sh"
git -C "$tmp/work" switch -q main
git -C "$tmp/work" -c user.email=t@t -c user.name=t commit -q --allow-empty -m ahead
git -C "$tmp/work" push -q origin main
git -C "$tmp/work" reset -q --hard HEAD~1
out="$(jq -n --arg d "$tmp/work" '{cwd: $d}' | "$hook")"
if grep -q "1 commit(s) behind origin/main" <<<"$out"; then echo "ok   report-behind names the gap"; else echo "FAIL report-behind: $out"; fail=1; fi
git -C "$tmp/work" merge -q --ff-only origin/main
out="$(jq -n --arg d "$tmp/work" '{cwd: $d}' | "$hook")"
if [ -z "$out" ]; then echo "ok   report-behind is silent when current"; else echo "FAIL report-behind when current: $out"; fail=1; fi

exit "$fail"
