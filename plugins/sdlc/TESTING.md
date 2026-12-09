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

The prompts are in `tests/triggers.tsv`, with why each is there. Run them
with `new-agent-skill`'s script from the repository root:

```bash
python3 -B plugins/authoring-skills/skills/new-agent-skill/scripts/trigger_test.py \
  plugins/sdlc/tests/triggers.tsv --plugin-dir plugins/sdlc --repo plugins/sdlc/tests/fixture
```

`tests/fixture/` is a small shop app with a `CLAUDE.md`, and no
`intent/` folder for the idea being tested. In an empty folder the
should-load prompts miss for reasons that are not the descriptions'
fault. With no code, "write it up" reasonably goes to a document tool
instead, and "update the plan" goes looking for a plan that is not there.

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

### 2026-12-09 - with trigger_test.py, fixture `tests/fixture/`, 3 turns

9/11. Two should-load prompts missed, and neither is a script fault:

- "Apply our security and brand skills to this intent..." 0/3. Every miss ran
  out of turns while looking for the intent; with `--max-turns 8` it was 2/3.
- "I changed the caching approach mid-build..." 1/3. The fixture has no
  plan to update, so the agent reports that instead.

The 3/3 "In a repo" column above came from clones that already held the
intent and spec, and carried later history.

### 2026-12-09 - same fixture, 6 turns (the script's default since)

11/11. The policy-clash prompt loaded 2/3 once runs could explore first,
and the drift prompt 3/3 - though with no plan in the fixture it is still
not a fair test until the fixture gains an in-flight change with a
`plan.md`. The PRD prompt went to `product-management:write-spec` 3/3.
All 17 tool calls listed for review were reads (`ls`, `find`, `git log`,
`cat`).
