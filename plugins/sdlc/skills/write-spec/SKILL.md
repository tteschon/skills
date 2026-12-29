---
name: write-spec
description: Turn an accepted intent.md into spec.md - numbered requirements, a design, a table proving each intent constraint is met, the intent's open questions answered or carried forward, and areas of concern with named owners - applying the installed policy skills and flagging where they conflict. Use when an intent.md is approved and needs requirements and a design to plan against. Not for a PRD from a bare idea with no intent.md, nor for the implementation plan (write-plan).
compatibility: Requires python3 3.9 or later for the chain check.
---

# Write spec.md

Produces `spec.md` beside an accepted `intent.md`: the requirements and the
design in one pass, constrained by the organization's policy skills, with
every place they could not be satisfied flagged for a named owner. It is
the second file of the intent -> spec -> plan chain from Anthropic's
AI-native SDLC playbook; `write-plan` reads it next.

Done means `scripts/check_chain.py` passes on the change folder with no
WARN left unexplained, and the spec is ready for the product owner to
review. The product owner reviews it and decides whether it goes to build -
you do not.

## Before you start

1. **Find the intent.** Usually `intent/<change>/intent.md`, or wherever
   the product keeps its intent home. With no intent,
   stop and offer `write-intent` - a spec with nothing upstream has nothing
   to be checked against.
2. **Check it is accepted.** Accepted means merged to the default branch,
   or the user says so. `Status:` stays `draft` after acceptance - the
   merge is the record, so do not read the status line. Unmerged and
   nobody says otherwise: ask once; the playbook starts the spec on
   acceptance.
3. **Read the codebase it lands in.** `CLAUDE.md` first, then the modules
   the intent names. A design that ignores what exists is a rewrite.
4. **Load the policy skills.** Look through the available skills for
   security, privacy, compliance, brand, UX, accessibility and API
   standards, and load each one that applies to this change. Record each
   with its version on the `Skills applied:` line: the `version` in its
   plugin manifest or frontmatter, else the short hash of the last commit to
   its `SKILL.md`, else `(unversioned)`. With none installed, write
   `Skills applied: none` - do not invent the organization's policy.
5. **Classify the risk.** Use the organization's own definition, from
   `CLAUDE.md` or a policy skill. With none, `higher` means the change
   touches sign-in or permissions, personal data, payments, a data
   migration or a public API, or cannot be rolled back; anything else is
   `routine`. Unsure is `higher`. For `higher`, name the technical lead the
   product owner should consult, by role if you have no name.

When running non-interactively (a job fired by the intent's merge), ask
nothing: each thing you would have asked becomes an area of concern.

## Step 1 - Requirements

Write `R1.`, `R2.` ... from the Proposed outcome and the Constraints.

- **One observable behaviour each,** testable without reading the code:
  "the response carries these three fields and nothing else", not "the API
  is secure".
- **Numbers are permanent.** The plan, the tests and the review cite them.
  Append new ones; mark a dropped one `R3. (removed)` rather than
  renumbering.

## Step 2 - Design

Just enough to plan against: the components that change or appear, which
calls which, where data comes from, and any caching or limits. Name real
modules and services from the codebase. No file-by-file list - that is the
plan.

## Step 3 - Prove each constraint

One table row per intent constraint, its text copied verbatim into the
first column, and what meets it in the second - a requirement number or a
design element. A constraint the design cannot meet gets
`Not met - see concern N`, never a softened row.

## Step 4 - Carry the open questions

Each intent question, by number: answered (with the answer and where it
came from), or `Not answered. Carried forward as concern N.` None is
dropped.

## Step 5 - Areas of concern

Numbered, each ending `Owner: <role or team>`. Raise one for:

| Finding | Write |
|---|---|
| Two policy skills contradict | Both skills by name, what each requires, a proposed resolution |
| A constraint cannot be met | Which constraint, why, what would meet it |
| An open question is unanswered | The question and why it blocks or does not |
| An assumption nobody has tested | The assumption and how to test it (a load test, a query) |
| The intent is wrong or incomplete | What, and that the product owner must change the intent - not you |

Order them by how much they could change the design.

## Step 6 - Write it

```markdown
# Spec: <same change name as the intent>
From: intent.md (<author>). Status: ready for product owner review.
Skills applied: <skill name> <version>, <skill name> (unversioned) - or none.
Risk: <routine, or higher> - <why>. Consult: <technical lead, if higher>.

## Requirements
- R1. ...

## Design
- ...

## How each constraint in the intent is met
| Constraint | Met by |
| :---- | :---- |
| <verbatim from intent> | R2. <how> |

## Open questions from the intent
- Q1. <question> <answer, or Not answered. Carried forward as concern 1.>

## Areas of concern
1. <finding>. Owner: <role or team>.

## Prompt
> <the request that produced this spec, verbatim>
```

**Prompt** is the audit record of what you were asked: the message that
asked for the spec, plus any later instruction that changed it, each line
quoted with `>`. In a job, it is the job's prompt. Replace a credential or
personal detail with `[redacted]`.

Write `None.` under Open questions or Areas of concern when there are none.

## Step 7 - Verify

```bash
python3 -B <this skill's directory>/scripts/check_chain.py <change folder>
```

It checks the spec's sections and numbering, that every concern a citation
names exists and has an owner, that each intent constraint and question
reappears with something that meets or answers it, and that the skill
versions, risk and prompt are recorded. Fix every FAIL and re-run. A WARN for a constraint or question
not carried usually means a paraphrase - copy the intent's text. Do not
report the spec as ready with a FAIL in the transcript.

## Step 8 - Report

Give the path, the requirement count, and each concern with its owner - the
product owner resolves those with the owners before engineering sees the
spec. Give the risk and why; if it is higher, say the product owner should
consult the technical lead named on the `Risk:` line before accepting. Next step: the product owner accepts it, then `write-plan`.

## Gotchas

- **Never resolve a policy conflict by quietly picking a side.** It reads as
  a cleaner spec and removes the one decision the policy owners needed to
  make. Propose a resolution in the concern and let the owner decide.
- **Do not edit intent.md.** The pair records what was asked for and what
  was decided; rewriting the ask to match the answer erases that. Raise a
  concern instead.
- **A requirement that restates the constraint proves nothing.** "R2. No
  other patron is shown" for "patrons must never see who else is in the
  queue" leaves the table circular. Say what the response contains.
- **Policy skills load on their own descriptions.** Check which ones are
  actually in context before naming them on `Skills applied:` - a listed
  skill that never loaded is a false audit record.

## Complete example

`intent/holds-queue-position/spec.md`, from the `write-intent` example:

```markdown
# Spec: patrons see their place in the holds queue
From: intent.md (M. Okafor, circulation services). Status: ready for product owner review.
Skills applied: patron-privacy 1.4.0, app-ux 2.1.0, library-voice (unversioned).
Risk: higher - returns data derived from patron records. Consult: app team technical lead.

## Requirements
- R1. A signed-in patron sees, for each open hold, their queue position and a wait range in weeks.
- R2. The response carries position, copies owned and wait range, and nothing else.
- R3. What the patron sees is at most 15 minutes old.

## Design
- New endpoint GET /holds/{id}/queue in catalog-api, behind the existing card sign-in.
- catalog-api reads queue length and copies from the library management system and caches each answer for 15 minutes.
- New QueueCard on the app's My Holds screen.

## How each constraint in the intent is met
| Constraint | Met by |
| :---- | :---- |
| Patrons must never see who else is in the queue | R2. Only counts leave catalog-api; no patron ids or names. |
| Existing library card sign-in only | The current card session. No new login or role. |

## Open questions from the intent
- Q1. Should staff be able to hide the wait for rare or reference items? Not answered. Carried forward as concern 1.

## Areas of concern
1. Hiding the wait for some items needs a per-item flag nobody maintains today. Left out of R1. Owner: circulation services.
2. app-ux says every estimate shows a date; library-voice says never to promise a date for a hold. I cannot satisfy both. Proposed: show "about 2-4 weeks", never a date. Owner: communications.
3. The library management system allows 10 requests a second. The 15-minute cache should hold, but nobody has load tested it. Owner: systems team.

## Prompt
> intent/holds-queue-position/intent.md was accepted. Write the spec, apply our privacy, UX and voice skills, and flag anything you cannot satisfy.
```
