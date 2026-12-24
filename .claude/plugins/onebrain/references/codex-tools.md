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
| `/skill` in shared docs | Invoke as `$onebrain:skill` on Codex; `/skill` on Claude; `/onebrain:skill` on Gemini, only for skills listed in `.gemini/commands/onebrain/` |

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
metadata is absent, also use the Codex fallback in `.claude/plugins/onebrain/references/session-identity.md`,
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

1. Find the agent prompt in `.claude/plugins/onebrain/agents/[name].md`. Some dispatches have no agent file (`/import` workers, checkpoint writers): write the message from the instructions that dispatch them, naming the skill section and reference files the sub-agent must read, and adding the resolved folders, the safety rules and any conversation context it needs
2. Fill any template variables. The sub-agent starts without this chat's history, so include every input the prompt lists
3. Run: `spawn_agent(task_name="[agent_name]_[NN]", fork_turns="none", message="Your task is to perform the following.\n\n<agent-instructions>\n[filled prompt]\n</agent-instructions>\n\nExecute now.")`. `task_name` takes lowercase letters, digits and underscores, and must be unique in the chat: Codex rejects a name already used. Number them, e.g. `inbox_classifier_01`, `inbox_classifier_02`
4. If the agent file's frontmatter says `model: haiku`, also pass `reasoning_effort="low"`. `haiku` is a Claude model name: never pass it as `model`, and leave `model` unset so the sub-agent uses the session's model. For other agents, leave `reasoning_effort` unset too
5. Use `wait_agent` when the result is required. Codex has no `close_agent` step.

The parameters can differ between Codex models. Follow the ones your own `spawn_agent` tool lists: leave out any it does not have, and start the sub-agent without chat history if it offers a way to.

## TodoWrite → not needed

OneBrain does not use `TodoWrite` for session tracking. Task items are written directly to vault markdown files using Obsidian task syntax (`- [ ] Task 📅 YYYY-MM-DD`).
