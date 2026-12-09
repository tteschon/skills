#!/usr/bin/env python3
"""Measure whether a plugin's skills load on the prompts they should.

Runs each prompt in a prompts file in fresh headless Claude Code sessions
(`claude -p`), each inside its own copy of a fixture app, with the
plugin loaded from its working-tree directory via `--plugin-dir`. A run
counts as a load when the session calls the Skill tool with the skill's
`<plugin>:<skill>` name.

Prompts file: one prompt per line, tab-separated, `#` starts a comment.

    write-intent<TAB>Turn this Jira ticket into an intent.md<TAB>optional note
    -<TAB>Write a PRD for SSO support<TAB>product-management owns PRDs

The first column is the skill that should load (with or without the
`<plugin>:` prefix), or `-` when no skill of this plugin should load.

A should-load prompt passes when more than half its runs load that skill;
a `-` prompt passes when no more than half its runs load any of the
plugin's skills. Runs that error are left out of the count and reported.

Exit codes:
    0  every prompt passed
    1  at least one prompt failed
    2  usage error (bad flags, prompts file, plugin directory or repo)
    3  a run could not be judged - claude failed to start or sign in, timed
       out before its first event, or did not load the plugin from
       --plugin-dir; the pass/fail counts cannot be trusted

Example:
    python3 -B trigger_test.py plugins/sdlc/tests/triggers.tsv \\
        --plugin-dir plugins/sdlc --repo ../fixture-app --ref 6ddd549
"""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional

READ_ONLY_TOOLS = {
    "Read", "Glob", "Grep", "LS", "Skill", "ToolSearch", "TodoWrite",
    "NotebookRead", "WebSearch", "WebFetch",
}


class UsageError(Exception):
    pass


# --- inputs -----------------------------------------------------------------

def plugin_name(plugin_dir: str) -> str:
    for rel in ("plugin.json", ".claude-plugin/plugin.json"):
        path = os.path.join(plugin_dir, rel)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                name = json.load(f).get("name")
            if name:
                return name
    raise UsageError(
        f"no plugin.json with a name in {plugin_dir} - pass the plugin's "
        "root, e.g. --plugin-dir plugins/sdlc")


def plugin_skills(plugin_dir: str) -> List[str]:
    root = os.path.join(plugin_dir, "skills")
    if not os.path.isdir(root):
        return []
    return sorted(d for d in os.listdir(root)
                  if os.path.isfile(os.path.join(root, d, "SKILL.md")))


def read_prompts(path: str, plugin: str, skills: List[str]) -> List[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 2 or not parts[1].strip():
                raise UsageError(
                    f"{path}:{lineno}: expected `skill<TAB>prompt`, got "
                    f"{line[:60]!r} - separate the columns with a tab")
            expect = parts[0].strip()
            if expect != "-":
                short = expect.split(":", 1)[1] if ":" in expect else expect
                if ":" in expect and expect.split(":", 1)[0] != plugin:
                    raise UsageError(
                        f"{path}:{lineno}: {expect} is not in plugin {plugin}")
                if short not in skills:
                    raise UsageError(
                        f"{path}:{lineno}: no skill {short!r} in the plugin - "
                        f"have {', '.join(skills) or 'none'}")
                expect = f"{plugin}:{short}"
            rows.append({
                "id": f"L{lineno}", "expect": expect, "prompt": parts[1].strip(),
                "note": parts[2].strip() if len(parts) > 2 else "",
            })
    if not rows:
        raise UsageError(f"{path}: no prompts found")
    return rows


# --- one run ----------------------------------------------------------------

def parse_stream(lines, plugin: str, plugin_dir: str, expect: str,
                 stop=None) -> dict:
    """Read stream-json lines and summarise one session.

    `stop` is called once the expected skill loads, so the caller can end
    the session early.
    """
    run = {"init": False, "loaded": [], "plugin_path": None,
           "plugin_skills": [], "calls": {}, "changes": [], "result": None,
           "max_turns": False}
    for raw in lines:
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            run["init"] = True
            run["plugin_skills"] = [s for s in ev.get("skills") or []
                                    if s.startswith(plugin + ":")]
            for p in ev.get("plugins") or []:
                if p.get("name") == plugin:
                    run["plugin_path"] = p.get("path")
        elif kind == "assistant":
            for c in (ev.get("message") or {}).get("content") or []:
                if c.get("type") != "tool_use":
                    continue
                name, args = c.get("name"), c.get("input") or {}
                run["calls"][c.get("id")] = (name, args)
                if name == "Skill" and args.get("skill"):
                    run["loaded"].append(args["skill"])
                    if args["skill"] == expect and stop:
                        stop()
        elif kind == "user":
            content = (ev.get("message") or {}).get("content")
            for c in content if isinstance(content, list) else []:
                if c.get("type") != "tool_result":
                    continue
                name, args = run["calls"].get(c.get("tool_use_id"), (None, {}))
                if name and name not in READ_ONLY_TOOLS and not c.get("is_error"):
                    run["changes"].append(
                        f"{name} {json.dumps(args, ensure_ascii=False)[:100]}")
        elif kind == "result":
            run["result"] = ev.get("result") if ev.get("is_error") else None
            run["max_turns"] = ev.get("subtype") == "error_max_turns"
    del run["calls"]
    return run


def judge(run: dict, plugin: str, plugin_dir: str, expect: str) -> str:
    """LOADED, NOT-LOADED, or ERROR: <why>."""
    if not run["init"]:
        return "ERROR: no session started" + (
            f" - {run['stderr']}" if run.get("stderr") else "")
    want = os.path.realpath(plugin_dir)
    got = run["plugin_path"] and os.path.realpath(run["plugin_path"])
    if got != want:
        return (f"ERROR: session loaded {plugin} from {run['plugin_path']}, "
                f"not {plugin_dir}")
    if expect != "-" and expect not in run["plugin_skills"]:
        return (f"ERROR: {expect} not among the session's skills "
                f"({', '.join(run['plugin_skills']) or 'none from ' + plugin})")
    mine = [s for s in run["loaded"] if s.startswith(plugin + ":")]
    hit = expect in mine if expect != "-" else bool(mine)
    if not hit and run["result"] and not run["max_turns"]:
        # The session ended on an error (usage limit, API failure) before it
        # could load anything - that is no evidence about the description.
        return f"ERROR: session ended with: {run['result'][:100]}"
    return "LOADED" if hit else "NOT-LOADED"


def run_once(args, row: dict, n: int, plugin: str) -> dict:
    base = tempfile.mkdtemp(prefix=f"trig-{row['id']}-{n}-", dir=args.keep)
    work = os.path.join(base, "work")
    if args.repo and args.commit:
        # Fetch only the history up to --ref: a plain clone carries every
        # branch and later commit, and an agent running `git log --all`
        # finds the answer the prompt asks for.
        for cmd in (["git", "init", "-q", work],
                    ["git", "-C", work, "fetch", "-q", "--no-tags",
                     os.path.realpath(args.repo), args.commit],
                    ["git", "-C", work, "checkout", "-q", "-b", "main",
                     "FETCH_HEAD"]):
            subprocess.run(cmd, check=True, capture_output=True)
    elif args.repo:
        # A plain folder becomes a one-commit repository.
        shutil.copytree(args.repo, work, ignore=shutil.ignore_patterns(
            "__pycache__", ".DS_Store"))
        ident = ["-c", "user.name=trigger-test", "-c",
                 "user.email=trigger-test@localhost"]
        for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                    ["git", *ident, "commit", "-qm", "Fixture"]):
            subprocess.run(cmd, cwd=work, check=True, capture_output=True)
    else:
        os.makedirs(work)
    cmd = shlex.split(args.claude) + [
        "-p", row["prompt"], "--output-format", "stream-json", "--verbose",
        "--max-turns", str(args.max_turns), "--plugin-dir",
        os.path.realpath(args.plugin_dir)] + shlex.split(args.extra)
    with open(os.path.join(base, "stderr.txt"), "w+") as err:
        proc = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE,
                                stderr=err, text=True)
        timer = threading.Timer(args.timeout, proc.kill)
        timer.start()
        transcript = open(os.path.join(base, "stream.jsonl"), "w")

        def lines():
            for line in proc.stdout:
                transcript.write(line)
                yield line

        try:
            run = parse_stream(lines(), plugin, args.plugin_dir, row["expect"],
                               stop=proc.terminate)
        finally:
            timer.cancel()
            proc.wait()
            transcript.close()
        err.seek(0)
        first = next((l.strip() for l in err if l.strip()
                      and not l.startswith("[mcp-sdk]")), "")
    run["stderr"] = first[:200]
    run["verdict"] = judge(run, plugin, args.plugin_dir, row["expect"])
    run["row"], run["n"], run["dir"] = row["id"], n, base
    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    return run


# --- report -----------------------------------------------------------------

def summarise(rows, runs_by_row, plugin):
    lines, failed, errored = [], 0, 0
    for row in rows:
        runs = runs_by_row[row["id"]]
        ok = [r for r in runs if not r["verdict"].startswith("ERROR")]
        hits = sum(r["verdict"] == "LOADED" for r in ok)
        errs = len(runs) - len(ok)
        if not ok:
            status = "ERROR"
            errored += 1
        elif row["expect"] == "-":
            status = "PASS" if hits <= len(ok) / 2 else "FAIL"
        else:
            status = "PASS" if hits > len(ok) / 2 else "FAIL"
        if status == "FAIL":
            failed += 1
        if errs and status != "ERROR":
            errored += 1
        others: Dict[str, int] = {}
        for r in ok:
            for s in set(r["loaded"]):
                if s != row["expect"]:
                    others[s] = others.get(s, 0) + 1
        target = row["expect"] if row["expect"] != "-" else f"none of {plugin}"
        line = f"{status:5} {hits}/{len(ok)}  {target:28} {row['prompt'][:70]}"
        if errs:
            line += f"  [{errs} run(s) errored]"
        maxed = sum(r["verdict"] == "NOT-LOADED" and r["max_turns"] for r in ok)
        if row["expect"] != "-" and maxed:
            line += f"  [{maxed} miss(es) ran out of turns - retry with more]"
        if others:
            line += "  also: " + ", ".join(f"{k} x{v}" for k, v in
                                          sorted(others.items()))
        lines.append(line)
    return lines, failed, errored


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Run a plugin's trigger prompts in headless Claude Code "
                    "sessions and report how often each skill loads.",
        epilog="Example: python3 -B trigger_test.py plugins/sdlc/tests/"
               "triggers.tsv --plugin-dir plugins/sdlc --repo ../fixture-app",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", help="tab-separated prompts file")
    ap.add_argument("--plugin-dir", required=True,
                    help="the plugin's root directory; this copy is tested, "
                         "not the installed one")
    ap.add_argument("--repo", help="fixture each run works in: a git repository "
                                   "(cloned up to --ref) or a plain folder "
                                   "(copied and committed once)")
    ap.add_argument("--ref", help="commit or branch of --repo to start from; "
                                  "runs see no history after it")
    ap.add_argument("--no-repo", action="store_true",
                    help="run in an empty folder instead (prompts about code "
                         "will miss for want of it)")
    ap.add_argument("--runs", type=int, default=3, help="runs per prompt (3)")
    ap.add_argument("--jobs", type=int, default=4, help="sessions at once (4)")
    ap.add_argument("--max-turns", type=int, default=6,
                    help="turns per session (6); the session acts until then. "
                         "A run stops early once the expected skill loads; "
                         "raise this when misses ran out of turns")
    ap.add_argument("--timeout", type=int, default=300,
                    help="seconds before a session is killed (300)")
    ap.add_argument("--keep", metavar="DIR",
                    help="keep each run's clone and stream.jsonl under DIR")
    ap.add_argument("--json", metavar="FILE", help="write every run to FILE")
    ap.add_argument("--claude", default="claude", help="claude command (claude)")
    ap.add_argument("--extra", default="",
                    help='more claude flags, e.g. "--disallowedTools Artifact"')
    ap.add_argument("--dry-run", action="store_true",
                    help="check the inputs and print the session count only")
    args = ap.parse_args(argv)

    try:
        if not os.path.isdir(args.plugin_dir):
            raise UsageError(f"--plugin-dir {args.plugin_dir} is not a directory")
        if not args.repo and not args.no_repo:
            raise UsageError(
                "pass --repo PATH (a small app with a CLAUDE.md) or --no-repo; "
                "in an empty folder prompts about code miss for want of it")
        args.commit = None
        if args.repo and not os.path.isdir(args.repo):
            raise UsageError(f"--repo {args.repo} is not a directory")
        is_git = args.repo and os.path.exists(os.path.join(args.repo, ".git"))
        if args.ref and not is_git:
            raise UsageError("--ref needs --repo to be a git repository")
        if is_git:
            # Resolve once: fetch needs a full hash or a ref name.
            found = subprocess.run(
                ["git", "-C", args.repo, "rev-parse", "--verify", "--quiet",
                 (args.ref or "HEAD") + "^{commit}"],
                capture_output=True, text=True)
            if found.returncode:
                raise UsageError(f"--ref {args.ref} is not a commit in {args.repo}")
            args.commit = found.stdout.strip()
        if args.runs < 1 or args.jobs < 1 or args.max_turns < 1:
            raise UsageError("--runs, --jobs and --max-turns must be at least 1")
        if args.keep:
            os.makedirs(args.keep, exist_ok=True)
        plugin = plugin_name(args.plugin_dir)
        rows = read_prompts(args.prompts, plugin,
                            plugin_skills(args.plugin_dir))
    except (UsageError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    total = len(rows) * args.runs
    should = sum(r["expect"] != "-" for r in rows)
    print(f"plugin {plugin} from {os.path.realpath(args.plugin_dir)}")
    print(f"repo   {args.repo + (' @ ' + args.ref if args.ref else '') if args.repo else '(empty folder)'}")
    print(f"{len(rows)} prompts ({should} should load, {len(rows) - should} "
          f"should not) x {args.runs} runs = {total} sessions, "
          f"up to {args.max_turns} turns each")
    if args.dry_run:
        return 0
    if shutil.which(shlex.split(args.claude)[0]) is None:
        print(f"error: {args.claude!r} not found on PATH", file=sys.stderr)
        return 3

    runs_by_row: Dict[str, List[dict]] = {r["id"]: [] for r in rows}
    done = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run_once, args, row, n, plugin)
                   for row in rows for n in range(1, args.runs + 1)]
        for fut in as_completed(futures):
            try:
                run = fut.result()
            except subprocess.CalledProcessError as e:
                detail = (e.stderr or b"").decode(errors="replace").strip()
                print(f"error: could not prepare a run: {' '.join(e.cmd)}: "
                      f"{detail or e}", file=sys.stderr)
                return 2
            runs_by_row[run["row"]].append(run)
            done += 1
            print(f"  {done}/{total} {run['row']}#{run['n']} {run['verdict']}",
                  file=sys.stderr)

    lines, failed, errored = summarise(rows, runs_by_row, plugin)
    print()
    print("\n".join(lines))

    changes = [(r["row"], r["n"], c) for rs in runs_by_row.values()
               for r in rs for c in r["changes"]]
    if changes:
        print(f"\nReview - {len(changes)} tool call(s) succeeded that may "
              "change something (inside a run's clone is harmless):")
        for row_id, n, c in changes[:20]:
            print(f"  {row_id}#{n} {c}")
        if len(changes) > 20:
            print(f"  ... {len(changes) - 20} more; see --json")
    errors = sorted({r["verdict"] for rs in runs_by_row.values() for r in rs
                     if r["verdict"].startswith("ERROR")})
    for e in errors[:5]:
        print(e, file=sys.stderr)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"plugin": plugin, "rows": rows, "runs": runs_by_row},
                      f, indent=1)
    passed = len(rows) - failed - sum(1 for l in lines if l.startswith("ERROR"))
    print(f"\n{passed}/{len(rows)} prompts passed, {failed} failed"
          + (f", {errored} with errors" if errored else ""))
    if errored:
        return 3
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
