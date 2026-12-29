"""Checks review-build's check_diff.py against small throwaway git repos.

    python3 -B plugins/sdlc/tests/test_check_diff.py
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "skills/review-build/scripts/check_diff.py"
PLAN = "# Plan: x\n\n## Files that change\n{}\n\n## Order of work\n1. Do it (R1).\n"


class CheckDiff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.write("app/a.py", "1\n")
        self.write("app/b.py", "1\n")
        self.write("Makefile", "all:\n")
        self.write("intent/x/intent.md", "# Intent: x\n")
        self.write("intent/x/spec.md", "# Spec: x\n")
        self.plan("app/a.py, app/new.py (new)")
        self.commit()
        self.git("checkout", "-q", "-b", "change")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@localhost", *args],
                       cwd=self.root, check=True, capture_output=True)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def plan(self, files):
        self.write("intent/x/plan.md", PLAN.format(files))

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "c")

    def build(self):
        self.write("app/a.py", "2\n")
        self.write("app/new.py", "1\n")

    def check(self, *args, base="main"):
        run = subprocess.run([sys.executable, "-B", str(SCRIPT), "intent/x", "--base", base, *args],
                             cwd=self.root, capture_output=True, text=True)
        return run.returncode, run.stdout + run.stderr

    def test_build_that_matches_passes_before_and_after_the_commit(self):
        self.build()
        self.assertEqual(self.check()[0], 0, self.check()[1])
        self.commit()
        code, out = self.check()
        self.assertEqual((code, out.splitlines()[-1]), (0, "PASS"), out)

    def test_unplanned_file(self):
        self.build()
        self.write("app/b.py", "2\n")
        self.write("app/extra file.py", "1\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("UNPLANNED app/b.py", out)
        self.assertIn("UNPLANNED app/extra file.py", out)

    def test_planned_file_not_changed(self):
        self.write("app/a.py", "2\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("UNTOUCHED app/new.py", out)

    def test_editing_the_spec_is_reported_and_updating_the_plan_is_not(self):
        self.build()
        self.write("app/b.py", "2\n")
        self.plan("app/a.py, app/b.py, app/new.py (new)")
        self.assertEqual(self.check()[0], 0, self.check()[1])
        self.write("intent/x/spec.md", "# Spec: y\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("UPSTREAM  spec.md", out)

    def test_documents_added_with_the_code_are_not_upstream_edits(self):
        self.git("checkout", "-q", "main")
        self.git("rm", "-rq", "intent")
        self.git("commit", "-qm", "no docs")
        self.git("checkout", "-q", "-b", "all-in-one")
        self.write("intent/x/spec.md", "# Spec: x\n")
        self.plan("app/a.py")
        self.write("app/a.py", "2\n")
        self.commit()
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_directories_globs_and_names_without_an_extension(self):
        self.build()
        self.write("db/migrations/1.sql", "x")
        self.write("Makefile", "all: a\n")
        self.plan("app/*.py, db/migrations/ (new), Makefile")
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_work_on_the_base_after_branching_is_ignored(self):
        self.build()
        self.commit()
        self.git("checkout", "-q", "main")
        self.write("app/b.py", "3\n")
        self.commit()
        self.git("checkout", "-q", "change")
        self.assertEqual(self.check()[0], 0, self.check()[1])

    def test_head_ignores_the_working_tree(self):
        self.build()
        self.commit()
        self.write("app/b.py", "2\n")
        self.assertEqual(self.check()[0], 1)
        self.assertEqual(self.check("--head", "change")[0], 0)

    def test_usage_errors(self):
        self.assertEqual(self.check(base="nope")[0], 2)
        (self.root / "intent/x/plan.md").unlink()
        code, out = self.check()
        self.assertEqual(code, 2)
        self.assertIn("no plan.md", out)


if __name__ == "__main__":
    unittest.main()
