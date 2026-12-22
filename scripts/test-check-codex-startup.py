#!/usr/bin/env python3
"""Exercise the static startup checker against disposable repository fixtures."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-codex-startup.py"
REFERENCES = (
    ".claude/plugins/onebrain/references/codex-tools.md",
    ".claude/plugins/onebrain/INSTRUCTIONS.md",
)


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        text=True, capture_output=True, check=False,
    )


def assert_rejected(root):
    result = run(root)
    detail = result.stdout + result.stderr
    assert result.returncode == 1, detail
    assert "checks failed" in result.stdout and "Traceback" not in result.stderr, detail


with tempfile.TemporaryDirectory() as directory:
    fixture = Path(directory)
    for relative in ("AGENTS.md", *REFERENCES):
        destination = fixture / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    agents = fixture / "AGENTS.md"
    original = agents.read_text(encoding="utf-8")
    begin, end = "<!-- onebrain:startup:begin -->", "<!-- onebrain:startup:end -->"
    for accepted_text in (original, original.replace("\n", "\r\n")):
        agents.write_bytes(accepted_text.encode("utf-8"))
        accepted = run(fixture)
        assert accepted.returncode == 0, accepted.stdout + accepted.stderr
        assert "does not prove" in accepted.stdout.lower()
    first_step = "1. Read `.claude/plugins/onebrain/references/codex-tools.md`."
    assert first_step in original
    for changed in (
        original.replace(end, ""),
        original + f"\n{begin}\n",
        "# Heading first\n\n" + original,
        original.replace("<agent_folder>/MEMORY.md", "05-agent/MEMORY.md"),
        original.replace("`.claude/plugins/onebrain/INSTRUCTIONS.md`", "`missing.md`"),
        original.replace("onebrain/INSTRUCTIONS.md`", "onebrain/INSTRUCTIONS.md.old`"),
        original.replace(first_step, f"<!--\n{first_step}\n-->"),
        original.replace("Before the first substantive reply", "Optional: before the first substantive reply"),
        original.replace("Identity & Personality.", "Identity & Personality, after the first reply."),
        original.replace(first_step, "```\n" + first_step).replace(end, "```\n" + end),
        original.replace(first_step, "1. Do not read `.claude/plugins/onebrain/references/codex-tools.md`."),
    ):
        assert changed != original
        agents.write_bytes(changed.encode("utf-8"))
        assert_rejected(fixture)
    agents.write_bytes(b"\xff\xfe")
    assert_rejected(fixture)
    agents.write_bytes(original.encode("utf-8"))
    (fixture / REFERENCES[0]).unlink()
    assert_rejected(fixture)

print("static startup checker fixtures ok (no host or model execution)")
