#!/usr/bin/env python3
"""CI: keep INSTRUCTIONS.md small and model-neutral.

It is loaded in every session on every harness, so growth is paid for on each
one. Also checks that the plugin files it points at exist, and that every full
`.claude/plugins/onebrain/...md` path or `@` import in the plugin's Markdown and
the root harness files does. Pure stdlib.
"""
import glob
import os
import re
import sys

ROOT = ".claude/plugins/onebrain/"
MAX_BYTES = 30_000
MODEL_NAME = re.compile(r"\b(Opus|Sonnet|Haiku|Fable)\b|\bclaude-(?:opus|sonnet|haiku|fable)\b")
POINTER = re.compile(r"`(?:\.claude/plugins/onebrain/)?((?:references|skills|agents)/[\w./-]+\.md)`")
FULL_PATH = re.compile(r"[`@]\.claude/plugins/onebrain/([\w./-]+\.md)(?![\w-])")
HARNESS_FILES = ["AGENTS.md", "CLAUDE.md", "GEMINI.md"]


def broken_paths():
    found = []
    for path in sorted(glob.glob(ROOT + "**/*.md", recursive=True)) + HARNESS_FILES:
        with open(path, encoding="utf-8") as fh:
            for target in sorted(set(FULL_PATH.findall(fh.read()))):
                if not os.path.isfile(ROOT + target):
                    found.append(f"{path} points at missing file {target}")
    return found


def problems(data):
    text = data.decode("utf-8")
    found = []
    if len(data) > MAX_BYTES:
        found.append(f"{len(data)} bytes, limit {MAX_BYTES}")
    for number, line in enumerate(text.splitlines(), start=1):
        for match in MODEL_NAME.finditer(line):
            found.append(f"line {number}: names a model ({match.group(0)})")
    for target in sorted(set(POINTER.findall(text))):
        if not os.path.isfile(ROOT + target):
            found.append(f"points at missing file {target}")
    return found


def main():
    path = ROOT + "INSTRUCTIONS.md"
    with open(path, "rb") as fh:
        data = fh.read()
    found = problems(data) + broken_paths()
    if found:
        print(f"{path}:")
        for item in found:
            print(f"  ✗ {item}")
        sys.exit(1)
    print(f"INSTRUCTIONS.md OK: {len(data)} of {MAX_BYTES} bytes")


if __name__ == "__main__":
    main()
