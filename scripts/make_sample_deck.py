#!/usr/bin/env python3
"""Write the sample deck: one slide for each of the 44 archetypes, about one fictional company (REQ-152).

The slides come from the three example specs in `skill/examples/`. The first example that holds an archetype
supplies it, in the order of `tests/golden_support.SAMPLE_SOURCES`. The deck opens with `title` and `divider`; the rest
follow in alphabetical order.

    uv run python scripts/make_sample_deck.py          write skill/examples/sample-deck.json
    uv run python scripts/make_sample_deck.py --check  exit 1 if the committed file differs
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "skill" / "examples"
SOURCES = ("gallery.json", "showcase-v2.json", "test-spec.json")
OUT = EXAMPLES / "sample-deck.json"
FIRST = ("title", "divider")


def assemble() -> dict:
    from pasteproof.deckkit.archetypes import REGISTRY

    seen: dict[str, dict] = {}
    deck: dict | None = None
    acronyms: list[str] = []
    for name in SOURCES:
        spec = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
        deck = deck if deck is not None else copy.deepcopy(spec["deck"])
        acronyms += [a for a in spec["deck"].get("known_acronyms", []) if a not in acronyms]
        for slide in spec["slides"]:
            seen.setdefault(slide["archetype"], copy.deepcopy(slide))
    missing = sorted(set(REGISTRY) - set(seen))
    if missing:
        raise LookupError(f"no example slide for {missing}")
    deck["title"] = "Sample deck: all 44 archetypes"
    deck["known_acronyms"] = acronyms
    order = list(FIRST) + sorted(a for a in seen if a not in FIRST)
    return {"deck": deck, "slides": [seen[a] for a in order]}


def text(spec: dict) -> str:
    return json.dumps(spec, indent=1, ensure_ascii=False)


def main(argv: list[str]) -> int:
    new = text(assemble())
    if "--check" in argv:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != new:
            print(f"{OUT.name} is out of date: run scripts/make_sample_deck.py", file=sys.stderr)
            return 1
        print(f"{OUT.name}: up to date")
        return 0
    OUT.write_text(new, encoding="utf-8")
    print(f"wrote {OUT} ({len(json.loads(new)['slides'])} slides)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
