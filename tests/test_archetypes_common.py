"""The four common tests of every archetype that need no renderer, and the check that all five exist (REQ-100).

`golden` is `tests/test_goldens.py` (REQ-093). `valid`, `invalid` and `gates` are here. `transfer` (REQ-090) needs
LibreOffice and belongs to session 2.6: it is the one leg of REQ-100 that is not tested yet, and the last test of this
file says so by name.
"""
from __future__ import annotations

import copy
import json

import pytest
from typer.testing import CliRunner

import archetype_support as A
import geometry_support as G
import golden_support as gs
import schema_support as ss
import test_goldens
from pasteproof.cli import app
from pasteproof.deckkit.archetypes import REGISTRY
from pasteproof.gates import quality, transfer
from pasteproof.schema import SLIDE_MODELS

ARCHETYPES = gs.archetypes()
runner = CliRunner()
# The author sizes every box of `custom`, so its largest content can overflow a box. Gate 1 reports it (rule `OF`),
# build exits 1 and still writes the kit (REQ-002). Pinned in test_geometry_properties.py, logged in DEV-013.
OVERFLOWS = {("custom", "max")}


def write(tmp_path, spec, name="spec.json"):
    spec = copy.deepcopy(spec)
    spec.pop("_base_dir", None)
    path = tmp_path / name
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


@pytest.mark.req("REQ-100")
@pytest.mark.parametrize("which", ["min", "max"])
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_valid_smallest_and_largest_content_build(archetype, which, tmp_path):
    """`valid`: every list at the smallest, then the largest, length the schema allows, through the command line."""
    spec = G.extreme(archetype, which)
    spec["deck"]["author"] = "Chris Ampadu"
    # The example's image sits beside the example specs, so build from a copy placed there.
    path = ss.EXAMPLES / f"_tmp_{archetype}_{which}.json"
    try:
        path.write_text(json.dumps(spec), encoding="utf-8")
        r = runner.invoke(app, ["build", str(path), "-o", str(tmp_path / "out.pptx")])
    finally:
        path.unlink(missing_ok=True)
    expected = 1 if (archetype, which) in OVERFLOWS else 0
    assert r.exit_code == expected, r.output
    assert (tmp_path / "out.pptx").stat().st_size > 0


@pytest.mark.req("REQ-100")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_invalid_beyond_a_limit_and_missing_key_exit_2(archetype, tmp_path):
    """`invalid`: one spec beyond a limit and one with a required key missing, each rejected with exit 2."""
    over = ss.one(archetype)
    ss.BREAKERS[archetype](ss.content(over))
    over_path = ss.EXAMPLES / f"_tmp_{archetype}_over.json"
    required = [n for n, f in SLIDE_MODELS[archetype].model_fields["content"].annotation.model_fields.items()
                if f.is_required()]
    missing = ss.one(archetype)
    if required:
        del ss.content(missing)[required[0]]
    else:  # exec_summary: `items` or `scr`, exactly one, so an empty content is the missing-key case
        ss.content(missing).clear()
    missing_path = ss.EXAMPLES / f"_tmp_{archetype}_missing.json"
    try:
        for path, spec in ((over_path, over), (missing_path, missing)):
            path.write_text(json.dumps(spec), encoding="utf-8")
            r = runner.invoke(app, ["build", str(path), "-o", str(tmp_path / "never.pptx")])
            assert r.exit_code == 2, (path.name, r.exit_code, r.output[:300])
    finally:
        over_path.unlink(missing_ok=True)
        missing_path.unlink(missing_ok=True)
    assert not (tmp_path / "never.pptx").exists()


@pytest.mark.req("REQ-100")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_gates_sample_slide_has_no_findings(archetype, tmp_path):
    """`gates`: the archetype's sample slide gives zero Gate 1 findings and zero Gate 3 findings."""
    path = tmp_path / "one.pptx"
    path.write_bytes(A.raw_for(A.spec_for(archetype)))
    one = transfer.check(str(path), author=ss.one(archetype)["deck"]["author"])
    assert [(i["code"], i["shape"]) for i in one.items] == []
    three = quality.check(str(path))
    assert [(i["code"], i["shape"]) for i in three.items] == []


def _parametrised(func, argname: str = "archetype") -> set[str]:
    out: set[str] = set()
    for mark in getattr(func, "pytestmark", []):
        if mark.name == "parametrize" and mark.args[0] == argname:
            out |= set(mark.args[1])
    return out


@pytest.mark.req("REQ-100")
def test_every_archetype_has_five_tests():
    """Reads the registry and the test functions. `transfer` is not written yet (session 2.6), so it is named."""
    five = {"golden": test_goldens.test_goldens, "valid": test_valid_smallest_and_largest_content_build,
            "invalid": test_invalid_beyond_a_limit_and_missing_key_exit_2,
            "gates": test_gates_sample_slide_has_no_findings}
    assert sorted(REGISTRY) == ARCHETYPES
    for leg, func in five.items():
        have = _parametrised(func)
        assert sorted(set(ARCHETYPES) - have) == [], f"{leg} test lacks {sorted(set(ARCHETYPES) - have)}"
    try:
        import test_transfer_archetypes  # noqa: F401  (session 2.6 adds it)
    except ImportError:
        pytest.xfail("NOT VERIFIED: the `transfer` leg of REQ-100 needs LibreOffice (REQ-090, session 2.6)")
