"""Tests for skills/retro/scripts/sessions.py: where a retro's window starts."""

import json
import os
import subprocess
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SCRIPT = os.path.join(ROOT, "skills/retro/scripts/sessions.py")

STATE = """# Retro 2026-11-09: agent-workflow, infra, rubens

retro-window: agent-workflow 2026-10-25T21:37:16Z..2026-11-09T13:15:58Z
retro-window: infra 2026-10-26T13:16:16Z..2026-11-09T13:16:16Z
retro-window: rubens 2026-10-26T13:16:34Z..2026-11-09T13:16:34Z
"""


def shell(call_id, command, start, end, name="Bash", error=False):
    """A Claude tool call and its result, `start` and `end` as HH:MM:SS on one day."""
    return [
        {"type": "assistant", "timestamp": f"2026-12-07T{start}Z", "message": {"content": [
            {"type": "tool_use", "id": call_id, "name": name, "input": {"command": command}}]}},
        {"type": "user", "timestamp": f"2026-12-07T{end}Z", "message": {"content": [
            {"type": "tool_result", "tool_use_id": call_id, "is_error": error, "content": "out"}]}},
    ]


class Home(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.state = os.path.join(self.home, ".local/state/retro")
        os.makedirs(self.state)
        self.repos = {}
        for name in ("rubens", "infra"):
            path = os.path.join(self.home, "projects", name)
            os.makedirs(path)
            subprocess.run(["git", "init", "-q", path], check=True)
            self.repos[name] = path


class Window(Home):
    def state_file(self, name, text):
        open(os.path.join(self.state, name), "w").write(text)

    def session(self, repo, sid, text, ts="2026-11-10T09:00:00Z"):
        d = os.path.join(self.home, ".claude/projects", sid)
        os.makedirs(d)
        cwd = self.repos[repo]
        rows = [
            {"type": "user", "timestamp": ts, "cwd": cwd, "message": {"role": "user", "content": "/retro"}},
            {"type": "assistant", "timestamp": ts, "cwd": cwd,
             "message": {"content": [{"type": "text", "text": text}, {"type": "tool_use", "name": "Bash", "input": {}}]}},
            {"type": "user", "timestamp": ts, "cwd": cwd, "message": {"role": "user", "content": "thanks"}},
        ]
        with open(os.path.join(d, sid + ".jsonl"), "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)

    def run_script(self, *repos):
        args = [a for r in repos for a in ("--repo", self.repos[r])]
        env = dict(os.environ, HOME=self.home)
        out = subprocess.run(["python3", "-I", SCRIPT, *args], env=env, capture_output=True, text=True, check=True)
        return [l.split("\t") for l in out.stdout.splitlines() if l.startswith("window\t")]

    def test_a_retro_run_elsewhere_chains_through_its_state_file(self):
        self.state_file("2026-11-09.md", STATE)
        [window] = self.run_script("rubens")
        self.assertTrue(window[1].startswith("2026-11-09T13:16:34Z.."), window)
        self.assertEqual(window[2], "last retro (2026-11-09.md)")

    def test_a_marker_for_another_repo_is_not_this_repos(self):
        self.state_file("2026-11-09.md", STATE.replace("retro-window: rubens", "retro-window: rubens-old"))
        [window] = self.run_script("rubens")
        self.assertTrue(window[2].startswith("default 14 days"), window)

    def test_an_in_session_marker_without_a_name_still_counts(self):
        self.session("rubens", "s1", "retro-window: 2026-11-01T00:00:00Z..2026-11-10T08:00:00Z")
        [window] = self.run_script("rubens")
        self.assertTrue(window[1].startswith("2026-11-10T08:00:00Z.."), window)
        self.assertEqual(window[2], "last retro (session s1)")

    def test_the_latest_marker_wins_across_session_and_state(self):
        self.state_file("2026-11-09.md", STATE)
        self.session("rubens", "s1", "retro-window: rubens 2026-11-01T00:00:00Z..2026-11-02T00:00:00Z")
        [window] = self.run_script("rubens")
        self.assertEqual(window[2], "last retro (2026-11-09.md)")
        self.state_file("2026-11-09.md", "")
        [window] = self.run_script("rubens")
        self.assertEqual(window[2], "last retro (session s1)")

    def test_an_in_session_marker_for_another_repo_is_skipped(self):
        self.session("rubens", "s1", "retro-window: infra 2026-11-01T00:00:00Z..2026-11-10T08:00:00Z")
        [window] = self.run_script("rubens")
        self.assertNotEqual(window[2], "last retro (session s1)")

    def test_each_repo_gets_its_own_table(self):
        self.state_file("2026-11-09.md", STATE)
        rubens, infra = self.run_script("rubens", "infra")
        self.assertTrue(rubens[1].startswith("2026-11-09T13:16:34Z.."), rubens)
        self.assertTrue(infra[1].startswith("2026-11-09T13:16:16Z.."), infra)


class Skeleton(unittest.TestCase):
    def skeleton(self, rows):
        path = os.path.join(tempfile.mkdtemp(), "s.jsonl")
        with open(path, "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
        out = subprocess.run(["python3", "-I", SCRIPT, "--skeleton", path], capture_output=True, text=True, check=True)
        return out.stdout.splitlines()

    def queued(self, prompt, mode="prompt"):
        return {"type": "attachment", "timestamp": "2026-12-07T13:21:20Z",
                "attachment": {"type": "queued_command", "prompt": prompt, "commandMode": mode}}

    def test_a_message_queued_while_the_agent_works_is_a_user_line(self):
        lines = self.skeleton([
            self.queued("and merge [Review comment: #216]"),
            self.queued([{"type": "text", "text": "use the other port"}, {"type": "image"}]),
            self.queued([{"type": "image"}, {"type": "text", "text": ""}, {"type": "text", "text": ""}]),
            self.queued([{"type": "text", "text": ""}]),
        ])
        self.assertEqual(lines, ["1 13:21 USER (queued) and merge [Review comment: #216]",
                                 "2 13:21 USER (queued) use the other port",
                                 "3 13:21 USER (queued) [image]"])

    def test_a_queued_task_notification_is_a_notify_line(self):
        lines = self.skeleton([self.queued("<task-notification>done</task-notification>", "task-notification")])
        self.assertEqual(lines, ["1 13:21 NOTIFY <task-notification>done</task-notification>"])

    def test_a_shell_command_of_30_seconds_is_a_slow_line_with_its_command(self):
        lines = self.skeleton([*shell("a", "pnpm test", "13:00:00", "13:00:30"),
                               *shell("b", "git status", "13:01:00", "13:01:29"),
                               *shell("c", "ask", "13:02:00", "13:09:00", name="AskUserQuestion")])
        self.assertEqual([l for l in lines if "SLOW" in l], ["2 13:00 SLOW[30 s] pnpm test"])

    def test_a_slow_command_that_fails_keeps_its_error_line(self):
        lines = self.skeleton(shell("a", "pnpm test", "13:00:00", "13:02:00", error=True))
        self.assertEqual(lines[1:], ["2 13:02 SLOW[120 s] pnpm test", "2 13:02 ERROR out"])

    def test_a_result_that_does_not_time_the_command_is_no_slow_line(self):
        lost, refused, stopped = (shell(i, i, "13:00:00", "13:05:00", error=True) for i in ("lost", "refused", "stopped"))
        lost[1].update(toolDenialKind="interrupted", toolCallEnded="end_unknown")
        refused[1].update(toolDenialKind="user-rejected")
        stopped[1].update(toolDenialKind="user-rejected", toolCallEnded="stopped_during_run")
        asleep = shell("asleep", "asleep", "14:00:00", "23:00:00")
        lines = self.skeleton([*lost, *refused, *stopped, *asleep])
        self.assertEqual([l for l in lines if "SLOW" in l], ["6 13:05 SLOW[300 s] stopped"])
        self.assertEqual(len([l for l in lines if "ERROR" in l]), 3)

    def test_history_a_fork_copied_is_timed_in_its_parent_only(self):
        copied = [dict(r, forkedFrom={"sessionId": "parent"}) for r in shell("a", "copied", "13:00:00", "13:01:00")]
        lines = self.skeleton([*copied, *shell("b", "own", "13:02:00", "13:03:00")])
        self.assertEqual([l for l in lines if "SLOW" in l], ["4 13:03 SLOW[60 s] own"])


class SlowColumns(Home):
    def table(self):
        env = dict(os.environ, HOME=self.home)
        out = subprocess.run(["python3", "-I", SCRIPT, "--repo", self.repos["rubens"], "--since", "2026-12-01"],
                             env=env, capture_output=True, text=True, check=True).stdout.splitlines()
        at = next(i for i, l in enumerate(out) if l.startswith("id\t"))
        return [dict(zip(out[at].split("\t"), l.split("\t"))) for l in out[at + 1:]]

    def test_the_table_counts_slow_commands_and_their_minutes(self):
        rows = [*shell("a", "pnpm test", "13:00:00", "13:02:00"), *shell("b", "ls", "13:03:00", "13:03:01"),
                *shell("c", "pnpm build", "13:04:00", "13:05:00")]
        d = os.path.join(self.home, ".claude/projects/p")
        os.makedirs(d)
        with open(os.path.join(d, "s1.jsonl"), "w") as f:
            f.writelines(json.dumps(dict(r, cwd=self.repos["rubens"])) + "\n" for r in rows)
        [row] = self.table()
        self.assertEqual((row["slow"], row["slow_min"]), ("2", "3.0"))

    def test_a_codex_session_is_unmeasured_not_zero(self):
        d = os.path.join(self.home, ".codex/sessions/2026/12/07")
        os.makedirs(d)
        call = {"type": "response_item", "timestamp": "2026-12-07T13:00:00Z", "payload": {"type": "custom_tool_call", "name": "exec"}}
        with open(os.path.join(d, "rollout-x.jsonl"), "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in [
                {"type": "session_meta", "timestamp": "2026-12-07T13:00:00Z", "payload": {"cwd": self.repos["rubens"]}}, call, call])
        [row] = self.table()
        self.assertEqual((row["slow"], row["slow_min"]), ("-", "-"))


if __name__ == "__main__":
    unittest.main()
