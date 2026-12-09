---
name: new-agent-skill
description: Author and package agent skills in this repository - a SKILL.md that triggers correctly, plus the plugin manifests and marketplace entries scripts/validate.py enforces. Use when writing a new skill, scaffolding a plugin, restructuring or splitting a SKILL.md, fixing a failed validation or CI run, or when the user mentions SKILL.md, Agent Plugins, marketplace.json, .codex-plugin, or .claude-plugin. Do NOT use it to invoke an existing skill - only to author or repair one.
compatibility: Run from a checkout of the skills repository; needs python3 and uv (for uvx) to run the validators, and git plus a signed-in Claude Code CLI for the trigger tests.
---

# New Agent Skill

Turn an idea into a skill directory that does three things: fires when it
should, is worth reading when it does, and passes CI.

The job is not done when `SKILL.md` exists. It is done when Step 6 goes
green, the description has been read cold against the sibling skills, and
Step 7 has shown the skill fires and helps - or the report says plainly
that it has not been run.

## Before you write

Ask only what cannot be inferred, in one batch. In clients with structured
questions, use one prompt containing all of them:

1. **What the skill does** - the task, and what "done" looks like for it.
2. **When it should fire** - the sentences a user would actually type. This
   is the raw material for the description, and it is the hardest thing to
   reconstruct later.
3. **Which plugin** - list `plugins/*/` and offer what is actually there, or
   a new plugin. Never assume the set of plugins from memory; it grows.
4. **What it is drawn from** - a task done with an agent and the corrections
   it needed, real inputs and outputs, runbooks, review comments. A skill
   written from general knowledge comes out as general advice. With nothing
   to draw on, offer to do the task once first and write the skill from it.

**Skip any question the user already answered.** "Add a skill to python-skills
that sets up Terraform modules" answers the first three. Asking anyway costs a
round trip and tells the user you were not reading.

## Step 1 - Place it

| Situation | Location |
|---|---|
| Fits an existing plugin's theme | `plugins/<plugin>/skills/<name>/` |
| Needs a new theme or audience | New plugin - see `references/packaging.md` |
| Replaces or extends an existing skill | Edit in place; do not fork a near-copy |

Each plugin declares its own theme, so decide fit by reading rather than by
guessing: `.codex-plugin/plugin.json` holds the `shortDescription`,
`longDescription`, and `category` that a user sees at install time. If
widening that text to cover the new skill would make it vague or false, the
skill belongs in a different plugin - or a new one. A new plugin is five
files and two marketplace entries, so do not create one casually, but do not
stuff an unrelated skill into the largest existing plugin either.

The `obsidian-skills` and `python-skills` splits in this repository's
history are worked examples: each happened when the install-time text had to
describe two unrelated jobs in one sentence. The only fixed vocabulary is the
Codex `category` bucket a new plugin must pick;
`references/packaging.md` lists the current set.

Directory name rules, checked by three separate validators: lowercase letters,
digits and hyphens only, 1-64 chars, no leading, trailing, or doubled hyphen.
The directory name and the frontmatter `name` must be identical.

## Step 2 - Write the frontmatter

Exactly six keys are permitted. Anything else is an error in `skills-ref` and
a warning in `scripts/validate.py`:

| Key | Required | Rules |
|---|---|---|
| `name` | yes | Matches the directory name exactly |
| `description` | yes | Non-empty, max 1024 chars - the whole triggering surface |
| `compatibility` | no | Max 500 chars; what must exist on the machine |
| `allowed-tools` | no | Space-separated tools pre-approved to run, e.g. `Bash(git:*) Read`. Experimental; see the Gotchas entry before using it |
| `license` | no | Only if it differs from the repo's MIT |
| `metadata` | no | Map of string keys to string values - see below |

The description is the only part of the skill an agent sees before deciding
whether to load it: third person, what the skill does and the concrete
situations that should pull it in, in the words a user would type. Read
`references/writing-style.md` before drafting it.

Keep every value on one line, or continue it on an indented line. The repo's
own validator parses this frontmatter with a small hand-rolled parser, and
`>`/`|` block scalars survive it as literal `>` text in the value. An
unquoted `: ` inside a value is a YAML error - the existing skills use ` - `
where they want a colon.

`metadata` is the exception: an indented map of quoted string values.
`scripts/validate.py` reads it as one joined string and checks nothing
inside it, so only `skills-ref` catches a mistake there.

## Step 3 - Write the body

Read `references/writing-style.md`. It covers the house style these skills
share - imperative steps, a table at every real decision point, a verify
step that must go green, and a Gotchas section that holds only what an agent
would otherwise get wrong.

Two rules worth stating up front, because they are the ones that decide
whether a skill is used or skimmed:

- **Aim for under ~200 lines.** `SKILL.md` is loaded whole. Detail that is
  needed sometimes goes in `references/`, so the common path stays cheap.
- **Write what an agent gets wrong, not what it already knows.** Generic
  advice ("write clear code", "handle errors") is filler that dilutes the
  parts that matter. Every line should change an outcome.

## Step 4 - Supporting files

| Need | Put it in |
|---|---|
| Detail read only in some runs | `references/<topic>.md` |
| Deterministic work better done by code | `scripts/<name>.py` |
| Files the skill copies out verbatim, long templates | `assets/` |

Reference them by path relative to the skill directory, and say *when* to
read each one and *why* - "Read `references/configs.md` and copy the blocks
that match" beats a bare link, because an agent that does not know the payoff
will skip it. Keep references one level deep - a reference that sends the
agent to another reference is a chain it will not finish.

Before writing a script, read `references/scripts.md`: an agent runs it with
no terminal and acts on its output alone.

Never use a symlink anywhere under a plugin: `scripts/validate.py` treats any
symlink as an error, since package paths must stay inside the plugin root.

## Step 5 - Update the packaging

**Bump the plugin `version` in all three manifests.** This is not
bookkeeping - see the first entry under Gotchas. Adding a skill is a minor
bump (`1.0.0` to `1.1.0`); rewriting one in place is a patch bump; changing a
schema that existing notes or vaults already follow is a major bump.

`scripts/validate.py` enforces this: it diffs each plugin's `skills/` against
`VALIDATE_BASE_REF` (default `origin/main`) and errors when they changed but
the version did not. It skips when the base ref will not resolve, so a shallow
clone or a fresh repository does not fail - which is why CI checks out with
`fetch-depth: 0`.

A new skill can also make manifest text stale: `keywords` (identical in all
three manifests), the Codex `interface.*Description` and `defaultPrompt`
that a user reads at install time, and the layout tree in `README.MD`.
Creating a plugin, renaming one, or changing shared metadata has exact
field-sync rules - read `references/packaging.md` before touching any
manifest or marketplace file.

## Step 6 - Verify until green

Run all of them. Read each failure, fix it, run again, until every one exits
clean. These are exactly what `.github/workflows/validate.yml` runs, so a
green local run is a green CI run.

```bash
uvx check-jsonschema --schemafile https://agent-plugins.org/schemas/1.0.0/plugin.schema.json plugins/*/plugin.json
uvx check-jsonschema --schemafile https://www.schemastore.org/claude-code-marketplace.json .claude-plugin/marketplace.json
uvx check-jsonschema --schemafile https://www.schemastore.org/claude-code-plugin-manifest.json plugins/*/.claude-plugin/plugin.json
uv run --no-project --with skills-ref==0.1.1 python -m skills_ref.cli validate plugins/<plugin>/skills/<name>
python3 scripts/validate.py
```

The schema checks need network access; `scripts/validate.py` is stdlib-only
and offline, so run it first without a connection. It prints warnings to
stdout and errors to stderr, and only errors set the exit code - read the
warnings anyway: an unrecognized frontmatter key shows up there, and some
clients will ignore it.

Then do the check no validator performs: **read the description cold** beside
the descriptions of every sibling skill in the repo and answer two questions.
Which user sentences pull this skill in? Which sentences would wrongly pull
it in, or pull in a sibling instead? Fix the overlap now; a skill that never
fires is worse than no skill, and one that fires on everything is worse
still.

## Step 7 - Test that it fires and helps

The validators prove the skill is well-formed, not that it works. Two tests
do, and neither can be done by reading - `references/testing.md` has how:

- **Triggering** - 8-10 prompts that should load the skill and 8-10
  near-misses that should not, in `plugins/<plugin>/tests/triggers.tsv`.
  `scripts/trigger_test.py` runs each 3 times in fresh headless sessions
  against the working-tree copy, inside a fixture repo.
- **Output** - 2-3 realistic tasks, each run with and without the skill;
  the `skill-creator` skill automates this when installed.

Where headless `claude` cannot run or is not signed in, write the prompts
anyway and say in the report that they have not been run. Never report a
skill as triggering on the strength of the description reading well.

## Step 8 - Report

Tell the user the path, the description as written, the trigger phrases it
is meant to catch, the Step 7 results or that Step 7 has not run, and any
manifest or README text updated alongside it. Do not commit unless asked.

## Gotchas

These are the mistakes made without being told otherwise. They are specific
to this repository's validators.

- **A new skill that ships without a `version` bump is invisible to everyone
  who already installed the plugin.** Claude Code caches the extracted plugin
  under `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`. Re-adding
  the marketplace re-clones the repository, so the skill is on disk, but the
  cache key did not change and the stale payload is reused. Every validator
  passes and the skill simply does not appear. Bump `version` in all three
  manifests in the same commit.
- **`allowed-tools` can stop a skill from loading at all.** In headless
  `claude -p`, a skill that declares it was refused at the Skill call itself
  ("running the skill needs your permission"), while the same skill without
  it loaded and only the tool call it wanted was held back. Add it only for
  a tool call that must never prompt, and test a headless load first.
- **Renaming a skill means renaming the directory *and* the frontmatter
  `name`.** `skills-ref` NFKC-normalizes both before comparing, so lookalike
  Unicode names pass it - but `scripts/validate.py` compares raw strings and
  will not. Stay in ASCII.
- **Manifest rules are strict, and the messages are terse.** Shared fields
  (including `keywords` order) must be identical across the three manifests,
  the Codex `category` must equal the marketplace entry's, `skills` must be
  `./skills/`, a `[TODO:` marker is an error, and the portable `plugin.json`
  is a closed schema. `references/packaging.md` has each rule and its fix -
  read it before editing a manifest, rather than after CI fails.
- **Skill names are namespaced per plugin (`python-skills:foo`), but the
  descriptions all compete in one list.** Two skills in different plugins can
  share a name without failing validation and still confuse every agent that
  loads both. Check for a name or trigger collision across the whole repo,
  not just within the plugin.
