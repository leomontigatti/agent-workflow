#!/usr/bin/env python3
"""Lint the shared skills and agent briefs against the rules a shared file must keep.

Usage: python3 -I tests/lint_skills.py [--update-budget [path...]]

Fails (exit 1) when:

- a shared file names a project command (`pnpm`, `uv`, `just`, `vp`, ...);
- a shared file names a project file that `contract.md` does not list;
- a shared file links to a file `contract.md` lists, where it should name it in inline code;
- a relative Markdown link, or its anchor, does not resolve, anywhere in the repo;
- a skill's frontmatter `name:` is not its folder name, which the Skill tool calls it by;
- a skill's frontmatter holds an unquoted value that YAML rejects or cuts short (a `: ` or a ` #`
  inside it, or an indicator character first), which can drop the skill when a harness loads it;
- a shared file mentions an upstream repo (`upstreams/sources.json`, plus the former sources
  listed below);
- a shared file or `contract.md` names a platform the workflow no longer runs on, or one of its
  tools;
- a model id from the `model-ids` block of `agents/models.md`, with or without its provider prefix,
  is written anywhere else in the repo, except `tests/` (fixtures assert on ids) and
  `upstreams/decisions.md` (a log);
- a context load grows past its budget in `tests/context-budget.json`, or has no budget there;
- a shared Markdown file is over `ONE_READ` bytes, except one in `OVER_ONE_READ` that has not
  grown, or one is listed there that fits now.

A shell result over about 7.7 KB comes back with its middle cut out, and a session that reads a
skill with `cat` loses the steps in that middle. `ONE_READ` keeps every shared file one whole
read. `OVER_ONE_READ` holds the files written before that rule at their size until each is split;
a file leaves it when it fits, and none joins it.

A context load is text an agent's window carries. Two kinds are budgeted, in bytes:

- `always`: a skill's description, which every session of every project loads whether or not it fires;
- `on-load`: a whole `SKILL.md` or agent brief, loaded each time it is invoked.

Growth is a decision, so it shows in the PR: `--update-budget` sets the budgets of the files the
branch changed since its merge-base with the remote default branch to their current sizes, or of
the paths it is given, and the diff of `tests/context-budget.json` is the growth a reviewer
weighs. Every other budget stays as it is, so a file that shrank on the default branch is not
lowered inside an unrelated PR; with no git history to read, it rewrites them all. A file with no
budget gets one, and a gone file's budget goes, either way. Shrinking never fails; run
`--update-budget` on the branch that shrank a file to lower its ceiling.

"Shared file" means everything under `skills/` and `agents/`. Paths are checked in inline code and
link targets; commands in inline code and fenced blocks, and the unambiguous ones in prose too.
"""

import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"))
import model_ids  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
BUDGET = os.path.join(ROOT, "tests", "context-budget.json")
SHARED_DIRS = ["skills", "agents"]
INSTALL_ROOT = "~/.agents/workflow/"
MODEL_ID_HOME = os.path.join("agents", "models.md")
ONE_READ = 7000
OVER_ONE_READ = {
    "agents/models.md": 9891,
    "skills/babysit-pr/SKILL.md": 14303,
    "skills/code-review/SKILL.md": 10498,
    "skills/diagnosing-bugs/SKILL.md": 9834,
    "skills/implement-spec/SKILL.md": 11711,
    "skills/pr/SKILL.md": 7985,
    "skills/prototype/UI.md": 8991,
    "skills/retro/SKILL.md": 11006,
    "skills/wayfinder/SKILL.md": 12220,
    "skills/writing-for-agents/SKILL.md": 10856,
}
MODEL_ID_EXEMPT = ("tests" + os.sep, os.path.join("upstreams", "decisions.md"))

# Commands that only exist in some projects. In code they are matched at a command position; in
# prose only the ones that are never an English word.
PROJECT_COMMANDS = ["pnpm", "npm", "npx", "yarn", "bun", "bunx", "uv", "uvx", "vp", "just", "pip",
                    "pipx", "poetry", "make", "cargo", "vitest", "jest", "playwright-cli",
                    "playwright", "drizzle-kit", "tsc", "docker", "odoo", "pytest"]
PROSE_COMMANDS = ["pnpm", "npx", "yarn", "uvx", "vitest", "playwright-cli", "drizzle-kit",
                  "uv run", "vp check", "vp fmt"]

# Former sources that are not watched any more but must not reappear either.
FORMER_UPSTREAMS = ["course-video-manager", "humanlayer", "show-me", "do-work", "dexhorthy"]

# Platforms the workflow ran on once, and their tools: an instruction that names one cannot be
# followed any more.
RETIRED_PLATFORM = re.compile(r"(?<!\w)(T3|t3code|t3_\w+|instabox)(?!\w)")

# Paths that are harness or tool locations, not project files.
ALLOWED_PATHS = {"CLAUDE.md"}

# A bare file name counts when it is written like a project root file: CONTEXT.md, CODING_STANDARDS.md.
ROOT_DOC = re.compile(r"^[A-Z][A-Z0-9_-]*\.md$")
BARE_PROJECT_FILES = {"justfile", "Makefile", "Dockerfile", "package.json", "pyproject.toml"}
REL_PATH = re.compile(r"^\.?[\w-]+(/[\w.*<>{}…-]*)+$")
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
INLINE_CODE = re.compile(r"`([^`\n]+)`")
FENCE = re.compile(r"^\s*(```|~~~)")

problems = []


def report(path, line, msg):
    problems.append(f"{os.path.relpath(path, ROOT)}:{line}: {msg}")


def contract_entries():
    entries = []
    for line in open(os.path.join(ROOT, "contract.md"), encoding="utf-8"):
        if line.startswith("| `"):
            entries.append(line.split("`")[1])
    return entries


def upstream_names():
    data = json.load(open(os.path.join(ROOT, "upstreams", "sources.json"), encoding="utf-8"))
    names = set(FORMER_UPSTREAMS)
    for s in data["sources"]:
        names.add(s["repo"])
        names.add(s["id"])
        owner = s["repo"].split("/")[0]
        if len(owner) > 6:  # a short owner ("cursor") is an ordinary word; the full repo covers it
            names.add(owner)
    return sorted(names)


def split_code(lines):
    """Yield (lineno, text, in_fence) for each line."""
    in_fence = False
    for i, line in enumerate(lines, 1):
        if FENCE.match(line):
            in_fence = not in_fence
            yield i, line, True
            continue
        yield i, line, in_fence


def slug(heading):
    s = heading.strip().lower()
    s = re.sub(r"[`*_]", "", s)
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def anchors(path):
    out, in_fence = set(), False
    for line in open(path, encoding="utf-8"):
        if FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence and line.startswith("#"):
            out.add(slug(line.lstrip("#")))
    return out


def check_links(path, lines):
    base = os.path.dirname(path)
    for i, line, in_fence in split_code(lines):
        if in_fence:
            continue
        for target in LINK.findall(INLINE_CODE.sub("", line)):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                continue
            file_part, _, anchor = target.partition("#")
            dest = os.path.normpath(os.path.join(base, file_part)) if file_part else path
            if not os.path.exists(dest):
                report(path, i, f"broken link: {target}")
            elif anchor and dest.endswith(".md") and anchor not in anchors(dest):
                report(path, i, f"broken anchor: {target}")


def resolves(token, path):
    skill_dir = os.path.join(ROOT, *os.path.relpath(path, ROOT).split(os.sep)[:2])
    if token.startswith(INSTALL_ROOT):
        return os.path.exists(os.path.join(ROOT, token[len(INSTALL_ROOT):]))
    for base in (os.path.dirname(path), skill_dir, os.path.join(ROOT, "skills"), ROOT):
        if os.path.exists(os.path.normpath(os.path.join(base, token))):
            return True
    if "/" not in token:  # a bare name: a file anywhere in the same skill
        return any(token in files for _, _, files in os.walk(skill_dir))
    return False


def in_contract(token, contract):
    for entry in contract:
        if token == entry or fnmatch.fnmatch(token, entry):
            return True
        if entry.endswith("/") and token.startswith(entry):
            return True
        if token.endswith("/") and entry.startswith(token):
            return True
    return False


def check_paths(path, lines, contract):
    for i, line, in_fence in split_code(lines):
        if in_fence:
            continue
        for target in LINK.findall(INLINE_CODE.sub("", line)):
            if in_contract(target.partition("#")[0], contract):
                report(path, i, f"contract file written as a link, name it in inline code: {target}")
        tokens = INLINE_CODE.findall(line) + [t.partition("#")[0] for t in LINK.findall(line)]
        for token in tokens:
            token = token.strip()
            if not token or " " in token or token in ALLOWED_PATHS:
                continue
            if token.startswith(INSTALL_ROOT):
                if "<" not in token and not resolves(token, path):
                    report(path, i, f"installed path not in this repo: {token}")
                continue
            is_path = REL_PATH.match(token) and not re.match(r"^\.?[\w-]+/$", token)
            is_file = ROOT_DOC.match(token) or token in BARE_PROJECT_FILES
            if not (is_path or is_file):
                continue
            if re.search(r"[<{…]", token) and not in_contract(token, contract):
                continue  # a placeholder, not a path
            if in_contract(token, contract) or resolves(token, path):
                continue
            report(path, i, f"project file outside contract.md: {token}")


def check_commands(path, lines):
    code_cmd = re.compile(r"(?:^|[\s;&|(]|\$\()(" + "|".join(map(re.escape, PROJECT_COMMANDS)) + r")(?=\s|$)")
    prose_cmd = re.compile(r"\b(" + "|".join(map(re.escape, PROSE_COMMANDS)) + r")\b")
    for i, line, in_fence in split_code(lines):
        if in_fence:
            for m in code_cmd.finditer(line):
                report(path, i, f"project command in a code block: {m.group(1)}")
            continue
        for code in INLINE_CODE.findall(line):
            for m in code_cmd.finditer(code):
                report(path, i, f"project command in inline code: {m.group(1)}")
        for m in prose_cmd.finditer(INLINE_CODE.sub("", line)):
            report(path, i, f"project command in prose: {m.group(1)}")


def check_upstreams(path, text, names):
    pattern = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, names)) + r")(?![\w-])", re.I)
    for i, line in enumerate(text.splitlines(), 1):
        for m in pattern.finditer(line):
            report(path, i, f"mentions an upstream: {m.group(1)}")


def check_retired(path, text):
    for i, line in enumerate(text.splitlines(), 1):
        for m in RETIRED_PLATFORM.finditer(line):
            report(path, i, f"names a retired platform: {m.group(1)}")


def check_model_ids():
    text = open(os.path.join(ROOT, MODEL_ID_HOME), encoding="utf-8").read()
    ids = [w for full in model_ids.read(text).values() for w in (full, full.partition("/")[2])]
    pattern = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(ids, key=len, reverse=True))) + r")(?![\w-]|\.\w)")
    for path in walk(["."], ("",), hidden=True):
        rel = os.path.relpath(path, ROOT)
        if rel == MODEL_ID_HOME or rel.startswith(MODEL_ID_EXEMPT):
            continue
        try:
            text = open(path, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for m in pattern.finditer(line):
                report(path, i, f"model id outside agents/models.md: {m.group(1)}")


FRONT_NAME = re.compile(r"""^name:\s*(?:"([^"]*)"|'([^']*)'|(\S*?))\s*(?:\s#.*)?$""")


def frontmatter(path):
    """The frontmatter lines of a Markdown file, numbered from its second line, or []."""
    lines = open(path, encoding="utf-8").read().splitlines()
    if lines and lines[0] == "---" and "---" in lines[1:]:
        return list(enumerate(lines[1:lines.index("---", 1)], 2))
    return []


def check_skill_names():
    for d in sorted(os.listdir(os.path.join(ROOT, "skills"))):
        path = os.path.join(ROOT, "skills", d, "SKILL.md")
        if not os.path.isfile(path):
            continue
        for n, line in frontmatter(path):
            m = FRONT_NAME.match(line)
            if m:
                name = next(g for g in m.groups() if g is not None)
                if name != d:
                    report(path, n, f'skill name "{name}" does not match its folder "{d}"')
                break
        else:
            report(path, 1, "skill has no name: line in its frontmatter")


BLOCK_HEADER = re.compile(r"[|>]([1-9][+-]?|[+-][1-9]?)?([ \t]+#.*)?")
PLAIN_UNSAFE = re.compile(r":([ \t]|$)|[ \t]#")
PLAIN_FIRST = re.compile(r"[,\[\]{}#&*!|>%@`]|[-?:]([ \t]|$)")


def check_frontmatter_values():
    """Plain (unquoted) frontmatter values, their continuation lines included, by YAML's rules."""
    for d in sorted(os.listdir(os.path.join(ROOT, "skills"))):
        path = os.path.join(ROOT, "skills", d, "SKILL.md")
        if not os.path.isfile(path):
            continue
        key, plain = None, False
        for n, line in frontmatter(path):
            if line[:1] in " \t":
                bad = plain and not line.lstrip(" \t").startswith("#") and PLAIN_UNSAFE.search(line.rstrip(" \t"))
            else:
                key, sep, value = line.partition(":")
                value = value.strip(" \t")
                plain = (bool(sep) and not line.startswith("#") and value[:1] not in ("", '"', "'")
                         and not BLOCK_HEADER.fullmatch(value))
                bad = plain and (PLAIN_UNSAFE.search(value) or PLAIN_FIRST.match(value))
            if bad:
                report(path, n, f"frontmatter {key}: quote the value; YAML rejects it or cuts it short")


def description(path):
    """The description as written: a frontmatter value with its folded lines."""
    out = None
    for _, line in frontmatter(path):
        if out is None:
            if line.startswith("description:"):
                out = [line[len("description:"):].strip()]
        elif line[:1] in (" ", "\t") or not line.strip():
            out.append(line.strip())  # a folded line, or a blank line inside the scalar
        else:
            break
    return "\n".join(out or []).rstrip("\n")


def context_loads():
    """{"always": {path: bytes}, "on-load": {path: bytes}} for every budgeted file."""
    loads = {"always": {}, "on-load": {}}
    rel = lambda p: os.path.relpath(p, ROOT)
    skills = sorted(os.path.join(ROOT, "skills", d, "SKILL.md")
                    for d in os.listdir(os.path.join(ROOT, "skills")))
    for path in [p for p in skills if os.path.isfile(p)]:
        loads["always"][rel(path)] = len(description(path).encode())
        loads["on-load"][rel(path)] = os.path.getsize(path)
    for name in sorted(os.listdir(os.path.join(ROOT, "agents"))):
        path = os.path.join(ROOT, "agents", name)
        if name.endswith(".md") and os.path.isfile(path):
            loads["on-load"][rel(path)] = os.path.getsize(path)
    return loads


def check_budget(loads):
    try:
        budget = json.load(open(BUDGET, encoding="utf-8"))
    except FileNotFoundError:
        budget = {}
    fix = "if the growth is meant, run tests/lint_skills.py --update-budget and commit the diff"
    for kind, sizes in loads.items():
        allowed = budget.get(kind, {})
        for path, size in sizes.items():
            if path not in allowed:
                report(BUDGET, 1, f"{kind} {path}: {size} bytes and no budget; {fix}")
            elif size > allowed[path]:
                report(os.path.join(ROOT, path), 1,
                       f"{kind} context grew past its budget, {allowed[path]} to {size} bytes; {fix}")
        for path in sorted(set(allowed) - set(sizes)):
            report(BUDGET, 1, f"{kind} {path}: budget for a file that is gone; run --update-budget")


def check_one_read():
    split = "split it by sequence, or move reference behind a pointer, so each file fits one read"
    sizes = {os.path.relpath(p, ROOT): os.path.getsize(p) for p in walk(SHARED_DIRS, (".md",))}
    for rel, size in sizes.items():
        held = OVER_ONE_READ.get(rel)
        if size > ONE_READ and held is None:
            report(os.path.join(ROOT, rel), 1, f"{size} bytes, over the {ONE_READ}-byte one-read cap; {split}")
        elif held is not None and size > held:
            report(os.path.join(ROOT, rel), 1, f"over the one-read cap and grew, {held} to {size} bytes; {split}")
    for rel, held in sorted(OVER_ONE_READ.items()):
        if sizes.get(rel, 0) <= ONE_READ:
            report(os.path.abspath(__file__), 1, f"OVER_ONE_READ lists {rel}, which fits one read now or is gone; remove it")


def changed_paths():
    """Paths the branch changed, committed or not: those that differ both from its merge-base with
    the remote default branch and from that branch's tip, so a merge from it in progress adds
    nothing of its own. None when there is no git history to read."""
    def git(*args):
        try:
            run = subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True)
        except FileNotFoundError:
            return None
        return [p for p in re.split(r"[\0\n]", run.stdout) if p] if run.returncode == 0 else None
    top = git("rev-parse", "--show-toplevel")
    if not top or os.path.realpath(top[0]) != os.path.realpath(ROOT):
        return None
    tip = git("symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    base = tip and git("merge-base", "HEAD", tip[0])
    if not base:
        return None
    since_base = git("diff", "-z", "--name-only", base[0])
    since_tip = git("diff", "-z", "--name-only", tip[0])
    untracked = git("ls-files", "-z", "--others", "--exclude-standard")
    if None in (since_base, since_tip, untracked):
        return None
    return set(since_base) & set(since_tip) | set(untracked)


def scoped_budget(loads, paths):
    """loads, with every budget outside paths kept at its committed value."""
    try:
        budget = json.load(open(BUDGET, encoding="utf-8"))
    except FileNotFoundError:
        return loads
    out = {}
    for kind, sizes in loads.items():
        allowed = budget.get(kind, {})
        out[kind] = {path: size if path in paths or path not in allowed else allowed[path]
                     for path, size in sizes.items()}
    return out


def write_budget(loads):
    # Written whole to this run's own file, then swapped in: an interrupted or concurrent run
    # leaves the old budget or a whole new one, never a partial file.
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(BUDGET), prefix=".context-budget.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(loads, f, indent=2, sort_keys=True)
            f.write("\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, BUDGET)
    except BaseException:
        os.unlink(tmp)
        raise
    for kind, sizes in loads.items():
        print(f"{kind}: {sum(sizes.values())} bytes over {len(sizes)} files")


def walk(dirs, exts, hidden=False):
    for d in dirs:
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, d)):
            dirnames[:] = [n for n in dirnames if n != "__pycache__" and (n != ".git" if hidden else not n.startswith("."))]
            for name in sorted(filenames):
                if name.endswith(exts):
                    yield os.path.join(dirpath, name)


def main():
    if sys.argv[1:2] == ["--update-budget"]:
        loads = context_loads()
        named = {os.path.normpath(p) for p in sys.argv[2:]}
        unknown = sorted(p for p in named if not any(p in sizes for sizes in loads.values()))
        if unknown:
            print(f"--update-budget: no budgeted file at {', '.join(unknown)}; name it from the repo root",
                  file=sys.stderr)
            return 64
        paths = named or changed_paths()
        if paths is None:
            print("--update-budget: no git history of this repo to read, so every budget is rewritten; "
                  "keep only your files' lines in the diff", file=sys.stderr)
        write_budget(loads if paths is None else scoped_budget(loads, paths))
        return 0
    if sys.argv[1:]:
        print("usage: lint_skills.py [--update-budget [path...]]", file=sys.stderr)
        return 64

    contract = contract_entries()
    names = upstream_names()

    for path in walk(["."], (".md",)):
        if f"{os.sep}.git{os.sep}" in path:
            continue
        check_links(path, open(path, encoding="utf-8").read().splitlines())

    contract_path = os.path.join(ROOT, "contract.md")
    check_retired(contract_path, open(contract_path, encoding="utf-8").read())

    for path in walk(SHARED_DIRS, (".md", ".toml", ".yaml", ".yml", ".py", ".sh")):
        text = open(path, encoding="utf-8").read()
        check_upstreams(path, text, names)
        check_retired(path, text)
        if path.endswith(".md"):
            lines = text.splitlines()
            check_paths(path, lines, contract)
            check_commands(path, lines)

    check_model_ids()
    check_skill_names()
    check_frontmatter_values()
    check_budget(context_loads())
    check_one_read()

    for p in problems:
        print(p)
    if problems:
        print(f"\n{len(problems)} problem(s)")
        return 1
    print("lint: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
