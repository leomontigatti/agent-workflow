"""Tests for skills/test-audit/scripts/window.py: when a project is due for a test audit."""

import json
import os
import subprocess
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SCRIPT = os.path.join(ROOT, "skills/test-audit/scripts/window.py")


class Window(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.env = dict(os.environ, HOME=self.home, GIT_CONFIG_GLOBAL=os.devnull)
        self.origin = os.path.join(self.home, "acme", "shop.git")
        self.work = os.path.join(self.home, "work")
        self.git(None, "init", "-q", "-b", "main", self.origin)
        self.commit("start", {"README.md": 1})
        self.git(None, "clone", "-q", self.origin, self.work)

    def git(self, cwd, *args):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        out = subprocess.run(["git", *who, *args], cwd=cwd, env=self.env, check=True, capture_output=True, text=True)
        return out.stdout.strip()

    def commit(self, message, files):
        for name, lines in files.items():
            path = os.path.join(self.origin, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write("line\n" * lines)
        self.git(self.origin, "add", "-A")
        self.git(self.origin, "commit", "-qm", message)
        return self.git(self.origin, "rev-parse", "HEAD")

    def audited(self, sha):
        state = os.path.join(self.home, ".local/state/test-audit")
        os.makedirs(state)
        with open(os.path.join(state, "acme-shop.json"), "w", encoding="utf-8") as f:
            json.dump({"reviewed": sha}, f)

    def window(self, min_lines):
        out = subprocess.run(["python3", "-I", SCRIPT, "--project", self.work, "--min-lines", str(min_lines)],
                             env=self.env, check=True, capture_output=True, text=True)
        return json.loads(out.stdout)

    def test_a_project_never_audited_is_due(self):
        self.assertEqual(self.window(1500), {"due": True, "lines": None, "why": "never audited"})

    def test_only_test_lines_pushed_since_the_watermark_count(self):
        self.audited(self.commit("old", {"src/a.test.ts": 50}))
        self.commit("new", {"src/a.test.ts": 3, "tests/día.rs": 2, "src/latest.ts": 90, "scripts/test_x.py": 1})
        self.assertEqual(self.window(6)["lines"], 6)
        self.assertTrue(self.window(6)["due"])
        self.assertFalse(self.window(7)["due"])

    def test_a_renamed_test_file_counts_only_the_lines_it_gained(self):
        self.audited(self.commit("old", {"src/a.test.ts": 50}))
        self.git(self.origin, "mv", "src/a.test.ts", "src/b.test.ts")
        self.commit("move", {"src/b.test.ts": 2, "src/c.test.ts": 4})
        self.assertEqual(self.window(1)["lines"], 6)

    def test_a_watermark_outside_the_history_is_due(self):
        self.audited("0" * 40)
        self.assertTrue(self.window(1500)["due"])


if __name__ == "__main__":
    unittest.main()
