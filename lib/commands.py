"""Simple commands of a shell line, for the PreToolUse hooks that look for one.

commands(text) yields each simple command as its list of words, with env assignments and
wrappers (`sudo`, `env`, `then`, ...) dropped from its front. Words are split as the shell
splits them (shlex, with `;`, `&&`, `||`, `|`, `&`, `(`, `)` and newlines between commands);
text it cannot split (an open quote) yields nothing, so a hook lets it by.
"""

import re
import shlex

SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", ";;", "|&", "\n"}
PREFIXES = {"sudo", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "time",
            "command", "exec", "nohup", "env"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def commands(text):
    lexer = shlex.shlex(text.replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    try:
        words = list(lexer)
    except ValueError:
        return
    current = []
    for word in words + [";"]:
        if word in SEPARATORS:
            while current and (current[0] in PREFIXES or ASSIGNMENT.match(current[0])):
                current.pop(0)
            if current:
                yield current
            current = []
        else:
            current.append(word)
