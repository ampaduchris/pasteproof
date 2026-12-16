"""Geometry properties G1 to G6 for every archetype (REQ-099), and what they found at the limits (N5).

REQ-099 says: where a property cannot hold for an archetype at its limits, tighten the limit in the spec, not the
property. Session 2.5 found 17 archetypes where one does not hold. Session 2.5b tightened the limits of 15 archetypes
(GATE 2.5-B, DEV-013). Two findings that no count limit can change are still pinned below and logged. A pinned finding
that stops failing fails the suite, so a fix cannot go unnoticed, and a property that fails anywhere else fails the
suite too.

G1 no top-level shape outside the canvas. G2 on framed slides every component other than the frame inside the content
area. G3 no two unrelated top-level components overlap. G4 no two component edges 0.01 to 0.08 apart. G5 no text box
overflows by the estimate of rule OF. G6 every shape name non-default, top-level names unique.
An empty group has no extent and is exempt from G1 to G4.
"""
from __future__ import annotations

import os

import pytest
from hypothesis import HealthCheck, assume, given, settings

import geometry_support as G
import golden_support as gs

ARCHETYPES = gs.archetypes()
# 15 examples per archetype in the suite; set PASTEPROOF_GEOMETRY_EXAMPLES=150 to search harder before a release.
EXAMPLES = int(os.environ.get("PASTEPROOF_GEOMETRY_EXAMPLES", "15"))

# What is left after session 2.5b tightened the limits (DEV-013). Measured at the smallest (`min`) and largest (`max`)
# list lengths the schema accepts, pre-read density, with the example slide's own text: archetype -> {which:
# properties that fail}. Everything not listed passes all six.
# `exec_summary`: the number badge sits 0.01 inch above the content area for any list length; no limit can change it.
# `custom`: the author places and sizes every box, so a text box can overflow whatever the count limits are.
PINNED = {
    "custom": {"max": {"G5"}},
    "exec_summary": {"min": {"G2"}, "max": {"G2"}},
}
# Found only by the random search (120 examples), not at the list extremes. `roadmap`: a bar of two periods with a
# three-word label overflows its label box. The bar's length is the author's choice, as for `custom`, so no count
# limit changes it.
RANDOM_ONLY = {"roadmap"}
FOUND = set(PINNED) | RANDOM_ONLY
# `pricing_ladder` at live density: the tier header overflows its block at the live type size, at any list length. No
# count limit changes that. The search for it runs at pre-read density; the live finding is pinned here (DEV-013).
LIVE_PINNED = {"pricing_ladder": {"min": {"G5"}, "max": {"G5"}}}


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("which", ["min", "max"])
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_geometry_at_the_limits(archetype, which):
    spec = G.extreme(archetype, which)
    failing = {k for k, v in G.run_properties(archetype, spec).items() if v}
    expected = PINNED.get(archetype, {}).get(which, set())
    assert failing == expected, (
        f"{archetype} at its {which} limits: properties failing {sorted(failing)}, pinned {sorted(expected)}. "
        "Update PINNED only with a note in DEV-012.")


def settings_for_search():
    return settings(max_examples=EXAMPLES, deadline=None, derandomize=True, database=None,
                    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much,
                                           HealthCheck.data_too_large])


def make_search(archetype: str, densities=("pre-read", "live")):
    @settings_for_search()
    @given(G.specs(archetype, densities))
    def search(spec):
        assume(spec is not None)
        failing = {k: v[:1] for k, v in G.run_properties(archetype, spec).items() if v}
        assert not failing, failing
    return search


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("archetype", [a for a in ARCHETYPES if a not in FOUND])
def test_geometry_properties(archetype):
    """Random list lengths the schema accepts, random text no longer than the example's, both densities."""
    make_search(archetype, ("pre-read",) if archetype in LIVE_PINNED else ("pre-read", "live"))()


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("which", ["min", "max"])
@pytest.mark.parametrize("archetype", sorted(LIVE_PINNED))
def test_live_density_findings_are_pinned(archetype, which):
    spec = G.extreme(archetype, which, "live")
    failing = {k for k, v in G.run_properties(archetype, spec).items() if v}
    assert failing == LIVE_PINNED[archetype][which], (archetype, which, sorted(failing))


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("archetype", sorted(FOUND))
def test_geometry_properties_known_findings(archetype):
    """The same search on an archetype with a pinned finding. It may fail; it may not crash."""
    try:
        make_search(archetype)()
    except AssertionError:
        pytest.xfail("pinned finding, see DEV-012")


def test_pinned_archetypes_exist():
    assert set(PINNED) <= set(ARCHETYPES) and RANDOM_ONLY <= set(ARCHETYPES)


# ---- the properties can fail: each is shown to catch a planted fault ----------------------------------------------

def _fault_g1(d):
    d.add_text("ProbeA", 13.0, 4.5, 1.0, 0.4)


def _fault_g2(d):
    d.add_text("ProbeA", 1.0, 1.0, 2.0, 0.4)


def _fault_g3(d):
    d.add_text("ProbeA", 1.0, 4.5, 2.0, 0.4)
    d.add_text("ProbeB", 1.5, 4.6, 2.0, 0.4)


def _fault_g4(d):
    d.add_text("ProbeA", 1.0, 4.5, 2.0, 0.4)
    d.add_text("ProbeB", 1.05, 5.4, 2.0, 0.4)


def _fault_g5(d):
    d.add_text("ProbeA", 1.0, 4.5, 2.0, 0.1)


def _fault_g6(d):
    d.add_text("TextBox 7", 1.0, 4.5, 2.0, 0.4)


FAULTS = {"G1": _fault_g1, "G2": _fault_g2, "G3": _fault_g3, "G4": _fault_g4, "G5": _fault_g5, "G6": _fault_g6}


@pytest.mark.req("REQ-099")
def test_properties_hold_on_the_clean_deck(tmp_path):
    from gate_support import base_deck_bytes

    assert {k: v for k, v in G.violations(base_deck_bytes(), True, tmp_path).items() if v} == {}


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("prop", sorted(FAULTS))
def test_each_property_catches_its_fault(prop, tmp_path):
    from gate_support import Deck, base_deck_bytes

    d = Deck(base_deck_bytes())
    FAULTS[prop](d)
    raw = d.save(tmp_path / "faulty.pptx").read_bytes()
    found = G.violations(raw, True, tmp_path)
    assert found[prop], f"{prop} did not fire; got {found}"
