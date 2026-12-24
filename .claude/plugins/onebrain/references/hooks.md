# Hooks

Background on the hooks OneBrain ships. When a hook blocks a call, its own message says what to do; read this only to explain, configure or debug one.

## Lifecycle hooks

The Stop hook asks for a checkpoint with `decision:"block"` and `reason:"NN since <context>"` once the message count (default 15) or the elapsed time (default 30 min) since the last one is reached. It is the only checkpoint signal.

All three supported harnesses route lifecycle events through the same `onebrain hook` command. Every plugin-shipped registration — all of Codex's and Gemini's entries, plus Claude's `SessionStart` — wraps that command in a shell-level `|| echo` fail-open fallback: inert once the installed CLI is 3.4.25+, degrading to a harmless stand-in payload when the CLI is missing or older. Claude's own `PostToolUse` and `Stop` entries are CLI-registered directly into the vault's `.claude/settings.json` in exec form (`command:"onebrain", args:["hook"]`) and can't carry a shell `||`, so they're covered instead by the separate `check-cli-version.sh` SessionStart gate, which remains the user-facing messaging layer — Claude's wrapped `SessionStart` entry falls back to a bare `{}` rather than repeating the version-check message. The installed CLI selects session initialization, incremental search reindexing, checkpointing, and pending embedding from the stdin `hook_event_name`; Codex has exactly one Stop registration, so checkpoint and embedding work are not duplicated. PreCompact and PostCompact are not registered: PreCompact's `decision:"block"` aborts the compact entirely (bad UX), and Claude Code's PostCompact is observational-only — its stdout cannot reach the agent. Compact events (auto or manual) are observed indirectly through the Stop hook's accumulated message count, which carries across compacts and drives the next checkpoint emission via the normal threshold logic.

After upgrading this plugin, start a new agent session so the new registrations are loaded. The old `codex-hook` alias is intentionally absent.

## Compact Memory Index (SessionStart Hook)

`hooks/memory-index.sh` turns `[agent_folder]/MEMORY-INDEX.md` into one line per memory file: its name and first three topics. Rows marked `deprecated`, `archived` or `superseded` are left out; a row with an empty or unknown status stays in. Columns are found by the header row. Topics are cut at 200 bytes per file, and rows that cannot be read are counted in the last line. It reads the index at run time, so there is no second copy to keep in sync, but a session keeps the list it was sent.

**Claude Code** runs it as three SessionStart entries (`hook 1` to `hook 3`), because output over 10,000 characters per entry is replaced by a short preview. The matcher is `startup|clear|compact`; a resumed or forked session still has the first copy, and one that started without it gets it from `all`. When three parts cannot hold the topics, they carry file names only, which `/doctor` reports.

**Codex and Gemini** get no hook entry: Codex shortens hook output at about 2,500 tokens by default, and no limit is documented for Gemini. The agent runs `memory-index.sh all` at startup instead.

The hook form prints nothing in a headless run (`ONEBRAIN_HEADLESS=1`), with `ONEBRAIN_HOOK_BYPASS=1`, or outside a vault. When memory files exist but there is no readable index, it says so in one line and points to the folder; a vault without memory yet gets one line that says that. A second table in the file is ignored unless its header has File and Status. `all`, and `check` for `/doctor`, ignore both variables and always say why there is no list.

## Vault-read Ledger Gate (PreToolUse Hook)

The plugin statically registers a PreToolUse hook (`hooks/hooks.json`, matcher `Read`, script `hooks/read-hook.sh`, 5s timeout) that gates repeat `Read` calls on vault `.md` files already delivered unchanged this session — the token-optimization "already-sent ledger" (CLI v3.4.10+, design §5b). It calls `onebrain token check <path>` and translates the CLI's exit-code protocol straight through: exit 0 = allow (first-time read, or the doc changed since it was last sent) — the Read proceeds untouched; exit 2 = deny — stdout carries a reference envelope (`{doc_path, hash, sent_earlier: true, bytes_saved, rematerialize: "onebrain search get <path> --force"}`) that the hook surfaces as the block reason. When a Read is denied this way, use the `--force` re-materialize command from the envelope instead of retrying the same Read — the content was already delivered this session and is unchanged.

This hook is separate from the shared lifecycle registrations described above: each lifecycle event runs one `onebrain hook` command, and the installed CLI selects any session, reindex, checkpoint, or embedding work from `hook_event_name`. The Ledger Gate ships statically in this plugin's `hooks/hooks.json` and is always *present* once the plugin loads; what's conditional is its *behavior*, not its registration.

**Default: OFF.** The gate is active only when the vault's `onebrain.yml` sets `token_optimization.read_hook: ledger` (default `off`). Since v3.3.1 the hook script itself resolves the config with a cheap grep (walk up to the vault root) and, when `read_hook` is not `ledger`, allows the Read **without spawning `onebrain` at all** — so an off vault pays a grep, not a subprocess, per read. When `ledger` is set (or the config can't be resolved) it falls through to `onebrain token check`, which stays the source of truth for the verdict. (True dynamic registration — not registering the hook when off — is a planned v3.4.11 CLI+plugin follow-up.)

**Three ways it stays harmless:**
1. **Off by default** — `read_hook: off` (or absent) means the script short-circuits to an instant allow with no `onebrain` subprocess.
2. **`ONEBRAIN_HOOK_BYPASS=1`** — set this env var to skip the hook entirely for the session, regardless of onebrain.yml. (This variable disables both PreToolUse hooks — this Ledger Gate and the Search Cascade Grep Gate below — and the compact memory index.)
3. **Fail-open** — a missing or too-old `onebrain` CLI, a missing `jq`, a non-`.md` path, malformed hook input, the 5s hook timeout, or any exit code other than 0/2 all resolve to "allow, do nothing." The hook only ever blocks on a genuine repeat-send verdict from the CLI — never on its own trouble.

## Search Cascade Grep Gate (PreToolUse Hook)

The plugin statically registers a second PreToolUse hook (`hooks/hooks.json`, matcher `Grep`, script `hooks/grep-gate.sh`, 5s timeout) that enforces the search cascade (see Search Strategy in `INSTRUCTIONS.md` and `skills/startup/SEARCH.md`): a Grep that looks like a vault CONTENT search — targeting the vault's content folders (inbox/projects/areas/knowledge/resources, resolved from `onebrain.yml` `folders:` when readable, defaults otherwise), sweeping `.md` content, with a non-structural pattern — is blocked with an agent-facing reason (stderr, exit 2) telling the agent to route through `mcp__plugin_onebrain_search__query` first. The block reason is never shown to the user.

**What it never blocks:** structural patterns (task-line scans, frontmatter anchors and `<key>: value` field lookups, YAML list anchors, wikilink scans — literal or escaped, date/checkpoint filename patterns, exact code identifiers), a `path` pointing at a single existing file (known-file greps are blessed by SEARCH.md's decision table), anything outside the content folders, and non-`.md` targets.

**Escape hatch:** after a genuine MCP miss, append the alternation branch `|mcp-miss` to the Grep pattern (per SEARCH.md cascade step 3) — the hook allows it through on a plain substring match.

**Ways it stays harmless:**
1. **Search-disabled vaults are exempt** — when the resolved `onebrain.yml` has no `search.collection` (and no legacy top-level `qmd_collection`), the search MCP doesn't exist for that vault, so the hook allows everything. Same when no config file can be found at all.
2. **`ONEBRAIN_HOOK_BYPASS=1`** — the same env var that disables the Ledger Gate also skips this hook entirely for the session.
3. **Fail-open** — a missing `jq`, malformed hook input, an empty pattern, an unresolvable config, or the 5s hook timeout all resolve to "allow, do nothing." The hook only ever blocks when every gate condition is affirmatively met — never on its own trouble.
