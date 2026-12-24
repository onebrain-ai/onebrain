# Scheduling

## Which tool to use

OneBrain provides scheduling via OS-level cron (launchd on macOS). It is configured in `onebrain.yml` `schedule:` block, not invoked via slash. This is distinct from Claude Code's built-in `/loop` and `/schedule` commands.

| Tool | Use case | Runtime |
|------|---------|---------|
| Claude Code `/loop` | Active polling within current session | In-session, ephemeral |
| Claude Code `/schedule` | Remote agent runs without your machine on | Anthropic-hosted (cloud) |
| **OneBrain scheduler** | Auto-run OneBrain skill on local machine, writing to vault | Local OS scheduler (launchd) |

Use the OneBrain scheduler for: `/daily` morning brief, `/weekly` Friday review, `/recap` Sunday digest, `/doctor` weekly health check — anything that should fire on a recurring local schedule and write its output back to the vault.

For interactive setup:
- `/schedule-add` — recurring schedule wizard
- `/schedule-once` — one-shot wizard (fire once at a specific datetime, then auto-uninstall)
- `/schedule-list` — show all scheduled entries
- `/schedule-remove` — remove an entry

For manual config: edit `onebrain.yml` `schedule:` block + run `onebrain schedule register`.

## Skill mode vs command mode

`onebrain.yml` `schedule:` entries support two coexisting modes:

- **Skill mode** (`skill: /daily`) — invokes a OneBrain skill via the selected headless harness. Optional `harness: claude|gemini|codex` selects it per entry; omission remains `claude` for compatibility. Args use map form: `args: { key: value }` (emitted as `--key=value` flags). Requires the skill's frontmatter to declare `schedulable: true` (or `schedulable_with_args: true` with `required_args`).
- **Command mode** (`command: onebrain`) — invokes any CLI binary directly using the same `command + args[]` shape as Claude Code hooks (`settings.json`). Args use string array: `args: [arg1, arg2]` (positional argv). No frontmatter validation; trust model matches hooks.

`harness` is invalid on command-mode entries.

Example:

```yaml
schedule:
  - cron: "0 9 * * *"
    skill: /daily
    harness: codex
  - cron: "0 9 * * *"
    skill: /search
    args:
      query: open-decisions
  - cron: "0 3 * * 0"
    command: onebrain
    args: [search, reindex]
  - cron: "0 5 * * *"
    command: rsync
    args: [-av, /vault, /backup]
```

Use skill mode for OneBrain workflows. Use command mode for CLI maintenance and generic binaries that don't have (or don't need) a skill wrapper.

**Adding entries:** the `/schedule-add` wizard targets skill mode only. To add a command-mode entry, edit `onebrain.yml` directly and re-run `onebrain schedule register`. The `/schedule-list` and `/schedule-remove` skills handle both modes transparently.

## Presets

New users and fresh vaults can install a maintenance preset in one decision. Three opinionated tier bundles plus a custom escape hatch are defined in `.claude/plugins/onebrain/skills/_shared/schedule-presets.md`:

- **Minimal** — `/daily` 09:00 (1 entry)
- **Essentials (Recommended)** — `/daily` 09:00 + `/weekly` Friday 17:00 + `/recap` Sunday 12:00 (3 entries)
- **Maintenance Plus** — Essentials + `/doctor` monthly + `/tasks` daily 06:00 + `onebrain search reindex` Sunday 03:00 (6 entries; includes 1 command-mode entry)
- **Custom** — drops into the `/schedule-add` wizard

Presets surface automatically:
- In `/onboarding` after agent identity setup (default = Essentials)
- In `/schedule-add` Step 0 when `onebrain.yml` has no existing `schedule:` entries

Users with a populated `schedule:` block never see the preset prompt — preset selection is strictly first-run.

## Headless invocation

Scheduled skills run via `onebrain skill run --vault {VAULT} --skill /daily --harness {HARNESS} [--arg key=value ...]`. Claude/Gemini receive slash-style prompts; Codex receives `$onebrain:daily [args]` through `codex exec`. The selected harness invokes the shared `onebrain hook` command for SessionStart, tool-completion, and Stop-equivalent lifecycle events.

The scheduler artifacts emitted by `onebrain schedule register` always point at the local `onebrain` binary. Harness binaries are resolved inside that process; override with `CLAUDE_BIN`, `GEMINI_BIN`, or `CODEX_BIN` when needed.

Headless sessions have no prior conversation history — each invocation is fresh. Memory access is via filesystem only.

Skill arguments declared in `onebrain.yml` (`args: { query: open-decisions }`) are appended as `key=value` prompt tokens for all harnesses.

Permissions: scheduler runs with pre-allowed tools in `.claude/settings.json` `permissions.allow`. Avoid `--dangerously-skip-permissions` except for verified-safe contexts.

Error recovery: every skill run, failed or not, appends a record to `[logs_folder]/log/YYYY/MM/YYYY-MM-DD-{skill}.md` with `- **status:** ✅ ok` or `- **status:** ❌ exit N`. Session startup warns when a skill's newest run since yesterday failed; 3 consecutive failures → `/doctor` flags it as CRITICAL. Command-mode entries leave no record; `/doctor` asks the OS scheduler about those. Manual recovery (planned): create a `.paused` marker file; resume via `onebrain schedule register --resume <skill>`. (Note: auto-pause-on-failure is not yet implemented; the CLI only honors the marker if a future hook or manual action creates it.)

One-shot entries (those with `at:` instead of `cron:`) fire once, then the launchd plist self-deletes via an embedded shell wrapper. If the plist remains on disk after its timestamp passed, `/doctor` flags it as an expired one-shot to clean up.
