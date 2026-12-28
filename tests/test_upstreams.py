"""Unit tests for skills/upstream-review/scripts/upstreams.py: `collect` diffs only the watched paths
of a git remote, and `mark` moves only the watermarks."""

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from datetime import date

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
spec = importlib.util.spec_from_file_location("upstreams", os.path.join(ROOT, "skills/upstream-review/scripts/upstreams.py"))
upstreams = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upstreams)

SOURCES = """{
  "sources": [
    {
      "id": "a",
      "repo": "o/a",
      "paths": ["a/**"],
      "reviewed": "1111111",
      "reviewedAt": "2026-01-01"
    },
    {
      "id": "b",
      "repo": "o/b",
      "license": "MIT, Copyright (c) 2026 José Tan",
      "paths": ["b/**", "c/**"],
      "reviewed": "2222222",
      "reviewedAt": "2026-01-01"
    }
  ]
}
"""


class Mark(unittest.TestCase):
    def report_for(self, heads):
        lines = ["# Upstream review: 2026-02-02", ""]
        for s in json.loads(SOURCES)["sources"]:
            if s["id"] in heads and s["reviewed"] != heads[s["id"]]:
                lines.append(f"{s['id']}: {s['reviewed'][:7]} → {heads[s['id']][:7]}, 1 commits, 0 ideas (0 already decided)")
        return "\n".join(lines) + "\n"

    def run_mark(self, heads, report=True, text=None):
        d = tempfile.mkdtemp()
        upstreams.SOURCES = os.path.join(d, "sources.json")
        open(upstreams.SOURCES, "w", encoding="utf-8").write(SOURCES)
        json.dump(heads, open(os.path.join(d, "heads.json"), "w"))
        rep = os.path.join(d, "report.md")
        if report:
            open(rep, "w", encoding="utf-8").write(self.report_for(heads) if text is None else text)
        upstreams.mark(d, rep)
        self.assertFalse(os.path.exists(upstreams.SOURCES + ".tmp"))
        return open(upstreams.SOURCES, encoding="utf-8").read()

    def test_moves_only_the_watermark_lines(self):
        out = self.run_mark({"a": "1111111", "b": "3333333"})
        today = date.today().isoformat()
        want = SOURCES.replace('"2222222",\n      "reviewedAt": "2026-01-01"',
                               f'"3333333",\n      "reviewedAt": "{today}"')
        self.assertEqual(out, want)

    def test_up_to_date_leaves_the_file_unchanged(self):
        self.assertEqual(self.run_mark({"a": "1111111", "b": "2222222"}), SOURCES)

    def test_the_real_file_round_trips(self):
        path = os.path.join(ROOT, "upstreams", "sources.json")
        text = open(path).read()
        self.assertEqual(upstreams.dumps(json.loads(text)) + "\n", text)

    def test_adds_a_missing_review_date(self):
        global SOURCES
        old = SOURCES
        SOURCES = old.replace('"2222222",\n      "reviewedAt": "2026-01-01"', '"2222222"')
        try:
            out = json.loads(self.run_mark({"b": "3333333"}))
        finally:
            SOURCES = old
        self.assertEqual(out["sources"][1]["reviewedAt"], date.today().isoformat())

    def test_refuses_without_a_report(self):
        with self.assertRaises(SystemExit):
            self.run_mark({"a": "9999999"}, report=False)

    def refused(self, heads, text, want):
        with self.assertRaises(SystemExit) as cm:
            self.run_mark(heads, text=text)
        self.assertIn(want, str(cm.exception))
        self.assertEqual(open(upstreams.SOURCES, encoding="utf-8").read(), SOURCES)

    def test_refuses_a_report_without_its_title(self):
        heads = {"b": "3333333"}
        self.refused(heads, self.report_for(heads).split("\n", 1)[1], "# Upstream review: <date>")

    def test_refuses_a_report_without_a_moved_sources_line(self):
        heads = {"a": "9999999", "b": "3333333"}
        text = "\n".join(l for l in self.report_for(heads).splitlines() if not l.startswith("b:")) + "\n"
        self.refused(heads, text, "b: 2222222 → 3333333")

    def test_refuses_a_line_with_the_wrong_shas(self):
        self.refused({"b": "3333333"}, "# Upstream review: 2026-02-02\n\nb: 2222222 → 4444444, 1 commits\n", "b: 2222222 → 3333333")

    def test_refuses_a_title_and_line_held_only_in_a_code_fence(self):
        heads = {"b": "3333333"}
        fenced = "```\n" + self.report_for(heads) + "```\n"
        self.refused(heads, fenced, "# Upstream review: <date>")
        title = "# Upstream review: 2026-02-02\n\n"
        self.refused(heads, title + "```\n" + self.report_for(heads).split("\n", 2)[2] + "```\n", "b: 2222222 → 3333333")

    def test_a_source_that_does_not_move_needs_no_line(self):
        heads = {"a": "1111111", "b": "3333333"}
        self.assertIn("3333333", self.run_mark(heads, text=self.report_for({"b": "3333333"})))


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, files, message):
    for name, text in files.items():
        os.makedirs(os.path.join(repo, os.path.dirname(name)), exist_ok=True)
        open(os.path.join(repo, name), "w", encoding="utf-8").write(text)
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", message)
    return sh(repo, "git", "rev-parse", "HEAD")


class Collect(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.remote = os.path.join(self.d, "remote", "o", "a")
        os.makedirs(self.remote)
        sh(self.remote, "git", "init", "-q", "-b", "main")
        self.base = commit(self.remote, {"a/x.md": "one\n", "other/y.md": "one\n"}, "first")
        upstreams.REMOTE = "file://" + os.path.join(self.d, "remote", "{}")
        upstreams.CLONES = os.path.join(self.d, "clones")

    def run_collect(self, paths=("a/**",)):
        upstreams.SOURCES = os.path.join(self.d, "sources.json")
        json.dump({"sources": [{"id": "a", "repo": "o/a", "branch": "main", "paths": list(paths),
                                "reviewed": self.base}]}, open(upstreams.SOURCES, "w"))
        out = os.path.join(self.d, "work")
        upstreams.collect(out)
        return out, {n: open(os.path.join(out, n), encoding="utf-8").read() for n in os.listdir(out)}

    def test_diffs_only_the_watched_paths_since_the_watermark(self):
        head = commit(self.remote, {"a/x.md": "José\n", "other/y.md": "two\n"}, "second")
        _, files = self.run_collect()
        self.assertEqual(json.loads(files["heads.json"]), {"a": head})
        self.assertIn("+José", files["a.1.diff"])
        self.assertNotIn("other/y.md", files["a.1.diff"])
        self.assertIn("second", files["a.commits.1.md"])
        self.assertNotIn("first", files["a.commits.1.md"])

    def test_a_second_run_sees_commits_pushed_since_the_first(self):
        commit(self.remote, {"a/x.md": "two\n"}, "second")
        self.run_collect()
        head = commit(self.remote, {"a/x.md": "three\n"}, "third")
        _, files = self.run_collect()
        self.assertEqual(json.loads(files["heads.json"]), {"a": head})
        self.assertIn("+three", files["a.1.diff"])

    def test_names_git_would_quote_or_expand_get_their_own_patch(self):
        commit(self.remote, {"a/café.md": "one\n", "a/[draft].md": "one\n", "a/d.md": "one\n"}, "second")
        _, files = self.run_collect()
        self.assertEqual(files["a.1.diff"].count("diff --git"), 3)
        self.assertIn("a/café.md", files["a.1.diff"])

    def test_names_that_are_not_clean_utf8_text_keep_their_patch(self):
        raw = os.fsencode(self.remote)
        for name in (b"a/cr\r.md", b"a/latin\xff.md"):
            open(os.path.join(raw, name), "wb").write(b"one\n")
        commit(self.remote, {}, "second")
        _, files = self.run_collect()
        self.assertEqual(files["a.1.diff"].count("diff --git"), 2)
        self.assertEqual(files["a.1.diff"].count("+one"), 2)

    def test_a_star_matches_across_directories_as_fnmatch_does(self):
        commit(self.remote, {"a/sub/z.md": "one\n"}, "second")
        _, files = self.run_collect(paths=["a/*.md"])
        self.assertIn("+one", files["a.1.diff"])

    def test_a_move_out_of_the_watched_paths_shows_as_a_rename(self):
        sh(self.remote, "git", "mv", "a/x.md", "other/x.md")
        commit(self.remote, {}, "move")
        _, files = self.run_collect()
        self.assertIn("rename to other/x.md", files["a.1.diff"])

    def test_no_watched_paths_diffs_nothing(self):
        commit(self.remote, {"a/x.md": "two\n"}, "second")
        _, files = self.run_collect(paths=[])
        self.assertNotIn("a.1.diff", files)

    def test_up_to_date_writes_no_part(self):
        _, files = self.run_collect()
        self.assertEqual(json.loads(files["heads.json"]), {"a": self.base})
        self.assertEqual(sorted(files), ["heads.json", "index.md"])



class Gate(unittest.TestCase):
    """The weekly workflow's gate: exit 1 (skip the run) only when no watched path changed anywhere."""

    setUp = Collect.setUp

    def gate(self, paths=("a/**",)):
        upstreams.SOURCES = os.path.join(self.d, "sources.json")
        json.dump({"sources": [{"id": "a", "repo": "o/a", "branch": "main", "paths": list(paths),
                                "reviewed": self.base}]}, open(upstreams.SOURCES, "w"))
        return upstreams.gate()

    def test_skips_when_the_source_is_at_its_watermark(self):
        self.assertEqual(self.gate(), 1)

    def test_skips_when_only_unwatched_paths_moved(self):
        commit(self.remote, {"other/y.md": "two\n"}, "second")
        self.assertEqual(self.gate(), 1)

    def test_runs_when_a_watched_path_changed(self):
        commit(self.remote, {"a/x.md": "two\n"}, "second")
        self.assertEqual(self.gate(), 0)

    def test_runs_when_no_source_is_listed(self):
        upstreams.SOURCES = os.path.join(self.d, "sources.json")
        for sources in ({"sources": []}, {"sources": {}}, {}):
            json.dump(sources, open(upstreams.SOURCES, "w"))
            self.assertEqual(upstreams.gate(), 0, sources)

    def test_runs_when_a_source_watches_no_list_of_paths(self):
        commit(self.remote, {"a/x.md": "two\n"}, "second")
        for paths in ("a/x.md", [], [1], [""]):
            upstreams.SOURCES = os.path.join(self.d, "sources.json")
            json.dump({"sources": [{"id": "a", "repo": "o/a", "branch": "main", "paths": paths,
                                    "reviewed": self.base}]}, open(upstreams.SOURCES, "w"))
            self.assertEqual(upstreams.gate(), 0, paths)

    def test_runs_when_out_of_time(self):
        old, upstreams.GATE_SECONDS = upstreams.GATE_SECONDS, 0
        try:
            self.assertEqual(self.gate(), 0)
        finally:
            upstreams.GATE_SECONDS = old

    def test_runs_when_a_source_cannot_be_fetched(self):
        upstreams.REMOTE = "file://" + os.path.join(self.d, "nowhere", "{}")
        self.assertEqual(self.gate(), 0)

if __name__ == "__main__":
    unittest.main()
