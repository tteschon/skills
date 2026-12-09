"""Tests for new-agent-skill/scripts/trigger_test.py.

Run from the repository root:
    python3 -B plugins/authoring-skills/tests/test_trigger_test.py

No real claude sessions run: a fake `claude` writes hand-made stream-json,
chosen by words in the prompt.
"""

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "skills", "new-agent-skill", "scripts",
                      "trigger_test.py")
spec = importlib.util.spec_from_file_location("trigger_test", SCRIPT)
tt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tt)

# A stand-in for `claude -p`. The prompt decides what it does:
#   load:<skill>  the session calls Skill with that name
#   write         a Write call that succeeds, and a Bash call that is denied
#   slow          sleeps 20s after its events (to test the early stop)
#   noinit        prints an error to stderr and exits 1 with no events
#   elsewhere     reports the plugin loaded from another path
#   maxed         ends on error_max_turns instead of success
FAKE_CLAUDE = textwrap.dedent('''\
    import json, sys, time
    argv = sys.argv[1:]
    prompt = argv[argv.index("-p") + 1]
    plugin_dir = argv[argv.index("--plugin-dir") + 1]
    def emit(ev):
        print(json.dumps(ev), flush=True)
    if "noinit" in prompt:
        print("Failed to authenticate: expired", file=sys.stderr)
        sys.exit(1)
    path = "/somewhere/else" if "elsewhere" in prompt else plugin_dir
    emit({"type": "system", "subtype": "init",
          "skills": ["demo:alpha", "demo:beta", "other:alpha"],
          "plugins": [{"name": "demo", "path": path}]})
    calls = []
    for word in prompt.split():
        if word.startswith("load:"):
            calls.append(("Skill", {"skill": word[5:]}, False))
    if "write" in prompt:
        calls.append(("Write", {"file_path": "x.md"}, False))
        calls.append(("Bash", {"command": "rm -rf /"}, True))
    for i, (name, inp, err) in enumerate(calls):
        emit({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}]}})
        emit({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{i}", "is_error": err,
             "content": "ok"}]}})
    if "slow" in prompt:
        time.sleep(20)
    if "maxed" in prompt:
        emit({"type": "result", "subtype": "error_max_turns", "is_error": True})
    else:
        emit({"type": "result", "subtype": "success", "is_error": False})
''')


def make_plugin(root):
    plugin = os.path.join(root, "demo")
    for skill in ("alpha", "beta"):
        os.makedirs(os.path.join(plugin, "skills", skill))
        with open(os.path.join(plugin, "skills", skill, "SKILL.md"), "w") as f:
            f.write(f"---\nname: {skill}\ndescription: x\n---\n")
    with open(os.path.join(plugin, "plugin.json"), "w") as f:
        json.dump({"name": "demo", "version": "1.0.0"}, f)
    return plugin


GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e")


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, env=GIT_ENV,
                          capture_output=True, text=True).stdout.strip()


def make_repo(root):
    """Two commits: `init`, then `answer` adding intent/answer.md."""
    repo = os.path.join(root, "app")
    os.makedirs(repo)
    with open(os.path.join(repo, "CLAUDE.md"), "w") as f:
        f.write("# app\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")
    os.makedirs(os.path.join(repo, "intent"))
    with open(os.path.join(repo, "intent", "answer.md"), "w") as f:
        f.write("the answer\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "answer")
    return repo


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.plugin = make_plugin(self.root)
        self.repo = make_repo(self.root)
        self.fake = os.path.join(self.root, "fake_claude.py")
        with open(self.fake, "w") as f:
            f.write(FAKE_CLAUDE)

    def tearDown(self):
        self.tmp.cleanup()

    def prompts(self, text):
        path = os.path.join(self.root, "triggers.tsv")
        with open(path, "w") as f:
            f.write(text)
        return path

    def main(self, *extra, prompts):
        out, err = io.StringIO(), io.StringIO()
        argv = [prompts, "--plugin-dir", self.plugin, "--repo", self.repo,
                "--runs", "2", "--jobs", "4", "--timeout", "15",
                "--claude", f"{sys.executable} -B {self.fake}", *extra]
        with redirect_stdout(out), redirect_stderr(err):
            code = tt.main(argv)
        return code, out.getvalue(), err.getvalue()


class ReadPrompts(Base):
    def test_comments_prefixes_and_notes(self):
        path = self.prompts("# header\n\nalpha\tfirst\n"
                            "demo:beta\tsecond\tnote here\n-\tthird\n")
        rows = tt.read_prompts(path, "demo", ["alpha", "beta"])
        self.assertEqual([r["expect"] for r in rows],
                         ["demo:alpha", "demo:beta", "-"])
        self.assertEqual(rows[1]["note"], "note here")

    def test_unknown_skill_names_the_real_ones(self):
        path = self.prompts("gamma\tprompt\n")
        with self.assertRaisesRegex(tt.UsageError, "alpha, beta"):
            tt.read_prompts(path, "demo", ["alpha", "beta"])

    def test_other_plugin_prefix_rejected(self):
        path = self.prompts("other:alpha\tprompt\n")
        with self.assertRaisesRegex(tt.UsageError, "not in plugin demo"):
            tt.read_prompts(path, "demo", ["alpha"])

    def test_spaces_instead_of_tab(self):
        path = self.prompts("alpha    prompt with spaces\n")
        with self.assertRaisesRegex(tt.UsageError, "tab"):
            tt.read_prompts(path, "demo", ["alpha"])


class Judge(unittest.TestCase):
    def stream(self, *events):
        return [json.dumps(e) for e in events]

    init = {"type": "system", "subtype": "init", "skills": ["demo:alpha"],
            "plugins": [{"name": "demo", "path": "/p/demo"}]}

    def skill(self, name, i="t1"):
        return {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": i, "name": "Skill",
             "input": {"skill": name}}]}}

    def verdict(self, events, expect="demo:alpha", plugin_dir="/p/demo"):
        run = tt.parse_stream(self.stream(*events), "demo", plugin_dir, expect)
        return tt.judge(run, "demo", plugin_dir, expect)

    def test_loaded(self):
        self.assertEqual(self.verdict([self.init, self.skill("demo:alpha")]),
                         "LOADED")

    def test_same_short_name_in_another_plugin_is_not_a_load(self):
        self.assertEqual(self.verdict([self.init, self.skill("other:alpha")]),
                         "NOT-LOADED")

    def test_no_init_is_an_error_not_a_miss(self):
        self.assertTrue(self.verdict([]).startswith("ERROR"))

    def test_installed_copy_instead_of_plugin_dir(self):
        v = self.verdict([self.init], plugin_dir="/repo/plugins/demo")
        self.assertIn("not /repo/plugins/demo", v)

    def test_session_that_ends_on_an_error_is_not_a_miss(self):
        err = {"type": "result", "subtype": "success", "is_error": True,
               "result": "You've hit your 5-hour limit"}
        v = self.verdict([self.init, err])
        self.assertTrue(v.startswith("ERROR: session ended with"), v)
        self.assertIn("5-hour limit", v)

    def test_max_turns_ending_is_still_a_miss(self):
        end = {"type": "result", "subtype": "error_max_turns", "is_error": True,
               "result": "ran out"}
        self.assertEqual(self.verdict([self.init, end]), "NOT-LOADED")

    def test_load_before_an_error_still_counts(self):
        err = {"type": "result", "subtype": "success", "is_error": True,
               "result": "late failure"}
        self.assertEqual(
            self.verdict([self.init, self.skill("demo:alpha"), err]), "LOADED")

    def test_expected_skill_missing_from_session(self):
        v = self.verdict([self.init], expect="demo:beta")
        self.assertIn("demo:beta not among", v)

    def test_should_not_counts_any_skill_of_the_plugin(self):
        self.assertEqual(
            self.verdict([self.init, self.skill("demo:alpha")], expect="-"),
            "LOADED")

    def test_stop_called_on_expected_load_only(self):
        calls = []
        tt.parse_stream(self.stream(self.init, self.skill("demo:beta"),
                                    self.skill("demo:alpha", "t2")),
                        "demo", "/p/demo", "demo:alpha",
                        stop=lambda: calls.append(1))
        self.assertEqual(calls, [1])


class Main(Base):
    def test_pass_fail_and_other_skills(self):
        path = self.prompts(
            "alpha\tplease load:demo:alpha\n"
            "beta\tnothing loads here\n"
            "-\tload:other:alpha only\n")
        code, out, _ = self.main(prompts=path)
        self.assertEqual(code, 1, out)
        lines = [l for l in out.splitlines() if l[:4] in ("PASS", "FAIL")]
        self.assertTrue(lines[0].startswith("PASS  2/2  demo:alpha"))
        self.assertTrue(lines[1].startswith("FAIL  0/2  demo:beta"))
        self.assertTrue(lines[2].startswith("PASS  0/2  none of demo"))
        self.assertIn("also: other:alpha x2", lines[2])
        self.assertIn("2/3 prompts passed, 1 failed", out)

    def test_all_pass_exits_zero(self):
        path = self.prompts("alpha\tload:demo:alpha\n-\tunrelated\n")
        self.assertEqual(self.main(prompts=path)[0], 0)

    def test_errors_exit_three_and_are_not_misses(self):
        path = self.prompts("alpha\tnoinit\nbeta\telsewhere load:demo:beta\n")
        code, out, err = self.main(prompts=path)
        self.assertEqual(code, 3)
        self.assertIn("ERROR 0/0", out)
        self.assertIn("Failed to authenticate", err)
        self.assertIn("/somewhere/else", err)

    def test_changes_listed_for_review_denied_ones_not(self):
        path = self.prompts("alpha\tload:demo:alpha write\n")
        _, out, _ = self.main("--runs", "1", prompts=path)
        self.assertIn('Write {"file_path": "x.md"}', out)
        self.assertNotIn("rm -rf", out)

    def test_stops_once_expected_skill_loads(self):
        path = self.prompts("alpha\tload:demo:alpha slow\n")
        start = time.time()
        code, out, _ = self.main("--runs", "1", prompts=path)
        self.assertEqual(code, 0, out)
        self.assertLess(time.time() - start, 10)

    def test_runs_in_a_clone_of_the_repo(self):
        keep = os.path.join(self.root, "keep")
        path = self.prompts("alpha\tload:demo:alpha\n")
        self.main("--runs", "1", "--keep", keep, prompts=path)
        (run_dir,) = os.listdir(keep)
        self.assertTrue(os.path.isfile(
            os.path.join(keep, run_dir, "work", "CLAUDE.md")))
        self.assertTrue(os.path.getsize(
            os.path.join(keep, run_dir, "stream.jsonl")) > 0)

    def test_ref_hides_later_history(self):
        keep = os.path.join(self.root, "keep")
        first = git(self.repo, "rev-list", "--max-parents=0", "HEAD")[:7]
        path = self.prompts("alpha\tload:demo:alpha\n")
        self.main("--runs", "1", "--keep", keep, "--ref", first, prompts=path)
        (run_dir,) = os.listdir(keep)
        work = os.path.join(keep, run_dir, "work")
        self.assertFalse(os.path.exists(os.path.join(work, "intent")))
        self.assertEqual(git(work, "log", "--all", "--format=%s"), "init")

    def test_plain_folder_fixture_becomes_one_commit(self):
        plain = os.path.join(self.root, "plain")
        os.makedirs(os.path.join(plain, "__pycache__"))
        with open(os.path.join(plain, "CLAUDE.md"), "w") as f:
            f.write("# plain\n")
        keep = os.path.join(self.root, "keep")
        path = self.prompts("alpha\tload:demo:alpha\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = tt.main([path, "--plugin-dir", self.plugin, "--repo", plain,
                            "--runs", "1", "--keep", keep, "--claude",
                            f"{sys.executable} -B {self.fake}"])
        self.assertEqual(code, 0, out.getvalue() + err.getvalue())
        (run_dir,) = os.listdir(keep)
        work = os.path.join(keep, run_dir, "work")
        self.assertEqual(git(work, "log", "--format=%s"), "Fixture")
        self.assertFalse(os.path.exists(os.path.join(work, "__pycache__")))

    def test_ref_needs_a_git_fixture(self):
        plain = os.path.join(self.root, "plain")
        os.makedirs(plain)
        path = self.prompts("alpha\tx\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = tt.main([path, "--plugin-dir", self.plugin, "--repo", plain,
                            "--ref", "HEAD"])
        self.assertEqual(code, 2)
        self.assertIn("--ref needs --repo to be a git repository", err.getvalue())

    def test_bad_ref_is_a_usage_error(self):
        path = self.prompts("alpha\tx\n")
        code, _, err = self.main("--ref", "nope", prompts=path)
        self.assertEqual(code, 2)
        self.assertIn("--ref nope is not a commit", err)

    def test_misses_that_ran_out_of_turns_are_flagged(self):
        path = self.prompts("alpha\tmaxed\n-\tmaxed\n")
        _, out, _ = self.main(prompts=path)
        lines = [l for l in out.splitlines() if l[:4] in ("PASS", "FAIL")]
        self.assertIn("2 miss(es) ran out of turns", lines[0])
        self.assertNotIn("ran out of turns", lines[1])

    def test_dry_run_counts_sessions(self):
        path = self.prompts("alpha\tx\n-\ty\n")
        code, out, _ = self.main("--dry-run", "--runs", "3", prompts=path)
        self.assertEqual(code, 0)
        self.assertIn("2 prompts (1 should load, 1 should not) x 3 runs "
                      "= 6 sessions", out)

    def test_needs_repo_or_no_repo(self):
        path = self.prompts("alpha\tx\n")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = tt.main([path, "--plugin-dir", self.plugin])
        self.assertEqual(code, 2)
        self.assertIn("--no-repo", err.getvalue())

    def test_json_output(self):
        dest = os.path.join(self.root, "runs.json")
        path = self.prompts("alpha\tload:demo:alpha\n")
        self.main("--runs", "1", "--json", dest, prompts=path)
        with open(dest) as f:
            data = json.load(f)
        self.assertEqual(data["plugin"], "demo")
        self.assertEqual(data["runs"]["L1"][0]["verdict"], "LOADED")


if __name__ == "__main__":
    unittest.main()
