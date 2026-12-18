#!/usr/bin/env bash
#
# PreToolUse hook (matcher: Bash), wired at user level by install.sh for Claude Code and Codex;
# both harnesses send the command as `tool_input.command`.
#
# Blocks a Python edit script that writes to a file the result of a `.replace(old, new)` on text
# read from a file, when nothing in the script checks the old text is there. `str.replace` returns the
# text unchanged when `old` is missing (a formatter rewrapped the lines, an earlier edit changed
# them), so the script writes the file as it was and the session reports an edit that never
# happened. A replace counts as checked when its old text (the same literal or the same variable)
# appears in an `in` or `not in` test (`assert old in s`, `if old not in s: ...`) or in a
# `.count(`, `.index(` or `.find(` call, anywhere in the script (a helper that asserts its
# argument's count before replacing passes); when the replace is in the body of an `if` that tests
# the text it replaces in; when a later `==` or `!=` compares its result with file text (`assert
# new != s`); or when the old text is a slice or element of the file text itself (`old =
# s[s.index(a):s.index(b)]`) or a regex match in it (`m.group(0)`). Only text read from a file is looked at: a name bound to a `.read()`
# or `.read_text()`, or to an expression over such a name, or the read itself.
#
# Of those unchecked replaces it blocks only one sure to miss: its old text is a literal (or a name,
# or a helper's argument, bound to one), every file the script reads has a literal path that exists
# from the call's directory (after any `cd`), and the old text is in none of those files nor in the
# new text of another replace in the script. An unchecked replace it cannot resolve is let by: the
# check costs an edit script a blocked call only when the edit would really change nothing.
#
# The scripts read are `python`/`python3` given `-c <script>`, or reading the script from stdin
# (`python3 - <<'EOF'`, `python3 <<EOF`); a script file is not read. Commands and heredoc bodies
# come from lib/commands.py.

set -euo pipefail
# Without python3 the check cannot run: let the call by (check-tool-path.sh warns at start).
command -v python3 >/dev/null 2>&1 || { cat >/dev/null; exit 0; }

# Exit 2 blocks the call. Any other failure (no scratch file, a crash on input the parser did not
# foresee) lets it by: a hook that exits 1 only shows the harness an error.
input="$(mktemp 2>/dev/null)" || { cat >/dev/null || true; exit 0; }
trap 'rm -f "$input"' EXIT
cat >"$input" || exit 0
# Most calls hold no replace at all: skip the parse.
grep -q 'replace' "$input" || exit 0

code=0
python3 -I - "$input" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../lib" <<'PY' || code=$?
import ast, json, os, re, sys
sys.path.insert(0, sys.argv[2])
from commands import parts

data = json.loads(open(sys.argv[1], encoding="utf-8").read() or "{}")
command = (data.get("tool_input") or {}).get("command") or ""

PYTHON = re.compile(r"^python(3(\.\d+)?)?$")
VALUED = {"-W", "-X", "-Q"}  # interpreter options whose value is the next word
READS = {"read", "read_text"}
WRITES = {"write", "write_text", "writelines"}
CHECKS = {"count", "index", "find", "rindex", "rfind"}


def scripts(words, docs):
    """The source of the Python script one command runs inline, if any."""
    if not PYTHON.match(os.path.basename(words[0])):
        return
    args = iter(words[1:])
    stdin = True
    for a in args:
        if a == "-c":
            yield next(args, "")
            return
        if a in VALUED:
            next(args, None)
        elif a == "-" or a == "--":
            break
        elif a.startswith("-") and len(a) > 1:
            if a[1] == "c":
                yield a[2:]
                return
            if a[1] == "m":
                return
        else:
            return  # a script file, not read here
    if stdin and docs:
        yield docs[-1].body


def key(node):
    """The old text as written, for matching a check to a replace."""
    if isinstance(node, ast.Constant):
        return ("const", node.value)
    return ("expr", ast.dump(node, annotate_fields=False, include_attributes=False).replace("Load()", ""))


def calls(tree, names):
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr in names]


def is_replace(node):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
        and node.func.attr == "replace" and len(node.args) >= 2


def names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def bound(assign):
    """The names an assignment binds."""
    return set().union(*map(names, getattr(assign, "targets", None) or [assign.target]))


def unchecked(tree):
    """The `.replace(` calls whose result the script writes to a file, on text read from a file,
    that it never checks."""
    nodes = list(ast.walk(tree))
    writes = calls(tree, WRITES)
    if not writes:
        return []
    reads = {id(n) for n in calls(tree, READS)}
    assigns = [n for n in nodes if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign))
               and n.value is not None]
    sent = [m for w in writes for m in [*w.args, *(k.value for k in w.keywords)]]  # what writes write
    text, cut, written = set(), set(), set().union(*map(names, sent))
    returns = [(f.name, r.value) for f in nodes if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
               for r in ast.walk(f) if isinstance(r, ast.Return) and r.value]  # what each function returns

    def from_file(node):
        return any(id(n) in reads or (isinstance(n, ast.Name) and n.id in text) for n in ast.walk(node))

    def is_cut(node):  # a slice or element of file text as read, or a match in it: there by construction
        return (isinstance(node, ast.Subscript) and (id(node.value) in reads or
                                                     isinstance(node.value, ast.Name) and node.value.id in text)) \
            or (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "group" and from_file(node.func.value)) \
            or (isinstance(node, ast.Name) and node.id in cut)

    grew = True
    while grew:  # names bound to file text, and the names a write's text is made from
        grew = False
        for n in assigns:
            new = (bound(n) if from_file(n.value) else set()) - text
            new_cut = (bound(n) if is_cut(n.value) else set()) - cut
            new_written = (names(n.value) if bound(n) & written else set()) - written
            text, cut, written = text | new, cut | new_cut, written | new_written
            grew = grew or bool(new or new_cut or new_written)
        returned = set().union(*(names(r) for f, r in returns if f in written)) - written
        written |= returned  # a helper whose result is written: what it returns is written too
        grew = grew or bool(returned)
    reaches = {id(m) for a in sent for m in ast.walk(a)}
    reaches |= {id(m) for n in assigns if bound(n) & written for m in ast.walk(n.value)}
    reaches |= {id(m) for f, r in returns if f in written for m in ast.walk(r)}

    checked_old, checked = set(), set()
    compared = []  # (line, names) of a compare of file text before against after (`assert new != s`)
    for n in nodes:
        if isinstance(n, ast.Compare):
            operands = [n.left, *n.comparators]
            for i, op in enumerate(n.ops):
                pair = operands[i:i + 2]
                if isinstance(op, (ast.In, ast.NotIn)):
                    checked_old.add(key(operands[i]))
                elif isinstance(op, (ast.Eq, ast.NotEq)) \
                        and all(isinstance(o, ast.Name) and o.id in text for o in pair):
                    compared.append(((n.lineno, n.col_offset), {o.id for o in pair}))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in CHECKS \
                and n.args:
            checked_old.add(key(n.args[0]))
        elif isinstance(n, ast.If):  # a replace in the body of an `if` that tests the text it replaces in
            tested = names(n.test)
            checked |= {id(m) for s in n.body for m in ast.walk(s) if is_replace(m)
                        and isinstance(m.func.value, ast.Name) and m.func.value.id in tested}
    for n in assigns:
        if any(at > (n.end_lineno, n.end_col_offset) and bound(n) & pair for at, pair in compared):
            checked |= {id(m) for m in ast.walk(n.value) if is_replace(m)}
    return [n for n in nodes if is_replace(n) and id(n) in reaches and from_file(n.func.value)
            and not is_cut(n.args[0]) and id(n) not in checked and key(n.args[0]) not in checked_old]


def missing(tree, found, cwd):
    """Of the unchecked replaces, those given a literal old text that no file the script reads holds."""
    nodes = list(ast.walk(tree))
    binds = {}  # name: each value bound to it, None for one not known (a loop target, an unpacking)
    for n in nodes:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                for m in names(t):
                    binds.setdefault(m, []).append(n.value if isinstance(t, ast.Name) else None)
        elif isinstance(n, (ast.AugAssign, ast.For, ast.AsyncFor, ast.comprehension, ast.NamedExpr)):
            for m in names(n.target):
                binds.setdefault(m, []).append(None)
        elif isinstance(n, ast.AnnAssign):
            for m in names(n.target):
                binds.setdefault(m, []).append(n.value)
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            for m in names(n.optional_vars):
                binds.setdefault(m, []).append(n.context_expr if isinstance(n.optional_vars, ast.Name) else None)

    def one(node):  # the one value a name is bound to (followed through names), or the node itself
        seen = set()
        while isinstance(node, ast.Name) and node.id not in seen:
            seen.add(node.id)
            values = binds.get(node.id, [])
            if len(values) != 1 or values[0] is None:
                return None
            node = values[0]
        return None if isinstance(node, ast.Name) else node

    def string(node):
        node = one(node)
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    def path(node):  # the literal path of `<literal>`, `Path(<literal>)` or `open(<literal>, ...)`
        node = one(node)
        if isinstance(node, ast.Call) and node.args and (
                isinstance(node.func, ast.Name) and node.func.id in ("Path", "open")
                or isinstance(node.func, ast.Attribute) and node.func.attr == "Path"):
            return string(node.args[0])
        return string(node)

    texts = []
    for r in calls(tree, READS):
        where = r.func.value
        if r.func.attr == "read":  # open(p).read(), f.read() under `with open(p) as f`, Path(p).open().read()
            where = one(where)
            if isinstance(where, ast.Call) and isinstance(where.func, ast.Attribute) \
                    and where.func.attr == "open":
                where = where.func.value
        name = path(where)
        if name is None:
            return []
        try:
            with open(os.path.join(cwd, os.path.expanduser(name)), encoding="utf-8", errors="replace") as f:
                texts.append(f.read())
        except OSError:  # not there yet, or a directory: another step may make it
            return []
    news = [(id(n), v) for n in nodes if is_replace(n) for v in [string(n.args[1])] if v is not None]

    params, inside = {}, {}  # function name: its parameters; id of a replace: the function holding it
    for f in nodes:
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params[f.name] = [a.arg for a in f.args.posonlyargs + f.args.args]
            inside.update({id(m): f.name for m in ast.walk(f) if is_replace(m)})

    def olds(n):  # each literal old text the replace is given, None for one not known
        old, fn = n.args[0], inside.get(id(n))
        if isinstance(old, ast.Name) and fn in params and old.id in params[fn]:
            i = params[fn].index(old.id)
            for c in nodes:
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == fn:
                    given = [k.value for k in c.keywords if k.arg == old.id] or c.args[i:i + 1]
                    yield from (string(g) for g in given if not isinstance(g, ast.Starred))
            return
        yield string(old)

    def there(n, v):  # in a file, or put there by another replace in the script
        return any(v in t for t in texts) or any(v in t for at, t in news if at != id(n))

    return [n for n in found if any(v and not there(n, v) for v in olds(n))]


cwd = data.get("cwd") or os.getcwd()
dirs = {(): cwd}  # each subshell scope's directory; a scope with no `cd` has its parent's
for words, docs, scope in parts(command):
    here = dirs[max((s for s in dirs if scope[:len(s)] == s), key=len)]
    if words[0] in ("cd", "pushd") and len(words) > 1:
        target = os.path.join(here, os.path.expanduser(words[1]))
        if os.path.isdir(target):
            dirs[scope] = target
        continue
    for source in scripts(words, docs):
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError):
            continue
        found = missing(tree, unchecked(tree), here)
        if not found:
            continue
        first = found[0]
        old = ast.get_source_segment(source, first.args[0]) or ""
        old = " ".join(old.split())
        old = old if len(old) <= 70 else old[:67] + "..."
        print(f"Blocked: this Python script writes a file back after {len(found)} `.replace(` "
              f"call(s) whose old text is not in the file (the first, line {first.lineno}: {old}), "
              "and nothing in the script checks it. A replace whose old text is missing changes "
              "nothing, so the edit would be reported done when it never happened. Read the file "
              "again and use the Edit tool, or assert the old text is in the file before replacing "
              "it (`assert old in s`).", file=sys.stderr)
        sys.exit(2)
PY
[ "$code" -eq 2 ] && exit 2
exit 0
