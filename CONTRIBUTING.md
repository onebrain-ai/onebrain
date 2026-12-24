# Contributing to OneBrain

Thanks for your interest in contributing. This document covers how the project is structured and how to submit changes.

## What to Contribute

Good contributions include:

- New slash commands (skills)
- New background agents (focused autonomous tasks dispatched by skills)
- Improvements to existing skills — clearer instructions, better prompts, edge case handling
- Fixes to the `onebrain` CLI binary (Rust source at [`onebrain-ai/onebrain-cli`](https://github.com/onebrain-ai/onebrain-cli))
- New harness adapters (instruction file + tool-name reference for an additional AI harness)
- README and documentation improvements

## Project Structure

The plugin track ships TWO sibling trees — one per harness — both versioned together by `plugin.json`:

```text
.claude/plugins/onebrain/                Claude plugin (read by Claude Code)
├── .claude-plugin/
│   └── plugin.json                      Plugin manifest (name, version, description) — single source of truth for the plugin track
├── INSTRUCTIONS.md                      Shared agent instructions — harness-neutral core
├── references/                          Detail loaded on demand, plus harness tool maps
│   ├── session-identity.md              Startup and session-token fallbacks
│   ├── hooks.md                         How the shipped hooks work
│   ├── scheduling.md                    Schedule entries, presets, headless runs
│   ├── gemini-tools.md                  Tool name mapping for Gemini CLI
│   └── codex-tools.md                   Tool name mapping for Codex CLI
├── startup/                             Startup utilities loaded at session begin
│   └── scripts/                         Predefined shell scripts called by INSTRUCTIONS.md
│       └── open-in-obsidian.sh          Opens a vault file in the Obsidian app
├── skills/                              One directory per slash command (29 skills)
│   └── [name]/
│       ├── SKILL.md                     The skill prompt — what the AI follows when invoked
│       ├── references/                  Large content loaded on-demand (handlers, templates, procedures)
│       └── scripts/                     Predefined shell scripts called inline by the skill
└── agents/
    ├── knowledge-linker.md              Knowledge graph agent (used by /connect)
    ├── link-suggester.md                Auto-add wikilinks after note creation (no skill dispatches it yet)
    ├── tag-suggester.md                 Auto-add tags from vault vocabulary (used by /capture, /reading-notes)
    ├── inbox-classifier.md              Pre-classify inbox notes for /consolidate
    └── task-extractor.md                Extract action items from braindumps (used by /braindump)

.gemini/                                 Gemini CLI project config (read by Gemini CLI)
├── settings.json                        Declarative hooks (SessionStart, AfterAgent, AfterTool) + model.disableLoopDetection
└── commands/
    └── onebrain/                        Slash commands namespaced as /onebrain:<skill>
        └── *.toml                       One TOML per user-facing skill (29 commands; description + prompt)
```

Both trees are deployed to the user's vault by `onebrain plugin update` in a single sync step. Skills, agents, and INSTRUCTIONS live single-source-of-truth in `.claude/plugins/onebrain/`; the Gemini side references them on demand via the slash command prompts.

Key files: [plugin.json](.claude/plugins/onebrain/.claude-plugin/plugin.json) · [INSTRUCTIONS.md](.claude/plugins/onebrain/INSTRUCTIONS.md) · [.gemini/settings.json](.gemini/settings.json)

Skills are plain Markdown files. The AI reads them at runtime — no compilation or build step.

**Predefined scripts** (`startup/scripts/` and `skills/[name]/scripts/`) are shell scripts the AI calls via `bash "path/to/script.sh"` instead of writing bash inline. Use them for repeatable operations (datetime, session token detection, search index update, file opens, hook state reset) so Claude does not spend tokens re-generating the same bash logic each time. All scripts must be defensive — exit silently when conditions are not met (binary missing, variable unset, etc.).

## Multi-Harness Support

OneBrain is harness-agnostic — it ships entrypoint files for the major AI harnesses, plus a generic `AGENTS.md` for everything else. Each entrypoint loads harness-specific context before delegating to the shared `INSTRUCTIONS.md`:

| File | Harness | Loads |
|---|---|---|
| `CLAUDE.md` | Claude Code *(reference harness)* | `INSTRUCTIONS.md` directly |
| `GEMINI.md` | Gemini CLI | `references/gemini-tools.md` → `INSTRUCTIONS.md` |
| `AGENTS.md` | OpenAI Codex · Qwen Code · any AGENTS-spec harness | `references/codex-tools.md` → `INSTRUCTIONS.md` |

Users can also drive any of the above with a different LLM behind it (local via litellm/ollama proxy, or any cloud BYOK). See [README → How it works](README.md#how-it-works) for the user-facing flow.

**Keep INSTRUCTIONS.md small.** It loads in every session, so CI fails above 30,000 bytes or when it names a Claude model. Put detail that is only sometimes needed in `references/` or the skill, and leave the trigger and any safety rule inline.

**INSTRUCTIONS.md is harness-neutral** — it uses Claude Code tool names throughout. The `references/` files translate those names to each harness's equivalents.

When editing INSTRUCTIONS.md or skills, use Claude Code tool names (`Read`, `Write`, `Edit`, `Bash`, `Agent`, etc.) — the harness mapping handles translation automatically.

**Adding a new harness:** create a root entrypoint file (e.g. `MYHARNESS.md`) that points to `INSTRUCTIONS.md`, plus an optional `references/myharness-tools.md` for tool-name remapping. Update the table above and the install matrix in `README.md`.

## Skills vs Agents — When to Use Which

| | Skill | Agent |
|--|-------|-------|
| Invoked by | User (slash command or auto-route) | Another skill |
| Runs | Inline, sequential | Background or parallel |
| User interaction | Yes — can ask questions, confirm | No — autonomous, notifies only |
| Scope | Multi-step workflow | Single focused task |
| Reuse | One entry point | Can be dispatched by many skills |

**Create an agent when all of these are true:**
1. The task is self-contained and does not need user input mid-run
2. It would block the main agent for more than one step if done inline
3. It is either reusable across multiple skills, or benefits from parallel execution (e.g. classifying 10 inbox notes simultaneously)

**Keep it in the skill when:**
- The task is a single step that is already fast
- It needs user confirmation before acting
- It only makes sense in one skill's sequential flow

## Adding a New Skill

1. Create `.claude/plugins/onebrain/skills/[skill-name]/SKILL.md`
2. Add YAML frontmatter:

   ```yaml
   ---
   name: skill-name
   description: One-line description of what this skill does
   ---
   ```

   No `triggers:` field is needed. Skill routing is handled by the skill list in [INSTRUCTIONS.md](.claude/plugins/onebrain/INSTRUCTIONS.md) — register your command there (see step 4).

3. Write the skill as a numbered sequence of steps the AI should follow
4. Register the command in [INSTRUCTIONS.md](.claude/plugins/onebrain/INSTRUCTIONS.md) and [README.md](README.md) (also increment the command count in the README feature list)
5. Decide schedulability — add `schedulable: true|false` or `schedulable_with_args: true` + `required_args: [...]` to YAML frontmatter. See "Adding a Scheduled Skill" below for details.

### Long-running skills: heartbeat pattern

Skills that run more than a few seconds (multi-step workflows, batch processing) should emit progress heartbeats. Add a `## Progress reporting` section to your SKILL.md with the format:

```
→ [step N/M] <action being taken>
```

See `/research`, `/consolidate`, `/distill`, `/reorganize`, `/connect`, `/import` for reference implementations.

## Adding a Scheduled Skill

If your skill should be runnable via the OneBrain scheduler (`onebrain schedule register` / `/schedule-add` / `/schedule-once`), declare its schedulability in the skill's YAML frontmatter.

### Schedulable values

```yaml
# Skill runs without user input (e.g. /daily, /weekly, /recap):
---
schedulable: true
---

# Skill needs arguments but no user prompts (e.g. /distill, /research):
---
schedulable_with_args: true
required_args: [topic]
---

# Skill requires interactive user input (default — most skills):
---
schedulable: false
---
```

### Validation

`onebrain schedule register` reads the target skill's frontmatter at register time and rejects entries that don't meet the schedulable contract:

- `schedulable: false` → hard error
- `schedulable_with_args: true` + missing required args in onebrain.yml → hard error
- Arg value containing `"` → hard error (would break the one-shot shell wrapper)

### Headless context

Scheduled skills run via `onebrain skill run --vault {VAULT} --skill {SKILL} --harness {HARNESS}`. The session has:

- `onebrain.yml`, `MEMORY.md` and the SessionStart metadata. The rest of startup is skipped, so run `bash .claude/plugins/onebrain/hooks/memory-index.sh all`, or read `MEMORY-INDEX.md`, if the skill needs it
- Tool access per `settings.json` `permissions.allow`
- No prior conversation history
- No interactive user input

Design scheduled skills to be self-contained: read state, produce output, write to vault. Avoid AskUserQuestion calls.

### Output

A scheduled skill appends its output to `[logs_folder]/log/YYYY/MM/YYYY-MM-DD-{skill}.md` (see `skills/_shared/audit-log-format.md`). When the run ends, the CLI appends its own record to the same file: a `## HH:MM · {skill}` heading, then status, duration and the end of the output.

A failed run has `- **status:** ❌ exit N` in that record. 3 failures in a row → `/doctor` flags the schedule as CRITICAL. Automatic pausing is not implemented.

### One-shot vs recurring

Use `cron:` for recurring schedules and `at:` for one-shot fire-once-then-uninstall entries. Exactly one must be set per entry. The launchd plist for one-shot entries emits a self-delete shell wrapper that runs the skill, calls `launchctl bootout`, and deletes its own plist file.

### Don't wrap CLI tasks in skills

If you have a CLI maintenance task (e.g., `onebrain search reindex`), do NOT create a thin wrapper skill just to make it schedulable. Use command mode in `onebrain.yml` instead:

```yaml
schedule:
  - cron: "0 3 * * 0"
    command: onebrain
    args: [search, reindex]
```

Command mode matches the Claude Code hook shape — single source of pattern across event-driven (hooks) and time-driven (schedules) automation.

### Updating preset bundles

The canonical preset tier definitions live at `.claude/plugins/onebrain/skills/_shared/schedule-presets.md`. To add or modify a tier:

1. Edit `_shared/schedule-presets.md` — that file is the single source of truth.
2. Do NOT duplicate tier definitions in `/schedule-add` or `/onboarding`; both read from `_shared`.
3. Schedule entries may use skill mode (`skill: /name`) for OneBrain skills with `schedulable:` frontmatter, OR command mode (`command: binary`, `args: [...]`) for direct CLI invocations matching the Claude Code hook shape.

Reasonable cadences:
- Daily skills → 9am briefings; 6am pre-work refreshes
- Weekly workday-end (wrap work cycle) → Friday 17:00
- Weekly weekend (reflection / maintenance) → Sunday mid-day or pre-dawn
- Monthly → 1st of month 09:00 (calendar-based)

Stagger times across the day to avoid simultaneous launchd job spawns.

## Editing an Existing Skill

- Keep the frontmatter intact
- Prefer adding steps over removing them — removals can break workflows users depend on
- Test manually: open a vault, invoke the command, follow it through

## Adding a New Agent

1. Create `.claude/plugins/onebrain/agents/[agent-name].md`
2. Add YAML frontmatter:

   ```yaml
   ---
   name: Agent Display Name
   description: One-line description — what this agent does and when it runs
   color: blue
   ---
   ```

   Supported colors: `blue`, `green`, `red`, `yellow`, `purple`, `orange`.

   Optional `model`: omit it to use the session's model. Set `model: haiku` only for light agents you have compared with the session model. Codex ignores the model name but runs agents marked exactly `model: haiku` at low reasoning effort (see `references/codex-tools.md`).

3. Write the agent prompt with these sections:
   - **Input** — list every variable the agent receives
   - **Process** — numbered steps; keep it to ≤7 steps
   - **Constraints** — hard limits (max items, files it may not touch, exit conditions)

4. Dispatch the agent from the invoking skill using the Agent tool. Pass all required input as a structured prompt payload. Choose the dispatch mode:
   - `run_in_background: true` — for fire-and-forget tasks (link suggestion, tagging). The skill proceeds immediately; the agent notifies the user when done.
   - `run_in_background: false` — for tasks whose results the skill needs before continuing (classification, analysis). Launch multiple in parallel when processing a batch.

5. Add the filename to the `agents/` tree in the **Project Structure** section above.

Agents are stateless — they receive all context in the prompt payload and do not retain memory between invocations. Keep them focused on a single task.

## Adding a New Hook

Hooks run shell commands automatically when the harness performs certain actions. For Claude Code, hook configuration lives in the vault's `.claude/settings.json`; shell scripts (for PostToolUse hooks) go in `.claude/plugins/onebrain/hooks/`. For Gemini CLI, hooks live declaratively in `.gemini/settings.json` (under the `hooks` key).

OneBrain registers the same `onebrain hook` lifecycle command across every harness: Codex (`SessionStart`, `PostToolUse`, `Stop`), Claude (`SessionStart` alongside the version check and the compact memory index, plus its independent PreToolUse hooks), and Gemini (`SessionStart`, `AfterTool`, `AfterAgent`). Every plugin-shipped registration — all of Codex's and Gemini's entries, plus Claude's `SessionStart` — wraps the command in a shell-level `|| echo` fail-open fallback. Claude's own `PostToolUse` and `Stop` entries are CLI-registered directly into the vault's `.claude/settings.json` in exec form (`command:"onebrain", args:["hook"]`) and can't carry a shell `||`, so they're covered instead by the `check-cli-version.sh` SessionStart gate, which remains the user-facing messaging layer — Claude's wrapped `SessionStart` entry falls back to a bare `{}` rather than repeating the version-check message. The installed CLI selects session init, search reindex, checkpoint, or pending embedding from stdin `hook_event_name`; keep one Stop/AfterAgent entry so checkpoint work is not duplicated. Reference tables below list every event each harness supports — useful when adding new hooks or porting between harnesses.

**Claude Code hook events:**

| Event | Fires when | Can block? |
|-------|-----------|------------|
| `PreToolUse` | Before a tool call executes | Yes |
| `PostToolUse` | After a tool call succeeds | No |
| `PostToolUseFailure` | After a tool call fails | No |
| `PermissionRequest` | When a permission dialog appears | Yes |
| `UserPromptSubmit` | When user submits a prompt, before Claude processes it | Yes |
| `Stop` | When Claude finishes responding | Yes |
| `StopFailure` | When turn ends due to an API error | No |
| `SessionStart` | When a session begins or resumes | No |
| `SessionEnd` | When a session terminates | No |
| `InstructionsLoaded` | When CLAUDE.md or `.claude/rules/*.md` files are loaded | No |
| `SubagentStart` | When a subagent is spawned | No |
| `SubagentStop` | When a subagent finishes | Yes |
| `PreCompact` | Before context compaction | No |
| `PostCompact` | After context compaction completes | No |
| `Notification` | When Claude Code sends a notification | No |
| `ConfigChange` | When a configuration file changes during a session | Yes |
| `WorktreeCreate` | When a worktree is being created | Yes |
| `WorktreeRemove` | When a worktree is being removed | No |
| `TeammateIdle` | When an agent team teammate is about to go idle | Yes |
| `TaskCompleted` | When a task is being marked as completed | Yes |
| `Elicitation` | When an MCP server requests user input during a tool call | Yes |
| `ElicitationResult` | After user responds to MCP elicitation | Yes |

Most Claude hooks support a `matcher` field to filter by tool name or event subtype. `UserPromptSubmit`, `Stop`, `TeammateIdle`, `TaskCompleted`, `WorktreeCreate`, and `WorktreeRemove` fire on every occurrence and do not support matchers.

**Gemini CLI hook events:**

| Event | Fires when | Closest Claude analog |
|-------|-----------|----------------------|
| `BeforeTool` | Before a tool call executes | `PreToolUse` |
| `AfterTool` | After a tool call completes | `PostToolUse` |
| `BeforeToolSelection` | Before the model picks a tool | (none) |
| `BeforeAgent` | Before the agent loop starts | (none) |
| `AfterAgent` | After the agent loop completes | `Stop` |
| `BeforeModel` | Before each LLM request | (none) |
| `AfterModel` | After each LLM response | (none) |
| `SessionStart` | When a session starts (matcher: `startup`) | `SessionStart` |
| `SessionEnd` | When a session ends (matcher: `exit`) | (none) |
| `PreCompress` | Before chat history compression | `PreCompact` |
| `Notification` | On notification events | `Notification` |

Tool-name matchers in Gemini accept regex (e.g. `write_file|replace`) — they match Gemini's actual tool names (`read_file`, `write_file`, `replace`, `run_shell_command`, ...), NOT Claude's names (`Read`, `Write`, `Edit`, `Bash`, ...). The shared `onebrain hook` command emits `{}` on stdout for tool and unsupported events, satisfying Gemini's JSON protocol; each registration additionally wraps the command in a shell-level `|| echo '{}'` fail-open fallback so a missing or pre-3.4.25 CLI degrades to a harmless no-op instead of a blocking exit code.

**Example — checkpoint system:** OneBrain's checkpoint system uses the shared `onebrain hook` command on each harness's Stop-equivalent event to auto-save session snapshots. The CLI bridge calls `onebrain checkpoint stop` internally, tracks message count + elapsed time against configurable thresholds, and emits a `decision:block` JSON payload when a checkpoint is due. State is kept in `$TMPDIR/onebrain-{session_token}.state` (format: `count:last_ts:last_stop_nn`) so counts accumulate across responses, including across compact events.

After upgrading the plugin, start a new agent session so the lifecycle registrations are loaded. The old `codex-hook` alias is intentionally absent.

**To add a hook:**

1. Add the hook entry to the **vault's** `.claude/settings.json` under the appropriate event key. Hook commands use relative paths — Claude Code runs hooks from the vault directory as CWD.

2. For PostToolUse hooks that call a shell script, create the script in `.claude/plugins/onebrain/hooks/`. Write a single `.sh` script — it runs on macOS, Linux, and Windows (via Git Bash, which ships with Git for Windows). No `.ps1` variant is needed.

3. Make scripts defensive — they run on every matching event, so they should exit silently if there's nothing to do.

4. **Stop hooks must NOT use `"async": true`** — they inject prompts via `decision:block` written to stdout, which requires synchronous completion before Claude's next response. Async execution fires too late for prompt injection.

5. Use `/update` (or `onebrain plugin update`) to register or repair the shared `onebrain hook` lifecycle registrations automatically. The installed CLI selects checkpoint, search-reindex, or embedding behavior from each event payload.

## Memory System

### Layer Ownership

Each memory layer has designated skills. Do not write to a layer outside your skill's scope.

> Paths below use variable form — defaults are `05-agent/` for `[agent_folder]` and `07-logs/` for `[logs_folder]`. See the Configuration table in INSTRUCTIONS.md.

| Layer | Storage | Written by |
|---|---|---|
| Session logs | `[logs_folder]/` | `/wrapup` only |
| Memory files | `[agent_folder]/memory/` | `/learn`, `/recap`, `/memory-review` |
| MEMORY.md — Identity | `[agent_folder]/MEMORY.md` | `/onboarding`, manual |
| MEMORY.md — Active Projects | `[agent_folder]/MEMORY.md` | `/learn`, manual |
| MEMORY.md — Critical Behaviors | `[agent_folder]/MEMORY.md` | `/learn` only |

### Critical Behaviors Promotion Threshold

A behavior qualifies for MEMORY.md Critical Behaviors ONLY when ALL three are true:
1. Must apply every session without exception (not situational)
2. Forgetting causes high-impact failure (lost work, broken merge, etc.)
3. Cannot be inferred from context — must be explicitly remembered

If any condition fails → write to `memory/` with `type: behavioral` instead.

### Memory File Naming

- Format: `kebab-case.md` — lowercase, hyphens, no spaces
- Length: 3–5 words (e.g. `dev-workflow-superpowers.md`)
- No date prefix — creation date tracked in `created:` frontmatter
- One concept per file

### Recall Order

Skills that surface past information must search memory layers in this priority order — stop as soon as a confident answer is found:

1. `[agent_folder]/MEMORY.md` — always in context; check here first
2. `[agent_folder]/memory/` — pick relevant files by meaning from the compact memory index (`bash .claude/plugins/onebrain/hooks/memory-index.sh all` prints it), then read them; fall back to the search cascade if nothing fits
3. `[logs_folder]/` — grep session logs for past decisions and discussions

### MEMORY-INDEX.md Sync Rules

MEMORY-INDEX.md must be kept in sync at all times. Every skill that creates, updates, deprecates, or deletes a memory/ file must also update MEMORY-INDEX.md:

- Create → add row; increment `total_active`
- Deprecate → remove row; decrement `total_active`
- Delete (soft) → remove row; decrement `total_active`; move file to archive
- Update → update row Description and Type columns if changed
- After any change: set MEMORY-INDEX.md frontmatter `updated:` to today

## Vault Bootstrap

Vault setup is owned by the `onebrain` CLI binary (Rust — lives at [`onebrain-ai/onebrain-cli`](https://github.com/onebrain-ai/onebrain-cli)), **not** by shell scripts in this repo. The user flow is:

1. Install the CLI from any path — `brew install onebrain-ai/onebrain/onebrain` (macOS) or `npm install -g @onebrain-ai/cli` or direct download from [onebrain-ai/onebrain-cli/releases](https://github.com/onebrain-ai/onebrain-cli/releases/latest)
2. `onebrain init` — in a new or existing folder, writes `onebrain.yml`, scaffolds the 8 standard folders, downloads the latest plugin bundle, and registers the shared `onebrain hook` lifecycle registrations. The installed CLI selects checkpoint, search-reindex, or embedding behavior from each event payload. Aborts safely if a `onebrain.yml` already exists
3. `/onboarding` — inside the chosen harness, personalises identity + active projects

There are no `install.sh` or `install.ps1` scripts to maintain — the equivalent logic lives in the CLI's `init` and `update` commands. Bug fixes for vault bootstrap belong in the [`onebrain-ai/onebrain-cli`](https://github.com/onebrain-ai/onebrain-cli) repo, not this one.

## Pull Request Guidelines

- One logical change per PR
- Include a brief description of what changed and why
- If adding a skill, show an example interaction in the PR description
- Keep skill files readable — they're prompts, not code
- **Never commit directly to `main`** — all changes go through a PR with a worktree branch
- Update PR title and description after every new commit pushed to an open PR

## Versioning

This repo is plugin-only. Bump `plugin.json` for any vault-deployed content change.

| File | Bump when |
|---|---|
| `plugin.json` · `CHANGELOG.md` | ANY vault-deployed content changes — `.claude/plugins/onebrain/` (Claude plugin), `.gemini/` (Gemini config), or any future harness config. "Plugin" here means OneBrain content shipped to the vault, regardless of which harness reads it. |

**Bump rules**

- patch for fixes/docs
- minor for new content (skills, commands, hooks, harness configs)
- major for breaking schema changes or `requires.cli` floor bumps

The plugin has its own changelog (`CHANGELOG.md`) but no GitHub Release / git tag — `plugin.json` is the source of truth and `onebrain plugin update` reads it on every `/update` to detect drift. The OneBrain CLI is versioned and released separately at [`onebrain-ai/onebrain-cli`](https://github.com/onebrain-ai/onebrain-cli).

## Reporting Issues

Open a GitHub issue with:

- What you expected to happen
- What actually happened
- Which AI agent you were using (Claude Code, Gemini CLI, etc.)
- Relevant skill output if applicable
