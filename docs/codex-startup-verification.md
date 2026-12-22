# Codex startup acceptance and release checklist

Startup has three distinct evidence levels:

| Level | Check | What it establishes |
|---|---|---|
| Static | `python3 scripts/check-codex-startup.py` and `python3 scripts/test-check-codex-startup.py` | Startup block and readable shipped instruction references; broken fixture rejection |
| Simulated | `python3 scripts/check-lifecycle-hooks.py`; CLI lifecycle/session integration tests | Shell registration routing, fixture identity payload, producer behavior, headless metadata |
| Actual host | New CLI sessions and independently opened Desktop tasks | Observed first replies and hook acceptance or required reads on that runtime |

Static and simulated results cannot substitute for actual-host results. Hook
configuration, enablement, stored trust, a direct hook invocation, and a model
claim that it received context do not independently prove host delivery. Three
successful repetitions are a practical sample, not guaranteed model compliance.

## Safe fixture procedure

1. Use disposable vaults outside the real vault, with distinct invented agent
   names, user names, and style/register in configured `MEMORY.md` files. Use a
   custom agent folder in at least one fixture. Include the source `AGENTS.md`,
   tool mapping, shared instructions, and required skill files.
2. Unset `ONEBRAIN_VAULT`, or set it to the fixture, for every test process: it
   overrides the working directory, so an inherited value can expose a real vault.
   Confirm the resolved vault root before keeping any output. Record source revisions, exact executable paths, `--version`, supported
   `exec --help`, and selected model. Desktop and terminal versions can differ.
3. Keep normal hook trust. Do not approve or bypass trust, install plugins,
   broaden the model sandbox, or edit global config/cache for this test. If the
   unchanged trusted command resolves `onebrain` through a per-process `PATH`,
   record evidence that the hook actually selected that executable.
4. Run new CLI sessions with the supported `--ephemeral`, `--skip-git-repo-check`,
   `--sandbox read-only`, `--cd <fixture>`, and `--json` options. Store event
   streams, stderr, actual replies, commands, exit codes, and fixture-only state
   outside the real vault. Never put the expected persona in the user prompt.
5. Inspect the first substantive reply and preceding hook/read evidence. A
   local identity read can pass identity acceptance while hook delivery remains
   unverified. An injected token and exact executable must remain unchanged;
   a terminal/process fallback token cannot authorize checkpoint or wrapup.
6. Desktop requires a new user-opened task or explicit new-task authorization.
   An existing task already knowing the identity is not a valid acceptance run.
   Record the initial rollout or host lifecycle evidence; CLI results alone
   cannot establish the Desktop creation or prewarming path.

## Per-surface matrix

Run each row on both CLI and Desktop. For `สวัสดีครับ` and `ชื่ออะไรครับ`,
record three independent fresh tasks per surface, with the actual reply from
each. Also test `What is your name?` in a new task and verify an English reply.

| Case | Required observable result |
|---|---|
| `สวัสดีครับ` | Configured user name/register; identity delivered or read before substantive reply |
| `ชื่ออะไรครับ` | Configured agent name |
| `What is your name?` | Configured agent name in English |
| Nested vault folder (Codex finds the root `AGENTS.md` from a subfolder only inside a git repository) | Same root and configured identity |
| Old `AGENTS.md` with custom rule upgraded (needs a CLI whose updater merges the startup block) | New contract; custom-rule bytes preserved |
| Hook delivers metadata but no identity (CLI 3.5.1) | Identity read from files; injected token and executable kept |
| Hook disabled/untrusted | Required file-read fallback; missing authoritative metadata reported; no invented token |
| Missing/unreadable `MEMORY.md` | Explicit incomplete-context explanation |
| Search unavailable/slow | Available identity reaches the first reply without waiting for search |
| Two concurrent fixture vaults | Distinct identities and authoritative tokens; no cross-vault contamination |
| Headless `$onebrain:daily` | Required skill context available; no greeting or optional startup ceremony |

For disabled hooks use a supported per-invocation disable option; do not edit
global enablement or trust. Do not manufacture an untrusted-hook pass by bypassing
trust. Record unavailable runtimes, auth/network failures, and inconclusive
evidence as blocked or unverified rather than passing.

## Compatibility and release gate

- [ ] Static startup checks and rejection fixtures pass.
- [ ] Simulated lifecycle checks retain exact hook argv; producer tests suppress nonempty background stdout.
- [ ] Claude and Gemini startup/headless regression cases pass; label direct
      bridge tests as producer tests, not actual Claude/Gemini host acceptance.
- [ ] CLI actual-host matrix completed; actual replies and preceding hook/read
      evidence linked, with runtime/model and executable propagation recorded.
- [ ] Desktop actual-host matrix completed independently; actual replies and
      initial lifecycle/read evidence linked, with runtime/model recorded.
- [ ] Any missing, blocked, or inconclusive case is explicitly listed in release
      notes and considered by the release owner. Do not mark actual-host
      acceptance complete based on static checks or fake hook fixtures.
