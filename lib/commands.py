"""Simple commands of a shell line, for the PreToolUse hooks that look for one.

commands(text) yields each simple command as its list of words, with env assignments and
wrappers (`sudo`, `env`, `then`, ...) dropped from its front; parts(text) yields each with the
heredocs it reads, in order, and the subshells it runs in. Words are split as the shell
splits them: quotes, backslash escapes and line continuations, `#` comments to the end of the
line, heredoc bodies skipped as data, and `;`, `&&`, `||`, `|`, `&`, `(`, `)` and newlines
between commands. An open quote ends at the end of its line, so the lines after it are still read.
sequence(text) keeps what those two drop: the operator after each command, and its front words.
"""

import re

OPERATORS = ("&&", "||", ";;", "|&", ";", "&", "|", "(", ")", "\n")
PREFIXES = {"sudo", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "time",
            "command", "exec", "nohup", "env"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
BLANK = " \t\r"
GLUED = re.compile(r"(?:\\\n)*[^\s\\;&|()<>]")


class _Op(str):
    """An operator, told apart from a quoted word with the same text (`';'`). `glued` says a word
    starts right after it, as `/sub` does in `$(x)/sub`."""

    glued = False


class Heredoc:
    """A heredoc's body as the command reads it, and whether the shell leaves it as written: its
    delimiter was quoted, or the body holds nothing the shell would expand."""

    def __init__(self, quoted):
        self.quoted, self.body = quoted, ""

    @property
    def literal(self):
        return self.quoted or not any(c in self.body for c in "$`\\")


def _quoted_end(text, i):
    """The index just past the quote, substitution or expansion opening at i, None when it is
    left open, or i itself when none opens there."""
    n = len(text)
    if text.startswith("$'", i):
        i += 2
        while i < n and text[i] != "'":
            i += 2 if text[i] == "\\" else 1
        return i + 1 if i < n else None
    if text[i] == "'":
        j = text.find("'", i + 1)
        return j + 1 if j >= 0 else None
    if text[i] == '"':
        i += 1
        while i < n and text[i] != '"':
            if text.startswith(("$(", "${"), i):
                i = _quoted_end(text, i)
                if i is None:
                    return None
                continue
            i += 2 if text[i] == "\\" else 1
        return i + 1 if i < n else None
    if text.startswith("$((", i):
        return _paren_end(text, i + 3, 2)
    if text.startswith("$(", i):
        return _substitution_end(text, i + 2)
    if text.startswith("${", i):
        return _brace_end(text, i + 2)
    return i


def _paren_end(text, i, depth):
    """The index just past the parenthesis closing `depth` open ones before i, or None."""
    n = len(text)
    while i < n:
        if text[i] == "\\":
            i += 2
            continue
        j = _quoted_end(text, i) if text[i] in "'\"$" else i
        if j is None:
            return None
        if j != i:
            i = j
            continue
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        i += 1
        if depth == 0:
            return i
    return None


def _brace_end(text, i):
    """The index just past the `}` closing a `${` whose body starts at i, or None. Only a nested
    `${` opens another level; a bare `{` is data (`${json%%{*}`)."""
    n = len(text)
    while i < n:
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == "}":
            return i + 1
        j = _quoted_end(text, i) if text[i] in "'\"$" else i
        if j is None:
            return None
        i = j if j != i else i + 1
    return None


def _substitution_end(text, i):
    """The index just past the `)` closing a `$(` whose body starts at i, or None: the body is
    lexed as the shell lexes it, so its quotes, comments and heredocs hold no false `)`."""
    return _tokens(text, start=i, nested=True)


def _tokens(text, lenient=False, start=0, nested=False):
    """Words and operators, or None when a quote is left open. Lenient, an open quote ends at
    the end of its line instead."""

    def close(j):
        if j >= 0 or not lenient:
            return j
        k = text.find("\n", i)
        return n if k < 0 else k

    out, word, started, heredocs, i, n = [], [], False, [], start, len(text)
    depth = 0  # open parentheses, in a nested body
    skip = False  # the next word is a here-string's data

    def end_word():
        nonlocal word, started, skip
        if started:
            if not skip:
                out.append("".join(word))
            skip = False
        word, started = [], False

    while i < n:
        c = text[i]
        if c == "\\":
            if i + 1 < n and text[i + 1] == "\n":
                i += 2
                continue
            if i + 1 < n:
                word.append(text[i + 1])
            started, i = True, i + 2
            continue
        if text.startswith("$'", i):
            i += 2
            while i < n and text[i] != "'":
                if text[i] == "\\" and i + 1 < n:
                    word.append(text[i + 1])
                    i += 2
                    continue
                word.append(text[i])
                i += 1
            if i >= n:
                if not lenient:
                    return None
            started, i = True, i + 1
            continue
        if c == "'":
            j = close(text.find("'", i + 1))
            if j < 0:
                return None
            word.append(text[i + 1:j])
            started, i = True, j + (text[j:j + 1] == "'")
            continue
        if c == '"':
            i += 1
            stop = '"' if not lenient or re.search(r'(?<!\\)"', text[i:]) else '"\n'
            while i < n and text[i] not in stop:
                if text.startswith(("$(", "${"), i):
                    j = _quoted_end(text, i)
                    if j is not None:
                        word.append(text[i:j])
                        i = j
                        continue
                    if not lenient:
                        return None
                if text[i] == "\\" and i + 1 < n and text[i + 1] in '"\\$`\n':
                    if text[i + 1] != "\n":
                        word.append(text[i + 1])
                    i += 2
                    continue
                word.append(text[i])
                i += 1
            if i >= n and not lenient:
                return None
            started, i = True, i + (text[i:i + 1] == '"')
            continue
        if c == "#" and not started:
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c in BLANK:
            end_word()
            i += 1
            continue
        if text.startswith("<<<", i):
            end_word()
            i += 3
            while i < n and text[i] in BLANK:
                i += 1
            skip = True
            continue
        if text.startswith("${", i):
            j = _brace_end(text, i + 2)
            if j is not None:
                word.append(text[i:j])
                started, i = True, j
                continue
        if text.startswith("$((", i) or (not started and text.startswith("((", i)):
            start = i + (3 if c == "$" else 2)
            j = _paren_end(text, start, 2)
            if j is not None:
                word.append(text[i:j])
                started, i = True, j
                continue
        if text.startswith("<<", i):
            end_word()
            i += 2
            strip = i < n and text[i] == "-"
            i += strip
            while i < n and text[i] in BLANK:
                i += 1
            delim, quoted = [], False
            while i < n and text[i] not in BLANK + "\n;&|()<>":
                if text[i] == "\\" and i + 1 < n:
                    delim.append(text[i + 1])
                    i, quoted = i + 2, True
                elif text[i] in "'\"":
                    quoted = True
                    j = text.find(text[i], i + 1)
                    if j < 0:
                        return None
                    delim.append(text[i + 1:j])
                    i = j + 1
                else:
                    delim.append(text[i])
                    i += 1
            doc = Heredoc(quoted)
            heredocs.append(("".join(delim), strip, doc))
            out.append(doc)
            continue
        op = next((o for o in OPERATORS if text.startswith(o, i)), None)
        if op and nested and op in ("(", ")"):
            if op == ")" and depth == 0:
                return i + 1
            depth += 1 if op == "(" else -1
        if op:
            end_word()
            skip = False
            out.append(_Op(op))
            i += len(op)
            out[-1].glued = bool(GLUED.match(text, i))
            if op == "\n":
                for delim, strip, doc in heredocs:
                    body = []
                    while i < n:
                        j = text.find("\n", i)
                        line = text[i:] if j < 0 else text[i:j]
                        i = n if j < 0 else j + 1
                        line = line.lstrip("\t") if strip else line
                        if line == delim:
                            break
                        body.append(line + "\n")
                    doc.body = "".join(body)
                heredocs = []
            continue
        word.append(c)
        started, i = True, i + 1
    if nested:
        return None
    end_word()
    return out


def parts(text):
    """Each simple command's words, the Heredocs it reads, and its scope: a tuple naming each `( )`
    subshell it runs in, outermost first, each by a number no other subshell of the text has."""
    words = _tokens(text)
    if words is None:
        # An open quote ends at its line's end, so one odd line hides no other.
        words = _tokens(text, lenient=True) or []
    current, docs, scope, opened = [], [], (), 0
    for word in words + [_Op(";")]:
        if isinstance(word, _Op):
            while current and (current[0] in PREFIXES or ASSIGNMENT.match(current[0])):
                current.pop(0)
            if current:
                yield current, docs, scope
            current, docs = [], []
            if word == "(":
                opened += 1
                scope += (opened,)
            elif word == ")":
                scope = scope[:-1]
        elif isinstance(word, Heredoc):
            docs.append(word)
        else:
            current.append(word)


def commands(text):
    for words, _, _ in parts(text):
        yield words


def sequence(text):
    """Every simple command as (words, the operator after it, scope), front words such as `if` or
    `{` kept and empty commands included, or None when a quote is left open. The `&` or `|` of a
    redirection (`2>&1`, `&>log`, `>|log`) stays in its word."""
    tokens = _tokens(text)
    if tokens is None:
        return None
    out, current, scope, opened, joined = [], [], (), 0, False
    for token, after in zip(tokens + [_Op(";")], tokens[1:] + [_Op(";")] * 2):
        if isinstance(token, Heredoc):
            continue
        if not isinstance(token, _Op):
            if joined:
                current[-1] += token
            else:
                current.append(token)
            joined = False
            continue
        if token in ("&", "|") and current and current[-1].endswith((">", "<")):
            current[-1] += token
            joined = True
            continue
        if token == "&" and isinstance(after, str) and not isinstance(after, _Op) and after.startswith(">"):
            current.append(str(token))
            joined = True
            continue
        out.append((current, token, scope))
        current, joined = [], False
        if token == "(":
            opened += 1
            scope += (opened,)
        elif token == ")":
            scope = scope[:-1]
    return out
