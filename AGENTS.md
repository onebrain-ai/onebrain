<!-- onebrain:startup:begin -->
## Required startup — before the first response

Before the first substantive reply, including greetings and answers
about your name, load the OneBrain startup context:

1. Read `.claude/plugins/onebrain/references/codex-tools.md`.
2. Read `.claude/plugins/onebrain/INSTRUCTIONS.md`.
3. Read `onebrain.yml` and resolve the configured agent folder.
4. Load `<agent_folder>/MEMORY.md`, including Identity & Personality.

Do these in order: the agent folder must be known before reading MEMORY.md.
They count as the config and memory reads in INSTRUCTIONS.md Step 1; do not
repeat them. Use context already delivered by the current session's trusted startup
hook when it supplies the same material. Read anything still missing.
If `onebrain.yml` is missing, try the legacy `vault.yml`, then use the
defaults in INSTRUCTIONS.md (`05-agent`). Do not assume `@file` imports
expand. If INSTRUCTIONS.md or MEMORY.md cannot be read, state that startup
context is incomplete.
Brief operational progress updates may precede these reads; do not
present a default identity as the configured vault identity.
<!-- onebrain:startup:end -->

# OneBrain — Codex CLI

OneBrain is a personal AI OS built on a plain-Markdown vault — use its built-in web UI. INSTRUCTIONS.md is written using Claude Code
tool names — the mapping below translates them to Codex CLI equivalents and explains
how to dispatch sub-agents for skills that require parallel execution.

## Load Order

1. **Tool mapping** — translates Claude Code tool names to Codex CLI equivalents, and maps `Agent` dispatch to `spawn_agent`
2. **Shared agent instructions** — vault structure, skills, session behavior, and personality

## Tool Name Mapping

@.claude/plugins/onebrain/references/codex-tools.md

Read `.claude/plugins/onebrain/references/codex-tools.md` completely before
using any OneBrain workflow. The `@` line above is documentation, not a
guarantee that the Codex host expands file imports.

## Agent Instructions

@.claude/plugins/onebrain/INSTRUCTIONS.md

Then read `.claude/plugins/onebrain/INSTRUCTIONS.md` completely and apply its
vault configuration and session rules. Do not rely on `@file` expansion alone.
