#!/usr/bin/env python3
"""Lint the shared skills and agent briefs against the rules a shared file must keep.

Usage: python3 -I tests/lint_skills.py [--update-budget [path...] | --project <dir>]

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
- a model id from the `model-ids` block of `agents/models.md`, with or without its provider prefix,
  is written anywhere else in the repo, except `tests/` (fixtures assert on ids),
  `upstreams/decisions.md` (a log) and `agents/codex/`, whose wrappers must each name an id the
  block holds;
- a context load grows past its budget in `tests/context-budget/`, or has no budget there;
- the root `AGENTS.md` holds no implement route (below).

`--project <dir>` runs only the project check: the root `AGENTS.md` of `<dir>` must hold the
implement route `contract.md` requires, a list item or paragraph that tells a session to use the
`implement` skill for a code change. It matches `use the `implement` skill` (or run, load,
invoke, and one word may stand before the name) or `call the Skill tool with "implement"`, not
after not, never or n't, in an item that also says change, fix or feature, outside fences and
HTML comments, so a mention of the skill's `THREADS.md` alone does not count. Without `--project`
the lint runs it on this repo's own `AGENTS.md`. The project check also fails an `AGENTS.md` that
names the shared merge grant's file in any words but the line `contract.md` gives.

A context load is text an agent's window carries. Two kinds are budgeted, in bytes, in one file
per budgeted path (`tests/context-budget/<path>.json`), so two branches that grow different files
change different budget files:

- `always`: a skill's or agent wrapper's description, which every session of every project
  loads whether or not it fires;
- `on-load`: a whole `SKILL.md` or agent brief, loaded each time it is invoked.

Growth is a decision, so it shows in the PR: `--update-budget` sets the budgets of the files the
branch changed since its merge-base with the remote default branch to their current sizes, or of
the paths it is given, and the diff under `tests/context-budget/` is the growth a reviewer
weighs. Every other budget stays as it is, so a file that shrank on the default branch is not
lowered inside an unrelated PR; with no git history to read, it rewrites them all. A file with no
budget gets one, and a gone file's budget goes, either way. Shrinking never fails; run
`--update-budget` on the branch that shrank a file to lower its ceiling.

"Shared file" means everything under `skills/` and `agents/`. Paths are checked in inline code and
link targets; commands in inline code and fenced blocks, and the unambiguous ones in prose too.
"""

import contextlib
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lib"))
import model_ids  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
BUDGET = os.path.join(ROOT, "tests", "context-budget")
SHARED_DIRS = ["skills", "agents"]
INSTALL_ROOT = "~/.agents/workflow/"
MODEL_ID_HOME = os.path.join("agents", "models.md")
# agents/codex/ repeats its row's id because Codex reads a wrapper's model nowhere else; each
# one is checked against the block instead.
MODEL_ID_EXEMPT = ("tests" + os.sep, os.path.join("upstreams", "decisions.md"), os.path.join("agents", "codex") + os.sep)

# Commands that only exist in some projects. In code they are matched at a command position; in
# prose only the ones that are never an English word.
PROJECT_COMMANDS = ["pnpm", "npm", "npx", "yarn", "bun", "bunx", "uv", "uvx", "vp", "just", "pip",
                    "pipx", "poetry", "make", "cargo", "vitest", "jest", "playwright-cli",
                    "playwright", "drizzle-kit", "tsc", "docker", "odoo", "pytest"]
PROSE_COMMANDS = ["pnpm", "npx", "yarn", "uvx", "vitest", "playwright-cli", "drizzle-kit",
                  "uv run", "vp check", "vp fmt"]

# Former sources that are not watched any more but must not reappear either.
FORMER_UPSTREAMS = ["course-video-manager", "humanlayer", "show-me", "do-work", "dexhorthy"]

# Paths that are harness or tool locations, not project files.
ALLOWED_PATHS = {"CLAUDE.md", "pingdotgg/t3code"}

# A bare file name counts when it is written like a project root file: CONTEXT.md, CODING_STANDARDS.md.
ROOT_DOC = re.compile(r"^[A-Z][A-Z0-9_-]*\.md$")
BARE_PROJECT_FILES = {"justfile", "Makefile", "Dockerfile", "package.json", "pyproject.toml"}
REL_PATH = re.compile(r"^\.?[\w-]+(/[\w.*<>{}…-]*)+$")
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
INLINE_CODE = re.compile(r"`([^`\n]+)`")
FENCE = re.compile(r"^\s*(```|~~~)")

# The implement route: a session that never loads `implement` skips the whole workflow, and no
# other shared step decides to load it.
ROUTE_NAMES_SKILL = re.compile(r"(?<!\bnot\s)(?<!\bnever\s)(?<!n't\s)"
                               r'\b(?:(?:use|run|load|invoke)\s+the\s+(?:\w+\s+)?`implement`\s+skill\b(?!\')'
                               r'|call\s+the\s+Skill\s+tool\s+with\s+"implement")', re.I)
GRANT_FILE = "MERGE-GRANT.md"
GRANT_LINE = re.compile(r'"(\*\*Merging\*\* follows [^"]*' + re.escape(GRANT_FILE) + r'[^"]*)"')
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
ROUTE_NAMES_CHANGE = re.compile(r"\b(change|fix|feature)", re.I)
ITEM_START = re.compile(r"^\s*([-*+]|\d+[.)]|#+)\s")

problems = []


def report(path, line, msg):
    problems.append(f"{os.path.relpath(path, ROOT)}:{line}: {msg}")


def contract_entries():
    entries = []
    for line in open(os.path.join(ROOT, "contract.md"), encoding="utf-8"):
        if line.startswith("| `"):
            entries.append(line.split("`")[1])
    return entries


def blocks(text):
    """Yield each paragraph or list item outside fences and HTML comments, its whitespace collapsed."""
    prose = "\n".join("" if in_fence else line for _, line, in_fence in split_code(text.splitlines()))
    parts = []
    for line in HTML_COMMENT.sub("", prose).splitlines() + [""]:
        if parts and (not line.strip() or ITEM_START.match(line)):
            yield " ".join(" ".join(parts).split())
            parts = []
        if line.strip():
            parts.append(line)


def implement_route_problem(agents_md):
    """The problem with a project's root AGENTS.md as the contract's implement route, or None."""
    if not os.path.isfile(agents_md):
        return "no AGENTS.md at the project root"
    for text in blocks(open(agents_md, encoding="utf-8").read()):
        if ROUTE_NAMES_SKILL.search(text) and ROUTE_NAMES_CHANGE.search(text):
            return None
    return ("no implement route: a line that sends a code change through the `implement` skill "
            "(contract.md, the AGENTS.md row)")


def merge_grant_problem(agents_md):
    """The problem with how a project's root AGENTS.md adopts the shared merge grant, or None."""
    want = GRANT_LINE.search(open(os.path.join(ROOT, "contract.md"), encoding="utf-8").read()).group(1)
    for text in blocks(open(agents_md, encoding="utf-8").read()):
        if GRANT_FILE in text and ITEM_START.sub("", text) != want:
            return ("the merge grant is not adopted in contract.md's words (the AGENTS.md row); an exception "
                    f"is an item of its own below the line. Want: {want}")
    return None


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


def check_model_ids():
    text = open(os.path.join(ROOT, MODEL_ID_HOME), encoding="utf-8").read()
    named = model_ids.read(text)
    ids = [w for full in named.values() for w in (full, full.partition("/")[2])]
    for path in walk([os.path.join("agents", "codex")], (".toml",)):
        wrapper = tomllib.load(open(path, "rb"))
        model = wrapper.get("model", "")
        if model not in ids:
            report(path, 1, f"model {model!r} is not an id in the model-ids block of agents/models.md")
            continue
        # The model a wrapper is for: its name's suffix (reviewer-terra), else the one its
        # description runs it "on" (on Sol).
        suffix = wrapper.get("name", "").rpartition("-")[2]
        said = [n for n in named if n.lower() == suffix.lower()] or \
            [n for n in named if re.search(rf"\bon {re.escape(n)}\b", wrapper.get("description", ""), re.I)]
        if len(said) == 1 and model not in (named[said[0]], named[said[0]].partition("/")[2]):
            report(path, 1, f"model {model!r} is not {said[0].capitalize()}'s id, the model this wrapper is for")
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
    """The description as written: a TOML string, or a frontmatter value with its folded lines."""
    if path.endswith(".toml"):
        return tomllib.load(open(path, "rb")).get("description", "")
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
    for harness, ext in (("claude", ".md"), ("codex", ".toml")):
        for path in walk([os.path.join("agents", harness)], (ext,)):
            loads["always"][rel(path)] = len(description(path).encode())
    for name in sorted(os.listdir(os.path.join(ROOT, "agents"))):
        path = os.path.join(ROOT, "agents", name)
        if name.endswith(".md") and os.path.isfile(path):
            loads["on-load"][rel(path)] = os.path.getsize(path)
    return loads


def budget_file(path):
    return os.path.join(BUDGET, path + ".json")


def read_budget():
    """{"always": {path: bytes}, "on-load": {path: bytes}} from the budget files."""
    budget = {}
    for dirpath, _, filenames in os.walk(BUDGET):
        for name in filenames:
            if not name.endswith(".json"):
                continue
            file = os.path.join(dirpath, name)
            path = os.path.relpath(file, BUDGET)[:-len(".json")]
            for kind, size in json.load(open(file, encoding="utf-8")).items():
                budget.setdefault(kind, {})[path] = size
    return budget


def check_budget(loads):
    budget = read_budget()
    fix = "if the growth is meant, run tests/lint_skills.py --update-budget and commit the diff"
    for kind, sizes in loads.items():
        allowed = budget.get(kind, {})
        for path, size in sizes.items():
            if path not in allowed:
                report(budget_file(path), 1, f"{kind} {path}: {size} bytes and no budget; {fix}")
            elif size > allowed[path]:
                report(os.path.join(ROOT, path), 1,
                       f"{kind} context grew past its budget, {allowed[path]} to {size} bytes; {fix}")
        for path in sorted(set(allowed) - set(sizes)):
            report(budget_file(path), 1, f"{kind} {path}: budget for a file that is gone; run --update-budget")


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
    budget = read_budget()
    out = {}
    for kind, sizes in loads.items():
        allowed = budget.get(kind, {})
        out[kind] = {path: size if path in paths or path not in allowed else allowed[path]
                     for path, size in sizes.items()}
    return out


def write_budget(loads):
    """One file per budgeted path, so two branches that grow different files touch different
    files. Only a file whose budget changed is written; a gone file's budget is removed."""
    entries = {}
    for kind, sizes in loads.items():
        for path, size in sizes.items():
            entries.setdefault(path, {})[kind] = size
    for path, entry in entries.items():
        file = budget_file(path)
        text = json.dumps(entry, indent=2, sort_keys=True) + "\n"
        try:
            if json.load(open(file, encoding="utf-8")) == entry:
                continue
        except FileNotFoundError:
            os.makedirs(os.path.dirname(file), exist_ok=True)
        except ValueError:
            pass  # a malformed file is rewritten whole
        # Written whole to this run's own file, then swapped in: an interrupted or concurrent run
        # leaves the old budget or a whole new one, never a partial file.
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(file), prefix=".budget.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.chmod(tmp, 0o644)
            os.replace(tmp, file)
        except BaseException:
            os.unlink(tmp)
            raise
    # A concurrent run may remove the same gone budget or empty directory first.
    for dirpath, _, filenames in os.walk(BUDGET, topdown=False):
        for name in filenames:
            file = os.path.join(dirpath, name)
            if name.endswith(".json") and os.path.relpath(file, BUDGET)[:-len(".json")] not in entries:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(file)
        if dirpath != BUDGET:
            with contextlib.suppress(OSError):
                os.rmdir(dirpath)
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
                  "keep only your files' budgets in the diff", file=sys.stderr)
        write_budget(loads if paths is None else scoped_budget(loads, paths))
        return 0
    if sys.argv[1:2] == ["--project"] and len(sys.argv) == 3:
        agents_md = os.path.join(sys.argv[2], "AGENTS.md")
        problem = implement_route_problem(agents_md) or merge_grant_problem(agents_md)
        print(f"{agents_md}: {problem}" if problem else "project: ok")
        return 1 if problem else 0
    if sys.argv[1:]:
        print("usage: lint_skills.py [--update-budget [path...] | --project <dir>]", file=sys.stderr)
        return 64

    contract = contract_entries()
    names = upstream_names()

    for path in walk(["."], (".md",)):
        if f"{os.sep}.git{os.sep}" in path:
            continue
        check_links(path, open(path, encoding="utf-8").read().splitlines())


    for path in walk(SHARED_DIRS, (".md", ".toml", ".yaml", ".yml", ".py", ".sh")):
        text = open(path, encoding="utf-8").read()
        check_upstreams(path, text, names)
        if path.endswith(".md"):
            lines = text.splitlines()
            check_paths(path, lines, contract)
            check_commands(path, lines)

    check_model_ids()
    check_skill_names()
    check_frontmatter_values()
    check_budget(context_loads())
    route = implement_route_problem(os.path.join(ROOT, "AGENTS.md"))
    if route:
        problems.append(f"AGENTS.md: {route}")

    for p in problems:
        print(p)
    if problems:
        print(f"\n{len(problems)} problem(s)")
        return 1
    print("lint: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
