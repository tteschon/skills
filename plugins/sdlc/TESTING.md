# Testing the sdlc plugin

Three things can break independently, so test them separately.

## 1. The checkers

```bash
python3 -B plugins/sdlc/tests/test_check_chain.py
/usr/bin/python3 -B plugins/sdlc/tests/test_check_chain.py
python3 -B plugins/sdlc/tests/test_check_diff.py
```

`test_check_diff.py` covers `review-build`'s comparison of the changed files
with the plan, in throwaway git repos.

Covers every FAIL and WARN the checker prints, and the formats the playbook
itself uses - constraints as a paragraph of sentences, an unnumbered
question, an extra `## Action already taken` section. The fixture is the
chain each `SKILL.md` shows under "Complete example", so an example that
drifts from what the checker enforces fails here. It also fails if the
four copies of `check_chain.py` differ: edit one, copy it to the others. Run with `-B` so no `__pycache__` lands in the plugin, and with the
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
- [ ] The spec quotes the prompt and gives each policy skill a version
- [ ] On a higher-risk change, the spec names a technical lead to consult,
      and write-plan stops after writing `plan.md` until the approver accepts
- [ ] review-build gives every requirement a verdict, runs the plan's proofs,
      and leaves every file as it found it
- [ ] review-build finds a requirement that is broken while its tests pass

## 4. Output quality (evals)

Triggering says the skill loads; it does not say the document is better for
it. `tests/evals/evals.json` has five cases against the shop fixture - an
intent from an idea, an intent from an incident, a spec from an intent, a
plan from a spec, a review of a finished build - in the format of agentskills.io/skill-creation/evaluating-skills.
`tests/run_evals.py` runs each with the plugin and again with every skill
turned off, grades both against the assertions, and writes
`iteration-N/<eval>/<config>/run-K/{outputs,timing.json,grading.json}` and
`benchmark.json`:

```bash
python3 -B plugins/sdlc/tests/run_evals.py --workspace ../sdlc-workspace
```

- The review case copies `tests/evals/changes/` over the fixture after its
  first commit, so there is a diff to review. Its tests pass, but R2 is
  broken, the R3 test proves nothing, and `shop/export.py` is unplanned.
- Prompts say not to ask questions, because a headless run cannot answer.
- An assertion with a `check` is graded by code (`chain` runs
  `check_chain.py`, `exists:<glob>`, `unchanged:<path>`); one without is
  graded by a model that is not told which configuration made the output.
  Read `grading.json` evidence before trusting a score.
- Each assertion is tagged `format` (the house layout the skill defines -
  sections, Q numbers, owners, a proof per requirement) or `substance`
  (quality a careful author reaches unaided). A run without the skill cannot
  know the layout, so the overall gap mostly measures format. Read the two
  rates in `benchmark.json` separately.
- A `with_skill` run where the expected `sdlc:<skill>` never loaded is
  reported as an ERROR, not scored, and `grading.json` records
  `skills_loaded`.
- `--baseline DIR` compares against an earlier copy of the plugin instead of
  no skills; take the copy before editing. `--runs 3` smooths the noise
  from one run per cell. Expect roughly $0.20 per session.
- An eval that fails with the skill is either a skill gap or an assertion
  that is too strict. Decide which before editing either.
- `python3 -B plugins/sdlc/tests/test_run_evals.py` covers the runner's
  inputs and code checks without starting a session.

## Results

### sdlc 1.2.0

`review-build`'s trigger prompts and Execution items have not been run.

**Eval `review-planted-build`**, 2026-12-29, 3 runs per cell, all on
claude-opus-5-5, at commit 6f9acac:

| | With the skill | No skill |
|---|---|---|
| Overall | 100% | 89% |
| Substance | 100% | 100% |
| Format | 100% | 50% |
| Mean time | 83 s | 41 s |
| Mean cost per session, grading excluded | $0.80 | $0.46 |

Every run, with or without the skill, found all three planted problems and
edited nothing. So this eval shows no gain in detection: the skill adds a
verdict and a code location for every requirement, which no run without it
gave. The planted problems are too easy to tell more; a harder case is needed.

In all three skill runs the first call to the check scripts was blocked,
because the script path was in a shell variable. Step 1 now says to write
the path out. That wording has not been run.

### sdlc 1.1.0

Checker tests only. The trigger, execution and eval results below are from
1.0.0; none has been re-run with the 1.1.0 skills, so the two new Execution
items are unproven.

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

### 2026-12-11 - evals, sdlc 1.0.0, 1 run per cell, 30 turns

| Eval | With the skill | No skill |
|---|---|---|
| intent-from-idea | 83% | 33% |
| intent-from-incident | 100% | 67% |
| spec-from-intent | 100% | 57% |
| plan-from-spec | 100% | 71% |
| **Mean** | **96%** | **57%** |

Split by kind (recomputed from the run's `grading.json` files): **format**
100% with the skill against 43% without; **substance** 75% against 69%.
So most of the gap is the house layout, which is what the skill is for.
Substance barely moved at one run per cell; three runs would say whether
the one-assertion difference (a named owner on the guest-order concern) is
real.

With the skill took about twice the tokens (333k against 163k, $0.20
against $0.13) and the same time (about 25 s). Without it, the format misses
were: no `Open questions` section or Q numbers, no `Action already taken`,
no named owners on concerns, no `Skills applied` line, no proof per
requirement.

Both configurations failed one substance assertion, "names no endpoint,
table, class, library or screen". The runs name `shop/notify.py` under
"Affected users and systems". The skill only forbids designing endpoints,
screens and tables, and the 2026-12-09 manual run accepted module names
there, so the assertion was stricter than the skill. It now reads "proposes
no endpoint, table or screen (naming an existing system or module is
fine)". If you want intents to name no files at all, say so in
`write-intent` and restore the stricter wording. The re-worded assertion
has not been run.
