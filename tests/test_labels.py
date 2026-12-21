"""Tests for labels/sync.py, run as a project runs it, against a stub `gh` that keeps a repo's
labels in a JSON file: the sync leaves the repo holding the shared set plus the project's extras
and Dependabot's labels, and nothing else."""

import json
import os
import stat
import subprocess
import tempfile
import textwrap
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SYNC = os.path.join(ROOT, "labels", "sync.py")
with open(os.path.join(ROOT, "labels", "labels.json"), encoding="utf-8") as f:
    SHARED = [label for group in json.load(f)["groups"].values() for label in group]

# The stub answers the four label commands the sync may run, on the labels in $GH_STATE, and
# appends each call's argv to $GH_LOG.
STUB = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, os, sys
    args = sys.argv[1:]
    open(os.environ["GH_LOG"], "a").write(json.dumps(args) + "\\n")
    state = json.load(open(os.environ["GH_STATE"]))
    def opt(flag):
        return args[args.index(flag) + 1] if flag in args else None
    def find(name):
        return next(l for l in state if l["name"].lower() == name.lower())
    if args[:2] == ["label", "list"]:
        print(json.dumps(state))
        sys.exit(0)
    if args[:2] == ["label", "create"]:
        if any(l["name"].lower() == args[2].lower() for l in state):
            sys.exit("already exists")
        state.append({"name": args[2], "color": opt("--color"), "description": opt("--description")})
    elif args[:2] == ["label", "edit"]:
        label = find(args[2])
        label.update(name=opt("--name") or label["name"], color=opt("--color"), description=opt("--description"))
    elif args[:2] == ["label", "delete"]:
        state.remove(find(args[2]))
    else:
        sys.exit(f"unexpected: {args}")
    json.dump(state, open(os.environ["GH_STATE"], "w"))
""")

DEPENDABOT = [
    {"name": "dependencies", "color": "0366d6", "description": "Pull requests that update a dependency file"},
    {"name": "python:uv", "color": "2b67c6", "description": "Pull requests that update python:uv code"},
]
EXTRA = {"name": "source:app", "color": "006b75", "description": "Opened by the app"}


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


class Sync(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        bin_dir = os.path.join(self.dir, "bin")
        os.mkdir(bin_dir)
        gh = os.path.join(bin_dir, "gh")
        write(gh, STUB)
        os.chmod(gh, os.stat(gh).st_mode | stat.S_IEXEC)
        self.project = os.path.join(self.dir, "project")
        os.makedirs(os.path.join(self.project, ".github"))
        self.state = os.path.join(self.dir, "state.json")
        self.log = os.path.join(self.dir, "log")
        write(self.log, "")
        self.env = dict(os.environ, PATH=bin_dir + os.pathsep + os.environ["PATH"],
                        GH_STATE=self.state, GH_LOG=self.log)

    def live(self, labels):
        write(self.state, json.dumps(labels))

    def extras(self, labels):
        write(os.path.join(self.project, ".github", "labels.json"), json.dumps({"groups": {"mine": labels}}))

    def run_sync(self, *args):
        return subprocess.run(["python3", "-I", SYNC, *args], cwd=self.project, env=self.env,
                              capture_output=True, text=True)

    def repo(self):
        return sorted((l["name"], l["color"].lower(), l["description"]) for l in json.loads("\n".join(lines(self.state))))

    def calls(self):
        return [json.loads(line) for line in lines(self.log)]

    def mutations(self):
        return [c for c in self.calls() if c[:2] != ["label", "list"]]

    def test_leaves_the_shared_set_the_extras_and_dependabots_labels(self):
        self.live([
            {"name": "ready-for-agent", "color": "0e8a16", "description": "Fully specified"},
            {"name": "documentation", "color": "0075ca", "description": "Improvements or additions to documentation"},
            {"name": "bug", "color": "D73A4A", "description": "Something isn't working"},
            *DEPENDABOT,
        ])
        self.extras([EXTRA])
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        want = sorted((l["name"], l["color"], l["description"]) for l in [*SHARED, EXTRA, *DEPENDABOT])
        self.assertEqual(self.repo(), want)

    def test_a_label_differing_only_in_case_is_renamed_not_deleted(self):
        # A delete would strip the label from every issue that carries it.
        self.live([{"name": "Bug", "color": "d73a4a", "description": "Wrong behaviour today"}])
        self.assertEqual(self.run_sync().returncode, 0)
        self.assertNotIn("delete", [c[1] for c in self.mutations()])
        self.assertIn(("bug", "d73a4a", "Wrong behaviour today"), self.repo())

    def test_dry_run_prints_the_plan_and_changes_nothing(self):
        before = [{"name": "wontfix", "color": "ffffff", "description": "This will not be worked on"}]
        self.live(before)
        result = self.run_sync("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.mutations(), [])
        lines = result.stdout.splitlines()
        self.assertIn("would delete wontfix", lines)
        self.assertEqual(len([line for line in lines if line.startswith("would create ")]), len(SHARED))

    def test_a_matching_repo_gets_no_change(self):
        self.live([*SHARED, *DEPENDABOT])
        self.assertEqual(self.run_sync().returncode, 0)
        self.assertEqual(self.mutations(), [])

    def test_every_gh_call_names_the_repo_given(self):
        self.live([{"name": "invalid", "color": "e4e669", "description": "This doesn't seem right"}])
        self.assertEqual(self.run_sync("--repo", "o/r").returncode, 0)
        self.assertTrue(self.calls())
        for call in self.calls():
            self.assertEqual(call[-2:], ["--repo", "o/r"], call)

    def test_an_extra_reusing_a_shared_name_is_refused_before_any_gh_call(self):
        self.live([])
        self.extras([EXTRA, {"name": "BUG", "color": "000000", "description": "Mine"}])
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BUG is a shared label", result.stderr)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.repo(), [])

    def test_an_extra_with_a_bad_colour_is_refused_before_any_gh_call(self):
        self.live([])
        self.extras([{"name": "source:app", "color": "#006b75", "description": "Opened by the app"}])
        self.assertNotEqual(self.run_sync().returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_names_lists_the_shared_set_and_the_extras_without_gh(self):
        self.extras([EXTRA])
        result = self.run_sync("--names")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(result.stdout.split()), sorted([l["name"] for l in SHARED] + ["source:app"]))
        self.assertEqual(self.calls(), [])

    def test_without_extras_the_shared_set_alone_is_managed(self):
        self.live([{"name": "source:app", "color": "006b75", "description": "Opened by the app"}])
        self.assertEqual(self.run_sync().returncode, 0)
        self.assertNotIn("source:app", [name for name, _, _ in self.repo()])


class SharedFile(unittest.TestCase):
    def test_the_shared_file_passes_the_syncs_own_checks(self):
        result = subprocess.run(["python3", "-I", SYNC, "--names"], cwd=tempfile.mkdtemp(),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
