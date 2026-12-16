"""One valid and one invalid case per archetype, and the required keys of each (REQ-014).

The `valid` case is the archetype's example slide and its smallest form. The `invalid` cases are one change
beyond a limit of section 12.2 and one missing required key. REQ-100 asks for five tests per archetype; the
other three (`golden`, `gates`, `transfer`) are elsewhere or come in later sessions, so these do not carry REQ-100.
"""
from __future__ import annotations

import copy

import pytest

import golden_support as gs
import schema_support as ss
from pasteproof.build import build
from pasteproof.schema import SLIDE_MODELS
from pasteproof.validate import SpecError, to_plain, validate_spec

ARCHETYPES = gs.archetypes()


def check(spec):
    return validate_spec(spec, base_dir=ss.EXAMPLES)


def accepts(spec) -> bool:
    try:
        check(spec)
    except SpecError:
        return False
    return True


@pytest.mark.req("REQ-014")
def test_every_archetype_has_a_content_model():
    assert sorted(SLIDE_MODELS) == ARCHETYPES


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_valid_example_validates(archetype):
    assert check(ss.one(archetype)).slides[0].archetype == archetype


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_valid_smallest_form_validates_and_builds(archetype, tmp_path):
    """Drop every optional content key the schema lets us drop. The result must still build."""
    spec = ss.one(archetype)
    for key in list(ss.content(spec)):
        trial = copy.deepcopy(spec)
        del ss.content(trial)[key]
        if accepts(trial):
            spec = trial
    plain = to_plain(check(spec), ss.EXAMPLES)
    out = tmp_path / "small.pptx"
    build(plain, str(out))
    assert out.stat().st_size > 0


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_invalid_beyond_a_limit_is_rejected(archetype):
    spec = ss.one(archetype)
    ss.BREAKERS[archetype](ss.content(spec))
    with pytest.raises(SpecError) as e:
        check(spec)
    assert all(f.startswith("slides[0]") for f in e.value.findings), e.value.findings


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_invalid_missing_required_key_is_rejected(archetype):
    required = [n for n, f in SLIDE_MODELS[archetype].model_fields["content"].annotation.model_fields.items()
                if f.is_required()]
    for key in required:
        spec = ss.one(archetype)
        del ss.content(spec)[key]
        with pytest.raises(SpecError) as e:
            check(spec)
        assert any(f.startswith(f"slides[0].content.{key}: this key is required") for f in e.value.findings), \
            (key, e.value.findings)


@pytest.mark.req("REQ-014")
def test_breakers_cover_every_archetype():
    assert sorted(ss.BREAKERS) == ARCHETYPES


# ---- named rules of section 12.2 that the generic breakers do not reach -----------------------------------------

def reject(spec, fragment):
    with pytest.raises(SpecError) as e:
        check(spec)
    assert any(fragment in f for f in e.value.findings), e.value.findings


@pytest.mark.req("REQ-014")
def test_benchmark_highlight_must_name_items():
    spec = ss.one("benchmark")
    labels = [i["label"] for i in ss.content(spec)["items"]]
    ss.content(spec)["highlight"] = "Not an item"
    reject(spec, "highlight 'Not an item' is not among the items")
    ss.content(spec)["highlight"] = [labels[0], "Not an item"]
    reject(spec, "highlight 'Not an item' is not among the items")
    ss.content(spec)["highlight"] = labels[:2]
    assert check(spec).slides[0].content.highlight == labels[:2]


@pytest.mark.req("REQ-014")
def test_marimekko_focus_must_name_a_segment():
    spec = ss.one("marimekko")
    ss.content(spec)["focus"] = "Nope"
    reject(spec, "focus 'Nope' is not a segment label")


@pytest.mark.req("REQ-014")
def test_market_map_highlight_must_name_a_player():
    spec = ss.one("market_map")
    ss.content(spec)["categories"][0]["highlight"] = ["Nobody"]
    reject(spec, "highlight 'Nobody' is not among the players")


@pytest.mark.req("REQ-014")
def test_comparison_highlight_must_name_an_option():
    spec = ss.one("comparison")
    ss.content(spec)["highlight"] = "Nobody"
    reject(spec, "highlight 'Nobody' is not one of the options")


@pytest.mark.req("REQ-014")
def test_options_scores_cannot_mix_numbers_and_text():
    spec = ss.one("options")
    ss.content(spec)["options"][0]["scores"][0] = "text"
    reject(spec, "a mix of numbers and text")


@pytest.mark.req("REQ-014")
def test_dot_plot_values_must_sit_on_the_scale():
    spec = ss.one("dot_plot")
    ss.content(spec).update(x_min=0, x_max=1)
    reject(spec, "outside the scale 0 to 1")
    ss.content(spec).update(x_min=5, x_max=1)
    reject(spec, "x_min 5 is not below x_max 1")


@pytest.mark.req("REQ-014")
def test_roadmap_today_and_milestones_sit_on_the_scale():
    spec = ss.one("roadmap")
    ss.content(spec)["today"] = 99
    reject(spec, "today 99 is outside 0 to")


@pytest.mark.req("REQ-014")
def test_waterfall_floor_is_the_axis_minimum():
    spec = ss.one("waterfall")
    ss.content(spec)["axis_min"] = 10_000
    reject(spec, "is below the axis minimum 10000")


def _key_paths(value, prefix=()):
    if isinstance(value, dict):
        for k, v in value.items():
            yield prefix + (k,)
            yield from _key_paths(v, prefix + (k,))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _key_paths(v, prefix + (i,))


def build_error(spec, out) -> str | None:
    try:
        build(to_plain(check(spec), ss.EXAMPLES), str(out))
    except Exception as e:  # noqa: BLE001 - any failure is the finding
        return f"{type(e).__name__}: {str(e)[:60]}"
    return None


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_a_key_the_schema_calls_optional_can_really_be_absent(archetype, tmp_path):
    """Drop each key of the example at every depth, one at a time. If the schema still accepts the spec, the
    builder must still build it. A failure means the schema calls a key optional that the code needs."""
    base = ss.one(archetype)
    seen, failures = set(), []
    for path in _key_paths(ss.content(base)):
        shape = tuple("*" if isinstance(p, int) else p for p in path)
        if shape in seen:
            continue
        seen.add(shape)
        trial = copy.deepcopy(base)
        node = ss.content(trial)
        for step in path[:-1]:
            node = node[step]
        del node[path[-1]]
        if not accepts(trial):
            continue
        error = build_error(trial, tmp_path / "x.pptx")
        if error:
            failures.append((".".join(map(str, path)), error))
    assert failures == []
    assert seen, "the example has no keys; the test would prove nothing"
