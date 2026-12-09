# Testing that a skill fires and helps

Read this for Step 7. The validators in Step 6 prove the files are
well-formed; they say nothing about whether the description loads the skill
on the right prompts, or whether the body improves the result once loaded.
Both are measured by running an agent, never by reading the text.

For triggering, use `scripts/trigger_test.py` - it tests this repository's
working-tree copy inside a fixture repo, which matters for the reasons under
"Run them". For output, use the `skill-creator` skill when it is installed;
it runs the tasks with and without the skill and produces a report. The
rest of this file is the method, for when neither is available and for
judging their results.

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
Record them in `plugins/<plugin>/tests/triggers.tsv`, one per line -
the skill that should load (or `-` for none), a tab, the prompt, a tab, why:

```text
write-intent	The 5xx alert fired after the last deploy - capture it as an intent	An incident as the source
-	Write a PRD for SSO support	product-management:write-spec owns PRDs
```

`plugins/sdlc/tests/triggers.tsv` is the model. Point to the file from the
plugin's `TESTING.md` instead of copying the prompts into tables there.

### Run them

Each prompt in a fresh session, 3 times - the same prompt can load the skill
on one run and not the next. A prompt passes when more than half its runs
load the skill, or for `-`, when no more than half load any of the plugin's.

In Claude Code, `scripts/trigger_test.py` does all of it. Dry-run first - it
prints how many sessions the real run will start:

```bash
python3 -B <this skill's directory>/scripts/trigger_test.py \
  plugins/<plugin>/tests/triggers.tsv --plugin-dir plugins/<plugin> \
  --repo <fixture repo> [--ref <commit>] --dry-run
```

Then drop `--dry-run`. It prints PASS, FAIL or ERROR per prompt, with any
other skill that loaded instead, and exits 0 when all pass, 1 when one
fails, 3 when a run could not be judged:

| Result | Do |
|---|---|
| FAIL | Fix the description - next section |
| FAIL, "ran out of turns" | The agent explored before loading; rerun with `--max-turns 10` before blaming the description |
| `also: <other skill>` | A neighbour took the prompt; name it in a "Not for" clause, or accept it |
| ERROR, no session started | `claude` is not signed in - the user runs `claude auth login` |
| ERROR, loaded from another path | The run tested a different copy; check `--plugin-dir` |
| A "Review" list | Tool calls that succeeded; confirm each stayed inside its run's clone |

Things the script does that a hand-run loop gets wrong:

- **It tests the working tree.** `--plugin-dir` replaces the installed copy
  for each session, so an edited description is what runs. Plain `claude -p`
  tests the installed version, and the loop of editing and rerunning
  measures the old text every time.
- **It needs a fixture repository.** In an empty folder, prompts about code
  miss for want of code. Pass a small app with a `CLAUDE.md`, at a commit
  from before the change the prompts describe - a fixture that already
  holds the answer makes the agent point at it instead of loading a skill.
  Each run gets only the history up to `--ref`, so `git log --all` cannot
  find it either.
- **A run is a real session.** It has the user's connectors, permissions
  and pre-approved commands, and acts for up to `--max-turns` turns. The
  script stops a run once the expected skill loads and lists for review
  any tool call that succeeded. A prompt that writes - "add this to my daily
  note" - writes to the real place if that tool is pre-approved: block it
  with `--extra "--disallowedTools <tool>"`.

Without Claude Code headless sessions, run each prompt by hand in a fresh
session and count the `Skill` tool calls.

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
