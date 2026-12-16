"""The refactor's exit test: the schema route changes nothing the builder produces.

Every archetype's example slide is built twice, once as the goldens were built (the raw example data, straight
to the builder) and once through validate, dump and build, as `pasteproof build` does. The normalised kits must
be identical. If one differs, the schema has changed a value the builder reads.
"""
from __future__ import annotations

import pytest

import golden_support as gs
import schema_support as ss
from pasteproof.validate import to_plain, validate_spec


@pytest.mark.parametrize("archetype", gs.archetypes())
def test_schema_route_builds_the_golden_kit(archetype):
    _, _, spec = gs.sample(archetype)
    direct = gs.normalise(gs.build_raw(spec))
    plain = to_plain(validate_spec({k: v for k, v in spec.items() if k != "_base_dir"}, ss.EXAMPLES), ss.EXAMPLES)
    routed = gs.normalise(gs.build_raw(plain))
    assert routed == direct


@pytest.mark.parametrize("name", ["gallery", "showcase-v2", "test-spec"])
def test_schema_route_returns_the_example_unchanged(name):
    import json
    data = json.loads((ss.EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    plain = to_plain(validate_spec(data, ss.EXAMPLES), ss.EXAMPLES)
    plain.pop("_base_dir")
    assert ss.dumps(plain) == ss.dumps(data)
