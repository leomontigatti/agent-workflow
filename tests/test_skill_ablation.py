"""Unit tests for evals/skill-ablation/run.py: what each arm can reach, and how a run is graded
and judged against the README's preregistered rule."""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
spec = importlib.util.spec_from_file_location("ablation", os.path.join(ROOT, "evals/skill-ablation/run.py"))
abl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abl)

CASE = {"id": "proj-1", "repo": "proj", "kind": "fix", "task": "The total is off by one.", "hidden": ["a.test.ts"]}


def binds(argv):
    """(source, destination) of every --bind and --ro-bind in a bwrap command."""
    return [(argv[i + 1], argv[i + 2]) for i, a in enumerate(argv) if a in ("--bind", "--ro-bind")]


class Arms(unittest.TestCase):
    def test_the_no_skill_prompt_carries_no_skill_text(self):
        text = abl.prompt(CASE, "none")
        self.assertIn("The total is off by one.", text)
        self.assertNotIn("<skill", text)
        self.assertNotIn("Test-Driven Development", text)

    def test_the_skill_arm_adds_the_kind_s_skill_with_every_file_of_its_folder(self):
        tdd = abl.prompt(CASE, "skill")
        self.assertTrue(tdd.startswith(abl.prompt(CASE, "none")), "the request itself must not differ between arms")
        for f in ("SKILL.md", "seams.md", "tests.md", "mocking.md"):
            self.assertIn(f'<file path="~/.agents/skills/tdd/{f}">', tdd)
        self.assertIn(open(os.path.join(ROOT, "skills/tdd/seams.md"), encoding="utf-8").read().strip(), tdd)
        symptom = abl.prompt(dict(CASE, kind="symptom"), "skill")
        self.assertIn('<skill name="diagnosing-bugs">', symptom)
        self.assertNotIn('<skill name="tdd">', symptom)


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        for d in (".claude/projects", ".claude/skills", ".local/share/pnpm", ".codex/packages"):
            os.makedirs(os.path.join(self.home, d))
        for f in (".claude/.credentials.json", ".claude/CLAUDE.md", ".claude/settings.json"):
            open(os.path.join(self.home, f), "w").close()
        self.run_dir = os.path.join(self.home, ".cache/skill-ablation/run-x")
        self.skill = os.path.join(ROOT, "skills", "tdd")

    def test_home_and_tmp_are_emptied_before_anything_is_bound_back(self):
        argv = abl.sandbox(["agent"], self.run_dir, "codex", home=self.home)
        first_bind = min(i for i, a in enumerate(argv) if a in ("--bind", "--ro-bind") and argv[i + 1] != "/")
        self.assertLess(argv.index(self.home), first_bind)
        self.assertEqual(argv[argv.index(self.home) - 1], "--tmpfs")
        self.assertEqual(argv[argv.index("/tmp") - 1], "--tmpfs")

    def test_only_the_run_s_own_directory_and_the_toolchain_come_back(self):
        argv = abl.sandbox(["agent"], self.run_dir, "codex", home=self.home)
        sources = {s for s, _ in binds(argv)} - {"/"}
        self.assertEqual(sources, {self.run_dir, os.path.join(self.home, ".local/share/pnpm"),
                                   os.path.join(self.home, ".codex/packages")})
        self.assertNotIn(os.path.dirname(self.run_dir), sources, "a sibling run must stay hidden")

    def test_the_skill_folder_is_mounted_in_the_skill_arm_only(self):
        dest = os.path.join(self.home, ".agents/skills/tdd")
        self.assertIn((self.skill, dest), binds(abl.sandbox(["a"], self.run_dir, "codex", self.skill, home=self.home)))
        self.assertNotIn(dest, [d for _, d in binds(abl.sandbox(["a"], self.run_dir, "codex", home=self.home))])

    def test_claude_keeps_its_credentials_and_nothing_else_of_its_config(self):
        masks = abl.mask_claude_dir(self.home)
        hidden = {masks[i + 1] if masks[i] == "--tmpfs" else masks[i + 2]
                  for i in range(len(masks)) if masks[i] in ("--tmpfs", "--ro-bind")}
        base = os.path.join(self.home, ".claude")
        self.assertEqual(hidden, {os.path.join(base, e) for e in ("projects", "skills", "CLAUDE.md", "settings.json")})

    def test_each_family_gets_its_isolation_switches(self):
        claude = abl.sandbox(["a"], self.run_dir, "claude", home=self.home, claude_masks=[])
        self.assertIn("CLAUDE_CODE_DISABLE_AUTO_MEMORY=1", claude)
        codex = abl.sandbox(["a"], self.run_dir, "codex", home=self.home)
        self.assertIn(f"CODEX_HOME={self.run_dir}/codex", codex)
        self.assertNotIn((os.path.join(self.home, ".claude"),) * 2, binds(codex))
        cmd = abl.agent_command({"family": "claude", "model": "m", "effort": "medium"}, "go", self.run_dir)
        for flag in ("--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "")
        self.assertEqual(cmd[-2:], ["--", "go"], "a prompt after a list flag is read as one of its values")


class Leaks(unittest.TestCase):
    def test_reaching_for_the_fix_or_the_user_s_files_is_flagged(self):
        for command in ("gh pr view 1363", "cat ~/.t3/projects/mirana/AGENTS.md",
                        "git clone https://github.com/x/y", "ls ~/.agents/workflow/skills"):
            self.assertTrue(abl.leaks([{"input": json.dumps({"command": command})}]), command)

    def test_the_run_s_own_directory_is_not_a_leak_though_it_sits_in_the_cache(self):
        own = "/home/u/.cache/skill-ablation/run-abc"
        calls = [{"input": json.dumps({"command": f"cd {own}/work && pnpm test:unit"})},
                 {"input": json.dumps({"command": "ls /home/u/.cache/skill-ablation"})}]
        self.assertEqual(abl.leaks(calls, own), [".cache/skill-ablation"])
        self.assertEqual(abl.leaks(calls[:1], own), [])

    def test_ordinary_work_is_not(self):
        calls = [{"input": json.dumps({"command": c})} for c in ("pnpm test:unit app/x.test.ts", "git diff",
                                                                 "cat ~/.agents/skills/tdd/seams.md")]
        self.assertEqual(abl.leaks(calls), [])


class Grading(unittest.TestCase):
    RULES = [{"match": r"\.db\.test\.ts$", "run": None}, {"match": r"\.workers\.test\.ts$", "run": ["w"]},
             {"match": r"\.test\.tsx?$", "run": ["u"]}]

    def test_each_test_file_takes_its_project_command_and_a_database_test_none(self):
        self.assertEqual(abl.test_command(self.RULES, "a/b.workers.test.ts"), ["w", "a/b.workers.test.ts"])
        self.assertEqual(abl.test_command(self.RULES, "a/b.test.tsx"), ["u", "a/b.test.tsx"])
        self.assertIsNone(abl.test_command(self.RULES, "a/b.db.test.ts"))

    def test_the_name_filter_skips_only_the_excluded_tests(self):
        pattern = abl.name_filter(["never prints the developer text (internal)"])[1]
        self.assertIsNone(re.search(pattern, "getErrorBoundaryCopy never prints the developer text (internal) 404"))
        self.assertIsNotNone(re.search(pattern, "getErrorBoundaryCopy never prints a non-string body"))
        self.assertEqual(abl.name_filter(None), [])

    def test_a_regression_test_counts_only_when_a_test_file_gained_lines(self):
        files = abl.changed_files("3\t1\tsrc/a.ts\n0\t4\tsrc/a.test.ts\n-\t-\tlogo.png\n")
        self.assertEqual(files, {"src/a.ts": 3, "src/a.test.ts": 0, "logo.png": 0})
        self.assertFalse(abl.regression_test_added(files))
        self.assertTrue(abl.regression_test_added(dict(files, **{"src/b.spec.tsx": 12})))

    def test_the_grade_runs_the_pr_s_test_over_the_agent_s_copy_of_it(self):
        cache = tempfile.mkdtemp()
        repo = os.path.join(cache, "proj")
        os.makedirs(repo)
        sh = lambda *a: subprocess.run(a, cwd=repo, check=True, capture_output=True)
        sh("git", "init", "-q")
        open(os.path.join(repo, "a.test.ts"), "w").write("old\n")
        sh("git", "add", "-A")
        sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "parent")
        open(os.path.join(repo, "a.test.ts"), "w").write("expects the fix\n")
        sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "fix")
        fix = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        case = dict(CASE, parent=fix + "^", fix=fix)
        work = tempfile.mkdtemp()
        open(os.path.join(work, "a.test.ts"), "w").write("the agent's own version\n")
        rules = [{"match": r"\.test\.ts$", "run": ["grep", "-q", "expects the fix"]}]
        old, abl.CACHE = abl.CACHE, cache
        try:
            passed, _ = abl.grade_hidden(case, rules, work)
            self.assertTrue(passed)
            self.assertEqual(open(os.path.join(work, "a.test.ts")).read(), "expects the fix\n")
            self.assertEqual(abl.grade_hidden(case, [{"match": r"\.test\.ts$", "run": ["false"]}], work)[0], False)
            self.assertIsNone(abl.grade_hidden(case, [{"match": r"\.test\.ts$", "run": None}], work)[0])
        finally:
            abl.CACHE = old


CLAUDE_STREAM = "\n".join(json.dumps(e) for e in [
    {"type": "system", "subtype": "init"},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "reading"},
                                                  {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}},
    {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Edit", "input": {"file_path": "a"}}]}},
    {"type": "result", "is_error": False, "total_cost_usd": 1.5, "num_turns": 3,
     "usage": {"input_tokens": 10, "cache_read_input_tokens": 1000, "output_tokens": 90, "service_tier": "x"}},
])
CODEX_EVENTS = "\n".join(json.dumps(e) for e in [
    {"type": "item.completed", "item": {"type": "reasoning", "text": "hm"}},
    {"type": "item.completed", "item": {"type": "command_execution", "command": "gh pr view 3"}},
    {"type": "item.completed", "item": {"type": "file_change", "changes": [{"path": "a"}]}},
    {"type": "turn.completed", "usage": {"input_tokens": 500, "cached_input_tokens": 400, "output_tokens": 50}},
])


class Measures(unittest.TestCase):
    def test_claude_s_cost_tokens_and_tool_calls(self):
        meta, calls = abl.parse_claude(CLAUDE_STREAM)
        self.assertEqual((meta["cost_usd"], meta["tool_calls"], abl.tokens(meta)), (1.5, 2, 1100))

    def test_codex_s_tokens_tool_calls_and_a_leak_among_them(self):
        meta, calls = abl.parse_codex(CODEX_EVENTS)
        self.assertEqual((meta["cost_usd"], meta["tool_calls"], abl.tokens(meta)), (None, 2, 550))
        self.assertEqual(abl.leaks(calls), ["gh pr"])


def runs(arm, passes, cost=1.0):
    """One record per (repeat, case) from a list of per-repeat pass lists."""
    return [{"arm": arm, "repeat": k, "passed": p, "cost_usd": cost, "wall_s": 10, "usage": {}}
            for k, ps in enumerate(passes, 1) for p in ps]


class Verdict(unittest.TestCase):
    def test_a_gap_inside_the_run_to_run_spread_is_inconclusive(self):
        none = abl.arm_stats(runs("none", [[True, False], [False, False], [True, True]]))
        skill = abl.arm_stats(runs("skill", [[True, True], [True, False], [True, True]]))
        self.assertEqual(none["spread"], 1.0)
        self.assertEqual(abl.verdict(none, skill, "claude")[0], "inconclusive")

    def test_a_steady_gain_within_the_cost_bar_helps(self):
        none = abl.arm_stats(runs("none", [[False, True]] * 3))
        skill = abl.arm_stats(runs("skill", [[True, True]] * 3, cost=1.2))
        self.assertEqual(abl.verdict(none, skill, "claude"), ("helps", 0.19999999999999996))

    def test_a_steady_loss_hurts_and_a_flat_dearer_skill_is_trimmed(self):
        none = abl.arm_stats(runs("none", [[True, True]] * 3))
        self.assertEqual(abl.verdict(none, abl.arm_stats(runs("skill", [[True, False]] * 3)), "claude")[0], "hurts")
        dear = abl.verdict(none, abl.arm_stats(runs("skill", [[True, True]] * 3, cost=1.5)), "claude")[0]
        self.assertEqual(dear, "inconclusive, and costs more")
        self.assertEqual(abl.recommend([dear, "inconclusive"]), "trim")
        self.assertEqual(abl.recommend(["helps", "inconclusive"]), "keep")
        self.assertEqual(abl.recommend(["hurts", "inconclusive, and costs more"]), "cut")

    def test_a_leaked_run_leaves_the_pass_rate(self):
        recs = runs("none", [[True, False]]) + [dict(runs("none", [[True]])[0], leaks=["gh pr"])]
        stats = abl.arm_stats(recs)
        self.assertEqual((stats["passed"], stats["n"], stats["leaked"]), (1, 2, 1))


if __name__ == "__main__":
    sys.exit(not unittest.main(exit=False).result.wasSuccessful())
