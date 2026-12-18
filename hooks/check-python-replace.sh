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


def scripts():
    """The source of each Python script the command runs inline."""
    for words, docs, _ in parts(command):
        if not PYTHON.match(os.path.basename(words[0])):
            continue
        args = iter(words[1:])
        stdin = True
        for a in args:
            if a == "-c":
                yield next(args, "")
                stdin = False
                break
            if a in VALUED:
                next(args, None)
            elif a == "-" or a == "--":
                break
            elif a.startswith("-") and len(a) > 1:
                if a[1] == "c":
                    yield a[2:]
                    stdin = False
                    break
                if a[1] == "m":
                    stdin = False
                    break
            else:
                stdin = False  # a script file, not read here
                break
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


def unchecked(source):
    """The `.replace(` calls whose result the script writes to a file, on text read from a file,
    that it never checks."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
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
            new_written |= set().union(*(names(r) for f, r in returns if f in written)) - written
            text, cut, written = text | new, cut | new_cut, written | new_written
            grew = grew or bool(new or new_cut or new_written)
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


for source in scripts():
    found = unchecked(source)
    if found:
        first = found[0]
        old = ast.get_source_segment(source, first.args[0]) or ""
        old = " ".join(old.split())
        old = old if len(old) <= 70 else old[:67] + "..."
        print(f"Blocked: this Python script writes a file back after {len(found)} `.replace(` "
              f"call(s) on its text that nothing checks (the first, line {first.lineno}: {old}). "
              "A replace whose old text is missing changes nothing and fails silently, so the "
              "edit would be reported done when it never happened. Use the Edit tool, or assert "
              "the old text is in the file before replacing it (`assert old in s` or "
              "`assert s.count(old) == 1`).", file=sys.stderr)
        sys.exit(2)
PY
[ "$code" -eq 2 ] && exit 2
exit 0
