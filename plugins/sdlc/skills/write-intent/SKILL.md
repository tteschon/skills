---
name: write-intent
description: Write intent.md - a one-page proto-spec, in the originator's own terms, of the problem, the proposed outcome, who and what it affects, its constraints and its open questions - by brainstorming an idea, ticket, incident or alert until it is concrete. Use when someone wants to capture, write up or file an idea, ticket or incident as a change to a product or codebase before any spec or code exists, or asks for an intent.md. Not for requirements or a design - that is write-spec.
compatibility: Requires python3 3.9 or later for the chain check.
---

# Write intent.md

Produces `intent/<change>/intent.md`: what is wanted, why, and under which
constraints, in the words of the person who wants it. It is the first file
of the intent -> spec -> plan chain from Anthropic's AI-native SDLC
playbook, and the file `write-spec` reads next.

Done means `scripts/check_chain.py` passes on the folder, the originator has
corrected it, and it is ready to commit with `Status: draft`. Acceptance is
the product owner's, recorded as the merge - never yours.

## Before you start

Find out, in one batch, only what the conversation has not answered:

1. **What they cannot do today, or what went wrong** - in their words.
2. **Who they are** - name and team, for the `Author:` line.

Then find where intent lives:

| Situation | Write to |
|---|---|
| The repo has an `intent/` folder | `intent/<change>/intent.md` |
| Monorepo | `intent/<change>/` inside the product's own directory |
| A repo with no `intent/` yet | Create `intent/<change>/` at the root and say so |
| No repo (claude.ai, Cowork, a chat) | The working directory; tell the user it belongs in `intent/<change>/` of the product repo |

`<change>` is a short kebab-case slug of the outcome:
`holds-queue-position`, not `feature-1` or a ticket number.

## Step 1 - Take in the source

| Source | Do |
|---|---|
| A person's idea | Go to Step 2 |
| A ticket (Jira, Linear, GitHub issue) | Read it through the connector or `gh`; add `Record: <id>` to the header line so the two stay linked |
| An incident, alert or band breach | Collect the evidence - metric, reading, baseline, timestamps, recent deploys. Add `## Action already taken` after Constraints listing anything already done, with times |
| A non-interactive run (CI, a monitor) | Ask nothing. Everything you would have asked goes under Open questions. The author is the trigger: `Author: monitoring agent (<metric>, <rule>)`. Skip Step 4 - the product owner's review is the correction |

## Step 2 - Brainstorm until it is concrete

Ask the questions an analyst would ask, two or three at a time, until each
section below has something in the originator's words:

- **Problem** - who cannot do what, and what it costs now. Numbers only if
  they gave them.
- **Proposed outcome** - what is true for users when this is done.
- **Affected users and systems** - people and the systems they touch.
- **Constraints** - hard limits: policy, data, auth, budget, dates.
- **Open questions** - anything nobody in the room can answer.

Stop when the idea is concrete, not when it is designed. The intent says
what and why; how is the spec's job.

## Step 3 - Write it

```markdown
# Intent: <outcome in a few words>
Author: <name> (<team>). Status: draft.

## Problem
<who cannot do what today, and what it costs>

## Proposed outcome
<what is true for users when this is done>

## Affected users and systems
<people, teams, systems>

## Constraints
- <one hard limit per line>

## Open questions
- Q1. <question>
```

- **One constraint per bullet, one question per bullet, numbered Q1, Q2.**
  `write-spec` copies each constraint into a table and answers each
  question by number; a paragraph of three constraints gets one row.
- **Write `None.`** under a section that has nothing - never delete it.
- **Keep it under a page.** Detail beyond that is spec material.

## Step 4 - Have the originator correct it

Show the file and ask what you got wrong. Change their words only where
they tell you to. Leave `Status: draft`, even after acceptance - the
product owner accepts it by merging, or closes it, and the merge is the
record.

## Step 5 - Verify

```bash
python3 -B <this skill's directory>/scripts/check_chain.py <change folder>
```

PASS, or one WARN/FAIL line per problem. Fix every FAIL and re-run. A WARN
about the header line means `Author:` or `Status:` is missing - add it. Do
not report the intent as written with a FAIL in the transcript.

## Step 6 - Report

Give the path, the open questions, and the next step: commit it to the
intent home for the product owner to accept or close. If the user asked you
to commit, commit only this file. Once it is accepted, `write-spec` turns it
into `spec.md`.

## Gotchas

- **Do not design.** Agents drift into endpoints, screens and tables during
  the brainstorm. A solution in the intent hides the choice from the
  product owner and pre-empts the spec, where the organization's policy
  skills are applied. Record the idea as a Proposed outcome or an open
  question instead.
- **Do not invent evidence.** "Staff spend a third of their time on this"
  is only written if the originator said it. A plausible number that
  nobody measured becomes a requirement two files later.
- **A preference is not a constraint.** "Should feel fast" is an outcome;
  "must not add a new login" is a constraint. The spec has to prove every
  constraint is met, so a padded list buys false work.
- **Never edit an accepted intent to make it fit later work.** The playbook
  counts intent changes made after the spec exists as rework. If the intent
  was wrong, tell the product owner and let them change it.

## Complete example

`intent/holds-queue-position/intent.md`:

```markdown
# Intent: patrons see their place in the holds queue
Author: M. Okafor (circulation services). Status: draft.

## Problem
Patrons phone or visit a branch to ask when a book they reserved will
arrive. Staff look it up by hand in the library system for each call.

## Proposed outcome
Patrons see their position in the queue and a rough wait in the app.

## Affected users and systems
Patrons, branch circulation staff, the app team, catalog-api, the library
management system.

## Constraints
- Patrons must never see who else is in the queue.
- Existing library card sign-in only.

## Open questions
- Q1. Should staff be able to hide the wait for rare or reference items?
```
