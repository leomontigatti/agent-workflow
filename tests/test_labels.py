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

# The stub keeps the repo's labels in $GH_STATE and appends each call's argv to $GH_LOG. Like the
# real gh, `label list` fails on a repo with no labels, and `api` answers 404 for a file the repo
# lacks ($GH_REMOTE_EXTRAS holds the one it has). $GH_FAIL_CREATE names a label whose create fails.
STUB = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, os, sys
    args = sys.argv[1:]
    with open(os.environ["GH_LOG"], "a") as f:
        f.write(json.dumps(args) + "\\n")
    if args[0] == "api":
        path = os.environ.get("GH_REMOTE_EXTRAS", "")
        if not os.path.exists(path):
            sys.exit("gh: Not Found (HTTP 404)")
        print(open(path).read())
        sys.exit(0)
    with open(os.environ["GH_STATE"]) as f:
        state = json.load(f)
    group, verb, rest = args[0], args[1], args[2:]
    if "--repo" in rest:
        i = rest.index("--repo")
        del rest[i:i + 2]
    flags, positional, i = {}, [], 0
    while i < len(rest):
        if rest[i] == "--":
            positional += rest[i + 1:]
            break
        if rest[i] in ("--name", "--color", "--description", "--limit", "--json"):
            flags[rest[i]] = rest[i + 1]
            i += 2
            continue
        if not rest[i].startswith("-"):
            positional.append(rest[i])
        i += 1
    def find(name):
        return next(l for l in state if l["name"].lower() == name.lower())
    if verb == "list":
        if not state:
            sys.exit("no labels found in o/r")
        print(json.dumps(state))
        sys.exit(0)
    if verb == "create":
        if positional[0] == os.environ.get("GH_FAIL_CREATE") or any(l["name"].lower() == positional[0].lower() for l in state):
            sys.exit("could not create")
        state.append({"name": positional[0], "color": flags["--color"], "description": flags["--description"]})
    elif verb == "edit":
        find(positional[0]).update(name=flags["--name"], color=flags["--color"], description=flags["--description"])
    elif verb == "delete":
        state.remove(find(positional[0]))
    else:
        sys.exit(f"unexpected: {args}")
    with open(os.environ["GH_STATE"], "w") as f:
        json.dump(state, f)
""")

DEPENDABOT = [
    {"name": "dependencies", "color": "0366d6", "description": "Pull requests that update a dependency file"},
    {"name": "python:uv", "color": "2b67c6", "description": "Pull requests that update python:uv code"},
    {"name": "security", "color": "ee0701", "description": "Pull requests that address a security vulnerability"},
]
EXTRA = {"name": "source:app", "color": "006b75", "description": "Opened by the app"}
WONTFIX = {"name": "wontfix", "color": "ffffff", "description": "This will not be worked on"}


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def label_file(labels):
    return json.dumps({"groups": {"mine": labels}})


def triples(labels):
    return sorted((l["name"], l["color"].lower(), l["description"]) for l in labels)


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
        subprocess.run(["git", "init", "-q", self.project], check=True)
        self.state = os.path.join(self.dir, "state.json")
        self.log = os.path.join(self.dir, "log")
        write(self.log, "")
        self.env = dict({k: v for k, v in os.environ.items() if k != "GH_REPO"}, PATH=bin_dir + os.pathsep + os.environ["PATH"],
                        GH_STATE=self.state, GH_LOG=self.log,
                        GH_REMOTE_EXTRAS=os.path.join(self.dir, "remote-extras.json"))

    def live(self, labels):
        write(self.state, json.dumps(labels))

    def extras(self, labels):
        write(os.path.join(self.project, ".github", "labels.json"), label_file(labels))

    def run_sync(self, *args, cwd=None):
        return subprocess.run(["python3", "-I", SYNC, *args], cwd=cwd or self.project, env=self.env,
                              capture_output=True, text=True)

    def repo(self):
        return triples(json.loads("\n".join(lines(self.state))))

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
        self.assertEqual(self.repo(), triples([*SHARED, EXTRA, *DEPENDABOT]))

    def test_an_empty_repo_gets_the_whole_set(self):
        self.live([])
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.repo(), triples(SHARED))

    def test_a_label_differing_only_in_case_is_renamed_not_deleted(self):
        # A delete would strip the label from every issue that carries it.
        self.live([{"name": "Bug", "color": "d73a4a", "description": "Wrong behaviour today"}])
        self.assertEqual(self.run_sync().returncode, 0)
        self.assertNotIn("delete", [c[1] for c in self.mutations()])
        self.assertIn(("bug", "d73a4a", "Wrong behaviour today"), self.repo())

    def test_a_label_whose_name_starts_with_a_dash_is_deleted(self):
        self.live([*SHARED, {"name": "-old", "color": "ffffff", "description": "x"}])
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.repo(), triples(SHARED))

    def test_a_failed_create_leaves_every_label_it_would_delete(self):
        self.live([WONTFIX])
        self.env["GH_FAIL_CREATE"] = "bug"
        self.assertNotEqual(self.run_sync().returncode, 0)
        self.assertIn(triples([WONTFIX])[0], self.repo())

    def test_dry_run_prints_each_create_and_delete_and_changes_nothing(self):
        self.live([WONTFIX])
        result = self.run_sync("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.mutations(), [])
        self.assertEqual(self.repo(), triples([WONTFIX]))
        want = sorted([f"would create {l['name']}" for l in SHARED] + ["would delete wontfix"])
        self.assertEqual(sorted(result.stdout.splitlines()), want)

    def test_a_matching_repo_gets_no_change(self):
        self.live([*SHARED, *DEPENDABOT])
        self.assertEqual(self.run_sync().returncode, 0)
        self.assertEqual(self.mutations(), [])

    def test_repo_names_every_label_call_and_takes_that_repos_extras(self):
        # The checkout's own extras would delete the target's source:app and create source:local.
        self.extras([{"name": "source:local", "color": "000000", "description": "Here only"}])
        write(self.env["GH_REMOTE_EXTRAS"], label_file([EXTRA]))
        self.live([EXTRA, {"name": "bug", "color": "000000", "description": "old"}, WONTFIX])
        result = self.run_sync("--repo", "o/r")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.repo(), triples([*SHARED, EXTRA]))
        label_calls = [c for c in self.calls() if c[0] == "label"]
        self.assertEqual({c[1] for c in label_calls}, {"list", "create", "edit", "delete"})
        for call in label_calls:
            self.assertEqual(call[2:4], ["--repo", "o/r"], call)

    def test_gh_repo_in_the_environment_counts_as_repo(self):
        self.extras([{"name": "source:local", "color": "000000", "description": "Here only"}])
        write(self.env["GH_REMOTE_EXTRAS"], label_file([EXTRA]))
        self.env["GH_REPO"] = "o/r"
        result = self.run_sync("--names")
        self.assertEqual(sorted(result.stdout.split()), sorted([l["name"] for l in SHARED] + ["source:app"]))

    def test_repo_without_an_extras_file_manages_the_shared_set_alone(self):
        self.extras([EXTRA])
        result = self.run_sync("--repo", "o/r", "--names")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(result.stdout.split()), sorted(l["name"] for l in SHARED))

    def test_an_empty_repo_argument_is_refused_before_any_gh_call(self):
        self.live([WONTFIX])
        self.assertNotEqual(self.run_sync("--repo", "").returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.repo(), triples([WONTFIX]))

    def test_a_run_from_a_subdirectory_reads_the_checkouts_extras(self):
        os.mkdir(os.path.join(self.project, "sub"))
        self.extras([EXTRA])
        result = self.run_sync("--names", cwd=os.path.join(self.project, "sub"))
        self.assertIn("source:app", result.stdout.split())

    def test_an_extra_reusing_a_shared_name_is_refused_before_any_gh_call(self):
        self.live([WONTFIX])
        self.extras([EXTRA, {"name": "BUG", "color": "000000", "description": "Mine"}])
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BUG is a shared label", result.stderr)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.repo(), triples([WONTFIX]))

    def test_an_extra_with_a_bad_colour_is_refused_before_any_gh_call(self):
        self.live([WONTFIX])
        self.extras([{"name": "source:app", "color": "#006b75", "description": "Opened by the app"}])
        self.assertNotEqual(self.run_sync().returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.repo(), triples([WONTFIX]))

    def test_names_lists_the_shared_set_and_the_extras_without_gh(self):
        self.extras([EXTRA])
        result = self.run_sync("--names")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(result.stdout.split()), sorted([l["name"] for l in SHARED] + ["source:app"]))
        self.assertEqual(self.calls(), [])

    def test_a_label_the_extras_drop_is_deleted(self):
        self.live([*SHARED, EXTRA])
        self.assertEqual(self.run_sync().returncode, 0)
        self.assertEqual(self.repo(), triples(SHARED))


if __name__ == "__main__":
    unittest.main()
