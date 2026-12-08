# Scripts for agents to run

Read this before writing anything under `scripts/`. A script in a skill is
run by an agent in a non-interactive shell, usually from the user's project
directory, and the agent decides what to do next from stdout, stderr and the
exit code alone. Most mistakes come from writing it for a person at a
terminal instead.

## How the skill calls it

The agent's working directory is the user's project, not the skill. Name the
script by the skill's directory, as the existing skills do:

```bash
# WRONG - resolves against the user's project, where no scripts/ exists
python3 scripts/check_log.py events.csv

# CORRECT
python3 <this skill's directory>/scripts/check_log.py events.csv
```

Say in `SKILL.md` exactly what to pass and what each outcome means - a table
of results and what to do about each beats prose. `build-event-log` Step 4
is the model: one command, then PASS, WARN or FAIL with the action for each.

## Dependencies

| The script needs | Do |
|---|---|
| Only the standard library | Run it with `python3`; state the minimum version in `compatibility` and test on the oldest one you promise |
| Third-party packages | Declare them inline with a PEP 723 block and run it with `uv run`; name uv in `compatibility` |

```python
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6,<7"]
# ///
```

`uv run <this skill's directory>/scripts/x.py` builds an isolated environment
from that block, so nothing is installed into the user's project. Never tell
the agent to `pip install` - it lands in whatever environment is active.

## Input and output

- **No prompts.** Anything that waits on stdin for a person hangs the agent
  until it times out. Take everything as arguments or flags, and when one is
  missing, exit with a message naming the flag and an example.
- **`--help` that teaches the interface.** It is how an agent recovers after
  guessing a flag wrong. `argparse` with a one-line description and an
  example is enough.
- **Errors that say what to do.** "FAIL single-event cases - every case has
  one row; the case id is too fine, or this is current state" gets fixed on
  the next turn. "Error: invalid input" costs a turn of guessing.
- **Data on stdout, diagnostics on stderr.** The agent can then pipe or parse
  the data without stripping progress noise out of it.
- **Exit codes that differ by failure, documented in the docstring.**
  `check_log.py` exits 1 on any FAIL and 0 otherwise, WARNs included;
  argparse already exits 2 on a usage error. A check that fails must exit
  non-zero, or the skill's verify step passes on a failure.
- **Bounded output.** Harnesses truncate long tool output, often somewhere
  past 10-30K characters, and the cut is silent. Print a summary by default
  and offer a flag for the rest.

## Gotchas

- **Run a plugin's scripts and tests with `python3 -B` while working in this
  repo.** Without it Python writes `__pycache__/` beside the script, inside
  the plugin, and nothing ignores it.
- **Two skills that need the same script each get a copy.** A skill can be
  installed on its own, so a path into a sibling skill breaks, and symlinks
  fail `scripts/validate.py`. Keep the copies byte-identical and add a test
  that compares them, so an edit to one cannot quietly skip the others.
- **Test the script, not just the skill.** Put unit tests under the plugin's
  `tests/` with small fixtures, and list the command in its `TESTING.md`.
  `agent-performance` and `weather` both follow this layout.
