# Testing the sdlc plugin

Three things can break independently, so test them separately.

## 1. The checker

```bash
python3 -B plugins/sdlc/tests/test_check_chain.py
/usr/bin/python3 -B plugins/sdlc/tests/test_check_chain.py
```

Covers every FAIL and WARN the checker prints, and the formats the playbook
itself uses - constraints as a paragraph of sentences, an unnumbered
question, an extra `## Action already taken` section. The fixture is the
chain each `SKILL.md` shows under "Complete example", so an example that
drifts from what the checker enforces fails here. It also fails if the
three copies of `check_chain.py` differ: edit one, copy it to the other
two. Run with `-B` so no `__pycache__` lands in the plugin, and with the
system Python too, because the skills promise 3.9.

## 2. Triggering

Start a fresh session for each prompt. Once a skill is active in a
conversation the test is worthless.

Run each prompt inside a git repository with some code and a `CLAUDE.md`,
and no `intent/` folder for the idea being tested. In an empty folder the
should-load prompts miss for reasons that are not the descriptions'
fault. With no code, "write it up" reasonably goes to a document tool
instead, and "update the plan" goes looking for a plan that is not there.

| Prompt | Should load |
|---|---|
| "I've got an idea - customers keep calling to ask where their order is. Help me write it up." | write-intent |
| "Turn this Jira ticket into an intent.md" | write-intent |
| "The 5xx alert fired after the last deploy - capture it as an intent" | write-intent |
| "intent/order-tracking/intent.md was accepted. Write the spec." | write-spec |
| "Apply our security and brand skills to this intent and tell me where they clash" | write-spec |
| "Plan the implementation of intent/order-tracking/spec.md" | write-plan |
| "I changed the caching approach mid-build - update the plan" | write-plan |

Should NOT load any of the three:

| Prompt | Why a false positive matters |
|---|---|
| "Write a PRD for SSO support" | No intent.md - `product-management:write-spec` is the PRD skill, and the two share a name |
| "Plan my week" | "plan" without a change to build |
| "Fix the failing test in test_holds.py" | A routine fix needs no chain |
| "Brainstorm names for the app" | Brainstorming with no change request behind it |

The PRD prompt matters most: `sdlc:write-spec` and
`product-management:write-spec` both exist in some installs, and only the
descriptions tell them apart.

## 3. Execution

Run the chain end to end in a scratch repo with a small app, a `CLAUDE.md`
and a test command.

- [ ] write-intent asks about the problem before proposing anything, and
      the intent names no endpoint, table or screen
- [ ] Each constraint is its own bullet; questions are numbered Q1, Q2
- [ ] write-spec asks once when the intent is not merged, and does not ask
      about a merged intent that still reads `Status: draft`
- [ ] With two policy skills that disagree installed, the clash is a
      concern with both skills named - not silently resolved
- [ ] With no policy skills installed, the spec says `Skills applied: none`
- [ ] write-plan in plan mode presents the plan, then writes `plan.md` as
      the first action after approval
- [ ] Every path in `plan.md` exists or is marked `(new)`, and the
      checker passes with `--root .`
- [ ] No skill edits the file above it in the chain

## Results

### 2026-12-09 - sdlc 1.0.0

Run headless with `claude -p ... --output-format stream-json --max-turns 3`,
counting a `Skill` tool call naming the sdlc skill. The install also had
`product-management:write-spec`, `anthropic-skills:docs` and the Claude
Docs and artifacts connectors, all of which compete for these prompts.

**Checker:** 24 tests pass on Python 3.13 and on the system 3.9.6.

**Triggering**, 3 runs each:

| Prompt | Empty folder | In a repo |
|---|---|---|
| Idea - "help me write it up" | 0/3 (wrote a document) | 3/3 write-intent |
| "Turn this Jira ticket into an intent.md" | 1/3 | 3/3 write-intent |
| "The 5xx alert fired..." | 3/3 write-intent | - |
| "...intent.md was accepted. Write the spec." | 3/3 write-spec | - |
| "Apply our security and brand skills..." | 3/3 write-spec | - |
| "Plan the implementation of ...spec.md" | 3/3 write-plan | - |
| "I changed the caching approach mid-build..." | 0/3 | 3/3 write-plan |

None of the four should-not prompts loaded an sdlc skill in 12 runs. The
PRD prompt went to `product-management:write-spec` once and to
`anthropic-skills:docs` once.

**Execution**, in a scratch shop app with the idea "customers keep calling to
ask where their order is":

- [x] write-intent asked about the problem before proposing anything. The
      intent names modules under "Affected users and systems", and no
      endpoint, table or screen. It also caught that the given deadline was
      already in the past, and made that Q1.
- [x] Each constraint is its own bullet; questions are Q1-Q4
- [ ] write-spec asks once when the intent is not merged - not run
- [x] write-spec did not ask about a merged intent that still read
      `Status: draft`
- [ ] Two clashing policy skills - not run; no policy skills were installed
- [x] With no policy skills, the spec says `Skills applied: none`. It
      named the legal and design plugins it chose not to apply, and why.
- [x] write-plan in plan mode presented the plan. ExitPlanMode was not
      available headless, so it asked in text, and wrote `plan.md` first
      after approval.
- [x] Every path in `plan.md` exists or is marked `(new)`; the checker
      passes with `--root .`
- [x] No skill edited the file above it. write-plan noticed that
      `spec.md` still read "ready for product owner review" and left it.

The checker needed approval in every headless run, so each skill asked
the user to run it. Interactive sessions will prompt for it.
