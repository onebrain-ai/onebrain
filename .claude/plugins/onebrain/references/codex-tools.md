# Codex Tool Mapping

Skills and INSTRUCTIONS.md use Claude Code tool names. When you encounter these, use the Codex equivalent:

| INSTRUCTIONS references | Codex equivalent |
|---|---|
| `Read`, `Write`, `Edit` | Use native file tools |
| `Bash` (run commands) | Use native shell tools |
| `Glob`, `Grep` | Use native search tools |
| `WebSearch`, `WebFetch` | Use native web tools |
| `AskUserQuestion` | Use the structured user-input tool when available; otherwise ask conversationally |
| `Skill` (invoke a skill) | Skills load natively — follow instructions directly |
| `Agent` (dispatch sub-agent) | `spawn_agent`, then `wait_agent` when the result is required — see below |
| `mcp__plugin_onebrain_search__*` | Use the matching search MCP tools when they appear in the capability/tool list; otherwise use the documented native fallback |
| `/skill` in shared docs | Invoke as `$onebrain:skill` on Codex; keep `/skill` on Claude/Gemini |

## Startup delivery and diagnosis

Codex Desktop and the interactive Codex CLI load native plugin hooks through
their own host configuration and trust interface. A local plugin manifest,
SessionStart registration, or stored trust entry proves configuration only;
it does not prove that this chat received context. Use the active host's plugin
inspector and hook/trust UI when available. Check that host's help first: the
Desktop runtime and terminal CLI may be different versions, and their supported
inspection surfaces may differ. Changed hooks may require renewed trust and a
new task before they run. Diagnosis does not approve hooks or repair global
marketplace configuration.

For headless Codex runs, `onebrain skill run --harness codex` launches
`codex exec` with `ONEBRAIN_HEADLESS=1`. When SessionStart metadata is delivered,
`headless: true` suppresses the greeting and optional startup scans. Neither
that environment flag nor a direct `codex exec` invocation proves that native
hooks supplied context; delivery still depends on the active host.

Hook metadata (session token, executable path) does not include the vault
identity. Unless the identity itself was delivered, read it before the first
substantive reply: resolve the agent folder from `onebrain.yml` (then legacy
`vault.yml`, then the `05-agent` default), then read its `MEMORY.md`. If hook
metadata is absent, also use the Codex fallback in `INSTRUCTIONS.md` Step 1,
keep checkpoint/wrapup writes disabled, and say so once. Retain an injected
executable and session token exactly as given.

A run is headless when the metadata says `headless: true` or the environment has
`ONEBRAIN_HEADLESS=1`, even if no metadata arrived. Then skip the greeting,
startup status, and missing-metadata notice, and go straight to the skill.

## Sub-agent dispatch

Enable multi-agent support in `~/.codex/config.toml`:

```toml
[features]
multi_agent = true
```

When INSTRUCTIONS or a skill dispatches an agent (inbox-classifier, tag-suggester, etc.):

1. Find the agent prompt in `.claude/plugins/onebrain/agents/[name].md`
2. Fill any template variables
3. Run: `spawn_agent(agent_type="worker", message="Your task is to perform the following.\n\n<agent-instructions>\n[filled prompt]\n</agent-instructions>\n\nExecute now.")`
4. Use `wait_agent` when the result is required. Codex has no `close_agent` step.

## TodoWrite → not needed

OneBrain does not use `TodoWrite` for session tracking. Task items are written directly to vault markdown files using Obsidian task syntax (`- [ ] Task 📅 YYYY-MM-DD`).
