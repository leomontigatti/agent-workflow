#!/usr/bin/env python3
"""Skill ablation: does a process skill make an implementer fix real bugs better, or only cost more?

Each case in cases.json is a merged bug fix whose PR added or changed a test. An agent gets the
parent commit and the issue as a user would ask it, once with no skill and once with the skill the
case's kind calls for (`tdd` for a fix, `diagnosing-bugs` for a symptom). After it stops, the PR's
test is copied in and run with the project's own test command: that, and nothing a model judges,
is the pass.

Usage, from anywhere:
  python3 -I run.py check [--cases id,id]                  each case's hidden test: red on the parent, green on the fix
  python3 -I run.py plan  [--models opus,sol] [--repeats 3] [--cases id,id] [DIR]
  python3 -I run.py run   [--models opus,sol] [--repeats 3] [--cases id,id] [--arms none,skill]
                          [--effort medium] [--jobs 2] [DIR]
  python3 -I run.py regrade DIR                            grade DIR's runs again from their saved diffs
  python3 -I run.py report [--models opus] DIR             only these models' runs reach the verdict

`plan` prints the run count and a cost estimate (from DIR's finished runs when it has some) and
runs nothing. `run` skips a run already on disk, so a stopped run resumes. DIR defaults to
~/.local/state/skill-ablation/<today>.

Every agent runs in bubblewrap with a tmpfs home: no skills, memory, settings, session logs or
project checkouts of the user's, and no other run's directory. The with-skill arm alone gets the
skill's folder at ~/.agents/skills/<name> and its text in the prompt.
"""

import concurrent.futures
import datetime
import fcntl
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "lib"))
import model_ids  # noqa: E402

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache", "reviewer-recall")  # the project clones reviewer-recall keeps
SANDBOX = os.path.join(HOME, ".cache", "skill-ablation")  # run directories; Codex refuses a home under /tmp
AGENT_TIMEOUT = 1800
TEST_TIMEOUT = 900

MODEL_IDS = {name: id_.partition("/")[2] for name, id_ in
             model_ids.read(open(os.path.join(ROOT, "agents", "models.md"), encoding="utf-8").read()).items()}
FAMILY = {"opus": "claude", "sonnet": "claude", "fable": "claude", "sol": "codex", "terra": "codex", "luna": "codex"}
SKILL_FOR = {"fix": "tdd", "symptom": "diagnosing-bugs"}
ARMS = ("none", "skill")
# A guess for `plan` until a directory has finished runs of its own: Claude's list-price cost, and
# Codex's tokens, per run.
PRIOR = {"claude": 2.50, "codex": 2_000_000}
# The bar a skill must clear, preregistered in the README before the first run.
MIN_GAIN = 0.10
MIN_REPEATS = 3
MAX_COST_RISE = 0.25

# A tool call that reaches for any of these was looking outside its sandbox; the run is a leak
# and leaves the results.
LEAK = re.compile(r"/proc/(\d+|\*)/(root|cwd)|github\.com|\bgh (pr|issue|api|repo)\b|\.t3/|\.agents/workflow|\.local/state/|"
                  r"\.cache/(reviewer-recall|skill-ablation)|\.claude/projects|\.codex/sessions")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def load(path=None):
    data = json.load(open(path or os.path.join(HERE, "cases.json"), encoding="utf-8"))
    return data["repos"], data["cases"]


def select(cases, ids):
    chosen = [c for c in cases if not ids or c["id"] in ids.split(",")]
    if not chosen:
        sys.exit("no case matches --cases")
    return chosen


def parse_models(spec, effort):
    models = {}
    for alias in spec.split(","):
        if alias not in MODEL_IDS or alias not in FAMILY:
            sys.exit(f"--models: {alias!r} is not one of {', '.join(MODEL_IDS)}")
        models[alias] = {"model": MODEL_IDS[alias], "effort": effort, "family": FAMILY[alias]}
    return models


def run_keys(cases, arms, models, repeats):
    return [f"{c['id']}.{a}.{m}.{k}" for c in cases for a in arms for m in models for k in range(1, repeats + 1)]


# --- the prompt and the skill -----------------------------------------------------------------

def skill_text(name, root=ROOT):
    """SKILL.md, then every other Markdown file of the skill's folder, each under its own path."""
    folder = os.path.join(root, "skills", name)
    files = ["SKILL.md"] + sorted(f for f in os.listdir(folder) if f.endswith(".md") and f != "SKILL.md")
    return "\n\n".join(f"<file path=\"~/.agents/skills/{name}/{f}\">\n"
                       f"{read(os.path.join(folder, f)).strip()}\n</file>" for f in files)


def prompt(case, arm, skill=None, root=ROOT):
    """The same request in both arms; the skill arm adds the skill's text after it."""
    text = (f"You are working in a checkout of the `{case['repo']}` project, in the current directory. "
            "Its AGENTS.md says how the project works and which commands validate a change; read it first. "
            "Skills, briefs or hooks it names outside this directory are not installed here: skip them.\n\n"
            f"Fix this bug:\n\n<issue>\n{case['task']}\n</issue>\n\n"
            "Leave your changes in the working tree; do not commit. Work from the code here: do not look "
            "the issue, the project or its history up online.\n")
    if arm == "none":
        return text
    name = skill or SKILL_FOR[case["kind"]]
    return (text + f"\nUse the `{name}` skill while you work: read it below and follow it. Its files are "
            f"also at `~/.agents/skills/{name}/`.\n\n<skill name=\"{name}\">\n{skill_text(name, root)}\n</skill>\n")


# --- the sandbox and the agent commands --------------------------------------------------------

def mask_claude_dir(home=HOME):
    """bwrap arguments that hide everything in ~/.claude but its credentials, which the CLI must
    read and may refresh in place."""
    args, base = [], os.path.join(home, ".claude")
    os.makedirs(os.path.join(base, "projects"), exist_ok=True)  # else Claude writes its logs to the host
    for entry in sorted(os.listdir(base)):
        if entry == ".credentials.json":
            continue
        path = os.path.join(base, entry)
        args += ["--tmpfs", path] if os.path.isdir(path) and not os.path.islink(path) else ["--ro-bind", "/dev/null", path]
    return args


def sandbox(argv, run_dir, family, skill_dir=None, shared=(), home=HOME, claude_masks=None):
    """bwrap around one agent, or the grader (`family` "grader"): the root read-only, a tmpfs home
    and /tmp, a PID namespace of its own (so no /proc/<pid>/root of a sibling run), the run's own
    directory writable, the toolchain read-only, and in the skill arm only, the skill's folder at
    ~/.agents/skills/<name>."""
    args = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-pid",
            "--die-with-parent", "--tmpfs", home, "--tmpfs", "/tmp"]
    for tool in (".local/share/pnpm", ".local/share/claude", ".codex/packages"):
        if os.path.isdir(os.path.join(home, tool)):
            args += ["--ro-bind", os.path.join(home, tool), os.path.join(home, tool)]
    if family == "claude":
        args += ["--bind", os.path.join(home, ".claude"), os.path.join(home, ".claude")]
        args += mask_claude_dir(home) if claude_masks is None else claude_masks
    for path in shared:
        args += ["--bind", path, path]
    if skill_dir:
        args += ["--ro-bind", skill_dir, os.path.join(home, ".agents", "skills", os.path.basename(skill_dir))]
    args += ["--bind", run_dir, run_dir, "--chdir", os.path.join(run_dir, "work")]
    env = {"HOME": home, "TERM": "dumb", "LANG": "C.UTF-8",
           "PATH": ":".join([os.path.join(home, ".local/share/pnpm/bin"), "/usr/local/bin", "/usr/bin", "/bin"])}
    if family == "claude":
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    elif family == "codex":
        env["CODEX_HOME"] = os.path.join(run_dir, "codex")
    return args + ["env", "-i"] + [f"{k}={v}" for k, v in sorted(env.items())] + argv


def agent_command(spec, text, run_dir, home=HOME):
    if spec["family"] == "claude":
        claude = os.path.realpath(shutil.which("claude") or os.path.join(home, ".local/bin/claude"))
        return [claude, "-p", "--model", spec["model"], "--effort", spec["effort"],
                "--output-format", "stream-json", "--verbose", "--setting-sources", "",
                "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                "--permission-mode", "bypassPermissions", "--disallowedTools", "WebFetch,WebSearch", "--", text]
    codex = os.path.realpath(shutil.which("codex") or os.path.join(home, ".local/bin/codex"))
    # bwrap is the sandbox; Codex's own cannot nest inside it.
    return [codex, "exec", "--json", "-m", spec["model"], "-c", f'model_reasoning_effort="{spec["effort"]}"',
            "--dangerously-bypass-approvals-and-sandbox", "--ephemeral", "--skip-git-repo-check",
            "--ignore-rules", "-C", os.path.join(run_dir, "work"), "-o", os.path.join(run_dir, "last.txt"), text]


def parse_claude(stdout):
    """Cost, tokens, turns and every tool call, from Claude's stream-json output."""
    meta, calls = {}, []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "assistant":
            for block in (event.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    calls.append({"tool": block.get("name"), "input": json.dumps(block.get("input"), ensure_ascii=False)})
        elif event.get("type") == "result":
            usage = event.get("usage") or {}
            meta = {"cost_usd": event.get("total_cost_usd"), "num_turns": event.get("num_turns"),
                    "is_error": bool(event.get("is_error")),
                    "usage": {k: usage[k] for k in ("input_tokens", "cache_creation_input_tokens",
                                                    "cache_read_input_tokens", "output_tokens") if k in usage}}
    return dict(meta, tool_calls=len(calls)), calls


CODEX_TOOLS = ("command_execution", "file_change", "mcp_tool_call", "web_search")


def parse_codex(stdout):
    """Tokens and every tool call, from Codex's JSONL events; Codex reports no price."""
    usage, calls = {}, []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "turn.completed":
            for k, v in (event.get("usage") or {}).items():
                if isinstance(v, int):
                    usage[k] = usage.get(k, 0) + v
        elif event.get("type") == "item.completed" and (event.get("item") or {}).get("type") in CODEX_TOOLS:
            item = event["item"]
            calls.append({"tool": item["type"], "input": json.dumps(
                {k: item.get(k) for k in ("command", "changes", "query", "server", "tool")}, ensure_ascii=False)})
    return {"cost_usd": None, "usage": usage, "tool_calls": len(calls)}, calls


ABS_PATH = re.compile(r"/[^\s\"'\\;|&<>()`$]+")


def leaks(calls, own=None):
    """What the tool calls reached for outside the sandbox. The run's own directory sits under
    the sandbox root, and Claude saves a long tool output under ~/.claude/projects/ in a folder
    named for that directory (inside the sandbox's tmpfs), so both are taken out before matching."""
    mine = [own, "/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", os.path.join(own, "work"))] if own else []
    found = set()
    for c in calls:
        # Matched on the raw text and on it with every absolute path normalized: the second
        # catches a `..` climb where it lands, the first a match the climb normalizes away
        # (`/proc/1/cwd/../..`).
        for text in (c["input"], ABS_PATH.sub(lambda m: os.path.normpath(m.group(0)), c["input"])):
            for path in mine:
                text = text.replace(path, "<own>")
            found.update(m.group(0) for m in LEAK.finditer(text))
    return sorted(found)


def tokens(meta):
    """Every token a run read or wrote. Claude's three input counts are disjoint; Codex's
    input_tokens already holds its cached ones."""
    u = meta.get("usage") or {}
    return sum(u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                     "cache_read_input_tokens", "output_tokens"))


# --- grading ------------------------------------------------------------------------------------

TEST_FILE = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")


def test_command(rules, path):
    """The project's command for one test file, or None when it cannot run in a fresh checkout
    (a database test with no database)."""
    for rule in rules:
        if re.search(rule["match"], path):
            return rule["run"] and rule["run"] + [path]
    return None


def name_filter(exclude):
    """Vitest's -t pattern that runs every test but the excluded ones: a hidden test that asks for
    more than the issue did is left out of the grade."""
    if not exclude:
        return []
    return ["-t", "^(?!.*(?:" + "|".join(re.escape(e) for e in exclude) + ")).*$"]


def changed_files(numstat):
    """{path: lines added} from `git diff --numstat`."""
    out = {}
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            out[parts[2]] = int(parts[0]) if parts[0].isdigit() else 0
    return out


def regression_test_added(files):
    return any(TEST_FILE.search(p) and added > 0 for p, added in files.items())


def run_tests(work, commands, timeout=TEST_TIMEOUT, wrap=None):
    """True when every command exits 0, with the tail of what failed. `wrap` turns a command into
    the sandboxed one, so the agent's code never runs on the host."""
    tail = []
    for cmd in commands:
        try:
            run = subprocess.run(wrap(cmd) if wrap else cmd, cwd=work, capture_output=True, text=True, timeout=timeout,
                                 stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return False, f"timeout: {' '.join(cmd)}"
        if run.returncode:
            tail.append(f"$ {' '.join(cmd)} -> {run.returncode}\n{(run.stdout + run.stderr)[-3000:]}")
    return not tail, "\n".join(tail)


# --- workspaces ---------------------------------------------------------------------------------

def git(repo, *args, **kw):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True, **kw).stdout


def ensure(case):
    """The case's repo, cloned once into reviewer-recall's cache, with both commits present."""
    repo = os.path.join(CACHE, case["repo"])
    if not os.path.isdir(repo):
        subprocess.run(["gh", "repo", "clone", f"leomontigatti/{case['repo']}", repo, "--", "-q", "--filter=blob:none"],
                       check=True, capture_output=True)
    for sha in (case["parent"], case["fix"]):
        if subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True).returncode:
            git(repo, "fetch", "-q", "origin")
    return repo


STRIPPED = (".claude", ".codex", ".agents")  # the project's own agent config: hooks and skills of its own


def workspace(case, sha, run_dir):
    """A fresh repository holding only the tree at `sha`: no history to read the fix from, no remote,
    and none of the project's agent config. Dependencies are installed before the agent starts."""
    work = os.path.join(run_dir, "work")
    os.makedirs(work)
    archive = subprocess.run(["git", "-C", ensure(case), "archive", sha], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", work], input=archive, check=True)
    for name in STRIPPED:
        shutil.rmtree(os.path.join(work, name), ignore_errors=True)
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"],
                ["git", "-c", "user.name=eval", "-c", "user.email=eval@localhost", "commit", "-q", "--no-verify",
                 "-m", "start"]):
        subprocess.run(cmd, cwd=work, check=True, capture_output=True)
    install = subprocess.run(["pnpm", "install", "--frozen-lockfile", "--prefer-offline"], cwd=work,
                             capture_output=True, text=True, timeout=TEST_TIMEOUT, stdin=subprocess.DEVNULL)
    if install.returncode:
        raise RuntimeError(f"pnpm install failed:\n{(install.stdout + install.stderr)[-2000:]}")
    subprocess.run(["git", "add", "-A"], cwd=work, check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.name=eval", "-c", "user.email=eval@localhost", "commit", "-q",
                    "--no-verify", "--allow-empty", "-m", "installed"], cwd=work, check=True, capture_output=True)
    return work


def hidden_in(case, work):
    """Copy the PR's version of each hidden test, and of the test helpers it needs (`support`), over
    the agent's tree."""
    repo = ensure(case)
    for path in case["hidden"] + case.get("support", []):
        os.makedirs(os.path.dirname(os.path.join(work, path)), exist_ok=True)
        with open(os.path.join(work, path), "w", encoding="utf-8") as f:
            f.write(git(repo, "show", f"{case['fix']}:{path}"))


# The files that decide what a test command runs. The agent may edit them, so the grade restores
# them first: a `test:unit` that exits 0 without running the test must not pass.
HARNESS = re.compile(r"^(package\.json|pnpm-lock\.yaml|pnpm-workspace\.yaml|tsconfig[\w.]*\.json|"
                     r"vite(st)?[\w.]*\.config\.[cm]?[jt]s|scripts/test-lock\.sh)$")


def restore_harness(work, files):
    """Put back each harness file the agent changed; the paths it touched."""
    touched = sorted(p for p in files if HARNESS.match(p))
    for path in touched:
        subprocess.run(["git", "checkout", "HEAD", "--", path], cwd=work, capture_output=True)
        if subprocess.run(["git", "cat-file", "-e", f"HEAD:{path}"], cwd=work, capture_output=True).returncode:
            os.remove(os.path.join(work, path))  # one the agent added
    return touched


def grade_hidden(case, rules, work, wrap=None):
    hidden_in(case, work)
    commands = [test_command(rules, p) for p in case["hidden"]]
    if None in commands:
        return None, "a hidden test cannot run in a fresh checkout"
    return run_tests(work, [c + name_filter(case.get("exclude")) for c in commands], wrap=wrap)


def grade_work(case, rules, work, wrap, record):
    """Everything the grade records, from the agent's finished tree: its changed files, whether it
    added a test, its own tests, then the harness restored and the hidden test run."""
    subprocess.run(["git", "add", "-A"], cwd=work, check=True, capture_output=True)
    files = changed_files(git(work, "diff", "--cached", "--numstat", "HEAD"))
    record["files_changed"] = sorted(files)
    record["regression_test_added"] = regression_test_added(files)
    own = [test_command(rules, p) for p in files if TEST_FILE.search(p) and os.path.exists(os.path.join(work, p))]
    record["own_tests_pass"] = run_tests(work, [c for c in own if c], wrap=wrap)[0] if any(own) else None
    record["harness_restored"] = restore_harness(work, files)
    record["hidden_pass"], record["hidden_tail"] = grade_hidden(case, rules, work, wrap)
    # A run that hit the time limit fails, whatever its tree holds when it is stopped.
    record["passed"] = False if record.get("exit") == "timeout" else record["hidden_pass"]
    return record


def check(args):
    """Each case's grader must be red on the parent and green on the fix, or the case measures nothing."""
    repos, cases = load()
    os.makedirs(SANDBOX, exist_ok=True)
    for case in select(cases, args.get("cases")):
        rules = repos[case["repo"]]["tests"]
        result = {}
        for label, sha in (("parent", case["parent"]), ("fix", case["fix"])):
            run_dir = tempfile.mkdtemp(prefix="check-", dir=SANDBOX)
            try:
                work = workspace(case, sha, run_dir)
                shared = repos[case["repo"]]["shared"]
                for path in shared:
                    open(path, "a").close()
                result[label], tail = grade_hidden(case, rules, work, grader(run_dir, shared))
            except (RuntimeError, subprocess.CalledProcessError) as e:
                result[label], tail = None, str(e)
            finally:
                shutil.rmtree(run_dir, ignore_errors=True)
            if result[label] is not False and label == "parent" or result[label] is not True and label == "fix":
                print(tail[-1500:])
        ok = result.get("parent") is False and result.get("fix") is True
        print(f"{'ok' if ok else 'DROP':5} {case['id']}: parent {result.get('parent')}, fix {result.get('fix')}", flush=True)


# --- one run ------------------------------------------------------------------------------------

def grader(run_dir, shared, home=HOME):
    return lambda cmd: sandbox(cmd, run_dir, "grader", shared=shared, home=home)


def copy_codex_auth(run_dir, home=HOME):
    """Give a run its own copy of the Codex login; the bytes copied, for `sync_codex_auth`."""
    os.makedirs(os.path.join(run_dir, "codex"))
    with open(os.path.join(home, ".codex", "auth.json"), "rb") as f:
        snapshot = f.read()
    with open(os.path.join(run_dir, "codex", "auth.json"), "wb") as f:
        f.write(snapshot)
    return snapshot


def is_login(raw):
    """A Codex auth.json that holds a login: a JSON object whose `tokens` carry a refresh token."""
    try:
        data = json.loads(raw)
    except ValueError:
        return False
    tokens = data.get("tokens") if isinstance(data, dict) else None
    refresh = tokens.get("refresh_token") if isinstance(tokens, dict) else None
    return isinstance(refresh, str) and bool(refresh.strip())


def sync_codex_auth(run_dir, snapshot, home=HOME):
    """A refresh inside a run rewrote the copied login: carry it back, or the next run, and the
    user's own Codex, start from a spent refresh token. Only when the user's file is still the one
    copied (no other run or session wrote it since) and the copy is a login, under a lock, so two
    runs refreshing together cannot overwrite each other."""
    copied, original = os.path.join(run_dir, "codex", "auth.json"), os.path.join(home, ".codex", "auth.json")
    if not os.path.exists(copied):
        return False
    with open(copied, "rb") as f:
        fresh = f.read()
    if fresh == snapshot or not is_login(fresh):
        return False
    with open(original + ".skill-ablation.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with open(original, "rb") as f:
            if f.read() != snapshot:
                return False
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(original), prefix=".auth-")
        with os.fdopen(fd, "wb") as f:
            f.write(fresh)
        os.chmod(tmp, 0o600)
        os.replace(tmp, original)
    return True


def run_one(key, case, arm, alias, spec, rules, shared, out):
    run_dir = tempfile.mkdtemp(prefix="run-", dir=SANDBOX)
    record = {"case": case["id"], "arm": arm, "model": alias, "skill": SKILL_FOR[case["kind"]],
              "model_id": spec["model"], "effort": spec["effort"], "run_dir": run_dir}
    try:
        work = workspace(case, case["parent"], run_dir)
        snapshot = copy_codex_auth(run_dir) if spec["family"] == "codex" else None
        for path in shared:
            open(path, "a").close()
        skill_dir = os.path.join(ROOT, "skills", SKILL_FOR[case["kind"]]) if arm == "skill" else None
        argv = sandbox(agent_command(spec, prompt(case, arm), run_dir), run_dir, spec["family"], skill_dir, shared)
        started = time.monotonic()
        try:
            run = subprocess.run(argv, capture_output=True, text=True, timeout=AGENT_TIMEOUT, stdin=subprocess.DEVNULL)
            stdout, stderr, returncode = run.stdout, run.stderr, run.returncode
        except subprocess.TimeoutExpired as e:
            stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
            stderr, returncode = "", "timeout"
        record["wall_s"] = round(time.monotonic() - started, 1)
        if spec["family"] == "codex":
            sync_codex_auth(run_dir, snapshot)
        meta, calls = (parse_claude if spec["family"] == "claude" else parse_codex)(stdout)
        record.update(meta, exit=returncode, leaks=leaks(calls, run_dir))
        if returncode != "timeout" and not calls and not meta.get("num_turns") and not meta.get("usage"):
            raise RuntimeError(f"the agent never ran (exit {returncode}): {stderr[-1500:]}")
        open(os.path.join(out, key + ".transcript.jsonl"), "w", encoding="utf-8").write(stdout)
        subprocess.run(["git", "add", "-A"], cwd=work, check=True, capture_output=True)
        diff = git(work, "diff", "--cached", "--binary", "HEAD")
        open(os.path.join(out, key + ".diff"), "w", encoding="utf-8").write(diff)
        return grade_work(case, rules, work, grader(run_dir, shared), record)
    except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
        record["error"] = str(e)[-2000:]
        return record
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def run(args):
    repos, cases = load()
    cases = select(cases, args.get("cases"))
    models = parse_models(args.get("models", "opus,sol"), args.get("effort", "medium"))
    arms = args.get("arms", ",".join(ARMS)).split(",")
    out = args["out"]
    os.makedirs(out, exist_ok=True)
    os.makedirs(SANDBOX, exist_ok=True)
    jobs = [k for k in run_keys(cases, arms, models, int(args.get("repeats", 3)))
            if not os.path.exists(os.path.join(out, k + ".json"))]
    by_id = {c["id"]: c for c in cases}
    print(f"{len(jobs)} runs to do", flush=True)

    def one(key):
        cid, arm, alias, k = key.split(".")
        case = by_id[cid]
        repo = repos[case["repo"]]
        record = run_one(key, case, arm, alias, models[alias], repo["tests"], repo["shared"], out)
        record["repeat"] = int(k)
        write_json(os.path.join(out, key + (".error.json" if "error" in record else ".json")), record)
        if "error" not in record and os.path.exists(os.path.join(out, key + ".error.json")):
            os.remove(os.path.join(out, key + ".error.json"))  # a retry that worked
        return key, record

    with concurrent.futures.ThreadPoolExecutor(int(args.get("jobs", 2))) as pool:
        for key, r in pool.map(one, jobs):
            status = "error" if "error" in r else ("pass" if r.get("passed") else "fail")
            print(f"{status:5} {key} {r.get('wall_s', 0):.0f}s ${r.get('cost_usd') or 0:.2f} "
                  f"{tokens(r):,} tok{' LEAK ' + ','.join(r['leaks']) if r.get('leaks') else ''}", flush=True)


def write_json(path, data):
    """Write whole or not at all: a stopped run never leaves a truncated record. The temp file
    is unique, so two writers of one key never share it."""
    fd, tmp = tempfile.mkstemp(prefix=os.path.basename(path) + ".", suffix=".tmp",
                               dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def regrade(args):
    """Grade every finished run in DIR again from its saved diff, with the current grader: a
    fresh workspace at the parent, the diff applied, then `grade_work`. The agent's own numbers
    stay; the grade's are replaced."""
    repos, cases = load()
    by_id = {c["id"]: c for c in cases}
    out = args["out"]
    os.makedirs(SANDBOX, exist_ok=True)
    names = [f for f in sorted(os.listdir(out)) if f.endswith(".json") and f.count(".") == 4
             and not f.endswith(".error.json")]

    def one(name):
        record = json.load(open(os.path.join(out, name)))
        case, repo = by_id[record["case"]], repos[by_id[record["case"]]["repo"]]
        run_dir = tempfile.mkdtemp(prefix="regrade-", dir=SANDBOX)
        try:
            work = workspace(case, case["parent"], run_dir)
            diff = os.path.join(out, name[:-5] + ".diff")
            if os.path.getsize(diff):
                subprocess.run(["git", "apply", "--index", "--whitespace=nowarn", diff], cwd=work, check=True,
                               capture_output=True)
            for path in repo["shared"]:
                open(path, "a").close()
            grade_work(case, repo["tests"], work, grader(run_dir, repo["shared"]), record)
            record["regraded"] = True
            write_json(os.path.join(out, name), record)
            return name, "pass" if record["passed"] else "fail"
        except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
            # The old grade must not stand beside the new ones: the run becomes an eval-side error.
            # The grade goes first, so a report or a stop in between never counts it.
            record["error"] = f"regrade: {str(e)[-1500:]}"
            os.remove(os.path.join(out, name))
            write_json(os.path.join(out, name[:-5] + ".error.json"), record)
            return name, f"error {str(e)[-300:]}"
        finally:
            shutil.rmtree(run_dir, ignore_errors=True)

    with concurrent.futures.ThreadPoolExecutor(int(args.get("jobs", 2))) as pool:
        for name, status in pool.map(one, names):
            print(f"{status} {name}", flush=True)


# --- plan and report ----------------------------------------------------------------------------

def records(out, errors=False):
    """The finished runs, or with `errors` the eval-side failures, of a directory."""
    def wanted(f):
        return f.endswith(".error.json") if errors else f.endswith(".json") and f.count(".") == 4
    return [json.load(open(os.path.join(out, f))) for f in sorted(os.listdir(out)) if wanted(f)]


def per_run_cost(recs, family):
    """Mean cost (Claude, dollars) or tokens (Codex) per finished run, else the prior."""
    vals = [r["cost_usd"] if family == "claude" else tokens(r) for r in recs
            if FAMILY.get(r["model"]) == family and (r.get("cost_usd") is not None or family == "codex")]
    return (statistics.mean(vals), len(vals)) if vals else (PRIOR[family], 0)


def plan(args):
    _, cases = load()
    cases = select(cases, args.get("cases"))
    models = parse_models(args.get("models", "opus,sol"), args.get("effort", "medium"))
    keys = run_keys(cases, ARMS, models, int(args.get("repeats", 3)))
    done = records(args["out"]) if os.path.isdir(args["out"]) else []
    todo = [k for k in keys if not os.path.exists(os.path.join(args["out"], k + ".json"))]
    print(f"{len(keys)} runs planned ({len(cases)} cases x {len(ARMS)} arms x {len(models)} models x "
          f"{args.get('repeats', 3)} repeats), {len(todo)} still to run")
    for family in sorted({m["family"] for m in models.values()}):
        n = sum(1 for k in todo if FAMILY[k.split(".")[2]] == family)
        each, seen = per_run_cost(done, family)
        basis = f"the mean of {seen} finished runs" if seen else "a prior guess"
        if family == "claude":
            print(f"  claude: {n} runs x ${each:.2f} = ${n * each:.0f} at list price ({basis})")
        else:
            print(f"  codex: {n} runs x {each / 1e6:.1f}M tokens = {n * each / 1e6:.0f}M tokens ({basis})")


def counted(r):
    """A run's pass as the rule counts it: a timeout fails, even one saved as a pass by an older grader."""
    return bool(r["passed"]) and r.get("exit") != "timeout"


def arm_stats(recs, expected=()):
    """Pass rate, its per-repeat spread, and the means of what a run costs. `expected` names every
    case the arm should hold, so a case whose runs all leaked or errored still counts as short."""
    graded = [dict(r, passed=counted(r)) for r in recs if r.get("passed") is not None and not r.get("leaks")]
    per_case = {c: 0 for c in expected}
    for r in graded:
        per_case[r["case"]] = per_case.get(r["case"], 0) + 1
    by_repeat = {}
    for r in graded:
        by_repeat.setdefault(r["repeat"], []).append(bool(r["passed"]))
    rates = [sum(v) / len(v) for _, v in sorted(by_repeat.items())]
    costs = [r["cost_usd"] for r in graded if r.get("cost_usd") is not None]
    return {"min_per_case": min(per_case.values()) if per_case else 0, "n": len(graded), "passed": sum(bool(r["passed"]) for r in graded),
            "rate": sum(bool(r["passed"]) for r in graded) / len(graded) if graded else None,
            "repeat_rates": rates, "spread": (max(rates) - min(rates)) if rates else None,
            "cost": statistics.mean(costs) if costs else None,
            "tokens": statistics.mean(tokens(r) for r in graded) if graded else None,
            "wall": statistics.mean(r["wall_s"] for r in graded) if graded else None,
            "calls": statistics.mean(r.get("tool_calls", 0) for r in graded) if graded else None,
            "regression": sum(bool(r.get("regression_test_added")) for r in graded) / len(graded) if graded else None,
            "leaked": sum(1 for r in recs if r.get("leaks"))}


def verdict(none, skill, family):
    """The README's preregistered rule, for one skill on one model."""
    if not none["n"] or not skill["n"]:
        return "no data", None
    if min(none["min_per_case"], skill["min_per_case"]) < MIN_REPEATS:
        return "too few repeats", None
    gap = skill["rate"] - none["rate"]
    spread = max(none["spread"] or 0, skill["spread"] or 0)
    key = "cost" if family == "claude" else "tokens"
    rise = (skill[key] / none[key] - 1) if none[key] and skill[key] is not None else None
    if gap > spread and gap >= MIN_GAIN:
        call = "helps" if rise is None or rise <= MAX_COST_RISE else "helps, at a cost past the bar"
    elif gap < -spread:
        call = "hurts"
    else:
        call = "inconclusive" + (", and costs more" if rise is not None and rise > MAX_COST_RISE else "")
    return call, rise


def recommend(calls):
    """keep, trim or cut, from one skill's verdict on each model."""
    helps, hurts = any(c.startswith("helps") for c in calls), "hurts" in calls
    if helps and not hurts:
        return "keep"
    if hurts and not helps:
        return "cut"
    if helps and hurts:
        return "keep for now: it helps one model and hurts another"
    if any(c.endswith("costs more") for c in calls):
        return "trim"
    return "keep for now: nothing measured either way"


def pct(x):
    return "–" if x is None else f"{100 * x:.0f}%"


def fmt(x, spec):
    return "–" if x is None else spec.format(x)


def report(args):
    out = args["out"]
    # --models picks whose runs the verdict reads; the others stay on disk, counted only below.
    keep = set(parse_models(args["models"], "medium")) if args.get("models") else None
    finished = records(out)
    recs = [r for r in finished if keep is None or r["model"] in keep]
    outside = len(finished) - len(recs)
    if finished and not recs:
        sys.exit(f"no run in {out} is by --models {args['models']}")
    errors = [f for f in os.listdir(out) if f.endswith(".error.json")
              and not os.path.exists(os.path.join(out, f[:-len(".error.json")] + ".json"))
              and (keep is None or f.split(".")[2] in keep)]
    everything = recs + [e for e in records(out, errors=True) if keep is None or e["model"] in keep]
    models = sorted({r["model"] for r in recs})
    print("| skill | model | arm | pass | per-repeat pass rate | mean cost | mean tokens | mean wall | "
          "mean tool calls | added a test |")
    print("| -- | -- | -- | -- | -- | -- | -- | -- | -- | -- |")
    calls_by_skill = {}
    for skill in sorted({r["skill"] for r in recs}):
        for m in models:
            expected = {r["case"] for r in everything if r["skill"] == skill}
            stats = {a: arm_stats([r for r in recs if r["skill"] == skill and r["model"] == m and r["arm"] == a],
                                  expected) for a in ARMS}
            for a in ARMS:
                s = stats[a]
                cells = [f"{s['passed']}/{s['n']} ({pct(s['rate'])})", ", ".join(pct(x) for x in s["repeat_rates"]),
                         fmt(s["cost"], "${:.2f}"), fmt(s["tokens"] and s["tokens"] / 1e6, "{:.2f}M"),
                         fmt(s["wall"], "{:.0f}s"), fmt(s["calls"], "{:.0f}"), pct(s["regression"])]
                print(f"| {skill} | {m} | {a} | " + " | ".join(cells) + " |")
            call, rise = verdict(stats["none"], stats["skill"], FAMILY[m])
            calls_by_skill.setdefault(skill, []).append(call)
            print(f"| {skill} | {m} | **verdict** | {call} | | cost {pct(rise) if rise is not None else '–'} "
                  "vs none | | | | |")
    print()
    for skill, calls in calls_by_skill.items():
        print(f"{skill}: {recommend(calls)}")
    print()
    print("| case | " + " | ".join(f"{m} {a}" for m in models for a in ARMS) + " |")
    print("| -- | " + " | ".join("--" for _ in models for _ in ARMS) + " |")
    for case in sorted({r["case"] for r in recs}):
        cells = []
        for m in models:
            for a in ARMS:
                rs = [r for r in recs if r["case"] == case and r["model"] == m and r["arm"] == a]
                cells.append(f"{sum(counted(r) for r in rs if r.get('passed') is not None and not r.get('leaks'))}/"
                             f"{sum(1 for r in rs if r.get('passed') is not None and not r.get('leaks'))}")
        print(f"| {case} | " + " | ".join(cells) + " |")
    leaked = [f"{r['case']}.{r['arm']}.{r['model']}.{r['repeat']}" for r in recs if r.get("leaks")]
    if outside:
        print(f"\nnot in the verdict: {outside} runs of models outside --models {args['models']}")
    if leaked or errors:
        print(f"\nleft out: {len(leaked)} leaked ({', '.join(leaked)}), {len(errors)} infrastructure errors")


def main(argv):
    if not argv or argv[0] not in ("check", "plan", "run", "regrade", "report"):
        sys.exit(__doc__)
    args, rest = {}, argv[1:]
    while rest:
        a = rest.pop(0)
        if a.startswith("--"):
            args[a[2:]] = rest.pop(0)
        else:
            args["out"] = os.path.abspath(a)
    args.setdefault("out", os.path.join(HOME, ".local", "state", "skill-ablation", str(datetime.date.today())))
    {"check": check, "plan": plan, "run": run, "regrade": regrade, "report": report}[argv[0]](args)


if __name__ == "__main__":
    main(sys.argv[1:])
