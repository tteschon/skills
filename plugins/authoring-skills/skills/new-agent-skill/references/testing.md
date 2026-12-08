# Testing that a skill fires and helps

Read this for Step 7. The validators in Step 6 prove the files are
well-formed; they say nothing about whether the description loads the skill
on the right prompts, or whether the body improves the result once loaded.
Both are measured by running an agent, never by reading the text.

When the `skill-creator` skill is installed, use it for both tests - it runs
the prompts in parallel, splits them so the description is not tuned to the
test, and produces a report. The rest of this file is what it does, for when
it is not available and for judging its results.

## Triggering

### Write the prompts

About 20, labelled: 8-10 that should load the skill, 8-10 that should not.

**Should load** - vary them, because a description that only matches one
phrasing is too narrow:

- Casual and formal, terse and context-heavy, with a typo or two
- Some that name the domain ("mine this event log"), more that only
  describe the need ("how do our tickets actually move?")
- Some where the skill's task is one step inside a larger request

The most useful are the ones where the connection is not obvious. A prompt
that asks for exactly what the description says passes with any wording.

**Should not load** - near-misses only. A prompt with no overlap ("what's
the weather") tests nothing. Take them from the neighbours: the sibling
skills in this repo, common installed skills with similar names, and the
adjacent task the skill deliberately does not do:

| Skill | Weak negative | Strong negative |
|---|---|---|
| `build-event-log` | "Write a fibonacci function" | "Mine the process in this events.csv" - an existing log is `pmx-process-mining` |
| `new-python-project` | "What is a decorator?" | "Add requests as a dependency" - an already-configured project |

Make them realistic: file paths, names, "my manager wants", abbreviations.
Record them in the plugin's `TESTING.md` as the existing plugins do - one
table of should-load prompts, one of should-not, each with why.

### Run them

Each prompt in a fresh session, 3 times - the same prompt can load the skill
on one run and not the next. A prompt passes when its trigger rate (runs
that loaded the skill / runs) is above 0.5 for should-load, below 0.5 for
should-not.

In Claude Code a run can be headless. A skill load shows up as a `Skill`
tool call naming the skill as `<plugin>:<skill>`:

```bash
claude -p "$PROMPT" --output-format stream-json --verbose --max-turns 3 \
  | jq -e --arg s "process-mining:build-event-log" \
      'select(.type == "assistant") | .message.content[]?
       | select(.type == "tool_use" and .name == "Skill" and .input.skill == $s)' \
  > /dev/null && echo loaded || echo not-loaded
```

Check the first run's stream by hand before trusting the count - if the
client names the tool or the skill differently, every prompt reads as
`not-loaded` and the description looks broken when it is not.

### Fix the description without overfitting

Set aside about 40% of the prompts, with the same mix of should and
should-not, before changing anything. Fix only what the other 60% shows,
then check the held-out set.

| Failure | Fix |
|---|---|
| Should-load prompts do not load | Too narrow - add the category of need those prompts share, not their words |
| Should-not prompts load | Too broad - add the "Not for ..." clause naming the neighbour |
| Neither moves after a few rounds | Rewrite the description in a different shape; or the prompts are mislabelled |

Pasting a failed prompt's keywords into the description passes that prompt
and nothing like it. Keep the version with the best held-out pass rate,
which is not always the last one. Five rounds is usually enough, and every
round must stay under 1024 characters.

## Output

### Write the tasks

Two or three to start, each a realistic request with the files it needs and
one sentence on what a good result looks like. Include one edge case - the
malformed input, the ambiguous request, the trap the Gotchas warn about.
`process-mining/TESTING.md` "Task B" is the model: a file that already uses
the standard column names, where the failure is guessing flags.

### Run with and without

Run each task with the skill and without it - or with the previous version
when editing. The comparison is the point:

| Result | Means |
|---|---|
| With beats without | The skill earns its context |
| Both equally good | The agent already knows this; cut the skill to what it gets wrong, or drop it |
| Without beats with | The skill misleads; read the transcript for the instruction it followed |

Read the transcripts, not just the outputs. Time spent on wrong approaches
points to a vague instruction; an instruction followed where it did not
apply points to one that needs its condition stated; the same helper code
written in every run is a script waiting to be bundled.

After the first run, add checks a person or script can verify - "reports
42 events and 6 cases", "passes no column flags". Not "the output is good",
and not an exact phrase a correct answer could word differently.

### Change the skill

Fix the cause, not the test case: the skill will meet prompts the tests
never imagined. Prefer removing an instruction to adding one when results
plateau, and say why an instruction exists - a reason generalizes where a
bare rule does not. Every correction you had to make during a run is a
Gotchas entry.

Put each defect found and fixed in the `TESTING.md` regression log, so the
next edit does not bring it back.
