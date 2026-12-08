"""Checks the sdlc skills' check_chain.py and the examples their SKILL.md files show.

    python3 -B plugins/sdlc/tests/test_check_chain.py

The chain each skill documents under "Complete example" is the fixture, so
an example that drifts out of the format the checker enforces fails here.
"""

import contextlib
import importlib.util
import io
import re
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).parents[1] / "skills"
COPIES = [SKILLS / s / "scripts/check_chain.py" for s in ("write-intent", "write-spec", "write-plan")]

spec = importlib.util.spec_from_file_location("check_chain", COPIES[0])
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)


def example(skill):
    """The fenced markdown block under '## Complete example' in a SKILL.md."""
    text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    tail = text.split("## Complete example", 1)[1]
    return re.search(r"```markdown\n(.*?)```", tail, re.S).group(1)


EXAMPLES = {
    "intent.md": example("write-intent"),
    "spec.md": example("write-spec"),
    "plan.md": example("write-plan"),
}


def run(files, *args):
    with tempfile.TemporaryDirectory() as d:
        for name, text in files.items():
            Path(d, name).write_text(text, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cc.main([d, *args])
        return code, out.getvalue()


def edit(name, old, new):
    files = dict(EXAMPLES)
    assert old in files[name], f"fixture text not found in {name}: {old!r}"
    files[name] = files[name].replace(old, new)
    return files


class Copies(unittest.TestCase):
    def test_every_skill_ships_the_same_checker(self):
        first = COPIES[0].read_bytes()
        for copy in COPIES[1:]:
            self.assertEqual(first, copy.read_bytes(), f"{copy} differs from {COPIES[0]}")


class DocumentedExamples(unittest.TestCase):
    def test_full_chain_passes(self):
        code, out = run(EXAMPLES)
        self.assertEqual(code, 0, out)
        self.assertIn("3 requirements, 3 concerns", out)
        self.assertTrue(out.rstrip().endswith("PASS"), out)

    def test_each_prefix_of_the_chain_passes(self):
        for names in (["intent.md"], ["intent.md", "spec.md"]):
            code, out = run({n: EXAMPLES[n] for n in names})
            self.assertEqual((code, out.splitlines()[-1]), (0, "PASS"), out)


class Failures(unittest.TestCase):
    def assertFails(self, files, needle, *args):
        code, out = run(files, *args)
        self.assertEqual(code, 1, out)
        self.assertIn(needle, out)

    def test_requirement_the_plan_never_cites(self):
        files = edit("plan.md", "15 minutes in catalog-api (R3).", "15 minutes in catalog-api.")
        files["plan.md"] = files["plan.md"].replace("(R3)", "")
        self.assertFails(files, "R3 is never cited")

    def test_plan_cites_an_undefined_requirement(self):
        self.assertFails(edit("plan.md", "(R1, R2).", "(R1, R2, R9)."), "cites R9")

    def test_plan_cites_an_undefined_concern(self):
        self.assertFails(edit("plan.md", "(spec concern 3)", "(spec concern 7)"), "concern 7")

    def test_spec_cites_an_undefined_concern(self):
        self.assertFails(edit("spec.md", "as concern 1.", "as concern 4."), "concern 4")

    def test_duplicate_requirement_number(self):
        self.assertFails(edit("spec.md", "- R3. What", "- R2. What"), "R2 is defined twice")

    def test_missing_section(self):
        self.assertFails(edit("intent.md", "## Constraints", "## Limits"), "'## Constraints'")

    def test_empty_section(self):
        files = edit("plan.md", "## Risks\n", "## Risks\n\n## Notes\n")
        self.assertFails(files, "'## Risks' is empty")

    def test_listed_path_missing_under_root(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertFails(EXAMPLES, "app/src/holds/MyHolds.tsx does not exist", "--root", root)

    def test_new_paths_and_existing_paths_pass_under_root(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "app/src/holds").mkdir(parents=True)
            Path(root, "app/src/holds/MyHolds.tsx").write_text("")
            code, out = run(EXAMPLES, "--root", root)
            self.assertEqual(code, 0, out)

    def test_spec_with_no_requirements(self):
        files = edit("spec.md", "- R1. A signed-in", "- A signed-in")
        files["spec.md"] = files["spec.md"].replace("- R2. The", "- The").replace("- R3. What", "- What")
        files.pop("plan.md")
        self.assertFails(files, "no numbered requirements")

    def test_empty_folder_is_a_usage_error(self):
        code, _ = run({})
        self.assertEqual(code, 2)


class Warnings(unittest.TestCase):
    def assertWarnsOnly(self, files, needle):
        code, out = run(files)
        self.assertEqual(code, 0, out)
        self.assertIn("WARN", out)
        self.assertIn(needle, out)

    def test_paraphrased_constraint(self):
        files = edit("spec.md", "| Patrons must never see who else is in the queue |",
                     "| Other patrons stay hidden |")
        self.assertWarnsOnly(files, "intent constraint not in the constraint table")

    def test_open_question_not_carried(self):
        files = edit("spec.md", "- Q1. Should staff", "- Should staff")
        self.assertWarnsOnly(files, "open question not carried")

    def test_intent_without_author_line(self):
        self.assertWarnsOnly(edit("intent.md", "Author: M. Okafor (circulation services). Status: draft.\n", ""),
                             "no 'Author: ... Status: ...' line")

    def test_wrong_title(self):
        self.assertWarnsOnly(edit("plan.md", "# Plan: ", "# Implementation: "), "title should read '# Plan:")

    def test_spec_without_skills_applied(self):
        self.assertWarnsOnly(edit("spec.md", "Skills applied: patron-privacy, app-ux, library-voice.\n", ""),
                             "no 'Skills applied:' line")

    def test_requirement_numbering_gap(self):
        files = edit("spec.md", "- R3. What", "- R4. What")
        files["plan.md"] = files["plan.md"].replace("(R3)", "(R4)")
        self.assertWarnsOnly(files, "requirement numbers have gaps")

    def test_concern_without_owner(self):
        self.assertWarnsOnly(edit("spec.md", " Owner: systems team.", ""), "concern 3 names no 'Owner:'")


class Formats(unittest.TestCase):
    def test_removed_requirement_need_not_be_cited(self):
        files = edit("spec.md", "- R3. What the patron sees is at most 15 minutes old.",
                     "- R3. (removed)")
        files["plan.md"] = files["plan.md"].replace("(R3)", "")
        code, out = run(files)
        self.assertEqual(code, 0, out)

    def test_sentence_constraints_and_unnumbered_questions(self):
        # The playbook's own intent writes constraints as one paragraph of
        # sentences and its question without a number; both must still match.
        files = edit("intent.md",
                     "- Patrons must never see who else is in the queue.\n"
                     "- Existing library card sign-in only.",
                     "Patrons must never see who else is in the queue. Existing library card sign-in only.")
        files["intent.md"] = files["intent.md"].replace("- Q1. Should", "Should")
        files["spec.md"] = files["spec.md"].replace("- Q1. Should", "- Should")
        code, out = run(files)
        self.assertEqual((code, out.splitlines()[-1]), (0, "PASS"), out)

    def test_extra_sections_are_allowed(self):
        files = edit("intent.md", "## Open questions",
                     "## Action already taken\nRolled back at 14:02.\n\n## Open questions")
        code, out = run(files)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
