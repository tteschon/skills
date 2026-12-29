#!/usr/bin/env python3
"""Check the intent.md -> spec.md -> plan.md chain for one change.

Usage: check_chain.py <change-dir> [--root <repo-root>]

Reads whichever of intent.md, spec.md and plan.md exist in <change-dir> and
checks each one's sections and its links to the file above it: a step and a
proof in the plan for every requirement, every concern a citation points at,
an answer in the spec for every intent constraint and open question, and a
plan that does not lower the spec's risk. Prints one summary line, then PASS or one WARN/FAIL line per problem. Exits 1 on any
FAIL, 2 on a usage error. With --root, paths under "Files that change" in
plan.md must exist there unless marked (new).

This file is copied byte-for-byte into each sdlc skill so that every skill
works when installed alone. Edit every copy together.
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
REQ_REF = re.compile(r"\bR(\d+)(?:\s*[-\u2013]\s*R(\d+))?\b")
CONCERN_REF = re.compile(r"\bconcerns?\s+(\d+(?:\s*(?:,|and|&)\s*\d+)*)", re.I)
ITEM_START = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
QUESTION_ID = re.compile(r"^Q(\d+)\.\s*")
QUESTION_LINE = re.compile(r"^[\s\-*|\d.]*Q(\d+)\b[.:*]*(.*)$")
RISK = re.compile(r"\bRisk:\s*(routine|higher)\b", re.I)
MANUAL = re.compile(r"\b(?:manually|by hand)\b", re.I)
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


def planned_files(body):
    """(path, marked new) for each entry under 'Files that change'."""
    out = []
    for entry in re.split(r",|\n", body):
        entry = ITEM_START.sub("", entry).strip().strip("`")
        if not entry:
            continue
        path = entry.split()[0].strip("`")
        if "/" in path or re.search(r"\.\w+$", path):
            out.append((path, "(new)" in entry))
    return out


def concern_refs(text):
    refs = set()
    for m in CONCERN_REF.finditer(text):
        refs.update(int(n) for n in re.findall(r"\d+", m.group(1)))
    return refs


def req_refs(text):
    """Requirement numbers cited, with R1-R3 read as R1, R2 and R3."""
    refs = set()
    for m in REQ_REF.finditer(text):
        first = int(m.group(1))
        refs.update(range(first, int(m.group(2) or first) + 1))
    return refs


def risk(header):
    m = RISK.search(" ".join(header))
    return m.group(1).lower() if m else None


def check_constraint_rows(body, rep):
    """Every table row under the header must say what meets its constraint."""
    rows = [ln.strip() for ln in body.splitlines() if ln.strip().startswith("|")]
    for row in rows[2:]:
        inner = row[1:-1] if row.endswith("|") and len(row) > 1 else row[1:]
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", inner)]
        met = " ".join(c for c in cells[1:] if c)
        if not norm(met).strip("-"):
            rep.fail(f"spec.md: nothing meets the constraint {cells[0]!r} - "
                     "cite a requirement or design element, or 'Not met - see concern N'")
        elif norm(met).startswith("not met") and not concern_refs(met):
            rep.fail(f"spec.md: constraint {cells[0]!r} is not met and cites no concern")


def check_answers(body, questions, rep):
    """A numbered question must be followed by an answer, not just repeated."""
    blocks, current = {}, None
    for ln in body.splitlines():
        m = QUESTION_LINE.match(ln)
        if m:
            current = int(m.group(1))
            blocks[current] = m.group(2)
        elif current is not None:
            blocks[current] += " " + ln.strip()
    for q in questions:
        qid = QUESTION_ID.match(q)
        if not qid or int(qid.group(1)) not in blocks:
            continue
        block = blocks[int(qid.group(1))].strip()
        asked, text = norm(q[qid.end():]), norm(block)
        if asked and asked in text:
            empty = not text.replace(asked, "", 1).strip(" -.?!:;,")
        else:  # paraphrased: a lone question is still not an answer
            empty = not text or re.fullmatch(r"[^.?!]*\?[\s*_|]*", block) is not None
        if empty:
            rep.fail(f"spec.md: Q{qid.group(1)} has no answer - answer it, or "
                     "'Not answered. Carried forward as concern N.'")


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
    joined = " ".join(header)
    applied = re.search(r"Skills applied:\s*(.*?)\s*(?=Risk:|$)", joined)
    if not applied:
        rep.warn("spec.md: no 'Skills applied:' line - write 'none' if none")
    elif not norm(applied.group(1)).startswith("none"):
        for entry in applied.group(1).rstrip(". ").split(","):
            if len(entry.split()) < 2 and "@" not in entry:
                rep.warn(f"spec.md: skill {entry.strip()!r} has no version - "
                         "add it, or '(unversioned)'")
    if not sections.get("prompt"):
        rep.warn("spec.md: no '## Prompt' section recording the request that produced it")
    level = risk(header)
    if level is None:
        rep.warn("spec.md: no 'Risk: routine' or 'Risk: higher' line")
    elif level == "higher" and "Consult:" not in joined:
        rep.warn("spec.md: higher risk but names no 'Consult:' technical lead")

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
    # The prompt is quoted verbatim, so nothing in it is a citation.
    own_text = "\n".join([joined] + [b for s, b in sections.items() if s != "prompt"])
    for n in sorted(concern_refs(own_text) - set(concerns)):
        rep.fail(f"spec.md: cites concern {n}, which 'Areas of concern' does not define")

    check_constraint_rows(sections.get("how each constraint in the intent is met", ""), rep)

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
        check_answers(carried, intent["questions"], rep)
    return {"reqs": reqs, "removed": removed, "concerns": set(concerns), "risk": level}


def check_plan(text, spec, root, rep):
    header, sections = check_shape("plan.md", text, rep)
    proof = sections.get("proof", "")
    if MANUAL.search(proof):
        rep.warn("plan.md: 'Proof' relies on a manual check - name a test, a command "
                 "and its expected outcome, or a screenshot compared with a mock")
    level = risk(header)
    if level is None:
        rep.warn("plan.md: no 'Risk: routine' or 'Risk: higher' line")
    elif level == "higher" and "Approver:" not in " ".join(header):
        rep.warn("plan.md: higher risk but names no 'Approver:' tech lead or architect")
    if spec is not None:
        for n in sorted(req_refs(text) - set(spec["reqs"])):
            rep.fail(f"plan.md: cites R{n}, which spec.md does not define")
        live = set(spec["reqs"]) - spec["removed"]
        for n in sorted(live - req_refs(sections.get("order of work", ""))):
            rep.fail(f"plan.md: no step under 'Order of work' cites R{n}")
        for n in sorted(live - req_refs(proof)):
            rep.fail(f"plan.md: nothing under 'Proof' cites R{n}")
        if spec["risk"] == "higher" and level == "routine":
            rep.fail("plan.md: says routine, but spec.md says higher risk - a plan may "
                     "raise the risk, never lower it")
        for n in sorted(concern_refs(text) - spec["concerns"]):
            rep.fail(f"plan.md: cites concern {n}, which spec.md does not define")
    if root is not None:
        for path, new in planned_files(sections.get("files that change", "")):
            if not new and not (root / path).exists():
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
