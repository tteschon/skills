#!/usr/bin/env python3
"""Tests for run_evals.py's inputs, stream parsing and code checks.

Run: python3 -B plugins/sdlc/tests/test_run_evals.py
No Claude session is started; the model-graded path is not covered here.
"""
import argparse
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import run_evals as r  # noqa: E402

PLUGIN_DIR = os.path.dirname(HERE)
FILES = os.path.join(HERE, "evals", "files")


def args(**kw):
    base = dict(plugin_dir=PLUGIN_DIR, files=FILES, baseline=None)
    base.update(kw)
    return argparse.Namespace(**base)


class EvalFile(unittest.TestCase):
    def test_shipped_evals_load_and_their_input_files_exist(self):
        evals = r.load_evals(os.path.join(HERE, "evals", "evals.json"), [])
        self.assertGreaterEqual(len(evals), 4)
        for ev in evals:
            for rel in ev["files"]:
                self.assertTrue(os.path.isfile(os.path.join(FILES, rel)), rel)
            for rel in ev.get("changes", []):
                self.assertTrue(os.path.isfile(os.path.join(r.CHANGES, rel)), rel)

    def test_unknown_id_is_a_usage_error(self):
        with self.assertRaises(r.UsageError):
            r.load_evals(os.path.join(HERE, "evals", "evals.json"), ["nope"])

    def test_check_without_text_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "e.json")
            json.dump({"evals": [{"id": "a", "prompt": "p", "expected_output": "x",
                                  "assertions": [{"check": "chain"}]}]}, open(p, "w"))
            with self.assertRaises(r.UsageError):
                r.load_evals(p, [])


class Stream(unittest.TestCase):
    def lines(self, *events):
        return [json.dumps(e) for e in events]

    def test_reads_skills_loaded_usage_and_final_text(self):
        run = r.parse_stream(self.lines(
            {"type": "system", "subtype": "init", "skills": ["sdlc:write-plan", "x:y"],
             "plugins": [{"name": "sdlc", "path": "/p"}]},
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": "Skill", "input": {"skill": "sdlc:write-plan"}}]}},
            {"type": "result", "result": "done", "duration_ms": 5,
             "total_cost_usd": 0.5, "usage": {"output_tokens": 7}}))
        self.assertEqual(run["skills"], ["sdlc:write-plan"])
        self.assertEqual(run["loaded"], ["sdlc:write-plan"])
        self.assertEqual((run["result"], run["duration_ms"]), ("done", 5))

    def test_baseline_with_a_skill_available_is_not_usable(self):
        run = {"init": True, "error": None, "turns_out": False,
               "skills": ["sdlc:write-spec"], "plugin_path": None}
        self.assertIn("still available", r.judge_session(run, "without_skill", args(), "write-spec"))

    def test_plugin_from_another_path_is_not_usable(self):
        run = {"init": True, "error": None, "turns_out": False,
               "skills": [], "plugin_path": "/somewhere/else", "loaded": []}
        self.assertIn("not", r.judge_session(run, "with_skill", args(), "write-spec"))

    def test_with_skill_run_that_never_loaded_the_skill_is_not_usable(self):
        run = {"init": True, "error": None, "turns_out": False, "skills": [],
               "plugin_path": PLUGIN_DIR, "loaded": ["sdlc:write-intent"]}
        why = r.judge_session(run, "with_skill", args(), "write-spec")
        self.assertIn("never loaded", why)
        run["loaded"].append("sdlc:write-spec")
        self.assertIsNone(r.judge_session(run, "with_skill", args(), "write-spec"))


class Checks(unittest.TestCase):
    def work(self, **files):
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        for rel, body in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
            open(os.path.join(d, rel), "w").write(body)
        return d

    def test_exists_and_unchanged(self):
        src = "intent/order-tracking/intent.md"
        body = open(os.path.join(FILES, src)).read()
        w = self.work(**{src: body})
        self.assertTrue(r.code_check(args(), {}, {"check": "exists:intent/*/intent.md"}, w)[0])
        self.assertTrue(r.code_check(args(), {}, {"check": f"unchanged:{src}"}, w)[0])
        open(os.path.join(w, src), "a").write("edit")
        self.assertFalse(r.code_check(args(), {}, {"check": f"unchanged:{src}"}, w)[0])

    def test_chain_passes_on_the_shipped_pair_and_fails_on_junk(self):
        d = "intent/order-tracking/"
        good = self.work(**{d + n: open(os.path.join(FILES, d + n)).read()
                            for n in ("intent.md", "spec.md")})
        self.assertTrue(r.code_check(args(), {}, {"check": "chain"}, good)[0])
        bad = self.work(**{d + "intent.md": "# nothing\n"})
        self.assertFalse(r.code_check(args(), {}, {"check": "chain"}, bad)[0])
        self.assertFalse(r.code_check(args(), {}, {"check": "chain"}, self.work())[0])


if __name__ == "__main__":
    unittest.main()
