#!/usr/bin/env python3
"""Run the pasteproof command line from this skill folder. No install step, no network.

    python3 scripts/run.py build spec.json -o deck.pptx

The package sits in `scripts/lib/` when the skill is unpacked from the zip, and in the repository's `src/` when
the skill is used from a checkout or from the Claude Code plugin. The four Python libraries it needs
(python-pptx, pydantic, typer, pyyaml) must already be installed; this script never installs anything.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXIT_PROGRAM = 3


def find_package() -> Path | None:
    for candidate in (HERE / "lib", HERE.parents[1] / "src"):
        if (candidate / "pasteproof" / "__init__.py").is_file():
            return candidate
    return None


def main() -> None:
    root = find_package()
    if root is None:
        sys.exit("pasteproof: package not found next to this script (looked in scripts/lib and ../../src)")
    sys.path.insert(0, str(root))
    try:
        from pasteproof.cli import app
    except ModuleNotFoundError as e:
        print(f"pasteproof: missing Python library '{e.name}'. Install: python3 -m pip install python-pptx pydantic typer pyyaml", file=sys.stderr)
        raise SystemExit(EXIT_PROGRAM)
    app(prog_name="pasteproof")


if __name__ == "__main__":
    main()
