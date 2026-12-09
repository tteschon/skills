# Testing the authoring-skills plugin

## 1. The trigger-test script

```bash
python3 -B plugins/authoring-skills/tests/test_trigger_test.py
/usr/bin/python3 -B plugins/authoring-skills/tests/test_trigger_test.py
```

No real sessions run: a fake `claude` writes hand-made stream-json, chosen
by words in the prompt. The tests cover the prompts-file format, every
verdict (loaded, not loaded, a same-named skill in another plugin, no
session, the installed copy tested instead of `--plugin-dir`), the early
stop, the review list, and the exit codes. Run with the system Python too,
because the script promises 3.9.

Do not commit real `stream.jsonl` captures as fixtures: they list the
user's connectors, plugins and paths.

To check the script against real sessions, run the sdlc prompts. Expect
11/11 with the default 6 turns - see the last entry in `plugins/sdlc/TESTING.md`:

```bash
python3 -B plugins/authoring-skills/skills/new-agent-skill/scripts/trigger_test.py \
  plugins/sdlc/tests/triggers.tsv --plugin-dir plugins/sdlc --repo plugins/sdlc/tests/fixture
```

## 2. Triggering

Not written yet.
