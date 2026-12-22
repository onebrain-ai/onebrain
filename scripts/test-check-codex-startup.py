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


with tempfile.TemporaryDirectory() as directory:
    fixture = Path(directory)
    for relative in ("AGENTS.md", *REFERENCES):
        destination = fixture / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    original = (fixture / "AGENTS.md").read_text()
    accepted = run(fixture)
    assert accepted.returncode == 0, accepted.stdout + accepted.stderr
    assert "static" in accepted.stdout.lower()
    assert "does not prove" in accepted.stdout.lower()
    for changed in (
        original.replace("<!-- onebrain:startup:end -->", ""),
        original + "\n<!-- onebrain:startup:begin -->\n",
        "# Heading first\n\n" + original,
        original.replace("<agent_folder>/MEMORY.md", "05-agent/MEMORY.md"),
        original.replace(".claude/plugins/onebrain/INSTRUCTIONS.md", "missing.md"),
    ):
        (fixture / "AGENTS.md").write_text(changed)
        rejected = run(fixture)
        assert rejected.returncode == 1, rejected.stdout + rejected.stderr
    (fixture / "AGENTS.md").write_bytes(b"\xff\xfe")
    rejected = run(fixture)
    assert rejected.returncode == 1 and "Traceback" not in rejected.stderr, rejected.stderr
    (fixture / "AGENTS.md").write_text(original)
    (fixture / REFERENCES[0]).unlink()
    rejected = run(fixture)
    assert rejected.returncode == 1, rejected.stdout + rejected.stderr

print("static startup checker fixtures ok (no host or model execution)")
