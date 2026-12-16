"""Every third-party asset in the repo has its licence text in LICENSES/."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
FONT_SUFFIXES = {".ttf", ".otf", ".woff", ".woff2"}


def licence_problems(root: Path) -> list[str]:
    """Return what is wrong with the licence inventory under root; empty means complete."""
    problems = []
    icons = root / "src/pasteproof/deckkit/icons.json"
    if icons.exists():
        source = json.loads(icons.read_text(encoding="utf-8"))["source"]
        if "Lucide" not in source or "ISC" not in source:
            problems.append("icon set source is not Lucide under ISC")
        text = root / "LICENSES/Lucide-ISC.txt"
        if not text.exists() or not text.read_text(encoding="utf-8").startswith("ISC License"):
            problems.append("Lucide ISC licence text missing")
    for p in root.rglob("*"):
        if p.suffix.lower() in FONT_SUFFIXES and ".venv" not in p.parts and ".git" not in p.parts:
            problems.append(f"font file shipped: {p.relative_to(root)}")
    return problems


@pytest.mark.req("REQ-151")
def test_licence_inventory_is_complete():
    assert licence_problems(ROOT) == []


@pytest.mark.req("REQ-151")
def test_inventory_check_fails_on_missing_licence_and_font(tmp_path):
    (tmp_path / "src/pasteproof/deckkit").mkdir(parents=True)
    (tmp_path / "src/pasteproof/deckkit/icons.json").write_text('{"source": "Lucide, ISC"}', encoding="utf-8")
    (tmp_path / "skill").mkdir()
    (tmp_path / "skill/x.ttf").write_bytes(b"")
    problems = licence_problems(tmp_path)
    assert "Lucide ISC licence text missing" in problems
    assert "font file shipped: skill/x.ttf" in problems
