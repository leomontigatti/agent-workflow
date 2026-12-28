#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command` and the session's directory as `cwd`.
#
# Blocks the git commands that throw away work no commit or reflog holds. Agent threads run in
# Full access, so nothing else stands between such a command and the user's uncommitted changes.
#
# Each command is blocked only when git shows it has work to lose: `reset --hard`, `checkout -f`,
# `switch -f` and `switch --discard-changes` with tracked changes, or an untracked file the target
# tracks; `checkout <paths>` and `restore <paths>` with changes under them that they overwrite
# (unstaged ones when they restore from the index); `clean`, when git would run it, if its dry run
# with the same flags lists a file; `worktree remove --force`, unless git status is empty there
# and no earlier command of the line may have written to it.
# `stash drop` and `stash clear` are blocked always: the stash stack is shared by every worktree and
# session. Let by: `--ours` and `--theirs` (resolving a conflict) and `restore --staged` alone.
#
# Let by with work to lose: a checkout whose real path is under the temp folder or
# `~/.cache/agent-scratch/`, when it is certain the command runs there (lib/place.py), one the same
# line makes in a `mktemp -d` directory, and a stash whose whole repo is there.
#
# Blocked with nothing shown to lose: any of these commands after a `cd` the hook cannot follow, or
# with a `-C`, `--git-dir` or `--work-tree` it cannot (a variable, a substitution, a path not there
# yet), since the checkout it runs in is unknown (`checkout <word>` only when the word has a path's shape
# or is a path here: else it is taken for a branch), and `worktree remove --force` of a relative name after
# a command not known to only read, since the name may have come to mean another worktree.
#
# A rev or a path is told apart as git does; `--pathspec-from-file` is read. The repo is the
# session's directory, moved by `cd`, `pushd` or `git -C` to a directory that exists;
# `--git-dir` and `--work-tree` go to every probe. Text in quotes, comments and heredoc bodies is
# data.

set -euo pipefail
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || { cat >/dev/null; exit 0; }

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"

# Exit 2 blocks the call. Any other failure (a crash on input the parser did not foresee) lets it
# by, as a missing python3 does: a hook that exits 1 only shows the harness an error.
code=0
python3 -I - "$input" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" <<'PY' || code=$?
import json, os, re, shutil, subprocess, sys
sys.path.insert(0, sys.argv[2])
from place import git_line, scratch, walk, without_redirects

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
if not shutil.which("git"):
    sys.exit(0)
# Options whose value is the next word (or, for a short one, the rest of its cluster): git's own
# before the subcommand, and the subcommands'.
GLOBAL_VALUED = {"-c", "--namespace", "--config-env", "--super-prefix"}
LONG_VALUED = {"--source", "--orphan", "--conflict", "--create", "--force-create", "--exclude",
               "--pathspec-from-file"}
SHORT_VALUED = set("sbBcCe")
# A checkout argument that is a path by its shape, whatever the repo holds.
PATH_SHAPE = re.compile(r"\.{1,2}(?:/|$)|[/:]|.*(?:[*?\[]|/$|\.[A-Za-z]\w*$)")
LOSE = "it discards uncommitted changes that no commit or reflog holds"


def git(ctx, *args):
    """git's stdout as bytes, empty when it fails: a command git refuses loses nothing."""
    run = subprocess.run(["git", *ctx, *args], capture_output=True)
    return run.stdout.strip() if run.returncode == 0 else b""


def parse(args):
    """Flags, one per letter for a short cluster; the values of valued flags; the words before
    `--`; the words after it; and whether `--` was given."""
    flags, values, words, paths, it, after = [], {}, [], [], iter(args), False
    for a in it:
        if after:
            paths.append(a)
        elif a == "--":
            after = True
        elif a.startswith("--"):
            name, eq, value = a.partition("=")
            flags.append(name)
            if eq:
                values[name] = value
            elif name in LONG_VALUED:
                values[name] = next(it, "")
        elif a.startswith("-") and a != "-":
            for i, ch in enumerate(a[1:], 1):
                flags.append("-" + ch)
                if ch in SHORT_VALUED:
                    values["-" + ch] = a[i + 1:] or next(it, "")
                    break
        else:
            words.append(a)
    return flags, values, words, paths, after


def unquiet(args):
    """The arguments without `-q`, which would leave a dry run's list empty."""
    out, after = [], False
    for a in args:
        after = after or a == "--"
        if not after and a == "--quiet":
            continue
        if not after and a.startswith("-") and not a.startswith("--") and "e" not in a:
            a = a.replace("q", "")
            if a == "-":
                continue
        out.append(a)
    return out


def tracked_changes(ctx, specs=()):
    return bool(git(ctx, "status", "--porcelain", "--untracked-files=no", "--", *specs))


def unstaged_changes(ctx, specs=()):
    return bool(git(ctx, "diff", "--name-only", "--", *specs))


def untracked_in(ctx, rev):
    """Whether an untracked file sits where `rev` tracks a file, or under or over one of its
    paths, so checking `rev` out overwrites or deletes it."""
    untracked = [u for u in git(ctx, "ls-files", "--others", "--exclude-standard", "--full-name", "-z").split(b"\0") if u]
    if not untracked:
        return False
    files = {f for f in git(ctx, "ls-tree", "-r", "--full-tree", "--name-only", "-z", rev).split(b"\0") if f}
    dirs = {f.rsplit(b"/", 1)[0] for f in files if b"/" in f}
    dirs |= {d.rsplit(b"/", i)[0] for d in list(dirs) for i in range(d.count(b"/") + 1)}
    return any(u in files or u in dirs or any(u[:i] in files for i in range(len(u)) if u[i:i + 1] == b"/")
               for u in untracked)


def from_file(values, where):
    """The pathspecs in a --pathspec-from-file file; None (the whole tree) when it is stdin or
    unreadable."""
    path = values.get("--pathspec-from-file")
    if path is None:
        return []
    try:
        text = open(os.path.join(where, path), encoding="utf-8", errors="surrogateescape").read()
    except OSError:
        return None
    return [p for p in text.split("\0" if "--pathspec-file-nul" in values else "\n") if p]


def moved_name(place, name):
    """Whether git may find another worktree by this name than the list shows now."""
    return place.line.wrote and not os.path.isabs(name)


def names_path(ctx, where, word):
    """Whether `git checkout <word>` surely restores a path, in a checkout that is not known: the
    word is no rev here, and has a path's shape or is a path here."""
    return (not git(ctx, "rev-parse", "--verify", "-q", word + "^{commit}")
            and bool(PATH_SHAPE.match(word) or os.path.lexists(os.path.join(where, word))))


def may_lose(ctx, where, sub, args):
    """Whether the command throws work away in some checkout, for one that is not known."""
    flags, _, plain, after_dash, dashed = parse(without_redirects(args))
    flags = set(flags)
    if sub == "clean":
        return not flags & {"-n", "--dry-run"}
    if sub == "reset":
        return "--hard" in flags
    if flags & {"--ours", "--theirs"}:
        return False
    force, from_file = flags & {"-f", "--force"}, "--pathspec-from-file" in flags
    if sub == "checkout":
        if force or from_file or after_dash:
            return True
        if dashed or flags & {"-b", "-B", "--orphan", "--detach", "-d", "-t", "--track"}:
            return False
        return len(plain) > 1 or bool(plain) and names_path(ctx, where, plain[0])
    if sub == "switch":
        return bool(force or "--discard-changes" in flags)
    if sub == "restore":
        index_only = flags & {"-S", "--staged"} and not flags & {"-W", "--worktree"}
        return not index_only and bool(plain or after_dash or from_file)
    return False


def spare_worktree(place, plain):
    """Whether `worktree remove --force` loses nothing: the one worktree it names, found as git
    finds it, is scratch or has an empty git status."""
    plain = without_redirects(plain)
    if len(plain) != 2 or not place.certain(plain[1]) or place.line.elsewhere:
        return False
    if moved_name(place, plain[1]):
        return False
    listed = (git_line(place.path, "worktree", "list", "--porcelain", "-z") or "").split("\0")
    trees = [entry.removeprefix("worktree ") for entry in listed if entry.startswith("worktree ")]
    named = [tree for tree in trees if tree == plain[1] or tree.endswith("/" + plain[1])]
    if len(named) != 1:
        real = os.path.realpath(os.path.join(place.path, plain[1]))
        named = [tree for tree in trees if os.path.realpath(tree) == real]
    if len(named) != 1 or not os.path.isdir(named[0]):
        return False
    # The status is read now: an earlier command of the line may still put work there.
    return scratch(named[0]) or not place.line.wrote and git_line(
        named[0], "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none") == ""


def reason(words, place):
    """Why the command is blocked, or None, and the place it was judged in."""
    rest, extra, into = words[1:], {}, []
    # A backtick substitution comes as several words: the option's value ends at its closing one.
    for i, word in enumerate(rest):
        while word.count("`") % 2 and i + 1 < len(rest):
            word += " " + rest.pop(i + 1)
        rest[i] = word
    while rest and rest[0].startswith("-"):
        name, eq, value = rest[0].partition("=")
        if name == "-C" and len(rest) > 1:
            into.append(rest[1])
        elif name in ("--git-dir", "--work-tree"):
            extra[name] = os.path.expanduser(value if eq else (rest[1] if len(rest) > 1 else ""))
            rest = rest[1:] if eq else rest[2:]
            continue
        rest = rest[2:] if (rest[0] in GLOBAL_VALUED or rest[0] == "-C") else rest[1:]
    place = place.within(into)
    if extra:
        place = place.pointed(extra.get("--git-dir"), extra.get("--work-tree"))
    return (lost_work(rest, [f"{k}={v}" for k, v in extra.items()], place) if rest else None), place


def lost_work(rest, extra, place):
    where = place.path
    ctx = ["-C", where, *extra]
    sub, args = rest[0], rest[1:]
    flags, values, plain, after_dash, dashed = parse(args)
    force = "--force" in flags or "-f" in flags

    if sub == "stash" and plain[:1] in (["drop"], ["clear"]):
        if not extra and place.is_scratch() and place.owns_repo():
            return None
        return ("the stash stack is shared by every worktree and session, so the entry may be "
                "another session's work")
    if sub == "worktree" and plain[:1] == ["remove"] and force:
        if not extra and spare_worktree(place, plain + after_dash):
            return None
        why = "it deletes the worktree with its uncommitted changes"
        if len(plain + after_dash) > 1 and moved_name(place, (plain + after_dash)[1]):
            why += (", and an earlier command may have changed which worktree that name means: give "
                    "its absolute path")
        return why
    if place.fresh:
        return None
    if place.lost:
        return "it can discard work that no commit holds" if may_lose(ctx, where, sub, args) else None
    if not extra and place.is_scratch():
        return None
    if sub == "clean" and "-n" not in flags and "--dry-run" not in flags:
        required = git(ctx, "config", "--type=bool", "clean.requireForce") != b"false"
        if (force or not required) and git(ctx, "clean", "--dry-run", *unquiet(args)):
            if {"-x", "-X"} & set(flags):
                return "it deletes untracked and ignored files (such as `.env`), which no commit holds"
            return "it deletes untracked files, which no commit holds"
    if sub == "reset" and "--hard" in flags:
        if tracked_changes(ctx) or untracked_in(ctx, plain[0] if plain else "HEAD"):
            return LOSE
    if {"--ours", "--theirs"} & set(flags):
        return None
    listed = from_file(values, where)
    if sub == "checkout":
        if dashed:
            rev, specs = (plain[0] if plain else None), after_dash
        elif plain and git(ctx, "rev-parse", "--verify", "-q", plain[0] + "^{commit}"):
            rev, specs = plain[0], plain[1:]
        else:
            rev, specs = None, plain
        specs = None if listed is None else specs + listed
        if specs is None or specs:
            specs = specs or []
            if tracked_changes(ctx, specs) if rev else unstaged_changes(ctx, specs):
                return LOSE
        elif force and (tracked_changes(ctx) or untracked_in(ctx, rev or "HEAD")):
            return LOSE
    if sub == "switch" and (force or "--discard-changes" in flags):
        if tracked_changes(ctx) or untracked_in(ctx, plain[0] if plain else "HEAD"):
            return LOSE
    if sub == "restore":
        staged = "--staged" in flags or "-S" in flags
        if staged and not ("--worktree" in flags or "-W" in flags):
            return None
        specs = None if listed is None else plain + after_dash + listed
        if specs == []:
            return None
        source = values.get("-s") or values.get("--source")
        if source and untracked_in(ctx, source):
            return LOSE
        if tracked_changes(ctx, specs or []) if (source or staged) else unstaged_changes(ctx, specs or []):
            return LOSE
    return None


for words, place in walk(command, cwd):
    if words[:1] != ["git"]:
        continue
    why, judged = reason(words, place)
    if why:
        print(f"Blocked `{' '.join(words)[:120]}`: {why}.{judged.note()} Keep the work: commit it "
              "first (a WIP commit is fine), or ask the user to run the command.", file=sys.stderr)
        sys.exit(2)
PY
[ "$code" -eq 2 ] && exit 2
exit 0
