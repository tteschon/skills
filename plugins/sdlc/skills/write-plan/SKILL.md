---
name: write-plan
description: Turn an accepted spec.md and its intent.md into plan.md - the files that change, the order of work citing requirement numbers, the risks citing the spec's concerns, and the proof that each requirement is met - from the real codebase, ideally in plan mode, then keep plan.md in step when the build departs from it. Use when starting to implement a specced change, asked for plan.md, or when code has drifted from a committed plan.md. Not for writing spec.md (write-spec).
compatibility: Requires python3 3.9 or later for the chain check.
---

# Write plan.md

Produces `plan.md` beside `intent.md` and `spec.md`: how the change will be
made, written before any code, so the engineer can correct it while it is
still a document and the review can check the eventual diff against it. It
is the last file of the intent -> spec -> plan chain from Anthropic's
AI-native SDLC playbook.

Done means an engineer who never saw this conversation could implement the
change from the plan alone, `scripts/check_chain.py` passes, and its
approver has approved it: the engineer for a routine change, a tech lead or
architect for a higher-risk one.

## Before you start

| What exists | Do |
|---|---|
| `spec.md`, accepted - merged to the default branch, or the user says so | Plan against it; cite its requirement and concern numbers |
| `spec.md`, not merged yet | Say so and ask whether to plan anyway - requirements may still move |
| Only `intent.md` | Plan against the intent's outcome and constraints; say that nothing can be cited by number |
| Neither | Plan from the request, and offer `write-intent` if the change is more than routine |

Read `CLAUDE.md` for the build, test and lint commands - the Proof section
uses them.

**Carry the risk.** Copy `Risk:` from the spec. If the spec has none, use
the organization's definition, or call it `higher` when the change touches
sign-in or permissions, personal data, payments, a data migration or a
public API, or cannot be rolled back. Raise it if the code shows more risk
than the spec saw; never lower it - that is the product owner's call.

**In Claude Code plan mode, files cannot be written until the plan is
accepted.** Draft `plan.md` as the plan you present. Writing it beside `spec.md`
(usually `intent/<change>/plan.md`) is the first action after approval,
before any code.

## Step 1 - Read the code

Find every file the change touches, and open them. Each path you list must
exist, or be marked `(new)`. Note the tests that cover the area today and
the commands that run them.

## Step 2 - Files that change

Every file, one per line or comma-separated, with `(new)` on the ones that
do not exist yet. Include the test files.

## Step 3 - Order of work

Numbered steps an engineer could take one at a time, each ending with the
requirements it delivers: `Add the queue endpoint (R1, R2).` Every
requirement that is not `(removed)` appears in at least one step. Tests
are written in the step that introduces the behaviour, not in a final
"add tests" step.

## Step 4 - Risks

What this could break, and which step is riskiest. Cite every spec concern
that bears on implementation as `(spec concern 3)` and say how the plan
handles it.

## Step 5 - Proof

For each requirement, the check that shows it is met, stated so the session
can run it without asking: a test name, a command and its expected
outcome, or a screenshot compared with a named mock. "Manually verify" is
not proof.

## Step 6 - Interrogate it

Before presenting the plan, answer three questions in the conversation:
what could this break, which step is most likely to go wrong, and what did
you choose not to do and why. Move anything they turn up into Risks or the
Order of work. Iterate with the engineer until they approve. On a
higher-risk change that is not the final approval: the approver on the
`Risk:` line still has to accept the plan before any code is written.

## Step 7 - Write it

```markdown
# Plan: <change> (from intent.md and spec.md)
Risk: <routine, or higher> - <why>. Approver: <engineer, or tech lead or architect if higher>.

## Files that change
<path> (new), <path>, <test path>

## Order of work
1. <step> (R1, R2).
2. <step> (R3).

## Risks
<risk, and how the plan handles it> (spec concern N).

## Proof
<test or command> covers R1 and R2; <check> shows R3.
```

## Step 8 - Verify

```bash
python3 -B <this skill's directory>/scripts/check_chain.py <change folder> --root .
```

Run it from the repo root. It fails on a requirement that no step cites
or no proof cites, a plan that lowers the spec's risk, a citation of a requirement or concern the spec does not define,
and a listed path that does not exist and is not marked `(new)`. Fix every
FAIL and re-run. Do not present the plan as final with a FAIL in the
transcript. In plan mode this first runs after the engineer approved: fix
the file, re-run, and tell the engineer exactly what changed before
writing any code.

## Step 9 - Report

Give the path, the risk, its approver and one line per step. Next: the
approver approves, the plan is committed - commit it yourself only if asked
- and implementation starts. If the risk is higher and only the engineer has
approved, stop here and say whose approval is outstanding, even when plan
mode has just been accepted. With a plan this specific the build is often one pass.
After it, `review-build` checks the code against the spec and this plan.

## When the build departs from the plan

It will. Update `plan.md` in the same commit as the code that departs - a
new file in Files that change, a reordered step, a risk that turned out
real. `review-build` checks the diff against the committed plan, so a plan
that is not updated turns an honest change into a finding. If the change
means a requirement cannot be met as written, stop: that is a spec
change for the product owner, not a plan edit.

## Gotchas

- **Invented paths are the most common failure.** A plan written from the
  spec rather than the code names `src/api/queue.ts` where the repo has
  `catalog-api/routes/`. Every path comes from a file you opened or a
  directory you listed - `--root` catches the rest.
- **No code in the plan.** Function bodies in `plan.md` go stale on the
  first edit and are reviewed as if they were the change. Name files,
  functions and behaviours; leave code for the build.
- **Do not edit spec.md or intent.md.** If the plan cannot satisfy a
  requirement, say so to the engineer and the product owner - the
  playbook counts spec changes after planning as rework, and that number
  is only honest if the plan does not rewrite it.

## Complete example

`intent/holds-queue-position/plan.md`, from the `write-spec` example:

```markdown
# Plan: patrons see their place in the holds queue (from intent.md and spec.md)
Risk: higher - returns data derived from patron records. Approver: app team technical lead.

## Files that change
catalog-api/routes/holds_queue.py (new), catalog-api/tests/test_holds_queue.py (new), app/src/holds/QueueCard.tsx (new), app/src/holds/MyHolds.tsx

## Order of work
1. Add GET /holds/{id}/queue behind the card session, returning position, copies and wait range only (R1, R2).
2. Cache each answer for 15 minutes in catalog-api (R3).
3. Add QueueCard to My Holds, showing "about N-M weeks" and never a date (R1).

## Risks
The library management system allows 10 requests a second; step 2 must land before the card ships (spec concern 3). Concern 2's wording is pending with communications, so QueueCard keeps the label in one constant.

## Proof
test_holds_queue.py covers R1 and fails on any field beyond the three in R2; a test with a frozen clock shows a second read within 15 minutes does not reach the library system (R3); a screenshot of My Holds matches the approved mock.
```
