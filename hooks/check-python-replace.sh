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
# Of those unchecked replaces it blocks only one sure to miss, so a blocked call costs an edit
# script something only when its edit would change nothing. The script reads one regular file, by a
# literal path from the call's directory (after any `cd`), as UTF-8; its text is bound only to the
# read or to replaces on it; and the shell leaves the script as written. The hook then runs the
# script's replaces on that text in order (a helper's at each call, given that call's literals), and
# blocks one whose literal old text is in no text any replace before it could have made. Any value
# it cannot resolve, and any replace in a loop, stops the run there. A script that writes before its
# read, rebinds the text to anything else, or follows a command that may change files (any but `cd`
# and a few read-only ones) is let by whole.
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
    """The source of the Python script one command runs inline, if any, and whether the shell
    surely left it as written: a `-c` script holding no `$`, backquote or backslash, in a command
    with no `$'...'` quote; a heredoc quoted or holding nothing the shell expands."""
    if not PYTHON.match(os.path.basename(words[0])):
        return
    args = iter(words[1:])
    stdin = True
    for a in args:
        if a == "-c":
            source = next(args, "")
            yield source, not any(c in source for c in "$`\\") and "$'" not in command
            return
        if a in VALUED:
            next(args, None)
        elif a == "-" or a == "--":
            break
        elif a.startswith("-") and len(a) > 1:
            if a[1] == "c":
                yield a[2:], not any(c in a[2:] for c in "$`\\") and "$'" not in command
                return
            if a[1] == "m":
                return
        else:
            return  # a script file, not read here
    if stdin and docs:
        yield docs[-1].body, docs[-1].literal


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


def resolve(tree):
    """Helpers to resolve a name to the one literal bound to it, for `missing`."""
    binds = {}  # name: each value bound to it, None for one not known (a loop target, an unpacking)
    for n in ast.walk(tree):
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
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            for a in n.args.posonlyargs + n.args.args + n.args.kwonlyargs:
                binds.setdefault(a.arg, []).append(None)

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

    return binds, one, string


def utf8(node, string):  # no argument but a UTF-8 encoding: Python decodes it the way this hook does
    keywords = {k.arg: k.value for k in node.keywords}
    return all(k == "encoding" and (string(v) or "").lower().replace("-", "") == "utf8"
               for k, v in keywords.items())


def missing(tree, found, cwd):
    """Of the unchecked replaces, those sure to miss: run in order on the one file the script
    reads, a literal old text that is in no text the replaces before it could have made."""
    nodes = list(ast.walk(tree))
    if not found or len(nodes) > 20_000:  # a script that long is let by rather than slow
        return []
    binds, one, string = resolve(tree)

    def path(node):  # the literal path of `<literal>`, `Path(<literal>, ...)` or `open(<literal>)`
        node = one(node)
        if isinstance(node, ast.Call) and node.args and not node.keywords and (
                isinstance(node.func, ast.Name) and node.func.id == "Path"
                or isinstance(node.func, ast.Attribute) and node.func.attr == "Path"):
            parts_ = [string(a) for a in node.args]
            return None if None in parts_ else os.path.join(*parts_)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open" \
                and node.args and utf8(node, string) \
                and all(string(m) in ("r", "rt") for m in node.args[1:2]) and len(node.args) <= 2:
            return string(node.args[0])
        return string(node)

    reads, paths = calls(tree, READS), set()
    for r in reads:
        if r.args or not utf8(r, string):
            return []
        where = r.func.value
        if r.func.attr == "read":  # open(p).read(), f.read() under `with open(p) as f`, Path(p).open().read()
            where = one(where)
            if isinstance(where, ast.Call) and isinstance(where.func, ast.Attribute) \
                    and where.func.attr == "open" and len(where.args) <= 1 and utf8(where, string) \
                    and all(string(m) in ("r", "rt") for m in where.args):
                where = where.func.value
            elif not (isinstance(where, ast.Call) and isinstance(where.func, ast.Name) and where.func.id == "open"):
                return []
        name = path(where)
        if name is None:
            return []
        try:  # the OS resolves a path in the script physically
            paths.add(os.path.realpath(os.path.join(cwd, os.path.expanduser(name))))
        except (ValueError, UnicodeError, OSError):
            return []
    if len(paths) != 1:  # several files: which text a replace runs on is not followed
        return []
    def end(node):
        return (node.end_lineno, node.end_col_offset)
    read_at = max(end(r) for r in reads)
    if any(end(w) < read_at for w in calls(tree, WRITES)):
        return []  # a write before the read may make the text the replace looks for
    file = paths.pop()
    try:  # a regular file only: a FIFO would hang the read
        if not os.path.isfile(file) or os.path.getsize(file) > 5_000_000:
            return []
        with open(file, encoding="utf-8") as f:
            start = f.read()
    except (OSError, UnicodeDecodeError, ValueError):
        return []

    # The file text's names, bound only to a read, another such name or a replace chain on one:
    # text transformed any other way (`.upper()`, a split, a slice) is not followed.
    def base(node):
        while is_replace(node):
            node = node.func.value
        return node
    read_ids = {id(r) for r in reads}
    assigns = [n for n in nodes if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and n.value is not None]
    text, grew = set(), True
    while grew:
        grew = False
        for n in assigns:
            b = base(n.value)
            if not isinstance(n, ast.AugAssign) and (id(b) in read_ids or isinstance(b, ast.Name) and b.id in text):
                new = {t.id for t in getattr(n, "targets", None) or [n.target] if isinstance(t, ast.Name)} - text
                text, grew = text | new, grew or bool(new)
    first_read = min(end(r) for r in reads)
    for n in assigns:
        targets = set().union(*map(names, getattr(n, "targets", None) or [n.target]))
        b = base(n.value)
        direct = id(b) in read_ids or isinstance(b, ast.Name) and b.id in text
        mentions = names(n.value) & text or any(id(m) in read_ids for m in ast.walk(n.value))
        if targets & text and (isinstance(n, ast.AugAssign) or not direct and (mentions or end(n) > first_read)):
            return []  # file text rebound to something not followed

    def on_text(r):
        b = base(r.func.value)
        return id(b) in read_ids or isinstance(b, ast.Name) and b.id in text

    looped = {id(m) for n in nodes if isinstance(n, (ast.For, ast.AsyncFor, ast.While, ast.comprehension))
              for part in ([n.iter, n.target] if isinstance(n, ast.comprehension) else n.body + n.orelse)
              for m in ast.walk(part)}  # run more than once: their order is not followed
    looped |= {id(m) for n in nodes if isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp))
               for m in ast.walk(n)}

    funcs = {f.name: f for f in nodes if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
    inside = {}
    for f in funcs.values():
        inside.update({id(m): f for m in ast.walk(f) if is_replace(m)})

    # Each replace on file text runs, in order, as (where, replace, old, new, count); None for a
    # value not known. A helper's replace runs at each call of the helper, given that call's values.
    steps = []
    for r in (n for n in nodes if is_replace(n) and on_text(n)):
        f = inside.get(id(r))
        count = r.args[2].value if len(r.args) > 2 and isinstance(r.args[2], ast.Constant) \
            and isinstance(r.args[2].value, int) else (-1 if len(r.args) < 3 else None)
        if f is None:
            known = id(r) not in looped
            steps.append((end(r), r, string(r.args[0]) if known else None, string(r.args[1]), count))
            continue
        params = [a.arg for a in f.args.posonlyargs + f.args.args]
        rebound = {m.id for b in f.body for m in ast.walk(b) if isinstance(m, ast.Name)
                   and isinstance(m.ctx, ast.Store)}
        sites = [c for c in nodes if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == f.name]
        if not sites:
            steps.append((end(r), r, None, None, count))
        for c in sites:
            def value(arg):
                if isinstance(arg, ast.Name) and arg.id in params:
                    if arg.id in rebound or any(isinstance(a, ast.Starred) for a in c.args):
                        return None
                    i = params.index(arg.id)
                    given = [k.value for k in c.keywords if k.arg == arg.id] or c.args[i:i + 1]
                    return string(given[0]) if given else None
                return None if isinstance(arg, ast.Name) and arg.id in rebound else string(arg)
            known = id(c) not in looped and id(r) not in looped
            steps.append((end(c), r, value(r.args[0]) if known else None, value(r.args[1]), count))
    steps.sort(key=lambda s: s[0])

    sure, seen, known = set(), {start}, True
    for _, r, old, new, count in steps:
        if old is None:
            known = False
        elif known and old and not any(old in t for t in seen):
            sure.add(id(r))
        if not known or new is None or count is None or len(seen) > 64:
            known = False
            continue
        seen |= {t.replace(old, new, count) for t in seen}
    return [n for n in found if id(n) in sure]


# Read-only commands a script's file may follow in the same call; any other command before the
# script (or a redirect to a file) may change what it reads, so the script is let by.
QUIET = {"cd", "ls", "cat", "head", "tail", "grep", "rg", "wc", "echo", "pwd", "true", "sed",
         "git", "diff", "test", "["}
QUIET_GIT = {"status", "diff", "log", "show", "rev-parse", "branch", "ls-files", "grep", "fetch"}


def quiet(words):
    if words[0] not in QUIET or any(re.match(r"^\d*>", w) and not w.endswith("/dev/null") for w in words) \
            or any("$(" in w or "`" in w for w in words):
        return False
    if words[0] == "sed":  # only `sed -n <lines>p <files>`: a sed script can write files too
        rest = words[1:]
        return len(rest) >= 2 and rest[0] == "-n" and re.fullmatch(r"\$?\d*(,(\d+|\$))?p", rest[1]) is not None \
            and not any(w.startswith("-") for w in rest[2:])
    if words[0] == "git":
        return any(w in QUIET_GIT for w in words[1:])
    return True


cwd = data.get("cwd") or os.getcwd()
dirs = {(): cwd}  # each subshell scope's directory; a scope with no `cd` has its parent's
changed = False  # a command before this one may have changed a file, or the directory is unsure
for words, docs, scope in parts(command):
    here = dirs[max((s for s in dirs if scope[:len(s)] == s), key=len)]
    if words[0] == "cd" and len(words) == 2:
        target = os.path.normpath(os.path.join(here, os.path.expanduser(words[1])))  # logically, as Bash's cd does
        if os.path.isdir(target):
            dirs[scope] = target
        else:
            changed = True
        continue
    sources = list(scripts(words, docs))
    for source, literal in sources:
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError):
            continue
        found = unchecked(tree)
        if not literal or changed:
            continue
        found = missing(tree, found, here)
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
    if sources or not quiet(words):
        changed = True
PY
[ "$code" -eq 2 ] && exit 2
exit 0
