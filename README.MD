> **Note:** This is a public repository to share some of my AI agent skills.

[![Install the tteschon skills pack from skills.sh](https://img.shields.io/badge/skills.sh-install%20pack-000000?logo=vercel&logoColor=white)](https://www.skills.sh/p/k9F32rDgRDOqfsd3)

# Skills

> Skills are reusable capabilities for AI agents. They provide procedural knowledge that helps agents accomplish specific tasks more effectively. Skills can include code generation patterns, domain expertise, tool integrations, and more.

The skills in this repository follow the open source [agent skills format](http://agentskills.io/specification), and they are packaged as [Agent Plugins 1.0](https://agent-plugins.org/specification) plugins.

## Layout

```
.agents/plugins/marketplace.json       # Codex marketplace
.claude-plugin/marketplace.json        # Claude Code marketplace
plugins/
├── agent-performance/     # What Claude Code agents cost, and how they perform
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   ├── tests/
│   └── skills/agent-cost/
├── authoring-skills/      # Authoring and packaging agent skills
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   ├── tests/
│   └── skills/new-agent-skill/
├── fun-skills/            # Fun and creative agent skills
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   ├── tests/
│   └── skills/chompsaw-project-designer/
├── obsidian-skills/       # Working in an Obsidian vault
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   ├── tests/
│   └── skills/obsidian-cli/
├── process-mining/        # Process mining event logs with the pmx CLI
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   └── skills/
│       ├── build-event-log/
│       └── pmx-process-mining/
├── python-skills/         # Python projects and their toolchain
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   ├── tests/
│   └── skills/new-python-project/
├── sdlc/                  # A change from intent.md to spec.md to plan.md, then its review
│   ├── plugin.json
│   ├── .codex-plugin/plugin.json
│   ├── .claude-plugin/plugin.json
│   ├── TESTING.md
│   ├── tests/
│   └── skills/
│       ├── write-intent/
│       ├── write-spec/
│       ├── write-plan/
│       └── review-build/
└── weather/               # US weather from the National Weather Service
    ├── plugin.json
    ├── .codex-plugin/plugin.json
    ├── .claude-plugin/plugin.json
    ├── TESTING.md
    ├── tests/
    └── skills/us-weather/
```

Each plugin keeps a portable Agent Plugins manifest at its root plus native
Codex and Claude Code manifests for their respective install surfaces.

## Codex

Add this repository as a Codex marketplace:

```bash
codex plugin marketplace add tteschon/skills
```

Then install any or all of the plugins:

```bash
codex plugin add agent-performance@tteschon-agent-skills
codex plugin add authoring-skills@tteschon-agent-skills
codex plugin add fun-skills@tteschon-agent-skills
codex plugin add obsidian-skills@tteschon-agent-skills
codex plugin add process-mining@tteschon-agent-skills
codex plugin add python-skills@tteschon-agent-skills
codex plugin add sdlc@tteschon-agent-skills
codex plugin add weather@tteschon-agent-skills
```

Start a new Codex session after installation so the bundled skills are loaded.

## Claude Code

You can register this repository as a Claude Code Plugin marketplace by running the following command in Claude Code:

```
/plugin marketplace add tteschon/skills
```

Then, to install a specific set of skills:

1. Select `Browse and install plugins`
2. Select `tteschon-agent-skills`
3. Select the plugin you want
4. Select `Install now`

Alternatively, directly install a Plugin via:

```
/plugin install agent-performance@tteschon-agent-skills
/plugin install authoring-skills@tteschon-agent-skills
/plugin install fun-skills@tteschon-agent-skills
/plugin install obsidian-skills@tteschon-agent-skills
/plugin install process-mining@tteschon-agent-skills
/plugin install python-skills@tteschon-agent-skills
/plugin install sdlc@tteschon-agent-skills
/plugin install weather@tteschon-agent-skills
```

## Other agents

Every directory under `plugins/` is a self-contained [Agent Plugins 1.0](https://agent-plugins.org/specification) package, so any client that supports the spec can load one straight from a clone:

```
git clone https://github.com/tteschon/skills
```
Then point your agent at `skills/plugins/<plugin>` using its own plugin-install command.

## Validation

```
python3 scripts/validate.py
```
Checks each plugin against the Agent Plugins 1.0 manifest rules, validates the
Codex and Claude Code manifests and marketplaces, keeps shared metadata in
agreement, and validates every `SKILL.md` against the Agent Skills format. Runs
on every push via [.github/workflows/validate.yml](.github/workflows/validate.yml),
which additionally checks the Claude Code marketplace and plugin manifests
against their published Schemastore schemas.

## License

[MIT](LICENSE)
