"""Unit tests for skills/t3-update-review/scripts/changes.py: the digest of the dependency entries."""

import importlib.util
import os
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
spec = importlib.util.spec_from_file_location("changes", os.path.join(ROOT, "skills/t3-update-review/scripts/changes.py"))
changes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(changes)

SAMPLE = """# T3 Code dependencies: a project

Status of an entry:

- **active**: we rely on T3 behaving this way.

## Active

### worktree-per-thread

- **Relies on:** T3 runs the setup script.
- **Used by:** `skills/implement/THREADS.md`
- **Breaks if:** T3 stops applying `defaultThreadEnvMode` or running create-time scripts,
  starts the agent before an `async: false` script exits.

### own-worktrees-only

- **Breaks if:** cleanup removes worktrees outside its folder.

## Watching

### preview-login

- **Workaround:** log in by hand.
- **Would improve if:** the preview keeps a session across tabs.

## Ready

## Resolved

### old-thing

- **Adopted:** in #12.
"""


class Digest(unittest.TestCase):
    def test_every_entry_once_with_its_status_and_clause_on_one_line(self):
        path = os.path.join(tempfile.mkdtemp(), "t3-dependencies.md")
        with open(path, "w") as f:
            f.write(SAMPLE)
        lines = changes.digest([path]).splitlines()
        expected = {
            "worktree-per-thread": ("active", "Breaks if: T3 stops applying `defaultThreadEnvMode` or running "
                                              "create-time scripts, starts the agent"),
            "own-worktrees-only": ("active", "Breaks if: cleanup removes worktrees outside its folder."),
            "preview-login": ("watching", "Would improve if: the preview keeps a session across tabs."),
            "old-thing": ("resolved", None),
        }
        self.assertEqual(len(expected), SAMPLE.count("\n### "))
        self.assertEqual(len(lines), len(expected))
        for entry, (status, clause) in expected.items():
            hits = [l for l in lines if f"`{entry}`" in l]
            self.assertEqual(len(hits), 1, entry)
            self.assertIn(f"({status})", hits[0])
            if clause:
                self.assertIn(clause, hits[0])
        self.assertIn(f"{path}:9 ", next(l for l in lines if "`worktree-per-thread`" in l))



class Gate(unittest.TestCase):
    """The weekly workflow's gate: exit 1 (skip the run) only when the installed T3 is the reviewed one."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.state = os.path.join(self.dir, "state.json")
        self.cli = os.path.join(self.dir, "t3")

    def cli_prints(self, text, code=0):
        with open(self.cli, "w") as f:
            f.write(f"#!/bin/sh\necho '{text}'\nexit {code}\n")
        os.chmod(self.cli, 0o755)

    def reviewed(self, version):
        with open(self.state, "w") as f:
            f.write('{"version": "%s"}' % version)

    def test_skips_when_the_installed_build_was_reviewed(self):
        self.cli_prints("t3 v0.1.17-nightly.20261214.6195")
        self.reviewed("0.1.17-nightly.20261214.6195")
        self.assertEqual(changes.gate(self.state, self.cli), 1)

    def test_runs_when_a_newer_build_is_installed(self):
        self.cli_prints("t3 v0.1.18-nightly.20261221.6400")
        self.reviewed("0.1.17-nightly.20261214.6195")
        self.assertEqual(changes.gate(self.state, self.cli), 0)

    def test_runs_when_unsure(self):
        self.cli_prints("t3 v0.1.17-nightly.20261214.6195")
        self.assertEqual(changes.gate(self.state, self.cli), 0, "no state file")
        self.reviewed("0.1.17-nightly.20261214.6195")
        self.cli_prints("", code=3)
        self.assertEqual(changes.gate(self.state, self.cli), 0, "the CLI fails")
        self.assertEqual(changes.gate(self.state, os.path.join(self.dir, "missing")), 0, "no CLI")

    def test_runs_when_the_version_output_is_not_one_version_line(self):
        self.reviewed("0.1.17-nightly.20261214.6195")
        self.cli_prints("t3 v0.1.18-nightly.20261221.6400\nwarning: last seen 0.1.17-nightly.20261214.6195")
        self.assertEqual(changes.gate(self.state, self.cli), 0)


class UnusedTools(unittest.TestCase):
    def test_reads_tool_names_on_one_line_and_across_lines(self):
        src = 'const A = Tool.make("read_issue", {\n});\nconst B = Tool.make(\n  "t3_thread_search", {});\n// Tool.make is the API'
        self.assertEqual(changes.tool_names_in(src, "a/tools.ts", {}.get), (["read_issue", "t3_thread_search"], []))

    def test_follows_a_constant_to_the_module_it_is_imported_from(self):
        files = {"packages/shared/src/toolOutput.ts": 'export const SEND_TO_USER_TOOL_NAME = "send_to_user";',
                 "apps/server/src/mcp/McpToolExposure.ts": 'export const TOOL_SEARCH = "tool_search";'}
        src = ('import {\n  X,\n  SEND_TO_USER_TOOL_NAME,\n} from "@t3tools/shared/toolOutput";\n'
               'import * as McpToolExposure from "../../McpToolExposure.ts";\n'
               'const A = Tool.make(SEND_TO_USER_TOOL_NAME, {});\nconst B = Tool.make(McpToolExposure.TOOL_SEARCH, {});')
        self.assertEqual(changes.tool_names_in(src, "apps/server/src/mcp/toolkits/m/tools.ts", files.get),
                         (["send_to_user", "tool_search"], []))

    def test_names_a_call_it_cannot_follow(self):
        src = 'Tool.make(NAME, {}); Tool.make(NAME + "_v2", {}); Tool.make(`new_tool`, {}); Tool.make(getName(), {})'
        names, unresolved = changes.tool_names_in(src, "a/tools.ts", {}.get)
        self.assertEqual(names, [])
        self.assertEqual(unresolved, [f"a/tools.ts: Tool.make({e})" for e in
                                      ("NAME", 'NAME + "_v2"', "`new_tool`", "getName()")])

    def test_reads_through_a_comment_an_alias_and_a_wrapped_expression(self):
        files = {"a/shared.ts": 'export const OLD = "actual_tool";\nexport const NAME = "unrelated_tool";'}
        src = ('import { OLD as NAME } from "./shared";\nTool.make /* c */ ("new_tool", {});\n'
               'Tool.make(NAME, {});\nTool.make(base +\n  "x", {});')
        names, unresolved = changes.tool_names_in(src, "a/tools.ts", files.get)
        self.assertEqual(names, ["new_tool", "actual_tool"])
        self.assertEqual(unresolved, ['a/tools.ts: Tool.make(base + "x")'])

    def test_an_imported_name_is_read_from_its_module_only(self):
        files = {"a/shared.ts": 'export const OLD = "actual_tool";'}
        src = 'import { OLD as NAME } from "./shared";\nconst OLD = "local_tool";\nTool.make(NAME, {});'
        self.assertEqual(changes.tool_names_in(src, "a/tools.ts", files.get), (["actual_tool"], []))

    def test_an_imported_name_used_anywhere_else_here_is_left_to_the_reviewer(self):
        files = {"a/shared.ts": 'export const NAME = "imported_tool";'}
        for local in ('const NAME = "local_tool";', 'const /* c */ NAME = "local_tool";',
                      'const other = 0, NAME = "local_tool";', 'function g(NAME) {}'):
            src = f'import {{ NAME }} from "./shared";\nfunction f() {{\n  {local}\n  return Tool.make(NAME, {{}});\n}}'
            self.assertEqual(changes.tool_names_in(src, "a/tools.ts", files.get), ([], ["a/tools.ts: Tool.make(NAME)"]), local)

    def test_a_comment_ends_at_its_own_close(self):
        src = 'const make = Tool.make /* ref */;\nTool.make("first_tool", {});\nTool.make /* call */ ("second_tool", {});'
        self.assertEqual(changes.tool_names_in(src, "a/tools.ts", {}.get), (["first_tool", "second_tool"], []))

    def test_a_namespaced_constant_is_read_from_its_module_only(self):
        files = {"a/shared.ts": 'export const NAME = "right";'}
        src = 'import * as X from "./shared";\nconst NAME = "wrong";\nTool.make(X.NAME, {});'
        self.assertEqual(changes.tool_names_in(src, "a/tools.ts", files.get), (["right"], []))

    def test_lists_the_tools_no_text_names_as_a_whole_word(self):
        texts = ["`read_issue` and mcp__t3-code__t3_thread_list",
                 "pull_request_read_more other_t3_thread_search other_mcp__t3__html_render mcp__t3-code__get__html_render",
                 "mcp__t3___list_issues mcp___t3__create_issue"]
        self.assertEqual(changes.unused_tools(["read_issue", "t3_thread_list", "pull_request_read", "t3_thread_search",
                                               "html_render", "list_issues", "create_issue"], texts),
                         ["html_render", "pull_request_read", "t3_thread_search"])

if __name__ == "__main__":
    unittest.main()
