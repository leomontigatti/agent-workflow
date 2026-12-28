"""Where each git command of a shell line runs, for the PreToolUse hooks that spare a throwaway
checkout.

walk(text, cwd) yields each simple command's words with its Place: the directory the line's `cd`s
lead to, and whether that is certain; within() and pointed() add git's own options.
scratch(path) says whether a path is under the temp folder or `~/.cache/agent-scratch/`, by real
path. A Place is certain only when each `cd` before the
command surely ran, in the same shell, to a directory that is there now; the hooks spare nothing
on an uncertain one, so every rule here errs to uncertain.
"""

import copy
import os
import re
import subprocess

from commands import ASSIGNMENT, PREFIXES, parts, sequence

# git's own options whose value is the next word.
GIT_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}
COMPOUND = {"if", "then", "elif", "else", "for", "while", "until", "do", "case", "select", "{",
            "function"}
MOVES = {"cd", "pushd", "popd"}
RUNS_TEXT = {"eval", "source", "."}  # may hold a `cd` of their own
# Commands that leave every file as it was; any other may write where the hook cannot see.
READS = {"cd", "pushd", "popd", "ls", "pwd", "true"}
HARMLESS_REDIRECT = re.compile(r"(?:\d*|&)>+(?:/dev/null|&\d)$")
UNEXPANDED = re.compile(r"[$`*?\[{]")
REDIRECT = re.compile(r"^(?:\d*|&)[<>][<>&|]*")
# These point git at another checkout than its directory's.
ELSEWHERE = re.compile(r"GIT_(?:DIR|WORK_TREE|COMMON_DIR)|core\.worktree", re.I)
FRESH = re.compile(r"\$(?:(\w+)|\{(\w+)\})(?:/(?!\.\.(?:/|$))[\w.-]+)*/?")


def git_line(where, *args):
    """The one line git prints, None when it fails or is not installed."""
    try:
        run = subprocess.run(["git", "-C", where, *args], capture_output=True)
    except FileNotFoundError:
        return None
    return os.fsdecode(run.stdout).removesuffix("\n") if run.returncode == 0 else None


def _within(path, root):
    return path.startswith(root.rstrip("/") + "/")


def scratch(path):
    """Whether the real path is strictly under a scratch folder. A temp folder that holds the
    home directory is not one."""
    path, home = os.path.realpath(path), os.path.realpath(os.path.expanduser("~"))
    roots = [os.path.realpath(os.path.expanduser(r))
             for r in (os.environ.get("TMPDIR") or "/tmp", "~/.cache/agent-scratch")]
    return any(_within(path, r) for r in roots if r != home and not _within(home, r))


def without_redirects(words):
    out, it = [], iter(words)
    for word in it:
        found = REDIRECT.match(word)
        if not found:
            out.append(word)
        elif found.end() == len(word):
            next(it, None)  # the file it names
    return out


class Place:
    """`path` is the directory judged; `lost` is the `cd` or git option that made it uncertain, or
    None; `fresh` says the command runs in a directory this same line makes with `mktemp -d`."""

    def __init__(self, path, line):
        self.path, self.line = path, line
        self.lost, self.fresh = None, False
        # Within the current `&&`/`||` list: a `cd` that held only if what came before it did,
        # the operator before the next command, and the place the list started from.
        self.tentative, self.before, self.start = None, ";", None
        # Variables that hold a `mktemp -d` directory, and those that do only if what came before
        # them in the list held.
        self.made, self.maybe = frozenset(), frozenset()
        # Those surely not empty, were mktemp to fail: under `set -e`, or in the same `&&` list.
        self.full, self.linked = frozenset(), frozenset()

    def within(self, options, flag="-C"):
        """The place after git's `-C` options, or after another option that names a directory."""
        place = copy.copy(self)
        for option in options:
            target = os.path.join(place.path, os.path.expanduser(option))
            place.fresh = place.makes(option)
            if place.fresh or re.search(r"[$`]", option) or not os.path.exists(target) or self.line.changed(target, removed=True):
                place.lost = f"git {flag} {option}"[:80]
                continue
            if os.path.isabs(os.path.expanduser(option)):
                place.lost = None
            place.path = target
        return place

    def pointed(self, git_dir, work_tree):
        """The place after `--git-dir` and `--work-tree`, each None when not given."""
        place, ends = copy.copy(self), []
        for flag, value in (("--git-dir", git_dir), ("--work-tree", work_tree)):
            if value is not None:
                ends.append(self.within([value], flag))
                # A relative value adds nothing to a place already uncertain.
                place.lost = place.lost or ends[-1].lost
        # Scratch only when both the repo and the files are.
        place.fresh = len(ends) == 2 and all(end.fresh for end in ends)
        return place

    def makes(self, word):
        """Whether the word is a path in a directory this line makes with `mktemp -d`."""
        found = FRESH.fullmatch(word)
        name = found and (found[1] or found[2])
        # Empty, `$T/p` is a path that is not there, but `$T` alone leaves git and cd where they are.
        return bool(name in self.made and ("/" in word or name in self.full | self.linked)
                    and not self.line.replaced and not self.line.elsewhere)

    def certain(self, path):
        """Whether `path`, taken from here, is what the disk shows now: no uncertain `cd` before
        it, and no earlier command of the line put something else there."""
        return (self.lost is None or os.path.isabs(path)) and not self.line.changed(
            os.path.join(self.path, path))

    def is_scratch(self):
        """Whether git works on a scratch checkout here."""
        if self.line.elsewhere or not self.certain("") or not os.path.isdir(self.path):
            return False
        top = git_line(self.path, "rev-parse", "--show-toplevel")
        return bool(top) and scratch(top)

    def owns_repo(self):
        """Whether the repo itself is scratch too, not a real one this is a worktree of."""
        common = git_line(self.path, "rev-parse", "--path-format=absolute", "--git-common-dir")
        return bool(common) and scratch(common)

    def note(self):
        """What a refusal adds when the directory is uncertain."""
        if self.lost is None:
            return ""
        return (f" The hook cannot tell which checkout this runs in after `{self.lost}`: in a call "
                "of its own, name the directory as a literal path, as in `git -C /path/to/checkout ...`.")


class _Line:
    """What the whole line has done so far, in any of its shells."""

    def __init__(self, text):
        self.text, self.elsewhere = text, bool(ELSEWHERE.search(text))
        self.removed, self.replaced = [], []  # paths, None for one only the shell knows
        self.ticks = 0
        self.errexit = False
        # An earlier command may have changed files, or which worktree a relative name finds.
        self.wrote = False

    def changed(self, path, removed=False):
        path = os.path.normpath(path)
        return any(p is None or path == p or _within(path, p)
                   for p in self.replaced + (self.removed if removed else []))

    def record(self, words, place):
        """Notes the paths a command removes, or puts something else at."""
        git_removes = words[:1] == ["git"] and "worktree" in words and {"remove", "move"} & set(words)
        if words[:1] and words[0] in ("mv", "ln"):
            into = self.replaced
        elif git_removes or words[:1] and words[0] in ("rm", "rmdir", "unlink"):
            into = self.removed
        else:
            return
        for word in words[1:]:
            if word.startswith("-"):
                continue
            word = os.path.expanduser(word)
            unknown = UNEXPANDED.search(word) or (place.lost and not os.path.isabs(word))
            into.append(None if unknown else os.path.normpath(os.path.join(place.path, word)))


def _writes_first(raw):
    """Whether the shell may write before the command runs: a substitution, whose own commands are
    hidden in a word, or output sent to a file."""
    return any("`" in w or "$(" in w or ">" in w and not HARMLESS_REDIRECT.match(w) for w in raw)


def _reads(words):
    """Whether a command itself surely changes no file and no worktree."""
    return (not words or words[0] in READS or words[:2] == ["git", "status"]
            or words[:3] == ["git", "worktree", "list"])


def _makes_fresh(words, place):
    """Whether these words are a `mktemp -d` whose directory is outside every repository, so git
    there works on a checkout the line itself puts there, or on none."""
    if words[:1] != ["mktemp"]:
        return False
    flags = [w for w in words[1:] if w.startswith("-")]
    names = [w for w in words[1:] if not w.startswith("-")]
    if not flags or set(flags) - {"-d", "--directory", "-q", "-dq", "-qd"} or set(flags) == {"-q"} or len(names) > 1:
        return False
    name = os.path.expanduser(names[0]) if names else os.path.join(os.environ.get("TMPDIR") or "/tmp", "x")
    parent = os.path.dirname(name)
    return (os.path.isabs(name) and not UNEXPANDED.search(name) and os.path.isdir(parent)
            and not place.line.replaced and git_line(parent, "rev-parse", "--git-dir") is None)


def _assigned(items, i, place):
    """The variable the i-th command sets to a fresh directory and nothing else in the line sets,
    with the operator after the command."""
    words, op, _ = items[i]
    if len(words) != 1 or not ASSIGNMENT.match(words[0]):
        return None
    name, _, value = words[0].partition("=")
    if value == "$" and op == "(" and i + 2 < len(items):
        inner = items[i + 1][0] if items[i + 1][1] == ")" and not items[i + 2][0] else []
        op = items[i + 2][1]
    elif value.startswith("$(") and value.endswith(")"):
        found = sequence(value[2:-1]) or []
        inner = found[0][0] if len(found) == 1 else []
    else:
        return None
    if op in ("|", "|&") or place.before in ("|", "|&", "||"):
        return None  # set in a subshell of its own, or perhaps not at all
    # `read T`, `for T in`, `T+=` or a second `T=`: any use of the bare name but this one.
    once = len(re.findall(rf"(?<![\w$])(?<!\$\{{){name}(?!\w)", place.line.text)) == 1
    return (name, op) if once and _makes_fresh(inner, place) else None


def _move(place, raw, words, op, compound, scope):
    """Follows one directory change."""
    line, piped = place.line, ("|", "|&")
    if place.before in piped or op in piped:
        return  # it runs in a subshell of its own
    args = without_redirects(words)
    shown = " ".join(args)[:80] + ("(...)" if op == "(" else "")
    word = args[1] if len(args) > 1 else "~"
    place.fresh = False
    if (place.makes(word) and raw[0] == "cd" and len(args) == 2
            and op != "(" and place.before != "||" and not compound):
        place.fresh, place.lost = True, shown
        # The clone it enters may have failed: then only `set -e` or `&&` stops the next command.
        if place.before == "&&" or not line.errexit or scope:
            place.tentative = shown
        return
    target = os.path.normpath(os.path.join(place.path, os.path.expanduser(word)))
    if words[0] == "popd" or op == "(" or not os.path.isdir(target):
        place.lost = shown
        return
    lost = place.lost if not os.path.isabs(os.path.expanduser(word)) else None
    # With CDPATH set, a name that starts with none of `/`, `.` and `..` may lead to another folder's.
    searched = not re.match(r"/|~|\.\.?(?:/|$)", word) and ("CDPATH" in line.text or os.environ.get("CDPATH"))
    literal_tilde = word.startswith("~") and re.search(r"""["'\\]~""", line.text)
    if (raw[0] not in MOVES or len(args) > 2 or compound or literal_tilde or searched or line.ticks % 2
            or place.before == "||" or line.changed(target, removed=True)):
        lost = shown
    if place.before == "&&":
        place.tentative = shown
    place.path, place.lost = target, lost


def _end(place, words, op):
    """Applies the operator after a command to the `cd`s of its `&&`/`||` list."""
    if op == "(" or (not words and op == "\n" and place.before in ("&&", "||", "|", "|&")):
        return place
    if op == "&" and place.start:
        place = place.start  # the whole list ran in a subshell
    if op not in ("&&", "|", "|&") and place.tentative:
        place.lost, place.fresh, place.tentative = place.tentative, False, None
    if op not in ("&&", "|", "|&"):
        place.made, place.maybe, place.linked = place.made - place.maybe, frozenset(), frozenset()
    if op not in ("&&", "||", "|", "|&"):
        place.start = None
    place.before = op
    return place


def _before_subcommand(words):
    """Whether a git command's words end before its subcommand."""
    i = 1
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in GIT_VALUED else 1
    return i >= len(words)


def _rejoined(items, i, words):
    """A git command's words with those after each unquoted `$(...)` in its own options
    (`git -C $(x) checkout .`), which sequence() yields as commands of their own."""
    scope, op = items[i][2], items[i][1]
    while words[0] == "git" and op == "(" and words[-1].endswith("$") and _before_subcommand(words):
        i = next((j for j in range(i + 1, len(items)) if items[j][2] == scope), None)
        if i is None:
            break
        rest, op, _ = items[i]
        words = list(words)
        if rest and items[i - 1][1].glued:
            words[-1] += rest[0]  # the rest of the word, as in `$(x)/sub`
            rest = rest[1:]
        words += rest
    return words


def walk(text, cwd):
    """Each simple command's words, as commands() yields them, with its Place."""
    items, line = sequence(text), _Line(text)
    readable = items is not None
    if not readable:
        items = [(words, ";", scope) for words, _, scope in parts(text)]
    stripped, compound = [], not readable
    for raw, _, _ in items:
        words = list(raw)
        while words and (words[0] in PREFIXES or ASSIGNMENT.match(words[0])):
            compound = compound or words[0] in COMPOUND
            words.pop(0)
        compound = compound or words[:1] and words[0] in COMPOUND
        stripped.append(words)
    places = {(): Place(cwd, line)}
    line.wrote = compound
    # A loop or a function runs its body out of order, a branch perhaps never.
    if compound and any(w[:1] and w[0] in MOVES for w in stripped):
        places[()].lost = "cd"
    for i, ((raw, op, scope), words) in enumerate(zip(items, stripped)):
        places = {s: p for s, p in places.items() if scope[:len(s)] == s}
        for depth in range(1, len(scope) + 1):
            if scope[:depth] not in places:
                inner = copy.copy(places[scope[:depth - 1]])
                inner.tentative, inner.before, inner.start = None, ";", None
                places[scope[:depth]] = inner
        place = places[scope]
        if place.start is None:
            place.start = copy.copy(place)
        line.wrote = line.wrote or _writes_first(raw)
        if words:
            yield _rejoined(items, i, words), place
            if words[0] in MOVES:
                _move(place, raw, words, op, compound, scope)
            elif words[0] in RUNS_TEXT:
                place.lost, place.fresh = " ".join(words)[:80], False
            elif raw[0] == "set" and len(raw) > 1 and not scope and op != "&":
                if raw[1].startswith("+"):
                    line.errexit = False
                elif re.match(r"-[a-z]*e", raw[1]) and place.before in (";", "\n"):
                    line.errexit = True
            line.record(words, place)
        else:
            found = _assigned(items, i, place)
            if found and not compound:
                name, after = found
                place.made |= {name}
                place.linked |= {name}
                if place.before == "&&":
                    place.maybe |= {name}
                elif line.errexit and not scope and after in (";", "\n"):
                    place.full |= {name}
        line.wrote = line.wrote or not _reads(words)
        line.ticks += sum(w.count("`") for w in raw)
        places[scope] = _end(place, raw, op)
