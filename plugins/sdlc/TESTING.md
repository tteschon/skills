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
