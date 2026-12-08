#!/usr/bin/env python3
"""Check the intent.md -> spec.md -> plan.md chain for one change.

Usage: check_chain.py <change-dir> [--root <repo-root>]

Reads whichever of intent.md, spec.md and plan.md exist in <change-dir> and
checks each one's sections and its links to the file above it: every
requirement the plan should cite, every concern a citation points at, every
intent constraint and open question the spec should carry. Prints one
summary line, then PASS or one WARN/FAIL line per problem. Exits 1 on any
FAIL, 2 on a usage error. With --root, paths under "Files that change" in
plan.md must exist there unless marked (new).

This file is copied byte-for-byte into each sdlc skill so that every skill
works when installed alone. Edit all three copies together.
Stdlib only; runs on Python 3.9 and later.
"""

import argparse
import re
import sys
from pathlib import Path

SECTIONS = {
    "intent.md": [
        "Problem",
        "Proposed outcome",
        "Affected users and systems",
        "Constraints",
        "Open questions",
    ],
    "spec.md": [
        "Requirements",
        "Design",
        "How each constraint in the intent is met",
        "Open questions from the intent",
        "Areas of concern",
    ],
    "plan.md": ["Files that change", "Order of work", "Risks", "Proof"],
}
TITLES = {"intent.md": "Intent", "spec.md": "Spec", "plan.md": "Plan"}

REQ_DEF = re.compile(r"^\s*(?:[-*]\s+)?R(\d+)\.\s*(.*)$")
REQ_REF = re.compile(r"\bR(\d+)\b")
CONCERN_REF = re.compile(r"\bconcerns?\s+(\d+(?:\s*(?:,|and|&)\s*\d+)*)", re.I)
ITEM_START = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
QUESTION_ID = re.compile(r"^Q(\d+)\.\s*")
NONE_TEXT = {"none", "none.", "n/a", "-"}


class Report:
    def __init__(self):
        self.lines = []
        self.failed = False

    def fail(self, msg):
        self.lines.append("FAIL " + msg)
        self.failed = True

    def warn(self, msg):
        self.lines.append("WARN " + msg)


def parse(text):
    """Return (title, header lines, {section name lowercased: body})."""
    title, header, sections, current = "", [], {}, None
    for line in text.splitlines():
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        elif line.startswith("## "):
            current = line[3:].strip().lower()
            sections[current] = []
        elif current is None:
            if line.strip():
                header.append(line.strip())
        else:
            sections[current].append(line)
    return title, header, {k: "\n".join(v).strip() for k, v in sections.items()}


def items(body):
    """Split a section into items - list entries if it has any, else sentences."""
    lines = [ln for ln in body.splitlines() if ln.strip()]
    if any(ITEM_START.match(ln) for ln in lines):
        out = []
        for ln in lines:
            if ITEM_START.match(ln):
                out.append(ITEM_START.sub("", ln, count=1).strip())
            elif out:
                out[-1] += " " + ln.strip()
        return [i for i in out if norm(i) not in NONE_TEXT]
    text = " ".join(ln.strip() for ln in lines)
    found = [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]
    return [s for s in found if norm(s) not in NONE_TEXT]


def norm(text):
    text = re.sub(r"[`*_|]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip().rstrip(".?!:;, ")


def numbered(body):
    """Numbered entries (1. ...) with their continuation lines."""
    out, current = {}, None
    for ln in body.splitlines():
        m = re.match(r"^\s*(\d+)\.\s+(.*)$", ln)
        if m:
            current = int(m.group(1))
            out[current] = m.group(2)
        elif current is not None and ln.strip():
            out[current] += " " + ln.strip()
    return out


def concern_refs(text):
    refs = set()
    for m in CONCERN_REF.finditer(text):
        refs.update(int(n) for n in re.findall(r"\d+", m.group(1)))
    return refs


def check_shape(name, text, rep):
    title, header, sections = parse(text)
    want = TITLES[name]
    if not title.lower().startswith(want.lower() + ":"):
        rep.warn(f"{name}: title should read '# {want}: <change>' (found {title!r})")
    for section in SECTIONS[name]:
        body = sections.get(section.lower())
        if body is None:
            rep.fail(f"{name}: no '## {section}' section")
        elif not body:
            rep.fail(f"{name}: '## {section}' is empty - write 'None.' if so")
    return header, sections


def check_intent(text, rep):
    header, sections = check_shape("intent.md", text, rep)
    joined = " ".join(header)
    if "Author:" not in joined or "Status:" not in joined:
        rep.warn("intent.md: no 'Author: ... Status: ...' line under the title")
    return {
        "constraints": items(sections.get("constraints", "")),
        "questions": items(sections.get("open questions", "")),
    }


def check_spec(text, intent, rep):
    header, sections = check_shape("spec.md", text, rep)
    if "Skills applied:" not in " ".join(header):
        rep.warn("spec.md: no 'Skills applied:' line - write 'none' if none")

    reqs, removed = {}, set()
    for ln in sections.get("requirements", "").splitlines():
        m = REQ_DEF.match(ln)
        if not m:
            continue
        n = int(m.group(1))
        if n in reqs:
            rep.fail(f"spec.md: R{n} is defined twice")
        reqs[n] = m.group(2)
        if "(removed)" in m.group(2).lower():
            removed.add(n)
    if not reqs:
        rep.fail("spec.md: no numbered requirements (- R1. ...)")
    elif sorted(reqs) != list(range(1, max(reqs) + 1)):
        rep.warn("spec.md: requirement numbers have gaps - keep removed ones "
                 "as 'R3. (removed)' so citations stay stable")

    concerns = numbered(sections.get("areas of concern", ""))
    for n, body in sorted(concerns.items()):
        if "owner:" not in body.lower():
            rep.warn(f"spec.md: concern {n} names no 'Owner:'")
    for n in sorted(concern_refs(text) - set(concerns)):
        rep.fail(f"spec.md: cites concern {n}, which 'Areas of concern' does not define")

    if intent is not None:
        table = norm(sections.get("how each constraint in the intent is met", ""))
        for c in intent["constraints"]:
            if norm(c) not in table:
                rep.warn(f"spec.md: intent constraint not in the constraint table: {c!r}")
        carried = sections.get("open questions from the intent", "")
        for q in intent["questions"]:
            qid = QUESTION_ID.match(q)
            if qid:
                found = re.search(rf"\bQ{qid.group(1)}\b", carried)
            else:
                found = norm(q) in norm(carried)
            if not found:
                rep.warn(f"spec.md: intent open question not carried: {q!r}")
    return {"reqs": reqs, "removed": removed, "concerns": set(concerns)}


def check_plan(text, spec, root, rep):
    _, sections = check_shape("plan.md", text, rep)
    cited = {int(n) for n in REQ_REF.findall(text)}
    if spec is not None:
        for n in sorted(cited - set(spec["reqs"])):
            rep.fail(f"plan.md: cites R{n}, which spec.md does not define")
        for n in sorted(set(spec["reqs"]) - spec["removed"] - cited):
            rep.fail(f"plan.md: R{n} is never cited - no step or proof covers it")
        for n in sorted(concern_refs(text) - spec["concerns"]):
            rep.fail(f"plan.md: cites concern {n}, which spec.md does not define")
    if root is not None:
        body = sections.get("files that change", "")
        for entry in re.split(r",|\n", body):
            entry = ITEM_START.sub("", entry).strip().strip("`")
            if not entry:
                continue
            path = entry.split()[0].strip("`")
            if "/" not in path and not re.search(r"\.\w+$", path):
                continue
            if "(new)" not in entry and not (root / path).exists():
                rep.fail(f"plan.md: {path} does not exist under {root} - mark it (new) if it is")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("change_dir", type=Path)
    ap.add_argument("--root", type=Path, help="repo root, to check plan.md paths exist")
    args = ap.parse_args(argv)

    present = [n for n in SECTIONS if (args.change_dir / n).is_file()]
    if not present:
        print(f"no intent.md, spec.md or plan.md in {args.change_dir}", file=sys.stderr)
        return 2

    rep, intent, spec = Report(), None, None
    read = lambda n: (args.change_dir / n).read_text(encoding="utf-8")
    if "intent.md" in present:
        intent = check_intent(read("intent.md"), rep)
    if "spec.md" in present:
        spec = check_spec(read("spec.md"), intent, rep)
    if "plan.md" in present:
        check_plan(read("plan.md"), spec, args.root, rep)

    summary = [", ".join(present)]
    if spec is not None:
        summary.append(f"{len(spec['reqs'])} requirements, {len(spec['concerns'])} concerns")
    print(" - ".join(summary))
    print("\n".join(rep.lines) if rep.lines else "PASS")
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
