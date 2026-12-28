#!/usr/bin/env python3
"""List the agent sessions that worked in a repo, with friction counters.

Usage: sessions.py [--repo PATH]... [--since ISO-DATE | --days N]
       sessions.py --skeleton TRANSCRIPT


Matches Claude Code transcripts (~/.claude/projects/*/*.jsonl) and Codex
rollouts (~/.codex/sessions/**/rollout-*.jsonl) to the repo by their cwd:
the main checkout, any live worktree, or a deleted sibling of one, unless
the folder they share also holds another repo's checkout. Without
--since/--days the window starts at the end of the last retro, else 14 days
ago. A retro is found by its `retro-window: [REPO] FROM..TO` line, in a session
of the repo or in a retro record (~/.local/state/retro/*.md); REPO is the main
checkout's directory name, and a line without one, in a session, means that
session's repo. --repo may repeat: one table per repo.

--skeleton prints one transcript as a numbered timeline (user turns in full,
messages the user queued while the agent worked as `USER (queued)`,
assistant text, tool calls and failing, oversized or slow results clipped), so a
reader finds the friction without loading the raw JSONL. A fork copies the
history of the session it left: the skeleton leaves out what that session's
transcript still holds, under a first line that names it.

`fork_of` is the session a Claude fork copied its history from, `-` for none
and for every Codex row, whose log marks no fork. `skeleton_kb` is the size of
the turns --skeleton prints: 0 is a fork that added none. The other counters of
a fork include the history it copied.

`slow` counts the Claude shell commands that took SLOW_SECONDS or more, and
`slow_min` adds up their minutes, a command that waits on purpose included.
A Codex row reads `-`: Codex returns a long command's call early, while the
command still runs, so its log holds no duration to count.
"""

import argparse
import datetime as dt
import functools
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
CLAUDE_DIR = HOME / ".claude" / "projects"
CODEX_DIR = HOME / ".codex" / "sessions"
STATE_DIR = HOME / ".local" / "state" / "retro"
MARKER = re.compile(r"retro-window: (?:(\S+) )?(\d{4}-\d\d-\d\dT[\d:.]+Z?)\.\.(\d{4}-\d\d-\d\dT[\d:.]+Z?)")
BIG_OUTPUT = 20_000  # characters in one tool result
SLOW_SECONDS = 30  # one shell command, from its call to its result
MAX_SECONDS = 660  # Claude stops waiting at 600 s; a longer gap is the laptop asleep


def git(repo, *args):
    out = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def repo_paths(repo):
    common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    if not common.name:
        sys.exit(f"not a git repository: {repo}")
    main = common.parent if common.name == ".git" else common
    trees = [Path(l[9:]) for l in git(repo, "worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]
    siblings = {t.parent for t in trees if t != main}
    return main, trees, {s for s in siblings if not holds_another_repo(s, common.resolve())}


def git_dir(checkout):
    """The git directory a checkout belongs to, shared by all its worktrees; None when it is no checkout."""
    link = checkout / ".git"
    if link.is_dir():
        return link.resolve()
    try:
        target = (checkout / link.read_text().removeprefix("gitdir:").strip()).resolve()
    except (OSError, UnicodeDecodeError):
        return None
    return target.parent.parent if target.parent.name == "worktrees" else target


def holds_another_repo(folder, common):
    """Whether a checkout of a repo other than `common`'s lies under `folder`, looked for nearest first."""
    folders = [folder]
    for f in folders:
        try:
            children = [Path(e.path) for e in os.scandir(f) if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        for child in children:
            owner = git_dir(child)
            if not owner:
                folders.append(child)
            elif owner != common and owner.exists():  # a link to a repo since moved or deleted names no other repo
                return True
    return False


def matches(cwd, main, trees, siblings):
    if not cwd:
        return None
    p = Path(cwd)
    for root in [main, *trees]:
        if p == root or root in p.parents:
            return "live"
    if any(s == p.parent or s in p.parents for s in siblings):
        return "live" if p.exists() else "gone"
    return None


def parse_ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


class SlowCalls:
    """Pairs each Claude shell call with its result to time it."""

    def __init__(self):
        self.open = {}

    def call(self, c, ts):
        if c.get("name") == "Bash" and ts:
            self.open[c.get("id")] = (ts, (c.get("input") or {}).get("command", ""))

    def result(self, c, r):
        """(seconds, command) when this result, in transcript row r, ends a slow command, else None."""
        start, command = self.open.pop(c.get("tool_use_id"), (None, ""))
        ts = r.get("timestamp")
        if not start or not ts or r.get("forkedFrom"):  # a fork's copied history is timed in its parent
            return None
        # A denied call never ran, or was closed when a lost session resumed: only a stop mid-run times it.
        if r.get("toolDenialKind") and r.get("toolCallEnded") != "stopped_during_run":
            return None
        seconds = (parse_ts(ts) - parse_ts(start)).total_seconds()
        return (seconds, command) if SLOW_SECONDS <= seconds <= MAX_SECONDS else None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") in ("text", "input_text", "output_text"))
    return ""


def new_stats(path, agent):
    return dict(agent=agent, path=str(path), id=path.stem, cwd=None, branch="", start=None, end=None,
                user=0, tools=0, errors=0, interrupts=0, big=0, slow=0, slow_min=0.0, compacts=0, fork_of="-", markers=[], retro_cmd=False)


def scan_claude(path):
    s = new_stats(path, "claude")
    timer = SlowCalls()
    with open(path, errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            ts = r.get("timestamp")
            if ts:
                s["start"] = s["start"] or ts
                s["end"] = ts
            s["cwd"] = s["cwd"] or r.get("cwd")
            s["branch"] = r.get("gitBranch") or s["branch"]
            if s["fork_of"] == "-":
                s["fork_of"] = origin_of(r) or "-"
            if r.get("isCompactSummary"):
                s["compacts"] += 1
            msg = r.get("message") or {}
            content = msg.get("content")
            if r.get("type") == "assistant" and isinstance(content, list):
                for c in content:
                    if c.get("type") == "tool_use":
                        s["tools"] += 1
                        timer.call(c, ts)
                s["markers"] += [m.group(1, 3) for m in MARKER.finditer(text_of(content))]
            elif r.get("type") == "user" and not r.get("isMeta"):
                if isinstance(content, list) and any(c.get("type") == "tool_result" for c in content):
                    for c in content:
                        if c.get("type") == "tool_result":
                            s["errors"] += bool(c.get("is_error"))
                            s["big"] += len(json.dumps(c.get("content"))) > BIG_OUTPUT
                            if slow := timer.result(c, r):
                                s["slow"] += 1
                                s["slow_min"] += slow[0] / 60
                    continue
                t = text_of(content)
                if t.startswith("[Request interrupted"):
                    s["interrupts"] += 1
                elif "<command-name>/compact<" in t:
                    s["compacts"] += 1
                elif t and not t.startswith(("<local-command", "<command-message", "<task-notification", "<system-reminder", "Caveat:")):
                    s["user"] += 1
                    s["retro_cmd"] |= "<command-name>/retro<" in t
    sub = path.with_suffix("") / "subagents"
    s["subagents"] = len(list(sub.glob("*.jsonl"))) if sub.is_dir() else 0
    return s


def scan_codex(path):
    s = new_stats(path, "codex")
    s["subagents"] = 0
    s["slow"] = s["slow_min"] = "-"
    with open(path, errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            ts = r.get("timestamp")
            if ts:
                s["start"] = s["start"] or ts
                s["end"] = ts
            p = r.get("payload") or {}
            if r.get("type") == "session_meta":
                s["cwd"] = p.get("cwd")
                s["branch"] = (p.get("git") or {}).get("branch") or ""
            elif r.get("type") == "response_item":
                kind = p.get("type")
                if kind in ("function_call", "custom_tool_call", "local_shell_call"):
                    s["tools"] += 1
                elif kind in ("function_call_output", "custom_tool_call_output"):
                    out = str(p.get("output", ""))
                    s["big"] += len(out) > BIG_OUTPUT
                    s["errors"] += bool(re.search(r'"exit_code":\s*[1-9]|Exit code: [1-9]', out))
                elif kind == "message":
                    t = text_of(p.get("content"))
                    if p.get("role") == "user" and t and not t.startswith(("<environment_context", "<user_instructions", "# AGENTS.md")):
                        s["user"] += 1
                        s["retro_cmd"] |= bool(re.match(r"\s*[$/]retro\b", t))
                    elif p.get("role") == "assistant":
                        s["markers"] += [m.group(1, 3) for m in MARKER.finditer(t)]
            elif r.get("type") == "compacted":
                s["compacts"] += 1
            elif r.get("type") == "event_msg" and p.get("type") == "turn_aborted":
                s["interrupts"] += 1
    return s


def clip(t, n):
    t = " ".join(str(t).split())
    return t if len(t) <= n else t[:n] + f"…(+{len(t) - n})"


def origin_of(r):
    """The id of the session a fork copied transcript row r from, else None."""
    return (r.get("forkedFrom") or {}).get("sessionId")


@functools.cache
def message_ids(session_id):
    """The ids of a Claude session's rows; empty when its transcript is not on disk."""
    ids = set()
    for path in CLAUDE_DIR.glob(f"*/{session_id}.jsonl"):
        with open(path, errors="replace") as f:
            for line in f:
                try:
                    ids.add(json.loads(line).get("uuid"))
                except ValueError:
                    continue
    return ids - {None}


def skeleton(path, in_origin=frozenset()):
    """The timeline's lines, without the rows a fork copied from the message ids `in_origin`."""
    codex = path.name.startswith("rollout-")
    timer = SlowCalls()
    with open(path, errors="replace") as f:
        for n, line in enumerate(f, 1):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (r.get("forkedFrom") or {}).get("messageUuid") in in_origin:
                continue
            ts = (r.get("timestamp") or "")[11:16]
            if codex:
                p = r.get("payload") or {}
                kind = p.get("type")
                if r.get("type") != "response_item":
                    if kind == "turn_aborted":
                        yield f"{n} {ts} INTERRUPT"
                    continue
                if kind == "message" and p.get("role") in ("user", "assistant"):
                    t = text_of(p.get("content"))
                    if p["role"] == "user" and not t.startswith(("<environment_context", "<user_instructions", "# AGENTS.md")):
                        yield f"{n} {ts} USER {clip(t, 1500)}"
                    elif p["role"] == "assistant":
                        yield f"{n} {ts} SAY {clip(t, 300)}"
                elif kind in ("function_call", "custom_tool_call", "local_shell_call"):
                    yield f"{n} {ts} CALL {p.get('name', kind)} {clip(p.get('arguments') or p.get('input') or p.get('action'), 200)}"
                elif kind in ("function_call_output", "custom_tool_call_output"):
                    out = str(p.get("output", ""))
                    if len(out) > BIG_OUTPUT or re.search(r'"exit_code":\s*[1-9]|Exit code: [1-9]', out):
                        yield f"{n} {ts} RESULT[{len(out)} chars] {clip(out, 400)}"
                continue
            msg = r.get("message") or {}
            content = msg.get("content")
            queued = r.get("attachment") or {}
            if r.get("type") == "attachment" and queued.get("type") == "queued_command":
                prompt = queued.get("prompt")
                t = text_of(prompt).strip()
                if not t and isinstance(prompt, list) and any(c.get("type") == "image" for c in prompt if isinstance(c, dict)):
                    t = "[image]"
                if queued.get("commandMode") == "task-notification":
                    yield f"{n} {ts} NOTIFY {clip(t, 200)}"
                elif t:
                    yield f"{n} {ts} USER (queued) {clip(t, 1500)}"
            elif r.get("isCompactSummary"):
                yield f"{n} {ts} COMPACTED"
            elif r.get("type") == "assistant" and isinstance(content, list):
                for c in content:
                    if c.get("type") == "text":
                        yield f"{n} {ts} SAY {clip(c['text'], 300)}"
                    elif c.get("type") == "tool_use":
                        timer.call(c, r.get("timestamp"))
                        yield f"{n} {ts} CALL {c.get('name')} {clip(json.dumps(c.get('input')), 200)}"
            elif r.get("type") == "user" and not r.get("isMeta"):
                if isinstance(content, list) and any(c.get("type") == "tool_result" for c in content):
                    for c in content:
                        if slow := timer.result(c, r):
                            yield f"{n} {ts} SLOW[{slow[0]:.0f} s] {clip(slow[1], 200)}"
                        size = len(json.dumps(c.get("content")))
                        if c.get("type") == "tool_result" and (c.get("is_error") or size > BIG_OUTPUT):
                            tag = "ERROR" if c.get("is_error") else f"BIG[{size} chars]"
                            yield f"{n} {ts} {tag} {clip(text_of(c.get('content')) or c.get('content'), 400)}"
                    continue
                t = text_of(content)
                if t.startswith("[Request interrupted"):
                    yield f"{n} {ts} INTERRUPT"
                elif t.startswith("<task-notification"):
                    yield f"{n} {ts} NOTIFY {clip(t, 200)}"
                elif t and not t.startswith(("<local-command", "<command-message", "<system-reminder", "Caveat:")):
                    yield f"{n} {ts} USER {clip(t, 1500)}"


def own_skeleton(path, fork_of):
    """The skeleton's lines, a fork's without the history its origin still holds."""
    return skeleton(path, message_ids(fork_of) if fork_of != "-" else frozenset())


def size_kb(lines):
    size = sum(len(l.encode(errors="replace")) + 1 for l in lines)
    return f"{max(size / 1000, 0.1):.1f}" if size else "0"


def recorded_markers():
    """(repo, end, file name) for each named retro-window line in the retro records."""
    return [(m.group(1), m.group(3), f.name) for f in sorted(STATE_DIR.glob("*.md"))
            for m in MARKER.finditer(f.read_text(errors="replace")) if m.group(1)]


def report(repo, scanned, recorded, a, now):
    main_root, trees, siblings = repo_paths(repo)
    name = main_root.name
    sessions, noise = [], 0
    for s in scanned:
        where = matches(s["cwd"], main_root, trees, siblings)
        if not where or not s["end"]:
            continue
        if s["tools"] <= 1 and s["user"] <= 1:
            noise += 1  # title and branch-name generators (one structured reply), aborted starts
            continue
        sessions.append(dict(s, where=where))

    if a.since:
        since, source = parse_ts(a.since if "T" in a.since else a.since + "T00:00:00Z"), "--since"
    elif a.days:
        since, source = now - dt.timedelta(days=a.days), f"--days {a.days}"
    else:
        found = [(parse_ts(end), f"session {s['id']}") for s in sessions for r, end in s["markers"] if r in (None, name)]
        found += [(parse_ts(s["end"]), f"session {s['id']}") for s in sessions if s["retro_cmd"] and not s["markers"]]
        found += [(parse_ts(end), f) for r, end, f in recorded if r == name]
        if found:
            since, where = max(found)
            source = f"last retro ({where})"
        else:
            since, source = now - dt.timedelta(days=14), "default 14 days (no earlier retro found)"

    window = sorted((s for s in sessions if parse_ts(s["end"]) > since), key=lambda s: s["start"])
    agents = sorted({s["agent"] for s in window})
    print(f"repo\t{main_root}")
    print(f"window\t{since.strftime('%Y-%m-%dT%H:%M:%SZ')}..{now.strftime('%Y-%m-%dT%H:%M:%SZ')}\t{source}")
    print(f"sessions\t{len(window)} in window ({', '.join(agents) or 'none'}); {noise} noise sessions skipped; codex logs {'found' if CODEX_DIR.is_dir() else 'absent'}")
    cols = ["id", "agent", "start", "end", "branch", "where", "user", "tools", "errors", "interrupts", "big", "slow", "slow_min", "compacts", "subagents", "mb", "skeleton_kb", "fork_of", "path"]
    print("\t".join(cols))
    for s in window:
        if s["agent"] == "claude":
            s["slow_min"] = f"{s['slow_min']:.1f}"
        s["mb"] = f"{os.path.getsize(s['path']) / 1e6:.1f}"
        s["skeleton_kb"] = size_kb(own_skeleton(Path(s["path"]), s["fork_of"]))
        s["start"], s["end"] = s["start"][:16], s["end"][:16]
        print("\t".join(str(s[c]) for c in cols))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", action="append")
    ap.add_argument("--since")
    ap.add_argument("--days", type=int)
    ap.add_argument("--skeleton", type=Path)
    a = ap.parse_args()
    if a.skeleton:
        scan = scan_codex if a.skeleton.name.startswith("rollout-") else scan_claude
        fork_of = scan(a.skeleton)["fork_of"]
        if fork_of != "-" and message_ids(fork_of):
            print(f"FORK of {fork_of}: the history it copied is in that session's skeleton")
        for line in own_skeleton(a.skeleton, fork_of):
            print(line)
        return

    now = dt.datetime.now(dt.timezone.utc)
    scanned = [scan_claude(p) for p in CLAUDE_DIR.glob("*/*.jsonl")] + [scan_codex(p) for p in CODEX_DIR.glob("**/rollout-*.jsonl")]
    recorded = recorded_markers()
    for n, repo in enumerate(a.repo or [os.getcwd()]):
        if n:
            print()
        report(repo, scanned, recorded, a, now)


if __name__ == "__main__":
    main()
