#!/usr/bin/env python3
"""Static startup guidance checks; never execute a hook or model turn."""

import argparse
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_config", ROOT / "scripts/check-config.py")
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or disposable fixture root")
    args = parser.parse_args()
    errors = []
    config.validate_startup_contract(errors, args.root / "AGENTS.md")
    # Config and MEMORY are vault-owned, so only shipped instruction references
    # must exist in the repository fixture. The placeholder must remain dynamic.
    for relative in config.STARTUP_REFERENCES[:2]:
        path = args.root / relative
        try:
            if not path.read_text(encoding="utf-8").strip():
                errors.append(f"{relative}: required instruction file is empty")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{relative}: required instruction file unreadable — {exc}")
    if errors:
        print("Static Codex startup checks failed:")
        for error in errors:
            print(f"  {error}")
        return 1
    print("Static Codex startup checks OK — startup block and shipped instruction references present.")
    print("This does not prove hook execution, context delivery, or first-message model behavior.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
