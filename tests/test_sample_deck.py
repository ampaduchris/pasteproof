"""The sample deck and the gallery (REQ-152, REQ-154). Nothing here needs a renderer."""
from __future__ import annotations

import importlib.util
import json
import re
import sys

import pytest

import golden_support as gs
from pasteproof.deckkit.archetypes import FRAME_FREE, REGISTRY

ROOT = gs.ROOT
EXAMPLES = gs.EXAMPLES
SPECS = ("sample-deck.json", *gs.SAMPLE_SOURCES)


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load(name: str) -> dict:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


@pytest.mark.req("REQ-152")
@pytest.mark.parametrize("name", SPECS)
def test_examples_are_marked_illustrative(name):
    spec = _load(name)
    framed = [s for s in spec["slides"] if s["archetype"] not in FRAME_FREE]
    assert framed, name
    missing = [s["archetype"] for s in framed if s.get("sticker") != "Illustrative"]
    assert missing == [], f"{name}: framed slides without the Illustrative sticker: {missing}"
    # No real author, no data vendor: the examples name one fictional company and say the figures are made up.
    text = json.dumps(spec)
    assert "Ampadu" not in text
    assert "Capital IQ" not in text


@pytest.mark.req("REQ-152")
def test_sample_deck_covers_the_registry_and_names_one_company():
    spec = _load("sample-deck.json")
    assert [s["archetype"] for s in spec["slides"][:2]] == ["title", "divider"]
    assert sorted(s["archetype"] for s in spec["slides"]) == sorted(REGISTRY)
    assert len(spec["slides"]) == 44
    assert "Helix Components GmbH" in spec["slides"][0]["content"]["subtitle"]


def test_sample_deck_file_is_current():
    """The committed sample deck is the output of scripts/make_sample_deck.py, so it cannot drift from the examples."""
    make = _script("make_sample_deck")
    assert make.text(make.assemble()) == (EXAMPLES / "sample-deck.json").read_text(encoding="utf-8")


@pytest.mark.req("REQ-154")
def test_gallery_has_44_pictures(tmp_path):
    """Names match the registry. The pictures here are the committed first renders, one per archetype, in the order of
    the sample deck. The render job builds the same page from a fresh render of the whole deck (test_gallery_render)."""
    gallery = _script("make_gallery")
    order = [s["archetype"] for s in _load("sample-deck.json")["slides"]]
    pictures = [ROOT / "tests" / "visual" / f"{a}.png" for a in order]
    names = gallery.build(pictures, tmp_path / "site")
    assert sorted(names) == sorted(REGISTRY)
    on_disk = sorted(p.stem for p in (tmp_path / "site" / "img").glob("*.png"))
    assert on_disk == sorted(REGISTRY)
    page = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert len(re.findall(r"<figure ", page)) == 44
    assert "{{" not in page


def test_gallery_refuses_a_wrong_picture_count(tmp_path):
    gallery = _script("make_gallery")
    with pytest.raises(SystemExit):
        gallery.build([ROOT / "tests" / "visual" / "bubble.png"], tmp_path / "site")
