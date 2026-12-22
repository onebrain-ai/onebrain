#!/usr/bin/env python3
"""CI: keep INSTRUCTIONS.md small and model-neutral.

It is loaded in every session on every harness, so growth is paid for on each
one. Also checks that the plugin files it points at exist. Pure stdlib.
"""
import os
import re
import sys

ROOT = ".claude/plugins/onebrain/"
MAX_BYTES = 30_000
MODEL_NAME = re.compile(r"\b(opus|sonnet|haiku|fable)\b", re.IGNORECASE)
POINTER = re.compile(r"`(?:\.claude/plugins/onebrain/)?((?:references|skills)/[\w./-]+\.md)`")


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
    found = problems(data)
    if found:
        print(f"{path}:")
        for item in found:
            print(f"  ✗ {item}")
        sys.exit(1)
    print(f"INSTRUCTIONS.md OK: {len(data)} of {MAX_BYTES} bytes")


if __name__ == "__main__":
    main()
