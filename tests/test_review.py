"""Unit tests for skills/implement/scripts/review.py: tiers and the record check."""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
spec = importlib.util.spec_from_file_location("review", os.path.join(ROOT, "skills/implement/scripts/review.py"))
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def rules():
    return {"full": [("money", re.compile(r"^app/finances/", re.I)), ("migration", re.compile(r"^db/migrations/"))],
            "quiet": [re.compile(p) for p in review.QUIET_DEFAULT]}


BODY = """## Summary

x

## Review

Tier: {tier}, reviewed abc1234

{lines}

Closes #1
"""


def body(tier, *axis_lines):
    return BODY.format(tier=tier, lines="\n".join(axis_lines))


class Tier(unittest.TestCase):
    def test_a_risky_path_is_full(self):
        self.assertEqual(review.tier_of(["app/finances/pay.ts", "README.md"], rules())[0], "full")

    def test_docs_only_keeps_the_readback(self):
        self.assertEqual(review.tier_of(["docs/x.md", ".claude/settings.json"], rules())[0], "readback")

    def test_code_outside_the_areas_adds_correctness(self):
        self.assertEqual(review.tier_of(["app/ui/button.ts"], rules())[0], "readback+correctness")


MODELS_MD = """# Roles and models

| Role            | What it does | Model                                                    | Effort | Fallback |
| --------------- | ------------ | -------------------------------------------------------- | ------ | -------- |
| Standards, Spec | two axes     | the other family: Sol, or Opus when Codex wrote it       | medium | recorded |
| Correctness     | the bug hunt | full tier: both, Opus and Sol; else the other family: Sol, or Opus when Codex wrote it | high | recorded |
| Readback        | restates     | Terra, or Sonnet when Codex wrote it                     | low    | recorded |

## Reaching each model

Each model's id, the provider, a slash, then the model:

```model-ids
Sol: acme/sol-9
Terra: acme/terra-9
Opus: beta/opus-9
Sonnet: beta/sonnet-9
```
"""


class Reviewers(unittest.TestCase):
    """What the orchestrator starts for a tier: each reviewer's model id, effort and brief."""

    def test_the_readback_model_follows_the_author(self):
        models = review.load_models(MODELS_MD)
        self.assertEqual(review.reviewers(review.requirements("readback", None), "claude", models),
                         [("readback", "acme/terra-9", "low", "skills/code-review/READBACK.md")])
        self.assertEqual(review.reviewers(review.requirements("readback", None), "codex", models),
                         [("readback", "beta/sonnet-9", "low", "skills/code-review/READBACK.md")])

    def test_correctness_runs_on_the_other_family_at_its_rows_effort(self):
        models = review.load_models(MODELS_MD)
        self.assertEqual(review.reviewers(review.requirements("readback+correctness", None), "claude", models)[1],
                         ("correctness", "acme/sol-9", "high", "skills/code-review/CORRECTNESS.md"))
        self.assertEqual(review.reviewers(review.requirements("readback+correctness", None), "codex", models)[1],
                         ("correctness", "beta/opus-9", "high", "skills/code-review/CORRECTNESS.md"))

    def test_the_full_tier_runs_correctness_on_both_families_whoever_wrote_it(self):
        models = review.load_models(MODELS_MD)
        for author in ("claude", "codex"):
            got = review.reviewers(review.requirements("full", None), author, models)
            self.assertEqual([r[0] for r in got], ["standards", "spec", "correctness", "correctness"])
            self.assertEqual(sorted(r[1] for r in got[2:]), ["acme/sol-9", "beta/opus-9"])
        self.assertEqual(review.reviewers(review.requirements("full", None), "claude", models)[0],
                         ("standards", "acme/sol-9", "medium", "skills/code-review/SKILL.md"))

    def test_an_id_named_outside_the_block_is_not_read(self):
        prose = MODELS_MD + "\nDo not start Sol as `anthropic/sol-9`: Sonnet (`wrong-9`) is not it.\n"
        self.assertEqual(review.reviewers(review.requirements("readback", None), "codex", review.load_models(prose))[0][1],
                         "beta/sonnet-9")

    def test_an_unreadable_block_line_fails_quoting_it(self):
        with self.assertRaises(SystemExit) as cm:
            review.load_models(MODELS_MD.replace("Terra: acme/terra-9", "Terra = acme/terra-9"))
        self.assertIn("Terra = acme/terra-9", str(cm.exception))

    def test_a_fence_with_text_after_it_does_not_close_the_block(self):
        with self.assertRaises(SystemExit) as cm:
            review.load_models(MODELS_MD.replace("Opus: beta/opus-9", "```bogus\nOpus = beta/opus-9"))
        self.assertIn("```bogus", str(cm.exception))

    def test_a_second_block_fails_rather_than_choosing_one(self):
        example = "````md\n```model-ids\nTerra: acme/wrong-9\n```\n````\n\n"
        with self.assertRaises(SystemExit) as cm:
            review.load_models(example + MODELS_MD)
        self.assertIn("has 2", str(cm.exception))

    def test_a_model_named_twice_fails(self):
        with self.assertRaises(SystemExit) as cm:
            review.load_models(MODELS_MD.replace("Opus: beta/opus-9", "Opus: beta/opus-9\nsol: beta/opus-9"))
        self.assertIn("two lines", str(cm.exception))

    def test_a_file_with_no_block_fails(self):
        with self.assertRaises(SystemExit) as cm:
            review.load_models(MODELS_MD.split("```model-ids")[0])
        self.assertIn("model-ids", str(cm.exception))

    def test_a_correctness_model_the_record_rejects_fails(self):
        light = MODELS_MD.replace("else the other family: Sol, or", "else the other family: Terra, or")
        with self.assertRaises(SystemExit) as cm:
            review.reviewers(review.requirements("readback+correctness", None), "claude", review.load_models(light))
        self.assertIn("Terra", str(cm.exception))

    def test_a_model_with_no_id_fails_naming_it(self):
        broken = MODELS_MD.replace("Terra: acme/terra-9", "Luna: acme/luna-9")
        with self.assertRaises(SystemExit) as cm:
            review.reviewers(review.requirements("readback", None), "claude", review.load_models(broken))
        self.assertIn("Terra", str(cm.exception))

    def test_the_real_table_gives_every_reviewer_a_model_and_a_brief(self):
        with open(os.path.join(ROOT, "agents", "models.md"), encoding="utf-8") as f:
            models = review.load_models(f.read())
        for tier in review.TIERS:
            for author in ("claude", "codex"):
                for axis, model_id, effort, brief in review.reviewers(review.requirements(tier, None), author, models):
                    self.assertRegex(model_id, r"^[a-z]+/[\w.-]+$", (tier, author, axis))
                    self.assertIn(effort, {"low", "medium", "high"}, (tier, author, axis))
                    self.assertTrue(os.path.isfile(os.path.join(ROOT, brief)), brief)


class Small(unittest.TestCase):
    def test_a_few_lines_of_code_are_small(self):
        self.assertEqual(review.small("readback+correctness", {"app/x.ts": 12, "app/x.test.ts": 18}, rules()), 30)

    def test_one_line_past_the_limit_is_not(self):
        self.assertIsNone(review.small("readback+correctness", {"app/x.ts": 31}, rules()))

    def test_quiet_paths_do_not_count(self):
        self.assertEqual(review.small("readback+correctness", {"app/x.ts": 3, "docs/a.md": 400}, rules()), 3)

    def test_a_binary_file_is_not_small(self):
        self.assertIsNone(review.small("readback+correctness", {"app/x.ts": 3, "app/logo.png": None}, rules()))

    def test_the_full_tier_is_never_small(self):
        self.assertIsNone(review.small("full", {"app/finances/pay.ts": 1}, rules()))


class Record(unittest.TestCase):
    def check(self, text, changed, later=()):
        return review.check_record(review.parse_record(text), changed, list(later), rules())

    def test_a_complete_full_record_passes(self):
        v, _ = self.check(body("full", "- standards (sol): no findings", "- spec (sol): no findings",
                               "- correctness (opus): 1 finding, fixed", "- correctness (sol): no findings"),
                          ["app/finances/a.ts"])
        self.assertEqual(v, [])

    def test_a_lowered_tier_fails(self):
        v, _ = self.check(body("readback", "- readback (luna): nothing surprising"), ["app/finances/a.ts"])
        self.assertTrue(any("but the diff is full" in x for x in v))

    def test_luna_cannot_run_correctness(self):
        v, _ = self.check(body("readback+correctness", "- readback (luna): ok", "- correctness (luna): ok"), ["app/x.ts"])
        self.assertTrue(any("correctness (Opus or Sol)" in x for x in v))

    def test_a_terra_readback_passes(self):
        v, _ = self.check(body("readback", "- readback (Terra): ok"), ["docs/a.md"])
        self.assertEqual(v, [])

    def test_the_full_tier_needs_both_families(self):
        v, _ = self.check(body("full", "- standards (sol): ok", "- spec (sol): ok", "- correctness (sol): ok"),
                          ["app/finances/a.ts"])
        self.assertTrue(any("correctness (Opus)" in x for x in v))

    def test_the_old_trial_line_still_reads(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "docs", "agents"))
            with open(os.path.join(root, "docs", "agents", "review.md"), "w") as f:
                f.write("```review-paths\nfull money: ^app/finances/\nboth-families\n```\n")
            self.assertEqual([area for area, _ in review.load_rules(root)["full"]], ["money"])

    def test_a_skipped_axis_warns_but_passes(self):
        v, w = self.check(body("readback+correctness", "- readback (luna): ok",
                               "- correctness (opus): skipped, no route to Sol"), ["app/x.ts"])
        self.assertEqual(v, [])
        self.assertTrue(w)

    def test_a_code_commit_after_the_review_fails(self):
        v, _ = self.check(body("readback", "- readback (luna): ok"), ["docs/a.md"], later=[("def5678", ["app/x.ts"])])
        self.assertTrue(any("def5678" in x for x in v))

    def test_a_docs_commit_after_the_review_passes(self):
        v, _ = self.check(body("readback", "- readback (luna): ok"), ["docs/a.md"], later=[("def5678", ["docs/b.md"])])
        self.assertEqual(v, [])

    def test_a_document_in_a_full_area_changed_after_the_review_fails(self):
        guarded = rules()
        guarded["full"].append(("checks", re.compile(r"^docs/agents/review\.md$")))
        record = review.parse_record(body("full", "- standards (sol): ok", "- spec (sol): ok",
                                          "- correctness (opus): ok", "- correctness (sol): ok"))
        v, _ = review.check_record(record, ["docs/agents/review.md"],
                                   [("def5678", ["docs/agents/review.md", "docs/b.md"])], guarded)
        self.assertEqual(len(v), 1)
        self.assertIn("def5678 changes docs/agents/review.md after", v[0])

    def test_a_rebased_away_review_fails(self):
        v, _ = review.check_record(review.parse_record(body("readback", "- readback (luna): ok")), ["docs/a.md"], None, rules())
        self.assertTrue(any("not on this branch" in x for x in v))

    def test_an_annotated_extra_line_still_passes(self):
        # Shapes rubens PRs use for fix rounds (#319, #348, #365), beside a plain line.
        v, _ = self.check(body("readback+correctness", "- readback (luna): ok",
                               "- readback (Luna), over abcd51a (the tools report): no findings",
                               "- correctness (sol): ok", "- correctness fix round (Sol): no findings",
                               "- correctness (Sol), fix round: no findings"), ["app/x.ts"])
        self.assertEqual(v, [])

    def test_a_model_id_in_the_parentheses_fails(self):
        # rubens#332's first body.
        v, _ = self.check(body("readback", "- readback (gpt-6-luna): ok"), ["docs/a.md"])
        self.assertTrue(any("(gpt-6-luna)" in x and review.LINE in x for x in v))

    def test_no_record_names_what_is_needed(self):
        v, _ = review.check_record(None, ["app/x.ts"], [], rules())
        self.assertIn("readback+correctness", v[0])


class RegressionTest(unittest.TestCase):
    """A `fix:` PR changes a test file, or says on its own line why it has none."""

    def check(self, title, changed, text=""):
        return review.check_regression_test(title, text, changed)

    def test_a_fix_with_no_test_change_fails(self):
        # en-escena#1858 changed one view and no test.
        self.assertIn("No regression test: <reason>", self.check("fix(admin): say the list filters by role",
                                                                  ["app/features/admin/users/list/view.tsx"]))

    def test_a_fix_with_a_test_passes(self):
        for test in ["app/lib/a.test.ts", "src/x.workers.test.ts", "tests/test_review.py", "pkg/a_test.go",
                     "app/__tests__/a.tsx", "spec/models/a_spec.rb", "e2e/flow.ts", "test_lint.sh"]:
            self.assertIsNone(self.check("fix: a bug", ["app/a.ts", test]), test)

    def test_a_stated_reason_passes(self):
        self.assertIsNone(self.check("fix(ui): tint the toast", ["app/app.css"],
                                     "Fixes the tint.\r\n\r\nNo regression test: styling, which a person judges.\r\n"))

    def test_an_empty_reason_or_one_inside_a_line_fails(self):
        self.assertIsNotNone(self.check("fix: x", ["a.ts"], "No regression test:\n"))
        self.assertIsNotNone(self.check("fix: x", ["a.ts"], "We wrote No regression test: none."))

    def test_other_types_and_no_title_are_not_checked(self):
        for title in ["feat: a screen", "chore(ci): pin", "docs: fix a typo", "refactor!: fix-up", None, ""]:
            self.assertIsNone(self.check(title, ["app/a.ts"]), title)

    def test_a_scoped_and_breaking_fix_is_checked(self):
        self.assertIsNotNone(self.check("fix(api)!: refuse a bad id", ["app/a.ts"]))
        self.assertIsNotNone(self.check("fix!: refuse a bad id", ["app/a.ts"]))


class CheckPr(unittest.TestCase):
    def test_a_pr_head_not_fetched_yet_is_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            # No user or system git config: a signing or hooks setting there would break the fixture.
            env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

            def git(cwd, *args):
                return subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True, text=True,
                                      env=env).stdout.strip()
            origin, work, local, bin_ = (os.path.join(tmp, d) for d in ("origin.git", "work", "local", "bin"))
            git(tmp, "init", "-q", "--bare", "-b", "main", origin)
            git(tmp, "clone", "-q", origin, work)
            for args in (("config", "user.email", "t@t"), ("config", "user.name", "t"),
                         ("commit", "-q", "--allow-empty", "-m", "base"), ("push", "-q", "origin", "main")):
                git(work, *args)
            git(tmp, "clone", "-q", origin, local)
            with open(os.path.join(work, "a.md"), "w") as f:
                f.write("x\n")
            git(work, "add", "a.md")
            git(work, "commit", "-q", "-m", "pr")
            head = git(work, "rev-parse", "HEAD")
            git(work, "push", "-q", "origin", "HEAD:refs/pull/1/head")
            pr = {"body": body("readback", "- readback (luna): ok").replace("abc1234", head[:7]),
                  "baseRefName": "main", "headRefOid": head, "author": {"login": "someone"}}
            os.mkdir(bin_)
            with open(os.path.join(bin_, "gh"), "w") as f:
                f.write("#!/bin/sh\ncat <<'JSON'\n" + json.dumps(pr) + "\nJSON\n")
            os.chmod(os.path.join(bin_, "gh"), 0o755)
            run = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "skills/implement/scripts/review.py"),
                                  "check", "--pr", "1"], cwd=local, capture_output=True, text=True,
                                 env={**env, "PATH": bin_ + os.pathsep + os.environ["PATH"]})
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("review record: ok", run.stdout)


class Checkout(unittest.TestCase):
    """A clone of a one-commit origin, on branch `feat`, where the script runs from its command line."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        # No user or system git config: a signing or hooks setting there would break the fixture.
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        origin, self.work = os.path.join(self.tmp, "origin.git"), os.path.join(self.tmp, "work")
        self.git(self.tmp, "init", "-q", "--bare", "-b", "main", origin)
        self.git(self.tmp, "clone", "-q", origin, self.work)
        for args in (("config", "user.email", "t@t"), ("config", "user.name", "t"),
                     ("commit", "-q", "--allow-empty", "-m", "base"), ("push", "-q", "origin", "main"),
                     ("remote", "set-head", "origin", "main"), ("checkout", "-q", "-b", "feat")):
            self.git(self.work, *args)

    def git(self, cwd, *args):
        return subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True, text=True,
                              env=self.env).stdout.strip()

    def commit(self, path):
        os.makedirs(os.path.dirname(os.path.join(self.work, path)) or self.work, exist_ok=True)
        with open(os.path.join(self.work, path), "a") as f:
            f.write("x\n")
        self.git(self.work, "add", path)
        self.git(self.work, "commit", "-q", "-m", path)
        return self.git(self.work, "rev-parse", "--short", "HEAD")

    def run_script(self, *args):
        return subprocess.run([sys.executable, "-I", os.path.join(ROOT, "skills/implement/scripts/review.py"), *args],
                              cwd=self.work, capture_output=True, text=True, env=self.env)


class LaterCommitsAndTheirRules(Checkout):
    """A commit after the reviewed one is judged by the rules it was reviewed under too."""

    RECORD = body("full", "- standards (sol): ok", "- spec (sol): ok", "- correctness (opus): ok", "- correctness (sol): ok")
    GUARDED = "```review-paths\nfull checks: ^docs/agents/review\\.md$\n```\n"

    def write(self, path, text):
        os.makedirs(os.path.dirname(os.path.join(self.work, path)), exist_ok=True)
        with open(os.path.join(self.work, path), "w") as f:
            f.write(text)
        self.git(self.work, "add", path)

    def check(self, reviewed):
        file = os.path.join(self.tmp, "body.md")
        with open(file, "w") as f:
            f.write(self.RECORD.replace("abc1234", reviewed))
        return self.run_script("check", "--body", file)

    def reviewed(self):
        self.write("docs/agents/review.md", self.GUARDED)
        self.git(self.work, "commit", "-q", "-m", "rules")
        return self.git(self.work, "rev-parse", "--short", "HEAD")

    def test_a_later_commit_cannot_drop_the_line_that_guards_it(self):
        sha = self.reviewed()
        self.assertEqual(self.check(sha).returncode, 0)
        self.write("docs/agents/review.md", "no rules\n")
        self.git(self.work, "commit", "-q", "-m", "drop")
        run = self.check(sha)
        self.assertEqual(run.returncode, 1)
        self.assertIn("changes docs/agents/review.md after", run.stderr)

    def test_later_rules_need_a_round_where_no_line_guards_them(self):
        self.write("docs/agents/review.md", "caf\u00e9\n")
        self.git(self.work, "commit", "-q", "-m", "rules")
        sha = self.git(self.work, "rev-parse", "--short", "HEAD")
        self.write("docs/agents/review.md", "caf\u00e9, changed\n")
        self.git(self.work, "commit", "-q", "-m", "change")
        self.env = {**self.env, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
        run = self.check(sha)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("changes docs/agents/review.md after", run.stderr)

    def test_a_later_commit_cannot_call_its_own_code_quiet(self):
        sha = self.reviewed()
        self.write("docs/agents/review.md", self.GUARDED.replace("full checks: ^docs/agents/review\\.md$", "quiet: ^src/"))
        self.write("src/app.py", "x\n")
        self.git(self.work, "commit", "-q", "-m", "hide")
        self.assertIn("src/app.py", self.check(sha).stderr)

    def test_reviewed_rules_with_windows_line_endings_still_guard(self):
        self.write("docs/agents/review.md", "```review-paths\r\nfull notes: ^docs/notes\\.md$\r\n```\r\n")
        self.git(self.work, "commit", "-q", "-m", "rules")
        sha = self.git(self.work, "rev-parse", "--short", "HEAD")
        self.write("docs/agents/review.md", "no rules\n")
        self.write("docs/notes.md", "x\n")
        self.git(self.work, "commit", "-q", "-m", "drop")
        self.assertIn("docs/notes.md", self.check(sha).stderr)


class TierCommand(Checkout):
    """`tier [base]`: the tier of the branch, from the command line."""

    def test_a_flag_as_the_base_is_refused_with_a_usage_line(self):
        run = self.run_script("tier", "--base", "origin/main")
        self.assertEqual(run.returncode, 2)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(len(run.stderr.strip().splitlines()), 1, run.stderr)
        self.assertTrue(run.stderr.startswith("usage: "), run.stderr)

    def test_a_plain_base_and_no_base_both_read_the_branch(self):
        self.commit("src/app.py")
        for args in (("tier", "origin/main"), ("tier",)):
            run = self.run_script(*args)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("Tier: readback+correctness", run.stdout)
        self.assertIn("review.py start <claude|codex> 'HEAD~1'`", self.run_script("tier", "HEAD~1").stdout)
        self.assertIn("review.py start <claude|codex> 'HEAD@{0 seconds ago}'`",
                      self.run_script("tier", "HEAD@{0 seconds ago}").stdout)

    def test_the_tier_line_comes_first_and_each_reviewer_follows_with_its_effort_and_brief(self):
        os.makedirs(os.path.join(self.work, "src"))
        self.write("src/app.py", 40)
        self.commit("src/app.py")
        run = self.run_script("tier")
        self.assertEqual(run.returncode, 0, run.stderr)
        out = run.stdout.splitlines()
        self.assertEqual(out[0], "Tier: readback+correctness")
        self.assertTrue(any(line.lstrip().startswith("readback: ") and "reasoning low" in line
                            and "~/.agents/workflow/skills/code-review/READBACK.md" in line for line in out), out)
        self.assertTrue(any(line.lstrip().startswith("correctness: ") and "reasoning medium" in line
                            and "~/.agents/workflow/skills/code-review/CORRECTNESS.md" in line for line in out), out)
        self.assertIn("When Claude wrote it:", out)
        self.assertIn("When Codex wrote it:", out)


    def write(self, path, lines):
        with open(os.path.join(self.work, path), "w") as f:
            f.write("x\n" * lines)

    def test_a_small_diff_keeps_correctness_alone(self):
        self.commit("src/app.py")
        run = self.run_script("tier")
        self.assertIn("Small: 1 changed line", run.stdout)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "Reviewers: correctness (Opus or Sol)")

    def test_a_small_diff_starts_no_readback_for_either_family(self):
        self.commit("src/app.py")
        out = self.run_script("tier").stdout.splitlines()
        self.assertEqual([line.split(":")[0].strip() for line in out if line.startswith("  ")],
                         ["correctness", "correctness"], out)

    def test_an_untracked_file_with_nul_bytes_is_binary(self):
        self.commit("src/app.py")
        with open(os.path.join(self.work, "src/blob.bin"), "wb") as f:
            f.write(b"a\0b\n")
        self.assertNotIn("Small:", self.run_script("tier").stdout)

    def test_uncommitted_and_untracked_lines_count(self):
        self.commit("src/app.py")
        self.write("src/app.py", 20)
        self.write("src/new.py", 20)
        run = self.run_script("tier")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertNotIn("Small:", run.stdout)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "Reviewers: readback, correctness (Opus or Sol)")


class CheckBody(Checkout):
    """`check --body <file>`: the record checked from the checkout, before the push."""

    def run_check(self, text, *extra):
        path = os.path.join(self.tmp, "body.md")
        with open(path, "w") as f:
            f.write(text)
        return self.run_script("check", "--body", path, *extra)

    def test_a_reviewed_branch_passes(self):
        sha = self.commit("a.md")
        run = self.run_check(body("readback", "- readback (luna): ok").replace("abc1234", sha))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("review record: ok", run.stdout)

    def test_a_full_model_name_fails_with_the_line_it_expects(self):
        # PR rubens#339's first body named each reviewer by its full model name.
        sha = self.commit("a.ts")
        run = self.run_check(body("readback+correctness", "- readback (GPT-6 Luna): ok",
                                  "- correctness (Claude Opus 5.5): no findings").replace("abc1234", sha))
        self.assertEqual(run.returncode, 1)
        self.assertIn("- correctness (Claude Opus 5.5)", run.stderr)
        self.assertIn("- <axis> (<model>): <outcome>", run.stderr)

    def test_a_raised_tier_names_the_path_that_raised_it(self):
        sha = self.commit("src/app.py")
        run = self.run_check(body("readback", "- readback (luna): ok").replace("abc1234", sha))
        self.assertEqual(run.returncode, 1)
        self.assertIn("src/app.py", run.stderr)
        self.assertIn("correctness (Opus or Sol)", run.stderr)

    def test_a_code_commit_after_the_review_needs_a_fix_round(self):
        sha = self.commit("a.ts")
        self.commit("b.ts")
        run = self.run_check(body("readback+correctness", "- readback (luna): ok", "- correctness (sol): ok")
                             .replace("abc1234", sha))
        self.assertEqual(run.returncode, 1)
        self.assertIn(f"git diff {sha}..HEAD", run.stderr)

    def rebase_onto_new_main(self, path, text):
        """Land a commit writing text to path on origin's main, then rebase the branch onto it."""
        self.git(self.work, "checkout", "-q", "main")
        with open(os.path.join(self.work, path), "w") as f:
            f.write(text)
        self.git(self.work, "add", path)
        self.git(self.work, "commit", "-q", "-m", "main moves")
        self.git(self.work, "push", "-q", "origin", "main")
        self.git(self.work, "checkout", "-q", "feat")
        self.git(self.work, "rebase", "-q", "origin/main")
        return self.git(self.work, "rev-parse", "--short", "HEAD")

    def test_completed_review_survives_a_clean_rebase_and_retry(self):
        self.commit("src/app.py")
        out = self.run_script("start", "claude", "--full").stdout
        tree = out.split("Review tree: ")[1].split()[0]
        self.assertEqual(self.run_script("finish", tree).returncode, 0)
        self.run_script("start", "claude", "--full")
        sha = self.rebase_onto_new_main("other.py", "other\n")
        current = self.git(self.work, "rev-parse", "HEAD^{tree}")
        text = out[out.index("## Review"):].replace("<sha>", sha).replace(tree, current).replace("<outcome>", "ok")
        run = self.run_check(text)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("intent", self.run_check(text.split("- intent")[0]).stderr)
        later = self.commit("src/late.py")
        changed = text.replace(sha, later).replace(current, self.git(self.work, "rev-parse", "HEAD^{tree}"))
        self.assertNotEqual(self.run_check(changed).returncode, 0)
        new_round = self.run_script("start", "claude").stdout
        self.assertNotIn("Fix diff:", new_round)
        self.assertIn("Full diff:", new_round)

    def test_a_rebased_review_names_the_commit_that_now_holds_it(self):
        # ba325d52 hand-edited each rebased PR's reviewed SHA with sed, looking each one up.
        self.commit("src/app.py")
        sha = self.commit("src/lib.py")
        rebased = self.rebase_onto_new_main("other.py", "y\n")
        run = self.run_check(body("readback+correctness", "- readback (luna): ok", "- correctness (sol): ok")
                             .replace("abc1234", sha))
        self.assertEqual(run.returncode, 1)
        self.assertIn(f"{rebased} holds the same change", run.stderr)

    def test_a_rebase_that_changed_the_reviewed_code_names_no_commit(self):
        sha = self.commit("src/app.py")
        self.rebase_onto_new_main("other.py", "y\n")
        self.commit("src/app.py")  # the reviewed change grows, and is squashed into one commit
        self.git(self.work, "reset", "-q", "--soft", "origin/main")
        self.git(self.work, "commit", "-q", "-m", "squashed")
        run = self.run_check(body("readback+correctness", "- readback (luna): ok", "- correctness (sol): ok")
                             .replace("abc1234", sha))
        self.assertEqual(run.returncode, 1)
        self.assertIn("is not on this branch", run.stderr)
        self.assertNotIn("holds the same change", run.stderr)

    def test_a_rebase_that_changed_only_indentation_names_no_commit(self):
        # In Python, indentation is behaviour: publish() moved out of its if is not what was reviewed.
        app = os.path.join(self.work, "app.py")
        with open(app, "w") as f:
            f.write("if ready:\n    publish()\n")
        self.git(self.work, "add", "app.py")
        self.git(self.work, "commit", "-q", "-m", "publish")
        sha = self.git(self.work, "rev-parse", "--short", "HEAD")
        self.rebase_onto_new_main("other.py", "y\n")
        with open(app, "w") as f:
            f.write("if ready:\npublish()\n")
        self.git(self.work, "commit", "-q", "-a", "--amend", "--no-edit")
        run = self.run_check(body("readback+correctness", "- readback (luna): ok", "- correctness (sol): ok")
                             .replace("abc1234", sha))
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("holds the same change", run.stderr)

    def test_a_fix_title_without_a_test_fails_and_with_one_passes(self):
        sha = self.commit("a.md")
        text = body("readback", "- readback (luna): ok").replace("abc1234", sha)
        run = self.run_check(text, "--title", "fix: a broken link")
        self.assertEqual(run.returncode, 1)
        self.assertIn("No regression test: <reason>", run.stderr)
        run = self.run_check(text + "\nNo regression test: a docs link.\n", "--title", "fix: a broken link")
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_the_base_can_be_given(self):
        self.commit("src/app.py")
        sha = self.commit("a.md")
        run = self.run_check(body("readback", "- readback (luna): ok").replace("abc1234", sha), "--base", "HEAD~1")
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_a_flag_as_the_base_is_refused_with_a_usage_line(self):
        sha = self.commit("a.md")
        run = self.run_check(body("readback", "- readback (luna): ok").replace("abc1234", sha), "--base", "--cached")
        self.assertEqual(run.returncode, 2)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(len(run.stderr.strip().splitlines()), 1, run.stderr)
        self.assertTrue(run.stderr.startswith("usage: "), run.stderr)

    def test_a_head_ref_is_checked_without_its_checkout(self):
        # bb382d9e switched branches to open each stacked layer.
        layer = self.commit("src/layer.py")
        self.git(self.work, "branch", "layer")
        self.git(self.work, "reset", "-q", "--hard", "HEAD~1")
        text = body("readback+correctness", "- readback (luna): ok", "- correctness (sol): ok").replace("abc1234", layer)
        self.assertEqual(self.run_check(text).returncode, 1)
        run = self.run_check(text, "--head", "layer")
        self.assertEqual(run.returncode, 0, run.stderr)
        run = self.run_check(text, "--head", "nowhere")
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("Traceback", run.stderr)

    def test_outside_a_repo_it_says_where_to_run(self):
        # 8c8ec1ca and a0457985 ran it from outside the checkout and got git's traceback.
        run = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "skills/implement/scripts/review.py"), "tier"],
                             cwd=self.tmp, capture_output=True, text=True, env=self.env)
        self.assertEqual(run.returncode, 2)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("inside the project's checkout", run.stderr)


class StartCommand(Checkout):
    """`start <family>`: the calls that start the round's reviewers, and the record they fill."""

    def calls(self, out):
        return [line.strip() for line in out.splitlines()
                if line.lstrip().startswith(("delegate_task(", "Agent(", "Codex agent"))]

    def test_each_reviewer_gets_the_call_its_family_starts_it_with(self):
        os.makedirs(os.path.join(self.work, "src"))
        with open(os.path.join(self.work, "src/app.py"), "w") as f:
            f.write("x\n" * 40)
        self.commit("src/app.py")
        run = self.run_script("start", "claude")
        self.assertEqual(run.returncode, 0, run.stderr)
        calls = self.calls(run.stdout)
        self.assertEqual(len(calls), 2, run.stdout)
        ids = review.load_models(open(os.path.join(ROOT, "agents", "models.md"), encoding="utf-8").read())["ids"]
        terra, sol = ids["terra"].partition("/")[2], ids["sol"].partition("/")[2]
        self.assertIn(f'providerInstanceId: "codex", model: "{terra}", options: {{ reasoningEffort: "low" }}', calls[0])
        self.assertIn(f'providerInstanceId: "codex", model: "{sol}", options: {{ reasoningEffort: "medium" }}', calls[1])
        self.assertTrue(all(call.startswith("delegate_task(") for call in calls), calls)

    def test_the_full_tier_starts_each_axis_on_its_family(self):
        os.makedirs(os.path.join(self.work, "docs/agents"))
        with open(os.path.join(self.work, "docs/agents/review.md"), "w") as f:
            f.write("```review-paths\nfull money: ^app/finances/\n```\n")
        self.commit("app/finances/price.py")
        calls = self.calls(self.run_script("start", "codex").stdout)
        self.assertEqual(len(calls), 4, calls)
        opus = [c for c in calls if "(Opus)" in c]
        self.assertEqual(len(opus), 3, calls)
        self.assertTrue(all('providerInstanceId: "claudeAgent"' in c and 'effort: "medium"' in c for c in opus), opus)
        sol = [c for c in calls if "correctness (Sol)" in c]
        self.assertEqual(len(sol), 1, calls)
        self.assertTrue(sol[0].startswith("Codex agent"), sol)
        self.assertIn('agent_type: "reviewer"', sol[0])
        self.assertTrue(any("SKILL.md`, the Standards sub-agent" in c for c in opus), opus)

    def test_a_native_reviewer_call_names_its_reviewer_wrapper(self):
        os.makedirs(os.path.join(self.work, "docs/agents"))
        with open(os.path.join(self.work, "docs/agents/review.md"), "w") as f:
            f.write("```review-paths\nfull money: ^app/finances/\n```\n")
        self.commit("app/finances/price.py")
        calls = self.calls(self.run_script("start", "claude").stdout)
        native = [c for c in calls if c.startswith("Agent(")]
        self.assertTrue(native, calls)
        self.assertTrue(all('subagent_type: "reviewer-opus"' in c for c in native), native)

    def test_reviewed_tree_must_match_even_when_the_body_claims_the_latest_sha(self):
        self.commit("src/app.py")
        path = os.path.join(self.work, "new.py")
        with open(path, "w") as f:
            f.write("original")
        start = self.run_script("start", "claude")
        self.assertIn("Review tree: ", start.stdout)
        tree = start.stdout.split("Review tree: ")[1].split()[0]
        self.assertFalse(self.git(self.work, "diff", "--cached", "--name-only"))
        self.git(self.work, "add", "new.py")
        self.git(self.work, "commit", "-qm", "reviewed change")
        def check():
            sha = self.git(self.work, "rev-parse", "--short", "HEAD")
            record = start.stdout.split("## Review")[-1].replace("<sha>", sha).replace("<outcome>", "ok")
            path = os.path.join(self.tmp, "record")
            with open(path, "w") as f:
                f.write("## Review" + record)
            return self.run_script("check", "--body", path)
        self.assertNotEqual(check().returncode, 0)
        self.assertEqual(self.run_script("finish", tree).returncode, 0)
        self.assertEqual(check().returncode, 0)
        self.commit("src/late.py")
        self.assertNotEqual(check().returncode, 0)
        self.assertNotEqual(self.run_script("finish", tree).returncode, 0)

    def test_manual_full_review_includes_an_independent_intent_audit_for_claude(self):
        self.commit("src/app.py")
        out = self.run_script("start", "claude", "--full").stdout
        self.assertIn("intent (Astra)", out)
        self.assertIn("Tier: full", out)
        self.assertNotIn("skipped, small diff", out)

    def test_codex_taking_over_a_claude_fix_keeps_astra(self):
        self.commit("src/app.py")
        self.run_script("start", "claude", "--full")
        self.commit("src/app.py")
        out = self.run_script("start", "codex").stdout
        self.assertIn("intent (Astra)", out)
        self.assertNotIn("intent (Opus)", out)

    def test_codex_raising_a_claude_change_to_full_starts_astra(self):
        self.commit("src/app.py")
        first = self.run_script("start", "claude")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertNotIn("intent (Astra)", first.stdout)
        self.commit("src/app.py")
        raised = self.run_script("start", "codex", "--full")
        self.assertEqual(raised.returncode, 0, raised.stderr)
        self.assertIn("intent (Astra)", raised.stdout)

    def test_legacy_rounds_keep_the_cap(self):
        self.commit("src/app.py")
        self.run_script("start", "claude")
        folder = os.path.join(self.work, ".git", "review-rounds")
        with open(os.path.join(folder, os.listdir(folder)[0]), "w") as f:
            json.dump({"rounds": 3, "state": "old", "tier": "full"}, f)
        self.assertIn("fix rounds done", self.run_script("start", "claude").stderr)

    def test_the_printed_record_passes_the_check_once_filled_in(self):
        # AGEN-13 and RUBE-61 had their first bodies refused for a missing readback line.
        sha = self.commit("src/app.py")
        out = self.run_script("start", "claude").stdout
        self.assertEqual(self.run_script("finish", out.split("Review tree: ")[1].split()[0]).returncode, 0)
        record = out[out.index("## Review"):].replace("<sha>", sha).replace("<outcome>", "no findings")
        self.assertIn("- readback (Terra): skipped, small diff", record)
        path = os.path.join(self.tmp, "body.md")
        with open(path, "w") as f:
            f.write("## Summary\n\nx\n\n" + record)
        run = self.run_script("check", "--body", path)
        self.assertEqual(run.returncode, 0, run.stderr)

    def titles(self, out):
        return re.findall(r'"Review round (\d+): (\w+) \(', out)

    def test_a_third_fix_round_is_refused_until_the_user_asked(self):
        # 82bb4870 ran seven rounds on #230 and cb69d4a2 ten on a hook fix, with no ask.
        for n in range(1, 4):
            self.commit("src/app.py")
            run = self.run_script("start", "claude")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(all(r == str(n) for r, _ in self.titles(run.stdout)), run.stdout)
        self.commit("src/app.py")
        refused = self.run_script("start", "claude")
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertIn("send the open findings to the user as asks", refused.stderr)
        self.assertEqual(self.calls(refused.stdout), [])
        asked = self.run_script("start", "claude", "--asked")
        self.assertEqual(asked.returncode, 0, asked.stderr)
        self.assertEqual({r for r, _ in self.titles(asked.stdout)}, {"4"}, asked.stdout)

    def test_a_full_claude_fix_round_rechecks_intent_and_correctness(self):
        os.makedirs(os.path.join(self.work, "docs/agents"))
        with open(os.path.join(self.work, "docs/agents/review.md"), "w") as f:
            f.write("```review-paths\nfull money: ^app/finances/\n```\n")
        self.commit("app/finances/price.py")
        calls = self.calls(self.run_script("start", "claude").stdout)
        self.assertEqual(len(calls), 5)
        self.assertTrue(any("intent (Astra)" in c and 'providerInstanceId: "codex"' in c for c in calls))
        with open(os.path.join(self.work, "app/finances/price.py"), "a") as f:
            f.write("fixed\n")  # an uncommitted fix is a new round too
        out = self.run_script("start", "claude").stdout
        self.assertEqual(sorted(self.titles(out)), [("2", "correctness"), ("2", "correctness"), ("2", "intent")], out)

    def test_a_start_over_an_unchanged_tree_is_the_same_round(self):
        self.commit("src/app.py")
        self.run_script("start", "claude")
        out = self.run_script("start", "claude").stdout
        self.assertEqual({r for r, _ in self.titles(out)}, {"1"}, out)

    def test_an_edit_to_an_untracked_file_with_a_quoted_name_is_a_new_round(self):
        self.commit("src/app.py")
        path = os.path.join(self.work, "café.py")
        with open(path, "w") as f:
            f.write("a\n")
        self.run_script("start", "claude")
        with open(path, "w") as f:
            f.write("b\n")
        out = self.run_script("start", "claude").stdout
        self.assertEqual({r for r, _ in self.titles(out)}, {"2"}, out)

    def test_a_fix_that_lowers_the_tier_keeps_the_first_rounds_correctness_reviewers(self):
        os.makedirs(os.path.join(self.work, "docs/agents"))
        with open(os.path.join(self.work, "docs/agents/review.md"), "w") as f:
            f.write("```review-paths\nfull money: ^app/finances/\n```\n")
        self.commit("src/app.py")
        self.commit("app/finances/price.py")
        self.run_script("start", "claude")
        self.git(self.work, "rm", "-q", "app/finances/price.py")
        self.git(self.work, "commit", "-q", "-m", "the fix drops the file")
        out = self.run_script("start", "claude").stdout
        self.assertEqual(sorted(self.titles(out)), [("2", "correctness"), ("2", "correctness"), ("2", "intent")], out)

    def test_a_retargeted_untracked_link_is_a_new_round(self):
        self.commit("src/app.py")
        link = os.path.join(self.work, "café.py")
        os.symlink("missing-a", link)
        self.run_script("start", "claude")
        os.remove(link)
        os.symlink("missing-b", link)
        out = self.run_script("start", "claude").stdout
        self.assertEqual({r for r, _ in self.titles(out)}, {"2"}, out)

    def test_a_long_branch_name_is_counted(self):
        self.git(self.work, "checkout", "-q", "-b", "chore/" + "é" * 42)
        self.commit("src/app.py")
        run = self.run_script("start", "claude")
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_a_retry_over_the_same_tree_keeps_a_raised_tier(self):
        os.makedirs(os.path.join(self.work, "docs/agents"))
        with open(os.path.join(self.work, "docs/agents/review.md"), "w") as f:
            f.write("```review-paths\nfull money: ^app/finances/\n```\n")
        self.commit("app/finances/price.py")
        self.git(self.work, "push", "-q", "origin", "HEAD:main")
        self.git(self.work, "fetch", "-q", "origin")
        self.commit("src/app.py")
        self.run_script("start", "claude")  # against main: the money path is not in the diff
        self.run_script("start", "claude", "HEAD~2")  # the same tree, against a base that has it
        self.commit("src/app.py")
        out = self.run_script("start", "claude").stdout
        self.assertEqual(sorted(self.titles(out)), [("2", "correctness"), ("2", "correctness"), ("2", "intent")], out)

    def test_each_branch_counts_its_own_rounds(self):
        for _ in range(3):
            self.commit("src/app.py")
            self.run_script("start", "claude")
        self.git(self.work, "checkout", "-q", "-b", "feat2", "main")
        self.commit("src/other.py")
        run = self.run_script("start", "claude")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual({r for r, _ in self.titles(run.stdout)}, {"1"}, run.stdout)

    def test_start_without_a_family_is_refused_with_a_usage_line(self):
        self.commit("src/app.py")
        run = self.run_script("start")
        self.assertEqual(run.returncode, 2)
        self.assertNotIn("Traceback", run.stderr)
        self.assertTrue(run.stderr.startswith("usage: "), run.stderr)


if __name__ == "__main__":
    unittest.main()
