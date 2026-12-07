"""Simple commands of a shell line, for the PreToolUse hooks that look for one.

commands(text) yields each simple command as its list of words, with env assignments and
wrappers (`sudo`, `env`, `then`, ...) dropped from its front. Words are split as the shell
splits them: quotes, backslash escapes and line continuations, `#` comments to the end of the
line, heredoc bodies skipped as data, and `;`, `&&`, `||`, `|`, `&`, `(`, `)` and newlines
between commands. Text it cannot split (an open quote) yields nothing, so a hook lets it by.
"""

import re

OPERATORS = ("&&", "||", ";;", "|&", ";", "&", "|", "(", ")", "\n")
PREFIXES = {"sudo", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "time",
            "command", "exec", "nohup", "env"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
BLANK = " \t\r"


def _arithmetic_end(text, i):
    """The index just past the `))` closing a `$((` whose body starts at i, or None."""
    depth, n = 2, len(text)
    while i < n:
        c = text[i]
        if c in "'\"":
            j = text.find(c, i + 1)
            if j < 0:
                return None
            i = j + 1
            continue
        if c == "\\":
            i += 2
            continue
        depth += {"(": 1, ")": -1}.get(c, 0)
        i += 1
        if depth == 0:
            return i
    return None


def _tokens(text):
    """Words and operators, or None when a quote is left open."""
    out, word, started, heredocs, i, n = [], [], False, [], 0, len(text)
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
        if c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                return None
            word.append(text[i + 1:j])
            started, i = True, j + 1
            continue
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\" and i + 1 < n and text[i + 1] in '"\\$`\n':
                    if text[i + 1] != "\n":
                        word.append(text[i + 1])
                    i += 2
                    continue
                word.append(text[i])
                i += 1
            if i >= n:
                return None
            started, i = True, i + 1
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
        if text.startswith("$((", i):
            j = _arithmetic_end(text, i + 3)
            if j is None:
                return None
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
            delim = []
            while i < n and text[i] not in BLANK + "\n;&|()<>":
                if text[i] == "\\" and i + 1 < n:
                    delim.append(text[i + 1])
                    i += 2
                elif text[i] in "'\"":
                    j = text.find(text[i], i + 1)
                    if j < 0:
                        return None
                    delim.append(text[i + 1:j])
                    i = j + 1
                else:
                    delim.append(text[i])
                    i += 1
            heredocs.append(("".join(delim), strip))
            continue
        op = next((o for o in OPERATORS if text.startswith(o, i)), None)
        if op:
            end_word()
            skip = False
            out.append(op)
            i += len(op)
            if op == "\n":
                for delim, strip in heredocs:
                    while i < n:
                        j = text.find("\n", i)
                        line = text[i:] if j < 0 else text[i:j]
                        i = n if j < 0 else j + 1
                        if (line.lstrip("\t") if strip else line) == delim:
                            break
                heredocs = []
            continue
        word.append(c)
        started, i = True, i + 1
    end_word()
    return out


def commands(text):
    words = _tokens(text)
    if words is None:
        return
    current = []
    for word in words + [";"]:
        if word in OPERATORS:
            while current and (current[0] in PREFIXES or ASSIGNMENT.match(current[0])):
                current.pop(0)
            if current:
                yield current
            current = []
        else:
            current.append(word)
