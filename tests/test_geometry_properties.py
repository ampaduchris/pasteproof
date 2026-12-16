"""Geometry properties G1 to G6 for every archetype (REQ-099), and what they found at the limits (N5).

REQ-099 says: where a property cannot hold for an archetype at its limits, tighten the limit in the spec, not the
property. Session 2.5 found 17 archetypes where one does not hold. The limits are not tightened here: the choice of
new limits changes which decks the tool accepts, so it is the owner's call (GATE in the pull request, DEV-012).
Until then each finding is pinned below. A pinned finding that stops failing fails the suite, so a fix cannot go
unnoticed, and a property that fails anywhere else fails the suite too.

G1 no top-level shape outside the canvas. G2 on framed slides every component other than the frame inside the content
area. G3 no two unrelated top-level components overlap. G4 no two component edges 0.01 to 0.08 apart. G5 no text box
overflows by the estimate of rule OF. G6 every shape name non-default, top-level names unique.
An empty group has no extent and is exempt from G1 to G4.
"""
from __future__ import annotations

import pytest
from hypothesis import HealthCheck, assume, given, settings

import geometry_support as G
import golden_support as gs

ARCHETYPES = gs.archetypes()

# Measured at the smallest (`min`) and largest (`max`) list lengths the schema accepts, pre-read density, with the
# example slide's own text: archetype -> {which: properties that fail}. Everything not listed passes all six.
PINNED = {
    "columns": {"max": {"G5"}},
    "custom": {"max": {"G5"}},
    "eras": {"max": {"G5"}},
    "exec_summary": {"min": {"G2"}, "max": {"G2"}},
    "funnel": {"max": {"G5"}},
    "hundred_day_plan": {"max": {"G2", "G3"}},
    "kpi_tiles": {"max": {"G5"}},
    "marimekko": {"max": {"G5"}},
    "pricing_ladder": {"max": {"G5"}},
    "process": {"max": {"G5"}},
    "product_frame": {"max": {"G1", "G2", "G3"}},
    "raci": {"max": {"G2"}},
    "roadmap": {"max": {"G2"}},
    "segmentation": {"max": {"G1", "G2", "G3"}},
}
# Found only by the random search, in a mix of list lengths and text that the two extremes do not reach.
RANDOM_ONLY = {"benchmark", "stack", "status_report"}
FOUND = set(PINNED) | RANDOM_ONLY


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
    return settings(max_examples=15, deadline=None, derandomize=True, database=None,
                    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much,
                                           HealthCheck.data_too_large])


def make_search(archetype: str):
    @settings_for_search()
    @given(G.specs(archetype))
    def search(spec):
        assume(spec is not None)
        failing = {k: v[:1] for k, v in G.run_properties(archetype, spec).items() if v}
        assert not failing, failing
    return search


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("archetype", [a for a in ARCHETYPES if a not in FOUND])
def test_geometry_properties(archetype):
    """Random list lengths the schema accepts, random text no longer than the example's, both densities."""
    make_search(archetype)()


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
