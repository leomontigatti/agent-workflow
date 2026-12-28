#!/usr/bin/env python3
"""Collect what changed in T3 Code between the last reviewed build and the installed one.

Usage: python3 -I changes.py <installed-version> [--since <version>] [--out DIR]
       python3 -I changes.py --digest FILE... [--out DIR]
       python3 -I changes.py --gate

Reads the last reviewed version from STATE (unless --since is given), lists the
releases in between (same channel as the installed one), gathers their
"What's Changed" items, and diffs the T3 source files our workflows depend on
(WATCHED_PATHS) between the two commits. Writes everything under --out, cut
into parts that each fit one Read (`release-items.<n>.md`, `watched.<n>.diff`)
and listed in `index.md`, and prints a short summary. Changes nothing else; `--mark` records the installed
version as reviewed.

--digest writes `entries.md` under --out: one line per `### ` entry of each
dependency file given, with its file and line, its status (the `## ` section it
sits in) and its **Breaks if** / **Would improve if** clauses cut to one line.

Collecting also writes `tools.txt`: every MCP tool T3's toolkits make at the
installed commit. --digest then writes `unused-tools.md` beside it: each of those
tools that no dependency file given and no shared skill, brief or hook names.

--gate is the weekly workflow's gate script: it exits 10 (SKIP) only when
`t3 --version` names the build STATE records as reviewed; any other answer, or
any doubt, exits 0. The workflow (lib/weekly.ts) skips the week on 10 and runs
the review on any other code, a crash's included.
"""

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib"))
import parts  # noqa: E402

REPO = "pingdotgg/t3code"
STATE_DIR = os.path.expanduser("~/.local/state/t3-update-review")
STATE = os.path.join(STATE_DIR, "state.json")
T3_CLI = os.path.expanduser("~/.t3/bin/t3")
SKIP = 10  # --gate's exit code for "skip"; the workflow runs the review on every other code

# T3 source that defines behavior our workflows rely on. Directories are
# listed so new files in them (e.g. a new MCP toolkit) show up too.
WATCHED_DIRS = ["apps/server/src/mcp/toolkits"]
WATCHED_PATHS = [
    "packages/provider-core/src/server/orchestrationInstructions.ts",
    "packages/provider-core/src/server/runtimeInstructions.ts",
    "apps/server/src/storageCleanup.ts",
    "packages/contracts/src/worktreeSetup.ts",
    "packages/shared/src/projectScripts.ts",
    "apps/marketing/src/pages/schema/t3.json.ts",
    "apps/server/src/git/linkCreatedPullRequest.ts",
    "apps/server/src/orchestration-v2/ThreadLaunchService.ts",
    "apps/server/src/orchestration-v2/ThreadPullRequestService.ts",
    "apps/server/src/orchestration-v2/WorktreeBranchSync.ts",
    "apps/server/src/orchestration-v2/ProviderTurnStartService.ts",
    "apps/server/src/project/ProjectSetupScriptRunner.ts",
    "apps/server/src/preview/ServerBrowserPage.ts",
    "apps/server/src/preview/ServerBrowser.ts",
    "apps/server/src/vcs/worktreeRemoval.ts",
    "apps/server/src/workspace/TaskFolders.ts",
    "packages/contracts/src/orchestratorMcp.ts",
    "packages/contracts/src/t3ProjectFile.ts",
    "packages/contracts/src/threadPullRequest.ts",
    "docs/user/project-settings.md",
    "docs/user/background-service.md",
    "docs/user/remote-access.md",
    "apps/server/src/mcp/OrchestratorMcpService.ts",
    "apps/server/src/mcp/threadAccess.ts",
    "apps/server/src/scheduledTasks/ScheduledTaskService.ts",
    "apps/server/src/scheduledTasks/Schedule.ts",
    "apps/server/src/worktreesDirectory.ts",
    "apps/server/src/workspace/restoreMissingWorktree.ts",
    "apps/server/src/orchestration-v2/ThreadDeletion.ts",
    "apps/server/src/orchestration-v2/pullRequestWatch.ts",
    "apps/web/src/components/settings/ScheduledTasksSettings.tsx",
    "packages/contracts/src/settings.ts",
    "apps/server/src/process/agentScope.ts",
    "apps/desktop/src/shell/DesktopShellEnvironment.ts",
    "docs/user/permission-modes.md",
    "docs/user/workflows.md",
    "apps/server/src/orchestration-v2/usageLimitRecovery.ts",
    "apps/server/src/mcp/LaunchNotices.ts",
    "apps/server/src/workflows/workflow.ts",
    "apps/server/src/workflows/workflowAgent.ts",
    "apps/server/src/workflows/WorkflowEngine.ts",
    "apps/server/src/workflows/triggers.ts",
    "apps/server/src/workflows/WorkflowRuntime.ts",
]

TOOLKIT = re.compile(r"apps/server/src/mcp/toolkits/[^/]+/tools\.ts$")
TOOL_MAKE = re.compile(r'Tool\.make\s*(?:/\*(?:(?!\*/)[\s\S])*\*/\s*)*\(\s*([^,]*?)\s*,')
IMPORT = re.compile(r'import\s+(?:\{([^}]*)\}|\*\s+as\s+(\w+))\s+from\s+"([^"]+)"')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", ".."))
PR_LINE = re.compile(r"^\* (.+?) by @\S+ in (https://github\.com/\S+/pull/(\d+))\s*$")
NAME_SHA = re.compile(r"\(([0-9a-f]{7,40})\)\s*$")
CLAUSES = ("Breaks if", "Would improve if")
CLAUSE_CHARS = 160


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def channel(version):
    m = re.search(r"-(nightly|preview)\.", version)
    return m.group(1) if m else "stable"


def releases():
    out = gh("release", "list", "-R", REPO, "-L", "300", "--json", "tagName,name,publishedAt")
    return sorted(json.loads(out), key=lambda r: r["publishedAt"])


CLONE = os.path.join(STATE_DIR, "t3code.git")


def git(*args):
    return subprocess.run(["git", "-C", CLONE, *args], check=True, capture_output=True, text=True).stdout


def fetch():
    """A local blobless clone of T3, so the watched diff costs no API calls (a month of builds
    is hundreds of files, past the API's rate limit)."""
    if not os.path.isdir(CLONE):
        os.makedirs(STATE_DIR, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--bare", "--filter=blob:none",
                        f"https://github.com/{REPO}.git", CLONE], check=True)
    git("fetch", "-q", "--tags", "origin", "+refs/heads/main:refs/heads/main")


def tree(sha):
    return set(git("ls-tree", "-r", "--name-only", sha).split("\n")) - {""}


def content(path, sha):
    """The file at sha. Called only for a path in that commit's tree, so a failed read (a blob
    the blobless clone cannot fetch) stops the run rather than drop the file from the diff."""
    return git("show", f"{sha}:{path}")


def module_path(spec, importer):
    """Where an import's module lives in T3's tree: `@t3tools/<pkg>/<sub>` or a relative path."""
    if spec.startswith("@t3tools/") and spec.count("/") >= 2:
        _, pkg, sub = spec.split("/", 2)
        return f"packages/{pkg}/src/{sub}" + ("" if sub.endswith(".ts") else ".ts")
    if spec.startswith("."):
        path = os.path.normpath(os.path.join(os.path.dirname(importer), spec))
        return path if path.endswith(".ts") else path + ".ts"
    return None


def tool_names_in(source, path, read):
    """The tool names a toolkit's `Tool.make` calls give, a constant followed one import deep
    (`read(path)` gives a file's text or None); and each call it could not follow, so a tool
    named that way is reported rather than lost."""
    names, unresolved = [], []
    for expr in TOOL_MAKE.findall(source):
        expr = " ".join(expr.split())
        literal = re.fullmatch(r'"([a-z0-9_]+)"', expr)
        if literal:
            names.append(literal.group(1))
            continue
        m = None
        ident = re.fullmatch(r"([A-Za-z_]\w*)(?:\.([A-Za-z_]\w*))?", expr)
        if ident:
            head, member = ident.groups()
            # An imported name lives only in its module (`X.NAME` in X's, `NAME` in the one it is
            # imported from); a bare name no import gives is declared here.
            where = []
            last = member or head
            for members, alias, spec in IMPORT.findall(source):
                named = dict((a or o, o) for o, a in re.findall(r"(\w+)(?:\s+as\s+(\w+))?", members or ""))
                if (alias == head) if member else head in named:
                    target = module_path(spec, path)
                    where.append((target and read(target)) or "")
                    if not member:
                        last = named[head]  # `import { OLD as NAME }`: the module declares OLD
            if not where and not member:
                where = [source]
            elif not member:
                # Trust the import only when the file names it nowhere but its imports and its
                # Tool.make calls; any other use may be a local binding that shadows it.
                rest = TOOL_MAKE.sub("", IMPORT.sub("", source))
                if re.search(rf"(?<![\w$.]){re.escape(head)}(?![\w$])", rest):
                    where = []
            m = next((m for w in where for m in [re.search(rf"\b{re.escape(last)}\b\s*[:=]\s*\"([a-z0-9_]+)\"", w)] if m), None)
        if m:
            names.append(m.group(1))
        else:
            unresolved.append(f"{path}: Tool.make({expr})")
    return names, unresolved


def unused_tools(names, texts):
    """The names no text holds as a whole token: bare, or as `mcp__<server>__<name>`."""
    text = "\n".join(texts)
    return sorted(n for n in set(names)
                  if not re.search(rf"(?:^|[^A-Za-z0-9_])(?:mcp___?[A-Za-z0-9-]+(?:_[A-Za-z0-9-]+)*_?__)?{re.escape(n)}(?![A-Za-z0-9_])", text, re.M))


def shared_texts():
    """The shared skills, briefs and hooks, read from this checkout."""
    out = []
    for d in ("skills", "agents", "hooks"):
        for base, _, files in os.walk(os.path.join(ROOT, d)):
            for f in files:
                if f.endswith((".md", ".sh", ".py", ".json")):
                    with open(os.path.join(base, f), encoding="utf-8", errors="replace") as fh:
                        out.append(fh.read())
    return out


def clip(text):
    text = " ".join(text.split())
    return text if len(text) <= CLAUSE_CHARS else text[:CLAUSE_CHARS - 1].rstrip() + "…"


def digest(paths):
    out = []
    for path in paths:
        status, entry, fields, field = None, None, {}, None

        def flush():
            if entry:
                clauses = "; ".join(f"{k}: {clip(fields[k])}" for k in CLAUSES if k in fields)
                out.append(f"- {path}:{entry[1]} `{entry[0]}` ({status})" + (f" {clauses}" if clauses else ""))

        for n, line in enumerate(open(path, encoding="utf-8"), 1):
            line = line.rstrip("\n")
            if line.startswith("## ") or line.startswith("### "):
                flush()
                entry, fields, field = None, {}, None
                if line.startswith("## "):
                    status = line[3:].strip().lower()
                else:
                    entry = (line[4:].strip(), n)
            elif entry and (m := re.match(r"^- \*\*([^*]+?):\*\*\s*(.*)$", line)):
                field = m.group(1)
                fields[field] = m.group(2)
            elif entry and field and line.startswith("  "):
                fields[field] += " " + line.strip()
            else:
                field = None
        flush()
    return "\n".join(out) + "\n"


def gate(state=STATE, cli=T3_CLI):
    """1 when the installed T3 is the reviewed one, else 0: a gate that fails open."""
    try:
        out = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=20, check=True).stdout
        m = re.fullmatch(r"t3 v?(\S+)", out.strip())
        with open(state, encoding="utf-8") as f:
            reviewed = json.load(f)["version"].lstrip("v")
    except Exception:
        return 0
    return 1 if m and m.group(1) == reviewed else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("installed", nargs="?")
    ap.add_argument("--digest", nargs="+", metavar="FILE", help="write entries.md for these dependency files and exit")
    ap.add_argument("--since")
    ap.add_argument("--out", default=os.path.join(STATE_DIR, "work"))
    ap.add_argument("--mark", action="store_true", help="record the installed version as reviewed and exit")
    ap.add_argument("--gate", action="store_true", help="exit 10 when the installed T3 was already reviewed, else 0")
    a = ap.parse_args()
    if a.gate:
        code = gate()
        print("T3: already reviewed, skip" if code else "T3: new build or unsure, run")
        sys.exit(SKIP if code else 0)
    if a.digest:
        os.makedirs(a.out, exist_ok=True)
        path = os.path.join(a.out, "entries.md")
        text = digest(a.digest)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"ENTRIES: {text.count(chr(10))} in {path}, {len(text)} chars")
        tools = os.path.join(a.out, "tools.txt")
        if os.path.exists(tools):
            texts = shared_texts() + [open(p, encoding="utf-8").read() for p in a.digest]
            lines = open(tools, encoding="utf-8").read().splitlines()
            unused = unused_tools([n for n in lines if n and not n.startswith("UNRESOLVED ")], texts)
            unresolved = [n for n in lines if n.startswith("UNRESOLVED ")]
            path = os.path.join(a.out, "unused-tools.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(f"- `{n}`\n" for n in unused)
                        + "".join(f"- {u}: find its name in T3's source and judge it too\n" for u in unresolved))
            print(f"UNUSED TOOLS: {len(unused)}" + (f", {len(unresolved)} UNRESOLVED" if unresolved else "") + f" in {path}")
        return
    if not a.installed:
        ap.error("the installed version is required")
    installed = a.installed.lstrip("v")

    rels = releases()
    by_version = {r["tagName"].lstrip("v"): r for r in rels}
    if installed not in by_version:
        sys.exit(f"installed version {installed} has no release in {REPO}")

    def sha_of(v):
        m = NAME_SHA.search(by_version[v]["name"])
        return m.group(1) if m else "v" + v

    if a.mark:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(STATE, "w") as f:
            json.dump({"version": installed, "commit": sha_of(installed),
                       "reviewedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}, f, indent=2)
        print(f"marked {installed} as reviewed")
        return

    since = a.since
    if not since and os.path.exists(STATE):
        since = json.load(open(STATE))["version"]
    if not since:
        sys.exit("no reviewed version recorded; pass --since <version> or run --mark")
    since = since.lstrip("v")
    if since == installed:
        print(f"UP TO DATE: {installed} already reviewed")
        return
    if since not in by_version:
        sys.exit(f"reviewed version {since} has no release in {REPO}")

    lo, hi = by_version[since]["publishedAt"], by_version[installed]["publishedAt"]
    ch = channel(installed)
    span = [r for r in rels if lo < r["publishedAt"] <= hi and channel(r["tagName"]) == ch]

    os.makedirs(a.out, exist_ok=True)
    for name in os.listdir(a.out):
        os.remove(os.path.join(a.out, name))

    items, seen, gone = [], set(), []
    for r in span:
        try:
            body = gh("release", "view", r["tagName"], "-R", REPO, "--json", "body", "-q", ".body")
        except subprocess.CalledProcessError:
            # A listed release can be deleted before it is read; its PRs reach a later one.
            gone.append(r["tagName"])
            continue
        for line in body.splitlines():
            m = PR_LINE.match(line.strip())
            if m and m.group(3) not in seen:
                seen.add(m.group(3))
                items.append(f"- #{m.group(3)} {m.group(1)} ({r['tagName']})")
    out = parts.Parts(a.out)
    out.add("release-items", "md", [("", item + "\n") for item in items])

    old_sha, new_sha = sha_of(since), sha_of(installed)
    fetch()
    old_tree, new_tree = tree(old_sha), tree(new_sha)
    paths = set(WATCHED_PATHS)
    for d in WATCHED_DIRS:
        paths |= {p for p in old_tree | new_tree if p.startswith(d + "/") and ".test." not in p}
    changed, diffs = [], []
    for p in sorted(paths):
        if p not in old_tree and p not in new_tree:
            changed.append(f"MISSING {p} (watched path no longer exists; update WATCHED_PATHS)")
            continue
        old = content(p, old_sha) if p in old_tree else ""
        new = content(p, new_sha) if p in new_tree else ""
        if old == new:
            continue
        kind = "ADDED" if p not in old_tree else "REMOVED" if p not in new_tree else "CHANGED"
        changed.append(f"{kind} {p}")
        diffs.append((p, "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                                      f"a/{p}@{old_sha}", f"b/{p}@{new_sha}"))))
    out.add("watched", "diff", diffs)
    index = out.write_index()
    def read(path):
        return content(path, new_sha) if path in new_tree else None

    tools, unresolved = set(), []
    for p in sorted(new_tree):
        if TOOLKIT.search(p):
            names, missed = tool_names_in(content(p, new_sha), p, read)
            tools |= set(names)
            unresolved += missed
    tools = sorted(tools)
    with open(os.path.join(a.out, "tools.txt"), "w", encoding="utf-8") as f:
        f.write("".join(n + "\n" for n in tools) + "".join(f"UNRESOLVED {u}\n" for u in unresolved))

    print(f"RANGE: {since} ({old_sha}) -> {installed} ({new_sha}), {len(span)} {ch} releases")
    print(f"RELEASE ITEMS: {len(items)}")
    if gone:
        print(f"SKIPPED: {len(gone)} releases no longer readable: {', '.join(gone)}")
    print(f"WATCHED SOURCE: {len(changed)} changed")
    print(f"PARTS: {len(out.rows)}, listed in {index}")
    print(f"T3 TOOLS: {len(tools)}" + (f", {len(unresolved)} UNRESOLVED (in tools.txt)" if unresolved else ""))
    for c in changed:
        print("  " + c)


if __name__ == "__main__":
    main()
