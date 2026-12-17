#!/usr/bin/env python3
"""Build the Claude Skill zip from the repository (REQ-008).

    uv run python scripts/build_skill.py [-o dist/pasteproof-skill.zip]

The zip holds one folder, `pasteproof/`: `SKILL.md`, `references/`, `examples/`, `scripts/run.py` and the package under
`scripts/lib/pasteproof/`. The package is copied from `src/`, so there is one copy of the code and the zip cannot
drift from it. Entries are sorted and carry a fixed timestamp, so the same tree gives the same bytes.
"""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skill"
PACKAGE = ROOT / "src" / "pasteproof"
FOLDER = "pasteproof"
STAMP = (2026, 1, 1, 0, 0, 0)
SKIP_PARTS = {"__pycache__"}
SKIP_FILES = {"setup_fonts.py"}  # points at a font the repository does not carry (DEV-001)


def entries() -> list[tuple[str, Path]]:
    """(path inside the folder, source file), sorted."""
    found: list[tuple[str, Path]] = []
    for base, prefix in ((SKILL, ""), (PACKAGE, "scripts/lib/pasteproof/")):
        for p in base.rglob("*"):
            rel = p.relative_to(base)
            if not p.is_file() or SKIP_PARTS & set(rel.parts) or p.suffix == ".pyc" or p.name in SKIP_FILES:
                continue
            found.append((f"{prefix}{rel.as_posix()}", p))
    return sorted(found)


def build_zip(out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, src in entries():
            info = zipfile.ZipInfo(f"{FOLDER}/{name}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if src.suffix == ".py" and src.parent.name == "scripts" else 0o644) << 16
            z.writestr(info, src.read_bytes())
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", type=Path, default=ROOT / "dist" / "pasteproof-skill.zip")
    path = build_zip(ap.parse_args().out)
    print(f"wrote {path} ({len(entries())} files)")
