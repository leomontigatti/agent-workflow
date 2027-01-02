#!/usr/bin/env python3
"""The review tier of a diff, and the check that a PR records the review its tier needs.

Usage, from a project checkout:
  python3 -I review.py tier [base]          the tier of everything since base (default: the
                                            remote default branch), uncommitted files included,
                                            then each reviewer's model id, reasoning mode and
                                            brief from agents/models.md, per author family
  python3 -I review.py finish <tree>       after receiving the reports for that snapshot
  python3 -I review.py start <claude|codex> [base] [--asked] [--full]
                                            the calls that start that tier's reviewers when
                                            that family wrote the change, one per reviewer, and
                                            the `## Review` record to fill in; pass the base
                                            given to `tier`. Each start over a changed tree is
                                            a new round of the branch: the second and third are
                                            fix rounds, which start correctness and any intent audit,
                                            and a fourth is refused unless the user approved
                                            the fixes it reviews (`--asked`)
  python3 -I review.py check --pr <n>       check PR <n>'s `## Review` record
  python3 -I review.py check --body <file> [--base <ref>] [--title <title>] [--head <ref>]
                                            the same for a body not pushed yet, against HEAD (or
                                            the head ref, checked out or not) and its merge-base
                                            with the remote default branch
  python3 -I review.py check                the same, from PR_BODY, BASE_SHA, HEAD_SHA,
                                            PR_AUTHOR and PR_TITLE in the environment (CI)

The tier comes from the changed paths and the project's `docs/agents/review.md`, whose
`review-paths` block lists them:

    ```review-paths
    full money: ^app/lib/(finances|prices)/
    full migration: ^app/db/migrations/
    quiet: ^\\.coderabbit\\.yaml$
    ```

- `full <area>: <regex>`: a changed path that matches sends the diff to the full tier.
- `quiet: <regex>`: a path that changes no runtime behaviour, beside the defaults below. A diff
  made only of quiet paths keeps the readback alone, and a commit made only of them may follow the
  reviewed one. A path that also matches a `full` line is not quiet for either, and
  a later commit is held to the rules of the reviewed one as well as its own. A later
  change to `docs/agents/review.md` itself is never quiet.

A `readback+correctness` diff of at most 30 changed lines outside the quiet paths is **small**:
`tier` says so, and names the correctness axis alone. The record keeps its readback line, as
`skipped, small diff`, which the check passes with a warning.

The full tier needs correctness from both model families, Opus and Sol; `both-families`, the line
that once turned this on, is still read and changes nothing.

The record is the `pr` skill's `## Review` section: `Tier: <tier>, reviewed <sha>`, then one
`- <axis> (<model>): <outcome>` line per reviewer. The agent writes it, so it proves nothing on its
own; what the check buys is that a skipped review, a lowered tier, or a commit pushed after the
review shows on the PR instead of passing quietly.

A `fix:` PR also keeps its **regression test**: it changes a test file (a path under `test/`,
`tests/`, `__tests__/`, `spec/` or `e2e/`, or named `*.test.*`, `*.spec.*`, `*_test.*` or
`test_*`), or its body says why it has none on a line of its own, `No regression test: <reason>`.
A fix to copy, styling or CI, which no test should assert, takes the line. The check reads the
title only when it has one: `--body` without `--title` skips it.
"""

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib"))
import model_ids  # noqa: E402

TIERS = ["readback", "readback+correctness", "full"]
QUIET_DEFAULT = [r"\.md$", r"^docs/", r"^\.agents/", r"^\.claude/", r"^\.codex/", r"^\.vscode/",
                 r"^\.github/labels\.json$", r"^NOTICE$", r"^LICENSE$"]
SMALL_LINES = 30  # changed lines outside the quiet paths, tests included
HEAVY = {"sol", "opus"}  # the models that may run the correctness axis
MODELS = {"sol", "opus", "terra", "luna", "sonnet"}
LINE = "- <axis> (<model>): <outcome>"
FAMILY = {"astra": "codex", "sol": "codex", "terra": "codex", "luna": "codex", "opus": "claude", "sonnet": "claude"}
FLAGS = {"finish": set(), "tier": set(), "start": {"--asked", "--full"}, "check": {"--pr", "--body", "--base", "--title", "--head"}}
MODELS_MD = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "agents", "models.md")
INSTALLED = "~/.agents/workflow"
AGENTS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "agents")
BRIEFS = {"intent": "skills/code-review/INTENT.md", "readback": "skills/code-review/READBACK.md", "correctness": "skills/code-review/CORRECTNESS.md",
          "standards": "skills/code-review/SKILL.md", "spec": "skills/code-review/SKILL.md"}
AUTHORS = {"claude": "Claude", "codex": "Codex"}
USAGE = ("usage: review.py finish <tree> | tier [base] | start <claude|codex> [base] [--asked] [--full] | "
         "check [--pr <n> | --body <file> [--base <ref>] [--title <title>] [--head <ref>]]")
FIX_TITLE = re.compile(r"^fix(\([^)]*\))?!?:")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|[._-](test|spec)s?\.[^/]+$|(^|/)test_[^/]+$")
NO_TEST = re.compile(r"^No regression test:[ \t]*\S", re.M)
FIX_ROUNDS = 2  # implement REVIEW.md § Fix round: at most twice


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def lines(text):
    return [line for line in text.splitlines() if line]


def load_rules(root):
    path = os.path.join(root, "docs", "agents", "review.md")
    return parse_rules(open(path, encoding="utf-8").read() if os.path.exists(path) else "")


def rules_at(commit):
    """The rules as `commit` has them; the defaults when it has no review.md."""
    if not git("ls-tree", "--full-tree", commit, "docs/agents/review.md"):
        return parse_rules("")
    show = ["git", "show", f"{commit}:docs/agents/review.md"]
    return parse_rules(subprocess.run(show, check=True, capture_output=True, encoding="utf-8").stdout)


def parse_rules(text):
    rules = {"full": [], "quiet": [re.compile(p) for p in QUIET_DEFAULT]}
    block = re.search(r"^```review-paths\n(.*?)^```", text, re.M | re.S)
    if not block:
        return rules
    for raw in block.group(1).splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line == "both-families":
            continue
        elif m := re.match(r"^full\s+([^:]+):\s*(.+)$", line):
            rules["full"].append((m.group(1).strip(), re.compile(m.group(2).strip(), re.I)))
        elif m := re.match(r"^quiet:\s*(.+)$", line):
            rules["quiet"].append(re.compile(m.group(1).strip()))
        else:
            sys.exit(f"review.md review-paths: cannot read line: {line}")
    return rules


def quiet(path, rules):
    return any(p.search(path) for p in rules["quiet"])


def in_full_area(path, rules):
    return any(rx.search(path) for _, rx in rules["full"])


def tier_of(paths, rules):
    reasons = [f"{area}: {p}" for p in paths for area, rx in rules["full"] if rx.search(p)]
    if reasons:
        return "full", reasons
    if paths and all(quiet(p, rules) for p in paths):
        return "readback", []
    return "readback+correctness", []


def small(tier, counts, rules):
    """counts: {path: changed lines, or None for a binary file}. The loud line count of a small diff, else None."""
    loud = [n for path, n in counts.items() if not quiet(path, rules)]
    if tier != "readback+correctness" or None in loud or sum(loud) > SMALL_LINES:
        return None
    return sum(loud)


def requirements(tier, rules):
    """Each requirement is (axis, allowed models or None)."""
    if tier == "full":
        return [("standards", None), ("spec", None), ("correctness", {"sol"}), ("correctness", {"opus"})]
    if tier == "readback+correctness":
        return [("readback", None), ("correctness", HEAVY)]
    return [("readback", None)]


def load_models(text):
    """agents/models.md read into its table rows ({role: (model cell, effort)}) and model ids ({name: id})."""
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 4 and not set(cells[0]) <= set("- "):
            for role in cells[0].split(","):
                rows[role.strip().lower()] = (cells[2], cells[3])
    ids = model_ids.read(text)
    return {"rows": rows, "ids": ids}


def reviewers(needs, author, models):
    """(axis, model id, effort, brief) for each of the needed reviewers, when `author`'s family wrote the change."""
    out = []
    for axis, allowed in needs:
        if axis not in models["rows"]:
            sys.exit(f"agents/models.md has no {axis.capitalize()} row")
        cell, effort = models["rows"][axis]
        if not effort:
            sys.exit(f"agents/models.md: the {axis.capitalize()} row has no effort")
        if allowed and len(allowed) == 1:
            name = next(iter(allowed))
        elif m := re.search(r"(\w+), or (\w+) when Codex wrote it", cell):
            name = (m.group(2) if author == "codex" else m.group(1)).lower()
        else:
            sys.exit(f"agents/models.md: cannot read the {axis.capitalize()} row's model: {cell}")
        if allowed and name not in allowed:
            sys.exit(f"agents/models.md gives {axis} to {name.capitalize()}, which the review record does not accept "
                     f"for it: {' or '.join(sorted(m.capitalize() for m in allowed))}")
        if name not in models["ids"]:
            sys.exit(f"agents/models.md names no id for {name.capitalize()} in its ```model-ids block")
        out.append((axis, models["ids"][name], effort, BRIEFS[axis]))
    return out


def label(req):
    axis, models = req
    return f"{axis} ({' or '.join(sorted(m.capitalize() for m in models))})" if models else axis


def parse_record(body):
    body = body.replace("\r\n", "\n")
    section = re.search(r"^## Review[ \t]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    if not section:
        return None
    head = re.search(r"^Tier:\s*`?(full|readback\+correctness|readback)`?\s*,\s*reviewed\s+`?([0-9a-f]{7,40})`?",
                     section.group(1), re.M | re.I)
    if not head:
        return None
    axes, unread = [], []
    for line in re.findall(r"^[-*]\s+(?:readback|standards|spec|correctness)\s*\(.*$", section.group(1), re.M | re.I):
        if m := re.match(r"^[-*]\s+(readback|standards|spec|correctness)\s*\((\w+)\)\s*:\s*(.*)$", line, re.I):
            axes.append((m.group(1).lower(), m.group(2).lower(), bool(re.match(r"skipped\b", m.group(3).strip(), re.I))))
        elif not re.match(r"^[-*]\s+\w+\s*\(\w+\)", line):
            # Only a model name the parser cannot read: an annotated extra line
            # (`- correctness (Sol), fix round: ...`) stays a note, as it always was.
            unread.append(line)
    return {"intent": bool(re.search(r"^[-*] intent \(Astra\):[ \t]+(?!<outcome>)[^\s]", section.group(1), re.M)),
            "trees": re.findall(r"^Reviewed tree: (.*)$", section.group(1), re.M), "tier": head.group(1).lower(), "reviewed": head.group(2), "axes": axes, "unread": unread}


def check_record(record, changed, later, rules, rebased=None, reviewed_rules=None):
    """later: [(sha, [paths])] of the branch's own commits after the reviewed one, or None.
    rebased: the branch commit that holds the same change as a reviewed commit not on it, or None.
    reviewed_rules: the rules at the reviewed commit, so that a later one cannot exempt itself."""
    derived, reasons = tier_of(changed, rules)
    if record is None:
        need = ", ".join(label(r) for r in requirements(derived, rules))
        return [f"The PR body has no review record. Add `## Review` with `Tier: {derived}, reviewed <sha>` "
                f"and a line per reviewer: {need} (the `pr` skill)."], []
    violations, warnings = [], []
    tier = record["tier"]
    if TIERS.index(tier) < TIERS.index(derived):
        loud = ", ".join(p for p in changed if not quiet(p, rules))
        violations.append(f"The record says tier {tier}, but the diff is {derived}: "
                          f"{'; '.join(reasons) or 'these paths change behaviour: ' + loud}. It needs "
                          f"{', '.join(label(r) for r in requirements(derived, rules))}.")
        tier = derived
    for line in record.get("unread", []):
        violations.append(f"Cannot read the reviewer line `{line}`. Write `{LINE}`, the model one word of "
                          f"{', '.join(sorted(MODELS))}.")
    for axis, model, _ in record["axes"]:
        if model not in MODELS:
            violations.append(f"Unknown model `{model}` on the {axis} line; use one of {', '.join(sorted(MODELS))}.")
    for req in requirements(tier, rules):
        axis, models = req
        hits = [a for a in record["axes"] if a[0] == axis and (models is None or a[1] in models)]
        if not hits:
            violations.append(f"Tier {tier} needs a {label(req)} line in the record, as `{LINE}`.")
        elif all(a[2] for a in hits):
            warnings.append(f"{label(req)} is recorded as skipped.")
    if later is None and rebased:
        violations.append(f"The reviewed commit {record['reviewed']} is not on this branch, but {rebased} holds "
                          f"the same change (a rebase): record `reviewed {rebased}` and update any Reviewed tree line.")
    elif later is None:
        violations.append(f"The reviewed commit {record['reviewed']} is not on this branch. After a rebase, "
                          "record the commit that now holds what was reviewed.")
    else:
        for sha, paths in later:
            loud = [p for p in paths if p == "docs/agents/review.md"
                    or any(not quiet(p, r) or in_full_area(p, r) for r in (rules, reviewed_rules or rules))]
            if loud:
                violations.append(f"Commit {sha} changes {', '.join(loud)} after the reviewed commit "
                                  f"{record['reviewed']}. Run the fix round on `git diff {record['reviewed']}..HEAD` "
                                  "and record the new head.")
    return violations, warnings


def check_regression_test(title, body, changed):
    """The violation of a `fix:` PR that changes no test file and says nothing of why, or None."""
    if not title or not FIX_TITLE.match(title) or any(TEST_PATH.search(p) for p in changed):
        return None
    if NO_TEST.search(body.replace("\r\n", "\n")):
        return None
    return ("a `fix:` PR keeps a regression test that goes red on the bug and green on the fix: add it, "
            "or write why it has none on its own line, `No regression test: <reason>`")


def commits_after(reviewed, base, head):
    try:
        git("merge-base", "--is-ancestor", reviewed, head)
    except subprocess.CalledProcessError:
        return None
    return [(sha[:7], lines(git("diff-tree", "--no-commit-id", "--name-only", "-r", sha)))
            for sha in lines(git("rev-list", "--no-merges", f"{reviewed}..{head}", f"^{base}"))]


def patch_id(old, new):
    diff = subprocess.run(["git", "diff", "--binary", old, new], check=True, capture_output=True).stdout
    out = subprocess.run(["git", "patch-id", "--verbatim"], input=diff, check=True, capture_output=True).stdout
    return out.split()[0] if out.strip() else None


def rebased_copy(reviewed, base, head):
    """The commit of base..head whose change since base is the reviewed commit's change since its own
    branch point, as a rebase leaves it; None when there is none or the reviewed commit is not here."""
    try:
        want = patch_id(git("merge-base", reviewed, base), reviewed)
        for sha in lines(git("rev-list", f"{base}..{head}")):
            if want and patch_id(base, sha) == want:
                return sha[:7]
    except subprocess.CalledProcessError:
        pass
    return None


def default_base():
    try:
        return git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    except subprocess.CalledProcessError:
        return "main"


def line_counts(base):
    """{path: changed lines} of the working tree against its merge-base with base; None for a binary file."""
    counts = {}
    for row in lines(git("diff", "--numstat", "--no-renames", git("merge-base", base, "HEAD"))):
        added, deleted, path = row.split("\t", 2)
        counts[path] = None if added == "-" else int(added) + int(deleted)
    for path in lines(git("ls-files", "--others", "--exclude-standard")):
        try:
            text = open(path, encoding="utf-8").read()
            counts[path] = None if "\0" in text else len(text.splitlines())
        except (UnicodeDecodeError, OSError):
            counts[path] = None
    return counts


def plan(base, rules):
    """The branch's tier, the paths that raised it, its reviewers' requirements and, for a small diff, its line count."""
    paths = sorted(set(lines(git("diff", "--name-only", f"{base}...HEAD")))
                   | set(lines(git("diff", "--name-only", "HEAD")))
                   | set(lines(git("ls-files", "--others", "--exclude-standard"))))
    tier, reasons = tier_of(paths, rules)
    needs = requirements(tier, rules)
    n = small(tier, line_counts(base), rules)
    if n is not None:
        needs = [r for r in needs if r[0] != "readback"]
    with open(MODELS_MD, encoding="utf-8") as f:
        models = load_models(f.read())
    return tier, reasons, needs, n, models


def with_intent(needs, required):
    return needs + [("intent", {"astra"})] if required else needs


def print_tier(base, rules):
    tier, reasons, needs, n, models = plan(base, rules)
    print(f"Tier: {tier}")
    for r in reasons:
        print(f"  {r}")
    if n is not None:
        print(f"Small: {n} changed line{'' if n == 1 else 's'} outside the quiet paths (limit {SMALL_LINES})")
    print(f"Each reviewer's task opens with {INSTALLED}/agents/reviewer.md, then its brief.")
    for author, name in AUTHORS.items():
        print(f"When {name} wrote it:")
        for axis, model_id, effort, brief in reviewers(with_intent(needs, tier == "full" and author == "claude"), author, models):
            print(f"  {axis}: {model_id}, reasoning {effort}, brief {INSTALLED}/{brief}")
    print(f"Start them with `review.py start <claude|codex> {shlex.quote(base)}`, which prints the calls and the record.")
    print("Reviewers: " + ", ".join(label(r) for r in needs))


def native_reviewer(family, model):
    """The reviewer wrapper under agents/<family>/ that runs on the model, or None."""
    folder = os.path.join(AGENTS, family)
    for entry in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not entry.startswith("reviewer"):
            continue
        text = open(os.path.join(folder, entry), encoding="utf-8").read()
        found = re.search(r'^model\s*[:=]\s*"?([\w.-]+)"?\s*$', text, re.M)
        if found and (found.group(1) == model or (family == "claude" and found.group(1) in model)):
            return os.path.splitext(entry)[0]
    return None


def start_call(author, axis, model_id, effort, brief, name, n=1):
    """The one call that starts a reviewer of round n from a session of the author's family, in T3."""
    family = FAMILY[name.lower()]
    model = model_id.partition("/")[2]
    part = f", the {axis.capitalize()} sub-agent" if axis in ("standards", "spec") else ""
    task = ("<the fixes alone, their diff command against the reviewed state, and each earlier finding with its "
            "verb, a decline with its disproof>" if n > 1 else "<the change, its diff command, the spec>")
    if axis == "intent":
        task = "<original request and corrections verbatim, accepted spec, full diff command and verification evidence>"
    prompt = json.dumps(f"Before anything else, read `{INSTALLED}/agents/reviewer.md` and follow it. "
                        f"Your brief is `{INSTALLED}/{brief}`{part}. {task}")
    title = json.dumps(f"Review round {n}: {axis} ({name})")
    agent = native_reviewer(family, model) if family == author else None
    if family == author == "claude":
        kind = f'subagent_type: "{agent}", ' if agent else ""
        return f'Agent({{ description: {title}, {kind}model: "{model}", effort: "{effort}", prompt: {prompt} }})'
    if family == author == "codex":
        kind = f'agent_type: "{agent}", ' if agent else ""
        return (f'Codex agent {{ title: {title}, {kind}model: "{model}", model_reasoning_effort: "{effort}", '
                f'message: {prompt} }}')
    provider, key = ("codex", "reasoningEffort") if family == "codex" else ("claudeAgent", "effort")
    return (f'delegate_task({{ title: {title}, task: {prompt}, mode: "async", target: {{ providerInstanceId: '
            f'"{provider}", model: "{model}", options: {{ {key}: "{effort}" }} }} }})')


def tree_state():
    """Snapshot what reviewers can read without staging anything in the user's index."""
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        def isolated(*args):
            return subprocess.run(["git", *args], env=env, check=True, capture_output=True, text=True).stdout.strip()
        isolated("read-tree", "HEAD")
        isolated("add", "-A", "--", ":/")
        return isolated("write-tree")


def round_file(branch):
    folder = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return os.path.join(folder, "review-rounds", hashlib.sha256(branch.encode()).hexdigest()[:16] + ".json")


def read_round(branch):
    try:
        with open(round_file(branch), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_round(branch, data):
    path = round_file(branch)
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False) as f:
        json.dump(data, f)
    os.replace(f.name, path)


def finish(tree):
    branch = git("branch", "--show-current")
    done = read_round(branch)
    if not tree or tree != done.get("tree") or tree != tree_state():
        sys.exit("The review tree changed or no matching round started. Run review.py start again.")
    save_round(branch, {**done, "finished": True})
    print("Review complete for tree", tree)


def next_round(asked, tier, author, base):
    branch = git("branch", "--show-current")
    if not branch:
        sys.exit("Start the review on the change's branch.")
    done = read_round(branch)
    if not done:
        done = {"rounds": 0, "tier": tier}
    tier = max(tier, done["tier"], key=TIERS.index)
    state = tree_state()
    n = done["rounds"] if done["rounds"] and done.get("tree") == state else done["rounds"] + 1
    if n > max(done["rounds"], FIX_ROUNDS + 1) and not asked:
        sys.exit(f"{FIX_ROUNDS} fix rounds done on {branch}: send the open findings to the user as asks, "
                 "unfixed (implement REVIEW.md § Fix round). When the user approves fixes, review them with "
                 "`review.py start <claude|codex> [base] --asked`; that pass's findings go back to the user unfixed.")
    previous = done.get("previous") if n == done["rounds"] else done.get("tree")
    if done.get("base") != base:
        previous = None
    claude = author == "claude" or done.get("claude", done.get("intent", False))
    data = {"rounds": n, "tree": state, "tier": tier, "base": base, "previous": previous,
            "claude": claude, "intent": tier == "full" and claude}
    if data != {k: v for k, v in done.items() if k != "finished"}:
        save_round(branch, data)
    if previous:
        print(f"Fix diff: git diff {previous} {state}")
    elif n > 1:
        print("No previous snapshot on this base. Use the full diff for fixes.")
    print("Review tree:", state)
    print("After all reports return, run: review.py finish", state)
    return n, tier, state, data["intent"]


def print_start(author, base, rules, asked=False, full=False):
    """The calls that start the round's reviewers, one per reviewer, and the record they fill."""
    tier, _, needs, n, models = plan(base, rules)
    if full:
        tier, needs, n = "full", requirements("full", rules), None
    names = {model_id: name.capitalize() for name, model_id in models["ids"].items()}
    start = git("merge-base", base, "HEAD")
    rnd, highest, tree, intent = next_round(asked, tier, author, start)
    if highest != tier:
        tier, needs, n = highest, requirements(highest, rules), None
    fix = [r for r in requirements(highest, rules) if r[0] == "correctness"]
    if rnd > 1 and fix:
        needs = fix
        print(f"Round {rnd}, a fix round: correctness over the fixes, plus any intent audit.")
    needs = with_intent(needs, intent)
    print(f"Full diff: git diff {start} {tree}")
    print("Start every reviewer in one message, each prompt filled in:")
    for axis, model_id, effort, brief in reviewers(needs, author, models):
        print("  " + start_call(author, axis, model_id, effort, brief, names[model_id], rnd))
    print()
    if rnd > 1:
        print("Reviewed tree: " + tree)
        print("Then update the record: the new reviewed commit, and this round's findings on its lines.")
        return
    print("The PR body's record (the pr skill § Review), with the reviewed commit and each outcome:")
    print("## Review")
    print()
    print(f"Tier: {tier}, reviewed <sha>")
    print("Reviewed tree: " + tree)
    print()
    if n is not None:
        _, model_id, _, _ = reviewers([("readback", None)], author, models)[0]
        print(f"- readback ({names[model_id]}): skipped, small diff")
    for axis, model_id, _, _ in reviewers(needs, author, models):
        print(f"- {axis} ({names[model_id]}): <outcome>")


def run_check(args, rules):
    # Each flag takes the word after it as its value, even one that opens with a dash (a title).
    opts = {args[i]: args[i + 1] for i in range(0, len(args) - 1, 2)}
    if "--pr" in opts:
        n = opts["--pr"]
        pr = json.loads(subprocess.run(["gh", "pr", "view", n, "--json", "body,baseRefName,headRefOid,author,title"],
                                       check=True, capture_output=True, text=True).stdout)
        # The head too: a push or `gh pr update-branch` may not have reached this checkout yet.
        git("fetch", "-q", "origin", pr["baseRefName"], f"pull/{n}/head")
        body, head, author, title = pr["body"], pr["headRefOid"], pr["author"]["login"], pr.get("title")
        base = git("merge-base", f"origin/{pr['baseRefName']}", head)
    elif "--body" in opts:
        # Before a push: the head is the checkout's, and only a Dependabot author skips the check.
        body = open(opts["--body"], encoding="utf-8").read()
        try:
            head, author = git("rev-parse", "--verify", "-q", opts.get("--head", "HEAD") + "^{commit}"), ""
        except subprocess.CalledProcessError:
            print(f"error: {opts.get('--head', 'HEAD')} names no commit here", file=sys.stderr)
            return 1
        title = opts.get("--title")
        base = opts["--base"] if "--base" in opts else git("merge-base", default_base(), head)
    else:
        body, base, head = os.environ.get("PR_BODY"), os.environ.get("BASE_SHA"), os.environ.get("HEAD_SHA")
        author, title = os.environ.get("PR_AUTHOR", ""), os.environ.get("PR_TITLE")
        if None in (body, base, head):
            sys.exit("set PR_BODY, BASE_SHA and HEAD_SHA, or pass --pr <n> or --body <file>")
    if author in ("dependabot[bot]", "app/dependabot"):
        print("Dependabot PR: no review record expected.")
        return 0
    record = parse_record(body)
    changed = lines(git("diff", "--name-only", f"{base}...{head}"))
    later = commits_after(record["reviewed"], base, head) if record else []
    rebased = rebased_copy(record["reviewed"], base, head) if later is None else None
    reviewed_rules = rules_at(record["reviewed"]) if later else None
    violations, warnings = check_record(record, changed, later, rules, rebased, reviewed_rules)
    if record and later is not None:
        trees = record["trees"]
        actual = git("rev-parse", record["reviewed"] + "^{tree}")
        if trees and trees != [actual]:
            violations.append("Reviewed tree does not match the named commit. Review the new tree.")
    if "--body" in opts and record and later is not None:
        branch = opts.get("--head", "HEAD").removeprefix("refs/heads/").removeprefix("refs/remotes/origin/")
        if branch == "HEAD":
            branch = git("branch", "--show-current")
        done = read_round(branch)
        if "tree" in done:
            if done["intent"] and not record["intent"]:
                violations.append("Record the intent (Astra) audit outcome or why it was unavailable.")
            if not done.get("finished") or not trees:
                violations.append("Finish the matching review and include its Reviewed tree line.")
            elif actual != done["tree"]:
                point = git("merge-base", base, record["reviewed"])
                original = patch_id(done["base"], done["tree"]) if point != done["base"] else None
                if not original or original != patch_id(point, actual):
                    paths = git("diff", "--name-only", done["tree"], actual)
                    violations.append(f"Changes since the completed review require another round: {paths}")
    regression = check_regression_test(title, body, changed)
    if regression:
        violations.append(regression)
    gha = os.environ.get("GITHUB_ACTIONS") == "true"
    for w in warnings:
        print(("::warning::" if gha else "warning: ") + w)
    for v in violations:
        print(("::error::" if gha else "error: ") + v, file=sys.stderr)
    if not violations:
        print("review record: ok")
    return 1 if violations else 0


def main(argv):
    if not argv or argv[0] not in ("tier", "start", "finish", "check"):
        sys.exit(__doc__)
    values = {i + 1 for i, a in enumerate(argv) if i and a == "--title"}  # a title may open with a dash
    unknown = [a for i, a in enumerate(argv[1:], 1)
               if i not in values and a.startswith("-") and a not in FLAGS[argv[0]]]
    if unknown:
        print(f"{USAGE} (unknown option {unknown[0]})", file=sys.stderr)
        return 2
    if argv[0] == "start" and (len(argv) < 2 or argv[1] not in AUTHORS):
        print(f"{USAGE} (start needs the author's family: claude or codex)", file=sys.stderr)
        return 2
    try:
        top = git("rev-parse", "--show-toplevel")
    except subprocess.CalledProcessError:
        print("review.py runs inside the project's checkout: cd into it first", file=sys.stderr)
        return 2
    if argv[0] == "finish":
        if len(argv) != 2:
            sys.exit(USAGE)
        finish(argv[1])
        return 0
    rules = load_rules(top)
    if argv[0] == "tier":
        print_tier(argv[1] if len(argv) > 1 else default_base(), rules)
        return 0
    if argv[0] == "start":
        args = [a for a in argv[2:] if a not in FLAGS["start"]]
        print_start(argv[1], args[0] if args else default_base(), rules, "--asked" in argv[2:], "--full" in argv[2:])
        return 0
    return run_check(argv[1:], rules)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
