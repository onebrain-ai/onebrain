#!/usr/bin/env python3
"""Behavior tests for hooks/memory-index.sh, the compact memory index sent at session start."""

import os
import pathlib
import shutil
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".claude/plugins/onebrain/hooks/memory-index.sh"
HOOK_LIMIT = 10_000  # Claude Code replaces longer hook output with a preview.
HEADER = "| File | Topics | Type | Status | Description |\n"
WINDOWS = os.name == "nt"
BASH = shutil.which("bash")  # by name alone, Windows would start the WSL one
NO_LIST = "No compact memory index: "
assert "$(LC_ALL=" not in SCRIPT.read_text(encoding="utf-8").replace("`$(LC_ALL=C awk ...)`", ""), "crashes at random on Homebrew bash 5.3"
AWK = os.environ.get("TEST_AWK")  # directory whose `awk` is used instead of the system one


def row(name, topics, status="active", description="What it says"):
    return f"| [[{name}]] | {topics} | dev | {status} | {description} |\n"


def vault(root, rows, config="folders:\n  agent: 05-agent\n", agent="05-agent", newline="\n", header=HEADER):
    root = pathlib.Path(root)
    if config is not None:
        (root / "onebrain.yml").write_text(config, encoding="utf-8")
    (root / agent).mkdir(parents=True, exist_ok=True)
    text = "---\ntags: [agent-index]\n---\n\n" + header + "|---|---|---|---|---|\n" + rows
    (root / agent / "MEMORY-INDEX.md").write_bytes(text.replace("\n", newline).encode("utf-8"))
    return root


def run(root, *args, **env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("ONEBRAIN", "CLAUDE"))}
    if AWK:
        clean["PATH"] = AWK + os.pathsep + clean["PATH"]
    done = subprocess.run([BASH, str(SCRIPT), *args], cwd=root, env={**clean, **env},
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=20)
    assert done.returncode == 0 and not done.stderr, (args, done)
    return done.stdout


def rows_of(text):
    assert text.startswith("OneBrain memory index, compact:"), text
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

# The folder is read from every form of the config that YAML allows here.
for config, agent in (
    ("folders:\n  agent: # default\n", "05-agent"),
    ('folders:\n  agent: "my #1 agent"   \n', "my #1 agent"),
    ("\ufefffolders:  # where things live\n  agent: 'brain'   # moved\n", "brain"),
    ("folders: {inbox: in, agent: brain, logs: out}\n", "brain"),
    ('folders: { agent: "my, agent" }\n', "my, agent"),
    ("folders:\n  agent: brain/\n", "brain"),
    ("folders:\n  agent: 'Kai''s Brain'  # it's mine\n", "Kai's Brain"),
    ('folders:\n  "agent" : "a \\"b\\" c"\n', 'a "b" c'),
    ('folders: {"inbox": "in", "agent": "brain"}\n', "brain"),
    ("other:\n  agent: no\n", "05-agent"),
    ("folders:\n  inbox: in\nother:\n  agent: no\n", "05-agent"),
    ("folders:\n  inbox: in\n# a note\n  agent: brain\n", "brain"),
    ('"folders" :\n  "agent": "brain"\n', "brain"),
    ("'folders': {'agent': 'brain'}\n", "brain"),
):
    if WINDOWS and '"' in agent:
        continue  # not a legal folder name there
    with tempfile.TemporaryDirectory() as d:
        assert rows_of(run(vault(d, row("one", "a"), config, agent), "all")) == ["one: a"], config

# No list is never silent for an agent. The hook speaks up only when memory files exist.
for rows, config, why in ((row("one", "a"), 'folders:\n  agent: "\\u0E01"\n', "onebrain.yml could not be read"),
                          (row("one", "a"), None, "no onebrain.yml")):
    with tempfile.TemporaryDirectory() as d:
        root = vault(d, rows, config)
        for form in ("all", "check"):
            assert run(root, form).startswith(NO_LIST) and why in run(root, form), run(root, form)
        assert run(root, "hook", "1") == ""
with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("one", "a"))
    index = root / "05-agent/MEMORY-INDEX.md"
    broken = root / "bin"
    broken.mkdir()
    (broken / "awk").write_text("#!/bin/sh\nexit 2\n", newline="\n")
    (broken / "awk").chmod(0o755)
    path = str(broken) + os.pathsep + os.environ["PATH"]
    assert "onebrain.yml could not be read. " in run(root, "all", PATH=path)
    (broken / "awk").write_text('#!/bin/sh\ncase "$*" in *MEMORY-INDEX.md) exit 2;; esac\n', newline="\n")
    assert "MEMORY-INDEX.md could not be read. " in run(root, "all", PATH=path)
    assert run(root, "hook", "1", PATH=path) == ""
    (root / "05-agent/memory").mkdir()
    (root / "05-agent/memory/one.md").write_text("x")
    assert "could not be read. " in run(root, "hook", "1", PATH=path)
    index.unlink()
    for args in (("all",), ("hook", "1")):
        text = run(root, *args)
        assert text.startswith(NO_LIST) and "does not exist. " in text and "list 05-agent/memory/" in text and "Tell the user once to run /doctor" in text, text
        assert "skip any with status: deprecated, archived or superseded" in text, text
    assert run(root, "hook", "2") == run(root, "hook", "1", ONEBRAIN_HEADLESS="1") == ""
    (root / "05-agent/memory/one.md").unlink()
    assert run(root, "hook", "1") == ""

# A row is listed, left out because it is retired, or counted as unreadable.
with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("no-status", "a", "") + row("odd-status", "a", "Draft") + row("alias|shown", "a, b")
                 + "  " + row("indented", "a") + row("raw-pipe", "a | b") + row("raw-pipe-old", "a | b", "deprecated")
                 + row("heading#part", "a") + row("bracketed", "[a, b]") + row("control", "a\x1b[31m\x07b")
                 + row("archived", "a", "Archived") + row("gone", "a", "superseded")
                 + row("described", "a", "", "Archived") + row("ก" * 70, "a")
                 + row("shifted", "a | b", "", "Archived")
                 + "[[bare]] | a, b | dev | active | x\n" + "[[bare-old]] | a | dev | deprecated | x\n"
                 + "[[alone]]\n[[after]] | a | dev | active | x\n[[note]] in a sentence\n"
                 + "| [[torn] | a | dev | active | x |\n" + row("suffix.md", "a")
                 + "| no-link | a | dev | active | x |\n" + row("", "a") + "\n| [not a row]\n\nSee [[other]] | not a row\n")
    text = run(root, "all")
    assert rows_of(text) == ["no-status: a", "odd-status: a", "alias: a, b", "indented: a", "raw-pipe: a", "heading: a",
                             "bracketed: a, b", "control: a [31m b", "described: a", "ก" * 70 + ": a", "shifted: a", "bare: a, b", "alone", "after: a", "suffix: a"], text
    assert "Before acting on a message, open `05-agent/memory/{name}.md` when its subject matters for that message; go by meaning" in text
    assert text.endswith("(4 more rows could not be read: see 05-agent/MEMORY-INDEX.md)\n"), text
    assert run(root, "hook", "1").endswith("(4 more rows could not be read: see 05-agent/MEMORY-INDEX.md)\n")
    assert "4 rows unreadable" in run(root, "check")
    assert "15 files, topics included" in run(root, "check", ONEBRAIN_HEADLESS="1", ONEBRAIN_HOOK_BYPASS="1")

with tempfile.TemporaryDirectory() as d:
    root = vault(d, "| active | [[one]] | a, b |\n| deprecated | [[two]] | c |\n", header="Status | File | Topics\n")
    assert rows_of(run(root, "all")) == ["one: a, b"]

# An empty index is fine in a new vault, and a problem when memory files exist.
with tempfile.TemporaryDirectory() as d:
    root = vault(d, "")
    for args in (("all",), ("check",), ("hook", "1")):
        assert run(root, *args) == "OneBrain memory index, compact: there are no active memory files yet.\n"
    assert run(root, "hook", "2") == run(root, "hook", "1", ONEBRAIN_HEADLESS="1") == ""
    (root / "05-agent/memory").mkdir()
    (root / "05-agent/memory/one.md").write_text("x")
    for args in (("all",), ("hook", "1")):
        assert run(root, *args).startswith(NO_LIST) and "list 05-agent/memory/" in run(root, *args)
    assert run(root, "hook", "2") == ""

# Another table in the file is not memory; a blank line inside the index table is harmless.
with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("one", "a") + "\n" + row("two", "a") + "\n## Retired\n\n| File | Replaced by |\n|---|---|\n| [[old]] | [[one]] |\n"
                 + "\n| Date | Change |\n|---|---|\n| 2026-01-01 | added [[one]] |\n\n" + row("three", "a"))
    assert rows_of(run(root, "all")) == ["one: a", "two: a", "three: a"]
    assert "0 rows unreadable" in run(root, "check")
    assert " Part 1 of 1.\n" in run(root, "hook", "1")

# Outer pipes may differ between the header and the rows without moving a cell.
with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("one", "a", "", "Archived"), header=HEADER.strip("| \n") + "\n")
    assert rows_of(run(root, "all")) == ["one: a"]

# Only unreadable rows is a problem; only retired rows is not.
for rows, why in (("| no-link | a | dev | active | x |\n", "(1 more rows could not be read"),
                  (row("old", "a", "deprecated"), "no active memory files yet")):
    with tempfile.TemporaryDirectory() as d:
        root = vault(d, rows)
        (root / "05-agent/memory").mkdir()
        (root / "05-agent/memory/old.md").write_text("x")
        for args in (("all",), ("hook", "1")):
            assert why in run(root, *args) and "/doctor" not in run(root, *args), run(root, *args)
        if "more rows" in why:
            assert run(root, "check") == "Memory index: 0 files, topics included, 0 files not listed, 1 rows unreadable.\n"

with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("one", "a"))
    (root / "onebrain.yml").rename(root / "vault.yml")
    assert rows_of(run(root, "all")) == ["one: a"]
    (root / "onebrain.yml").write_text("folders:\n  agent: other\n")
    assert "other/MEMORY-INDEX.md does not exist" in run(root, "all")

# One long row neither breaks the limit nor takes long, and no character is cut in half.
with tempfile.TemporaryDirectory() as d:
    root = vault(d, row("ascii", "x" * 12_000) + row("thai", "ก" * 5_000) + row("spaces", "a" + " " * 30_000 + "b")
                 + row("n" * 300, "a") + row("last", "z"))
    start = time.monotonic()
    text = run(root, "hook", "1")
    assert time.monotonic() - start < (4 if WINDOWS else 2)
    assert rows_of(text) == ["ascii: " + "x" * 200 + "...", "thai: " + "ก" * 66 + "...", "spaces: a b", "last: z"], text
    assert "(1 more rows could not be read" in text

# A long folder name counts against the limit too.
with tempfile.TemporaryDirectory() as d:
    folder = "/".join(["ก" * 60] * (2 if WINDOWS else 3))  # paths are limited to 260 characters there
    root = vault(d, "".join(row(f"memory-file-name-number-{i:04d}", "ปฏิทิน, two, three") for i in range(2000)),
                 f"folders:\n  agent: {folder}\n", folder)
    sizes = [len(run(root, "hook", str(p)).encode("utf-8")) for p in (1, 2, 3)]
    assert all(8000 < size < HOOK_LIMIT for size in sizes), sizes

# A nested vault: the agent's working directory decides for `all`, the session's project for the hook.
with tempfile.TemporaryDirectory() as d:
    outer = vault(d, row("outer", "a"))
    (outer / "inner").mkdir()
    inner = vault(outer / "inner", row("inner", "a"))
    assert rows_of(run(inner, "all", CLAUDE_PROJECT_DIR=str(outer))) == ["inner: a"]
    assert rows_of(run(inner, "hook", "1", CLAUDE_PROJECT_DIR=str(outer))) == ["outer: a"]

# (rows, topics kept, every row delivered)
for count, topics, complete in ((180, True, True), (273, True, True), (330, True, True), (700, False, True), (2000, False, False)):
    with tempfile.TemporaryDirectory() as d:
        root = vault(d, "".join(row(f"memory-file-name-number-{i:04d}", "ปฏิทิน, topic two, topic three, four") for i in range(count)) + "| torn | a | dev | active | x |\n")
        parts = [run(root, "hook", str(p)) for p in (1, 2, 3)]
        assert all(len(p.encode("utf-8")) < HOOK_LIMIT for p in parts), [len(p) for p in parts]
        got = [r for p in parts if p for r in rows_of(p)]
        names = [f"memory-file-name-number-{i:04d}" for i in range(count)]
        want = [n + ": ปฏิทิน, topic two, topic three" for n in names]
        assert got == (want if topics else names)[:len(got)], count
        assert run(root, "hook", "4") == ""
        last = sum(map(bool, parts))
        assert all(f" Part {i} of {last}.\n" in p for i, p in enumerate(parts, 1) if p)
        assert ["Topics are left out" in p for p in parts] == [not topics, False, False]
        assert ["could not be read" in p for p in parts] == [i == last for i in (1, 2, 3)]
        assert (len(got) == count) == complete, (count, len(got))
        if not complete:
            assert f"({count - len(got)} more: read 05-agent/MEMORY-INDEX.md)" in parts[2]
        assert rows_of(run(root, "all")) == want
        assert f"{count} files, topics {'included' if topics else 'left out'}, {count - len(got)} files not listed" in run(root, "check")

print("compact memory index ok")
