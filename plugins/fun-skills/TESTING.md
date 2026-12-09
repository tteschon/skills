# Testing the fun-skills plugin

## Triggering

Start a fresh session for each prompt; the script does. Prompts are in
`tests/triggers.tsv`, each with why it is there.

```bash
python3 -B plugins/authoring-skills/skills/new-agent-skill/scripts/trigger_test.py \
  plugins/fun-skills/tests/triggers.tsv --plugin-dir plugins/fun-skills --repo plugins/fun-skills/tests/fixture
```

### Results - 2026-12-09, fun-skills 1.0.0

16/16 prompts passed with 3 runs each at 6 turns. "Make me printable
templates for a cardboard marble run" loaded 2/3, the weakest of the
should-load prompts: it names neither the tool nor "cut out". The
should-not prompts were near-misses (a sewing pattern, a printable
invitation, a floor plan) and none loaded the skill; the floor-plan prompt
went to other skills once each.
