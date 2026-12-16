"""Every third-party asset in the repo has its licence text in LICENSES/."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.mark.req("REQ-151")
def test_icon_set_licence_present():
    icons = json.loads((ROOT / "skill/scripts/deckkit/icons.json").read_text(encoding="utf-8"))
    assert "Lucide" in icons["source"] and "ISC" in icons["source"]
    text = (ROOT / "LICENSES/Lucide-ISC.txt").read_text(encoding="utf-8")
    assert text.startswith("ISC License")


@pytest.mark.req("REQ-151")
def test_no_font_files_shipped():
    fonts = [p for p in ROOT.rglob("*") if p.suffix.lower() in {".ttf", ".otf", ".woff", ".woff2"} and ".venv" not in p.parts]
    assert fonts == []
