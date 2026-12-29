#!/usr/bin/env python3
"""Compare the files a change touched with the ones its plan.md lists.

Usage: check_diff.py <change-dir> --base <ref> [--head <ref>]

Diffs from the merge base of <ref> and HEAD to the working tree, untracked
files included, or to --head when given. plan.md is read from <change-dir>
as it is on disk, so check out the change first. Prints one summary line,
then one line per difference:

    UNPLANNED  changed, but not under "Files that change"
    UNTOUCHED  listed in the plan, but not changed
    UPSTREAM   intent.md or spec.md was edited, not added, by this change

or PASS when there are none. Exits 1 on any difference, 2 on a usage error.

Example: check_diff.py intent/holds-queue-position --base origin/main
Stdlib only; runs on Python 3.9 and later.
"""

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import check_chain  # noqa: E402  (the copy beside this file)


class UsageError(Exception):
    pass


def git(cwd, *args):
    run = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True)
    if run.returncode:
        raise UsageError(run.stderr.decode("utf-8", "replace").strip()
                         or f"git {args[0]} failed")
    return run.stdout.decode("utf-8", "surrogateescape")


def changed_files(top, base, head):
    """{path: status letter} between the merge base and head or the working tree."""
    start = git(top, "merge-base", "--end-of-options", base, head or "HEAD").strip()
    args = ["diff", "--name-status", "--no-renames", "-z", start] + ([head] if head else [])
    fields = git(top, *args, "--").split("\0")
    changed = dict(zip(fields[1::2], fields[0::2]))
    if not head:
        for path in git(top, "ls-files", "-o", "--exclude-standard", "-z").split("\0"):
            if path:
                changed[path] = "A"
    return start, changed


def covers(planned, path):
    planned = planned[2:] if planned.startswith("./") else planned
    return (path == planned or path.startswith(planned.rstrip("/") + "/")
            or fnmatch.fnmatchcase(path, planned))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 epilog="Example: check_diff.py intent/holds-queue-position --base origin/main")
    ap.add_argument("change_dir", type=Path)
    ap.add_argument("--base", required=True, help="branch or commit the change will merge into")
    ap.add_argument("--head", help="commit to compare instead of the working tree")
    args = ap.parse_args(argv)

    plan = args.change_dir / "plan.md"
    if not plan.is_file():
        print(f"no plan.md in {args.change_dir}", file=sys.stderr)
        return 2
    try:
        top = Path(git(args.change_dir, "rev-parse", "--show-toplevel").strip())
        start, changed = changed_files(top, args.base, args.head)
    except UsageError as e:
        print(e, file=sys.stderr)
        return 2

    folder = args.change_dir.resolve().relative_to(top.resolve()).as_posix()
    docs = {f"{folder}/{name}": name for name in check_chain.SECTIONS}
    _, _, sections = check_chain.parse(plan.read_text(encoding="utf-8"))
    body = sections.get("files that change", "")
    planned = [path for path, _ in check_chain.planned_files(body)]
    # Files with no extension, such as Makefile, are not recognised as paths.
    words = set(re.split(r"[\s,`]+", body))

    code = {p: s for p, s in changed.items() if p not in docs}
    lines = [f"UNPLANNED {p}" for p in sorted(code)
             if p not in words and not any(covers(q, p) for q in planned)]
    lines += [f"UNTOUCHED {q}" for q in planned if not any(covers(q, p) for p in code)]
    lines += [f"UPSTREAM  {docs[p]} was edited by this change"
              for p in sorted(changed) if p in docs and docs[p] != "plan.md" and changed[p] != "A"]

    print(f"{len(code)} files changed since {start[:7]}, {len(planned)} planned")
    print("\n".join(lines) if lines else "PASS")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
