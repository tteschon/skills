#!/usr/bin/env python3
"""Measure whether the sdlc skills make better documents than no skill.

For each eval in evals/evals.json this runs the prompt in a fresh headless
Claude Code session (`claude -p`) inside its own copy of the fixture app,
once with the plugin loaded from its working tree and once with every skill
turned off, then grades each run against the eval's assertions and writes
the results in the layout agentskills.io/skill-creation/evaluating-skills
describes:

    <workspace>/iteration-N/<eval-id>/<config>/run-K/
        outputs/       files the run created or changed, and response.md
        timing.json    total_tokens, duration_ms, cost_usd
        grading.json   one entry per assertion: passed and evidence
    <workspace>/iteration-N/benchmark.json

Every assertion has a kind. `format` is the house layout the skill defines,
which a run without it cannot know; `substance` is quality a careful author
would reach unaided. benchmark.json reports both, because the format gap
alone overstates what the skill adds.

An assertion with a `check` is graded by code; one without is graded by a
model that sees the prompt, the run's final message and its changed files,
and is not told which configuration produced them. Checks:

    chain             check_chain.py passes on every intent/<change>/ folder
    exists:<glob>     a file matching the glob was written
    unchanged:<path>  the file still has the contents it was given

Exit codes: 0 finished, 2 usage error, 3 a run or grade could not be
judged (sign-in, usage limit, a plugin loaded from the wrong place).

Example, from the repository root:
    python3 -B plugins/sdlc/tests/run_evals.py --workspace /tmp/sdlc-ws
"""

import argparse
import fnmatch
import glob
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
CHANGES = os.path.join(HERE, "evals", "changes")
PLUGIN = "sdlc"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".DS_Store"}
ALLOWED = "Bash(python3:*),Bash(ls:*),Bash(mkdir:*),Bash(cat:*),Bash(git diff:*),Bash(git log:*),Bash(git status:*),Bash(uvx pytest:*)"


class UsageError(Exception):
    pass


# --- inputs -----------------------------------------------------------------

def load_evals(path, only):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    evals = data.get("evals") or []
    ids = [e.get("id") for e in evals]
    if not evals or None in ids or len(set(ids)) != len(ids):
        raise UsageError(f"{path}: needs a non-empty list of evals with unique ids")
    for e in evals:
        for key in ("prompt", "expected_output", "assertions"):
            if not e.get(key):
                raise UsageError(f"{path}: eval {e['id']} has no {key}")
        e["assertions"] = [{"text": a} if isinstance(a, str) else a
                           for a in e["assertions"]]
        for a in e["assertions"]:
            if not a.get("text") or a.get("kind", "substance") not in (
                    "format", "substance"):
                raise UsageError(f"{path}: eval {e['id']}: each assertion needs "
                                 "text, and kind format or substance")
    if only:
        missing = [i for i in only if i not in ids]
        if missing:
            raise UsageError(f"no such eval: {', '.join(missing)}")
        evals = [e for e in evals if e["id"] in only]
    return evals


def configs(args):
    out = [("with_skill", ["--plugin-dir", os.path.realpath(args.plugin_dir)])]
    if args.baseline:
        out.append(("old_skill", ["--plugin-dir", os.path.realpath(args.baseline)]))
    else:
        out.append(("without_skill", ["--disable-slash-commands"]))
    return out


def next_iteration(workspace):
    os.makedirs(workspace, exist_ok=True)
    nums = [int(d.split("-")[1]) for d in os.listdir(workspace)
            if d.startswith("iteration-") and d.split("-")[1].isdigit()]
    return os.path.join(workspace, f"iteration-{max(nums, default=0) + 1}")


# --- one run ----------------------------------------------------------------

def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def snapshot(root):
    out = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name not in SKIP_DIRS:
                full = os.path.join(base, name)
                out[os.path.relpath(full, root)] = digest(full)
    return out


def make_workdir(args, ev, work):
    shutil.copytree(args.repo, work, ignore=shutil.ignore_patterns(*SKIP_DIRS))
    for rel in ev.get("files") or []:
        src = os.path.join(args.files, rel)
        if not os.path.isfile(src):
            raise UsageError(f"eval {ev['id']}: input file {src} does not exist")
        os.makedirs(os.path.dirname(os.path.join(work, rel)), exist_ok=True)
        shutil.copy(src, os.path.join(work, rel))
    ident = ["-c", "user.name=run-evals", "-c", "user.email=run-evals@localhost"]
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                ["git", *ident, "commit", "-qm", "Fixture"]):
        subprocess.run(cmd, cwd=work, check=True, capture_output=True)
    # A review eval needs a diff, so its changes land after the commit.
    for rel in ev.get("changes") or []:
        src = os.path.join(CHANGES, rel)
        if not os.path.isfile(src):
            raise UsageError(f"eval {ev['id']}: change file {src} does not exist")
        os.makedirs(os.path.dirname(os.path.join(work, rel)), exist_ok=True)
        shutil.copy(src, os.path.join(work, rel))


def parse_stream(lines):
    run = {"init": False, "skills": [], "plugin_path": None, "loaded": [],
           "text": "", "result": None, "error": None, "usage": {},
           "duration_ms": 0, "cost_usd": 0.0, "turns_out": False}
    for raw in lines:
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            run["init"] = True
            run["skills"] = [s for s in ev.get("skills") or []
                             if s.startswith(PLUGIN + ":")]
            for p in ev.get("plugins") or []:
                if p.get("name") == PLUGIN:
                    run["plugin_path"] = p.get("path")
        elif kind == "assistant":
            for c in (ev.get("message") or {}).get("content") or []:
                if c.get("type") == "tool_use" and c.get("name") == "Skill":
                    run["loaded"].append((c.get("input") or {}).get("skill"))
        elif kind == "result":
            run["result"] = ev.get("result") or ""
            run["error"] = ev.get("result") if ev.get("is_error") else None
            run["turns_out"] = ev.get("subtype") == "error_max_turns"
            run["usage"] = ev.get("usage") or {}
            run["duration_ms"] = ev.get("duration_ms") or 0
            run["cost_usd"] = ev.get("total_cost_usd") or 0.0
    return run


def judge_session(run, config, args, skill):
    """None when the run is usable, else why it is not."""
    if not run["init"]:
        return "no session started"
    if run["error"] and not run["turns_out"]:
        return f"session ended with: {str(run['error'])[:100]}"
    if config == "without_skill" and run["skills"]:
        return f"skills were still available: {', '.join(run['skills'])}"
    if config != "without_skill":
        want = args.plugin_dir if config == "with_skill" else args.baseline
        got = run["plugin_path"]
        if not got or os.path.realpath(got) != os.path.realpath(want):
            return f"plugin loaded from {got}, not {want}"
        if not any(s == f"{PLUGIN}:{skill}" for s in run["loaded"]):
            return (f"{PLUGIN}:{skill} never loaded, so this run measured "
                    "no skill; loaded: " + (", ".join(
                        s for s in run["loaded"] if s) or "nothing"))
    return None


def collect_outputs(work, before, out_dir):
    """Copy every file the run created or changed into out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    changed = []
    for rel, h in snapshot(work).items():
        if before.get(rel) != h:
            dest = os.path.join(out_dir, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(os.path.join(work, rel), dest)
            changed.append(rel)
    return sorted(changed)


def execute(args, ev, config, flags, n, run_dir):
    base = tempfile.mkdtemp(prefix=f"eval-{ev['id']}-{config}-")
    work = os.path.join(base, "work")
    try:
        make_workdir(args, ev, work)
        before = snapshot(work)
        cmd = shlex.split(args.claude) + [
            "-p", ev["prompt"], "--output-format", "stream-json", "--verbose",
            "--max-turns", str(args.max_turns), "--permission-mode",
            "acceptEdits", "--allowedTools", ALLOWED] + flags + shlex.split(args.extra)
        with open(os.path.join(base, "stderr.txt"), "w+") as err:
            proc = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE,
                                    stderr=err, text=True)
            timer = threading.Timer(args.timeout, proc.kill)
            timer.start()
            os.makedirs(run_dir, exist_ok=True)
            with open(os.path.join(run_dir, "stream.jsonl"), "w") as transcript:
                def lines():
                    for line in proc.stdout:
                        transcript.write(line)
                        yield line
                try:
                    run = parse_stream(lines())
                finally:
                    timer.cancel()
                    proc.wait()
        out_dir = os.path.join(run_dir, "outputs")
        changed = collect_outputs(work, before, out_dir)
        with open(os.path.join(out_dir, "response.md"), "w", encoding="utf-8") as f:
            f.write(run["result"] or "")
        problem = judge_session(run, config, args, ev.get("skill"))
        u = run["usage"]
        timing = {
            "total_tokens": sum(u.get(k, 0) for k in (
                "input_tokens", "output_tokens", "cache_creation_input_tokens",
                "cache_read_input_tokens")),
            "output_tokens": u.get("output_tokens", 0),
            "duration_ms": run["duration_ms"], "cost_usd": run["cost_usd"]}
        with open(os.path.join(run_dir, "timing.json"), "w") as f:
            json.dump(timing, f, indent=2)
        results = [] if problem else grade(args, ev, work, before, changed, run)
        return {"eval": ev["id"], "config": config, "n": n, "dir": run_dir,
                "problem": problem, "timing": timing, "results": results,
                "loaded": [s for s in run["loaded"] if s],
                "ran_out_of_turns": run["turns_out"]}
    finally:
        shutil.rmtree(base, ignore_errors=True)


# --- grading ----------------------------------------------------------------

def change_dirs(work):
    return sorted(d for d in glob.glob(os.path.join(work, "intent", "*"))
                  if os.path.isdir(d) and any(
                      os.path.isfile(os.path.join(d, f))
                      for f in ("intent.md", "spec.md", "plan.md")))


def code_check(args, ev, spec, work):
    kind, _, arg = spec["check"].partition(":")
    if kind == "exists":
        hits = [os.path.relpath(p, work) for p in
                glob.glob(os.path.join(work, arg))]
        return bool(hits), (f"found {', '.join(hits)}" if hits
                            else f"nothing matches {arg}")
    if kind == "unchanged":
        src = os.path.join(args.files, arg)
        dst = os.path.join(work, arg)
        if not os.path.isfile(dst):
            return False, f"{arg} is gone"
        same = digest(src) == digest(dst)
        return same, f"{arg} " + ("is as given" if same else "was edited")
    if kind == "chain":
        script = os.path.join(args.plugin_dir, "skills", "write-plan",
                              "scripts", "check_chain.py")
        dirs = change_dirs(work)
        if not dirs:
            return False, "no intent/<change>/ folder with an intent, spec or plan"
        notes, ok = [], True
        for d in dirs:
            p = subprocess.run([sys.executable, "-B", script, d, "--root", work],
                               capture_output=True, text=True)
            ok = ok and p.returncode == 0
            notes.append(f"{os.path.relpath(d, work)}: " +
                         " ".join((p.stdout + p.stderr).split())[:300])
        return ok, "; ".join(notes)
    raise UsageError(f"unknown check {spec['check']!r}")


def ask_grader(args, ev, response, files, texts):
    listing = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts))
    docs = "\n\n".join(f"--- {rel} ---\n{body}" for rel, body in files)
    prompt = (
        "You are grading the output of an AI coding agent against assertions. "
        "Judge only from what is below. Quote or point to the output as "
        "evidence. Be strict: pass an assertion only when the output plainly "
        "satisfies it.\n\n"
        f"The agent was asked:\n{ev['prompt']}\n\n"
        f"What success looks like:\n{ev['expected_output']}\n\n"
        f"The agent's final message:\n{response or '(empty)'}\n\n"
        f"Files the agent created or changed:\n{docs or '(none)'}\n\n"
        f"Assertions:\n{listing}\n\n"
        'Reply with only a JSON array, one object per assertion in order: '
        '[{"passed": true, "evidence": "..."}, ...]')
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run(
            shlex.split(args.claude) + ["-p", prompt, "--output-format", "json",
                                        "--max-turns", "2", "--tools", "",
                                        "--disable-slash-commands"],
            cwd=tmp, capture_output=True, text=True, timeout=args.timeout)
    try:
        text = json.loads(p.stdout).get("result") or ""
        out = json.loads(text[text.index("["): text.rindex("]") + 1])
        if len(out) != len(texts):
            raise ValueError("wrong count")
        return [(bool(o["passed"]), str(o.get("evidence", ""))) for o in out]
    except (ValueError, KeyError, TypeError):
        return None


def grade(args, ev, work, before, changed, run):
    results = [None] * len(ev["assertions"])
    model = []
    for i, a in enumerate(ev["assertions"]):
        if a.get("check"):
            ok, why = code_check(args, ev, a, work)
            results[i] = {"text": a["text"], "kind": a.get("kind", "substance"),
                          "passed": ok, "evidence": why, "graded_by": "code"}
        else:
            model.append(i)
    if model:
        files, total = [], 0
        for rel in changed:
            if not rel.endswith((".md", ".py", ".txt", ".json")):
                continue
            with open(os.path.join(work, rel), encoding="utf-8",
                      errors="replace") as f:
                body = f.read()[:12000]
            total += len(body)
            if total > 40000:
                break
            files.append((rel, body))
        texts = [ev["assertions"][i]["text"] for i in model]
        graded = ask_grader(args, ev, run["result"], files, texts)
        for k, i in enumerate(model):
            ok, why = graded[k] if graded else (False, "grader reply unreadable")
            results[i] = {"text": ev["assertions"][i]["text"],
                          "kind": ev["assertions"][i].get("kind", "substance"),
                          "passed": ok and bool(graded),
                          "evidence": why, "graded_by": "model" if graded else "failed"}
    return results


# --- report -----------------------------------------------------------------

def summarise(runs, cfg_names):
    bench = {"configs": {}}
    for cfg in cfg_names:
        mine = [r for r in runs if r["config"] == cfg and not r["problem"]]
        rates = [mean(x["passed"] for x in r["results"]) for r in mine]

        def by_kind(kind):
            xs = [mean(x["passed"] for x in r["results"] if x["kind"] == kind)
                  for r in mine if any(x["kind"] == kind for x in r["results"])]
            return round(mean(xs), 3) if xs else None
        bench["configs"][cfg] = {
            "runs": len(mine),
            "pass_rate": round(mean(rates), 3) if rates else None,
            "format_pass_rate": by_kind("format"),
            "substance_pass_rate": by_kind("substance"),
            "mean_total_tokens": round(mean(r["timing"]["total_tokens"] for r in mine)) if mine else None,
            "mean_duration_s": round(mean(r["timing"]["duration_ms"] for r in mine) / 1000, 1) if mine else None,
            "mean_cost_usd": round(mean(r["timing"]["cost_usd"] for r in mine), 3) if mine else None}
    return bench


def print_report(runs, evals, cfg_names, bench):
    print(f"\n{'eval':24} " + "  ".join(f"{c:>14}" for c in cfg_names))
    for ev in evals:
        cells = []
        for cfg in cfg_names:
            rs = [r for r in runs if r["eval"] == ev["id"] and r["config"] == cfg]
            good = [mean(x["passed"] for x in r["results"]) for r in rs if not r["problem"]]
            cells.append(f"{mean(good):>13.0%} " if good else f"{'ERROR':>14}")
        print(f"{ev['id']:24} " + "  ".join(cells))
    print()
    for cfg in cfg_names:
        b = bench["configs"][cfg]
        print(f"{cfg:14} pass {b['pass_rate']} (format {b['format_pass_rate']}, "
              f"substance {b['substance_pass_rate']})  tokens {b['mean_total_tokens']}  "
              f"{b['mean_duration_s']}s  ${b['mean_cost_usd']}")
    for r in runs:
        if r["problem"]:
            print(f"ERROR {r['eval']}/{r['config']}: {r['problem']}")
        elif r["ran_out_of_turns"]:
            print(f"NOTE  {r['eval']}/{r['config']}: ran out of turns; raise --max-turns")
    print("\nFailed assertions:")
    shown = 0
    for r in runs:
        for x in r["results"]:
            if not x["passed"]:
                shown += 1
                print(f"  {r['eval']}/{r['config']}: {x['text']}\n      {x['evidence'][:200]}")
    if not shown:
        print("  none")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--evals", default=os.path.join(HERE, "evals", "evals.json"))
    ap.add_argument("--files", default=os.path.join(HERE, "evals", "files"),
                    help="where each eval's input files live")
    ap.add_argument("--plugin-dir", default=os.path.dirname(HERE),
                    help="the plugin under test (this checkout's sdlc)")
    ap.add_argument("--baseline", metavar="DIR",
                    help="an earlier copy of the plugin to compare against "
                         "instead of running with no skills")
    ap.add_argument("--repo", default=os.path.join(HERE, "fixture"),
                    help="fixture app each run starts from")
    ap.add_argument("--workspace", default="sdlc-workspace",
                    help="where iteration-N/ folders go (sdlc-workspace)")
    ap.add_argument("--only", action="append", default=[], metavar="ID",
                    help="run just this eval; repeatable")
    ap.add_argument("--runs", type=int, default=1, help="runs per eval and config (1)")
    ap.add_argument("--jobs", type=int, default=4, help="sessions at once (4)")
    ap.add_argument("--max-turns", type=int, default=30, help="turns per session (30)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per session (600)")
    ap.add_argument("--claude", default="claude")
    ap.add_argument("--extra", default="", help="more claude flags")
    ap.add_argument("--dry-run", action="store_true", help="check inputs only")
    args = ap.parse_args(argv)

    try:
        for label, path in (("--plugin-dir", args.plugin_dir), ("--repo", args.repo),
                            ("--files", args.files)) + (
                (("--baseline", args.baseline),) if args.baseline else ()):
            if not os.path.isdir(path):
                raise UsageError(f"{label} {path} is not a directory")
        evals = load_evals(args.evals, args.only)
        for ev in evals:
            for rel in ev.get("files") or []:
                if not os.path.isfile(os.path.join(args.files, rel)):
                    raise UsageError(f"eval {ev['id']}: missing input file {rel}")
        cfgs = configs(args)
    except (UsageError, OSError, ValueError) as e:
        print(f"usage error: {e}", file=sys.stderr)
        return 2

    jobs = [(ev, cfg, flags, n) for ev in evals for cfg, flags in cfgs
            for n in range(1, args.runs + 1)]
    print(f"{len(evals)} evals x {len(cfgs)} configs x {args.runs} runs = "
          f"{len(jobs)} sessions, plus grading")
    if args.dry_run:
        return 0

    it = next_iteration(args.workspace)
    print(f"results: {it}")

    def go(job):
        ev, cfg, flags, n = job
        d = os.path.join(it, ev["id"], cfg, f"run-{n}")
        try:
            r = execute(args, ev, cfg, flags, n, d)
        except subprocess.TimeoutExpired:
            r = {"eval": ev["id"], "config": cfg, "n": n, "dir": d,
                 "problem": "grader timed out", "timing": {}, "results": [],
                 "loaded": [], "ran_out_of_turns": False}
        if r["timing"]:
            with open(os.path.join(d, "grading.json"), "w") as f:
                json.dump({"skills_loaded": r["loaded"], "problem": r["problem"],
                           "assertion_results": r["results"]}, f, indent=2)
        print(f"  done {ev['id']}/{cfg}/run-{n}", flush=True)
        return r

    try:
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            runs = list(pool.map(go, jobs))
    except UsageError as e:
        print(f"usage error: {e}", file=sys.stderr)
        return 2

    names = [c for c, _ in cfgs]
    bench = summarise(runs, names)
    for key in ("pass_rate", "format_pass_rate", "substance_pass_rate"):
        a, b = (bench["configs"][c][key] for c in names)
        bench["delta_" + key] = round(a - b, 3) if None not in (a, b) else None
    with open(os.path.join(it, "benchmark.json"), "w") as f:
        json.dump(bench, f, indent=2)
    print_report(runs, evals, names, bench)
    unjudged = any(r["problem"] or any(x["graded_by"] == "failed" for x in r["results"])
                   for r in runs)
    return 3 if unjudged else 0


if __name__ == "__main__":
    sys.exit(main())
