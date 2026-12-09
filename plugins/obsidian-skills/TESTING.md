# Testing the obsidian-skills plugin

## Triggering

Start a fresh session for each prompt; the script does. Prompts are in
`tests/triggers.tsv`, each with why it is there.

```bash
python3 -B plugins/authoring-skills/skills/new-agent-skill/scripts/trigger_test.py \
  plugins/obsidian-skills/tests/triggers.tsv --plugin-dir plugins/obsidian-skills --repo plugins/obsidian-skills/tests/fixture \
  --extra "--disallowedTools Bash(obsidian:*)"
```

**Block the `obsidian` command.** A run is a real session with your
permissions, and prompts like "add this to today's daily note" write to a
real vault if the command is allowed. `--disallowedTools` leaves the skill
loadable and the command unrunnable.

### Results - 2026-12-09, obsidian-skills 3.0.0

17/17 prompts passed with 3 runs each at 6 turns, after a first attempt
was invalidated: six prompts "missed" because the account's usage limit
ended those sessions, which the script then counted as misses. It now
reports them as ERROR. "Add mowing the lawn to my tasks" loaded nothing,
as intended since the task manager owns it.
