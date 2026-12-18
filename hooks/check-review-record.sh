#!/usr/bin/env bash
#
# PreToolUse hook (matchers: Bash, and T3 Code's PR tools), wired at user level by install.sh for
# Claude Code and Codex; both harnesses send the command as `tool_input.command`, the MCP tool's
# name as `tool_name` and its arguments as `tool_input`, and the session's directory as `cwd`.
#
# Runs the review-record check before a PR opens or turns ready, in a repo that follows the
# workflow (it has `docs/agents/review.md`): `gh pr create` checks its body file against HEAD,
# `gh pr ready` checks the PR. T3's `pull_request_create` checks its `body` and `title` against
# HEAD (or against the worktree of its `head` branch), and `pull_request_update` with `ready: true`
# checks the PR. A missing or stale `## Review` record blocks the call with the
# check's own message, so the record is fixed before the PR exists rather than after CI fails.
# A draft opens unchecked: its record is checked when it turns ready. A PR in another repo than
# the checkout's (`gh`'s `--repo`) is left to that repo's CI. A body given inline is
# checked too; one `gh` would write itself (`--fill`, an editor) cannot be read, and is blocked.
# A `git push` of the checked-out branch whose open, ready PR's record would not pass at the pushed
# head is blocked too, so the record names the new reviewed commit before the push lands rather
# than after CI fails. Any other ref, a delete, a dry run, a push with no PR, a draft, or no `gh`
# is let by. A push after a `git commit` (or another command that moves HEAD) in the same call is
# blocked: the hook runs before the commit exists, so it would check the wrong head.

set -euo pipefail
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || { cat >/dev/null; exit 0; }

input="$(mktemp)"
trap 'rm -f "$input"' EXIT
cat >"$input"
here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.."

python3 -I - "$input" "$here" <<'PY'
import json, os, re, subprocess, sys, tempfile
from urllib.parse import unquote
sys.path.insert(0, os.path.join(sys.argv[2], "lib"))
from commands import commands

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""
cwd = data.get("cwd") or os.getcwd()
review = os.path.join(sys.argv[2], "skills", "implement", "scripts", "review.py")


# gh pr create/ready options that take a value, each short name mapped to its long one.
VALUED = {"-t": "--title", "-b": "--body", "-F": "--body-file", "-B": "--base", "-H": "--head",
          "-a": "--assignee", "-l": "--label", "-m": "--milestone", "-p": "--project",
          "-r": "--reviewer", "-R": "--repo", "-T": "--template"}
FLAGS = {"-d": "--draft", "-f": "--fill", "-w": "--web", "-e": "--editor"}
FALSE = {"0", "f", "F", "false", "FALSE", "False"}  # what gh reads as false in --flag=<value>


def origin_repo():
    """The checkout's origin as owner/name, or None."""
    url = subprocess.run(["git", "-C", cwd, "remote", "get-url", "origin"], capture_output=True, text=True).stdout
    return owner_name(url)


def owner_name(repo):
    """The owner/name a remote URL or gh's [HOST/]OWNER/REPO ends in, lowercased, or None."""
    path = unquote(re.split(r"[?#]", repo.strip())[0]).lower()
    found = re.search(r"([^/:]+/[^/]+?)(?:\.git)?/?$", path)
    return found.group(1) if found else None


def another_repo(repo):
    """Whether repo, as gh's --repo takes it, names another repo than the checkout's origin.

    Another repo's PR is not this checkout's to check: its HEAD and worktrees are elsewhere, and
    that repo's own CI checks the record. Only owner/name is compared: a host has many spellings
    (an SSH alias, ssh.github.com, gh's default host), and a same-named repo on another host is
    checked here, which blocks rather than lets an unreviewed PR by. So does a repo the hook
    cannot read, such as one the shell expands from a variable, and any repo when the checkout's
    origin cannot be read."""
    if not repo or "$" in repo or "`" in repo:
        return False
    name, origin = owner_name(repo), origin_repo()
    return None not in (name, origin) and name != origin


def parse(args):
    """The options (by long name) and the positional arguments, as gh reads them."""
    opts, positional, it = {}, [], iter(args)
    for a in it:
        if a == "--":
            positional += list(it)
            break
        # A short option with its value attached, as gh reads `-Rowner/name` and `-R=owner/name`.
        if not a.startswith("--") and len(a) > 2 and a[:2] in VALUED:
            opts[VALUED[a[:2]]] = a[2:].removeprefix("=")
            continue
        # Grouped short flags (`-fRowner/name`) are not unpicked: one that may set the repo makes it
        # unreadable, so the PR is checked.
        if a.startswith("-") and not a.startswith("--") and len(a) > 2 and "R" in a:
            opts["--repo"] = "$"
            continue
        name, eq, value = a.partition("=") if a.startswith("--") else (a, "", "")
        name = VALUED.get(name, FLAGS.get(name, name))
        if name in VALUED.values() or name == "--recover":
            opts[name] = value if eq else next(it, None)
        elif a.startswith("-") and len(a) > 1:
            opts[name] = value not in FALSE if eq else True
        else:
            positional.append(a)
    return opts, positional


def follows_workflow(where):
    top = subprocess.run(["git", "-C", where, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return not top.returncode and os.path.exists(os.path.join(top.stdout.strip(), "docs", "agents", "review.md"))


def check_ready(target, repo):
    """Check the record of the PR that target (a number, URL or branch; None: the branch's) names."""
    # gh takes a PR URL's repo over --repo.
    url = re.match(r"https?://([^/:]+)(?::\d+)?/([^/]+/[^/]+)/pull/\d+", target or "")
    if url:
        repo = "/".join(url.groups())  # HOST/OWNER/REPO, so the lookups stay on the URL's host
    if another_repo(repo):
        return None
    # gh resolves the target to the PR's number.
    view = ["gh", "pr", "view", *([target] if target else []), "--json", "number", "-q", ".number"]
    # The repo the call targets, for both lookups: its own, else GH_REPO, else the checkout's. One
    # the hook cannot read is in doubt, so the PR is looked up in the checkout's repo.
    env = None
    if repo and ("$" in repo or "`" in repo):
        env = {k: v for k, v in os.environ.items() if k != "GH_REPO"}
    elif repo:
        env = {**os.environ, "GH_REPO": repo}
    try:
        resolved = subprocess.run(view, cwd=cwd, capture_output=True, text=True, env=env)
    except FileNotFoundError:
        return None
    number = resolved.stdout.strip()
    if resolved.returncode or not number:
        return None
    return run_check([sys.executable, "-I", review, "check", "--pr", number], cwd, env)


def check_body(body, body_file, title, base, where):
    """Check a PR body about to open, given as text or as a file, against where's HEAD."""
    if body_file is None or body_file == "-":
        fd, body_file = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
    run = [sys.executable, "-I", review, "check", "--body", os.path.join(cwd, body_file)]
    if title:
        run += ["--title", title]
    if base:
        run += ["--base", f"origin/{base}"]
    return run_check(run, where, None)


def run_check(run, where, env):
    result = subprocess.run(run, cwd=where, capture_output=True, text=True, env=env)
    return None if result.returncode == 0 else (result.stderr or result.stdout).strip()


def check(args):
    if not follows_workflow(cwd):
        return None
    sub = args[0]
    opts, positional = parse(args[1:])
    if sub == "ready":
        if opts.get("--undo"):
            return None
        return check_ready(positional[0] if positional else None, opts.get("--repo"))
    if opts.get("--draft") is True or another_repo(opts.get("--repo")):
        return None
    body_file = opts.get("--body-file")
    body = opts.get("--body")
    if body_file is None and body is None:
        return "write the PR body to a file and pass it with --body-file, so its `## Review` record can be checked"
    if (body_file is None or body_file == "-") and body is None:
        return "pass the PR body as a file with --body-file, so its `## Review` record can be checked"
    return check_body(body, body_file, opts.get("--title"), opts.get("--base"), cwd)


def worktree_of(branch):
    """The checkout that has branch checked out, or None."""
    listed = subprocess.run(["git", "-C", cwd, "worktree", "list", "--porcelain", "-z"], capture_output=True)
    path = None
    for line in map(os.fsdecode, listed.stdout.split(b"\0")):
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line == f"branch refs/heads/{branch}":
            return path
    return None


def check_tool(tool, args):
    """T3's pull_request_create, and pull_request_update when it sets ready."""
    if not follows_workflow(cwd):
        return None
    if tool == "update":
        if args.get("ready") is not True:
            return None
        # T3 applies a new title or body before ready, so the check would read the old ones.
        if args.get("body") is not None or args.get("title") is not None:
            return "update the title or body in one pull_request_update call and set ready in the next, so the record checked is the one the PR will have"
        number = args.get("number")
        return check_ready(str(number) if number else None, args.get("repository"))
    if args.get("draft") is True:
        return None
    where, head = cwd, args.get("head")
    if head:
        where = worktree_of(head)
        if where is None:
            return f"check out `{head}` in a worktree first, so its `## Review` record can be checked against it"
    return check_body(args.get("body") or "", None, args.get("title"), args.get("base"), where)


MOVES_HEAD = {"commit", "merge", "rebase", "cherry-pick", "am", "reset", "revert", "pull", "switch", "checkout"}


def git_command(words):
    """The directory a `git [global options] <subcommand> ...` runs in, and its words from the subcommand on."""
    where, rest = cwd, words[1:]
    while rest and rest[0].startswith("-"):
        flag = rest.pop(0)
        if flag in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env") and rest:
            value = rest.pop(0)
            if flag == "-C":
                where = os.path.join(where, value)
    return where, rest


def check_push(words, moved):
    """The problem with a `git [-C dir] push ...` of the checked-out branch, or None. moved: an earlier
    command of the same call may move HEAD."""
    where, rest = git_command(words)
    if not rest or rest[0] != "push" or not follows_workflow(where):
        return None
    positional, args = [], rest[1:]
    while args:
        arg = args.pop(0)
        if arg in ("-d", "--delete", "-n", "--dry-run", "--tags", "--prune"):
            return None
        if arg in ("--repo", "-o", "--push-option", "--receive-pack", "--exec") and args:
            args.pop(0)
        elif not arg.startswith("-"):
            positional.append(arg)
    branch = subprocess.run(["git", "-C", where, "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
    if not branch and moved:
        return "Run this push in its own call: an earlier command in this call moves HEAD off the detached one, so the hook cannot tell which PR's review record to check."
    if not branch:
        return None
    sources = {r.lstrip("+").split(":", 1)[0] for r in positional[1:]}
    every = {"--all", "--branches", "--mirror"} & set(rest)  # these push the checked-out branch too
    if sources and not every and not sources & {"HEAD", branch, f"refs/heads/{branch}"}:
        return None
    try:
        view = subprocess.run(["gh", "pr", "view", "--json", "number,state,isDraft,body,baseRefName,title"],
                              cwd=where, capture_output=True, text=True)
    except FileNotFoundError:
        return None
    if view.returncode:
        return None
    pr = json.loads(view.stdout)
    if pr.get("state") != "OPEN" or pr.get("isDraft"):
        return None
    if moved:
        return (f"Run this push in its own call: PR #{pr['number']}'s review record is checked against the "
                "head the push sends, and a commit made earlier in the same call does not exist yet when it is checked.")
    fd, body_file = tempfile.mkstemp(suffix=".md")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(pr.get("body") or "")
    try:
        problem = run_check([sys.executable, "-I", review, "check", "--body", body_file, "--title", pr.get("title") or "",
                             "--base", f"origin/{pr['baseRefName']}"], where, None)
    finally:
        os.unlink(body_file)
    if problem:
        return (f"PR #{pr['number']}'s record does not pass at the head you push. Run the review round the "
                f"change needs, update the PR body's `## Review` record with `gh pr edit {pr['number']} "
                f"--body-file <file>` (check the file first: `review.py check --body <file>`), then push:\n{problem}")
    return None


tool = re.fullmatch(r"mcp__t3-code__pull_request_(create|update)", data.get("tool_name") or "")
if tool:
    problem = check_tool(tool.group(1), data.get("tool_input") or {})
    if problem:
        print(f"Fix the review record before the PR opens or turns ready:\n{problem}", file=sys.stderr)
        sys.exit(2)

moved = False
for words in commands(command):
    if len(words) >= 3 and words[0] == "gh" and words[1] == "pr" and words[2] in ("create", "ready"):
        problem = check(words[2:])
        if problem:
            print(f"Fix the review record before the PR opens or turns ready:\n{problem}", file=sys.stderr)
            sys.exit(2)
    if words and os.path.basename(words[0]) == "git":
        problem = check_push(words, moved)
        if problem:
            print(problem, file=sys.stderr)
            sys.exit(2)
        rest = git_command(words)[1]
        moved = moved or bool(rest) and rest[0] in MOVES_HEAD
PY
