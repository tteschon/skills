# Testing the python-skills plugin

## Triggering

Start a fresh session for each prompt; the script does. Prompts are in
`tests/triggers.tsv`, each with why it is there.

```bash
python3 -B plugins/authoring-skills/skills/new-agent-skill/scripts/trigger_test.py \
  plugins/python-skills/tests/triggers.tsv --plugin-dir plugins/python-skills --repo plugins/python-skills/tests/fixture
```

`tests/fixture/` is a small repository: loose scripts in `tools/`, and
`billing/`, a package that is already set up with uv, ruff, pytest and ty.
The should-not prompts use `billing/` - adding a dependency, fixing a test,
upgrading ruff - because the description excludes already-configured projects.

### Results - 2026-12-09, python-skills 1.0.0

17/18 prompts passed with 3 runs each at 6 turns. All 9 should-not prompts
loaded nothing. The one miss, "make a poetry project for a FastAPI
service", loaded 1/3 at 6 turns and 2/3 at 10: the agent explores before it
loads the skill. If that matters, name poetry's job in the description.
