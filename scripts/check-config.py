#!/usr/bin/env python3
"""CI: validate every tracked JSON and TOML file parses, and that the plugin's
manifest files carry their required keys. Pure stdlib — no third-party deps.

A syntax error in plugin.json / marketplace.json / hooks.json / .mcp.json ships
a broken plugin to users, so this is the cheapest high-value gate we have.
"""
import json
import re
import subprocess
import sys

try:
    import tomllib  # py3.11+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None

REQUIRED = {
    ".claude/plugins/onebrain/.claude-plugin/plugin.json": ["name", "version", "description"],
    ".claude/plugins/onebrain/.codex-plugin/plugin.json": [
        "name", "version", "description", "skills", "mcpServers", "hooks"
    ],
    ".claude-plugin/marketplace.json": ["name", "plugins"],
}

STARTUP_BEGIN = "<!-- onebrain:startup:begin -->"
STARTUP_END = "<!-- onebrain:startup:end -->"
STARTUP_REFERENCES = [
    ".claude/plugins/onebrain/references/codex-tools.md",
    ".claude/plugins/onebrain/INSTRUCTIONS.md",
    "onebrain.yml",
    "<agent_folder>/MEMORY.md",
]


def tracked(*globs):
    out = subprocess.run(
        ["git", "ls-files", *globs], capture_output=True, text=True, check=True
    ).stdout
    return [p for p in out.splitlines() if p]


def validate_startup_contract(errors, path="AGENTS.md"):
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
    except (OSError, UnicodeError) as exc:
        errors.append(f"{path}: cannot validate startup contract — {exc}")
        return

    begin_count = text.count(STARTUP_BEGIN)
    end_count = text.count(STARTUP_END)
    lines = text.splitlines()
    if (
        begin_count != 1
        or end_count != 1
        or lines.count(STARTUP_BEGIN) != 1
        or lines.count(STARTUP_END) != 1
        or text.index(STARTUP_BEGIN) > text.index(STARTUP_END)
    ):
        errors.append(
            f"{path}: startup contract must have one ordered begin/end marker pair on separate lines"
        )
        return

    if not text.startswith(STARTUP_BEGIN):
        errors.append(f"{path}: startup contract must open the file")

    block = text[text.index(STARTUP_BEGIN):text.index(STARTUP_END) + len(STARTUP_END)]
    visible = re.sub(r"<!--.*?-->", "", block, flags=re.S)
    steps = re.findall(r"^\d+\. (?:Read|Load) `([^`]+)`", visible, flags=re.M)
    if steps != STARTUP_REFERENCES:
        errors.append(f"{path}: startup steps must read, in order: {', '.join(STARTUP_REFERENCES)}")


def main():
    errors = []

    validate_startup_contract(errors)

    for path in tracked("*.json"):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (json.JSONDecodeError, OSError) as exc:
            errors.append(f"{path}: invalid JSON — {exc}")
            continue
        for key in REQUIRED.get(path, []):
            if key not in data:
                errors.append(f"{path}: missing required key '{key}'")

    manifests = [
        ".claude/plugins/onebrain/.claude-plugin/plugin.json",
        ".claude/plugins/onebrain/.codex-plugin/plugin.json",
    ]
    versions = []
    for path in manifests:
        try:
            with open(path, encoding="utf-8") as fh:
                versions.append(json.load(fh)["version"])
        except (OSError, KeyError, json.JSONDecodeError) as exc:
            errors.append(f"{path}: cannot compare manifest version — {exc}")
    if len(set(versions)) > 1:
        errors.append(f"manifest versions differ: {versions}")

    toml_files = tracked("*.toml")
    if toml_files:
        if tomllib is None:
            errors.append("tomllib unavailable (need Python 3.11+) — cannot validate TOML")
        else:
            for path in toml_files:
                try:
                    with open(path, "rb") as fh:
                        tomllib.load(fh)
                except (tomllib.TOMLDecodeError, OSError) as exc:
                    errors.append(f"{path}: invalid TOML — {exc}")

    if errors:
        print("Config validation failed:")
        for e in errors:
            print(f"  ✗ {e}")
        sys.exit(1)
    print("Config OK — JSON/TOML parse; manifest keys and startup contract present.")


if __name__ == "__main__":
    main()
