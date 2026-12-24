# Startup and Session Identity: Fallbacks

Read this only when SessionStart metadata is missing or incomplete, a startup command fails, or the session token is gone from context (for example after a compact). The normal path is in `INSTRUCTIONS.md`.

## What the session token is

A chat-unique identifier. On all harnesses the shared `onebrain hook` bridge supplies it in the SessionStart metadata, with the exact CLI executable to use. Checkpoints and session logs are filed under it, so a wrong token mixes two chats together. Never mint, guess or substitute one.

## Part of the metadata missing at startup

If a token or the executable was injected, keep it and do not run `session init`: it would reset the checkpoint cadence. Fill only what is missing:

- `search_unembedded`: use the legacy `qmd_unembedded` if present, else treat it as `null`.
- `headless`: `true` when the environment has `ONEBRAIN_HEADLESS=1`, else `false`.
- `DATETIME`: `date '+%a · %d %b %Y · %H:%M'`.
- Executable, on every harness, now or later in the session: resolve `onebrain` once and keep that path. An injected token stays authoritative.
- Token: follow "Token missing" below.

## All metadata missing at startup

- **Fallback when no injected context exists — Claude:** if `CLAUDE_CODE_SESSION_ID` is empty, use the Gemini and Codex fallback below instead. Otherwise resolve the executable once, then recover identity via the hook's own derivation layer: POSIX `ONEBRAIN_HOOK_SESSION_ID="$CLAUDE_CODE_SESSION_ID" "{resolved executable}" session init --json` (PowerShell: `$env:ONEBRAIN_HOOK_SESSION_ID = $env:CLAUDE_CODE_SESSION_ID; & "{resolved executable}" session init --json`); preserve that exact executable for every later CLI call in this chat. This is the Step 1 startup path — `session init` is correct here because its state-clean side effect (resetting the Stop-hook cadence file) is exactly what a fresh session needs, and the fallback needs the full startup metadata `session init` returns. `ONEBRAIN_HOOK_SESSION_ID` is the resolver's top-priority layer and applies the same sha256[..16] derivation the Stop hook applies to `CLAUDE_CODE_SESSION_ID`, so the recovered `session_token` provably equals the one the Stop hook increments — authoritative for checkpoint and wrapup writes.
- **Fallback when no injected context exists — Gemini and Codex:** resolve the executable once and run `"{resolved executable}" session init --json`; preserve that exact fallback executable for later non-identity CLI calls. Treat its result as startup display metadata only, not proof that its `session_token` identifies this chat — Gemini has no harness-session env var in the resolver, and a terminal- or process-derived fallback token is not chat-unique on Codex either. Do not store that value as `session_token`: leave it unset and keep checkpoint and wrapup writes disabled for the whole session; never substitute a terminal, process, or manually generated token for an injected token.

Metadata JSON shape: `{"datetime":"Ddd · DD Mon YYYY · HH:MM","session_token":"XXXXX","search_unembedded":N|null,"qmd_unembedded":N|null,"headless":true|false}`.

- `--json` is required on CLI v3.1+, where the default output is text. The v3.0 alias `onebrain session-init` still works.
- `search_unembedded` is the canonical key (CLI v3.4.5+). If it is absent, read the legacy `qmd_unembedded`.
- `headless` is absent on older CLIs. `ONEBRAIN_HEADLESS=1` in the environment makes it `true` whatever the JSON says; otherwise treat absent as `false`.

If the fallback command also fails or is unavailable: use `date '+%a · %d %b %Y · %H:%M'` for `DATETIME`, treat `search_unembedded` as `null` and `headless` as `false` (`true` when the environment has `ONEBRAIN_HEADLESS=1`), leave `session_token` unset, and keep checkpoint and wrapup writes disabled.

## Token missing

At startup or later, for example after a compact.

- **Claude:** if `CLAUDE_CODE_SESSION_ID` is empty, do not recover: the CLI would fall back to a terminal or process id that chats can share. Otherwise resolve the executable if you do not hold it, run `ONEBRAIN_HOOK_SESSION_ID="$CLAUDE_CODE_SESSION_ID" "{resolved executable}" session token --json` and read `session_token`. Use `session token`, not `session init`: `session init` deletes the Stop-hook cadence state file, while `session token` only resolves. Both use the derivation the Stop hook uses, so the result is as authoritative as an injected token.
- **Gemini and Codex:** do not resolve a replacement from terminal, process or day state. Nothing else proves chat identity there: Gemini has no harness-session variable in the resolver, and Codex terminal fallbacks mix chats. Leave `session_token` unset; checkpoint and wrapup writes stay disabled.
- If resolution fails, abort the checkpoint silently.

## Startup command fallbacks

- **`task list` fails or is unknown (older CLI):** retry once without `--limit`. Then run the Grep tool twice, on `[projects_folder]` and on `[inbox_folder]`, with pattern `- \[ \] .*📅 [0-9]{4}-[0-9]{2}-[0-9]{2}` and `output_mode: "content"`; combine and keep dates ≤ today. This also shows task lines inside code fences.
- **Orphan checkpoints, when the CLI call fails or there is no authoritative token:** without a token, skip the CLI call. If `[logs_folder]/checkpoint/` exists, glob `[logs_folder]/checkpoint/*-checkpoint-*.md`; else glob `[logs_folder]/**/*-checkpoint-*.md` (pre-v2.4.0 layout). Discard files dated today. Discard every file of a token whose newest file, whatever its date, was modified within the last 60 minutes or twice `checkpoint.minutes` from `onebrain.yml`, whichever is longer: that chat may still be open. Discard files whose date has a session log that was not auto-saved (`[logs_folder]/session/YYYY/MM/`, or `[logs_folder]/YYYY/MM/` before v2.4.0). If you hold a token, also discard files that carry it: they belong to this chat. Count distinct session tokens among the rest.
- The v3.0 alias `onebrain orphan-scan` still works; `onebrain plugin update` rewrites it.
