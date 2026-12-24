#!/usr/bin/env python3
"""Behavior tests for hooks/memory-index.sh, the compact memory index sent at session start."""

import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".claude/plugins/onebrain/hooks/memory-index.sh"
HOOK_LIMIT = 10_000  # Claude Code replaces longer hook output with a preview.


def row(name, topics, status="active", description="What it says"):
    return f"| [[{name}]] | {topics} | dev | {status} | {description} |\n"


def vault(root, rows, config="folders:\n  agent: 05-agent\n", agent="05-agent", newline="\n"):
    root = pathlib.Path(root)
    if config is not None:
        (root / "onebrain.yml").write_text(config, encoding="utf-8")
    (root / agent).mkdir(parents=True, exist_ok=True)
    text = "---\ntags: [agent-index]\n---\n\n| File | Topics | Type | Status | Description |\n|---|---|---|---|---|\n" + rows
    (root / agent / "MEMORY-INDEX.md").write_bytes(text.replace("\n", newline).encode("utf-8"))
    return root


def run(root, *args, **env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("ONEBRAIN", "CLAUDE"))}
    done = subprocess.run(["bash", str(SCRIPT), *args], cwd=root, env={**clean, **env},
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=20)
    assert done.returncode == 0 and not done.stderr, (args, done)
    return done.stdout


def rows_of(text):
    return [l for l in text.splitlines()[1:] if not l.startswith(("Topics are left out", "("))]


with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("memory/calendar", "calendar, ปฏิทิน, icloud, นัด") + row("old", "x", "deprecated")
                 + row("check|shown as".replace("|", "\\|"), "a\\|b, , c", "needs-review", "has \\| pipe")
                 + row("plain", ""), newline="\r\n")
    expected = ["calendar: calendar, ปฏิทิน, icloud", "check: a|b, c", "plain"]
    assert rows_of(run(root, "all")) == expected
    assert rows_of(run(root, "hook", "1")) == expected
    assert run(root, "hook", "2") == run(root, "hook", "3") == ""
    assert run(root, "hook", "1", ONEBRAIN_HEADLESS="1") == ""
    assert run(root, "hook", "1", ONEBRAIN_HOOK_BYPASS="1") == ""
    assert rows_of(run(root, "all", ONEBRAIN_HEADLESS="1")) == expected
    (root / "01-projects").mkdir()
    assert rows_of(run(root / "01-projects", "all")) == expected
    assert rows_of(run("/", "all", CLAUDE_PROJECT_DIR=str(root))) == expected

with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("one", "a"), 'folders:\n  inbox: in\n  agent: "my agent"  # moved\nother:\n  agent: no\n', "my agent")
    assert rows_of(run(root, "all")) == ["one: a"]
    assert "my agent/memory/" in run(root, "all")

for rows, config in (("", "folders:\n"), (row("one", "a"), None)):
    with tempfile.TemporaryDirectory() as d:
        root = vault(d, rows, config)
        assert run(root, "all") == run(root, "hook", "1") == ""

# (rows, topics kept, every row delivered)
for count, topics, complete in ((273, True, True), (330, True, True), (700, False, True), (2000, False, False)):
    with tempfile.TemporaryDirectory() as d:
        root = vault(d, "".join(row(f"memory-file-name-number-{i:04d}", "ปฏิทิน, topic two, topic three, four") for i in range(count)))
        parts = [run(root, "hook", str(p)) for p in (1, 2, 3)]
        assert all(len(p) < HOOK_LIMIT for p in parts), [len(p) for p in parts]
        got = [r for p in parts if p for r in rows_of(p)]
        assert len(got) == len(set(got))
        assert (": ปฏิทิน" in got[0]) == topics, (count, got[0])
        assert ("Topics are left out" in parts[0]) != topics
        assert (len(got) == count) == complete, (count, len(got))
        if not complete:
            assert f"({count - len(got)} more: read 05-agent/MEMORY-INDEX.md)" in parts[2]
        assert len(rows_of(run(root, "all"))) == count

print("compact memory index ok")
