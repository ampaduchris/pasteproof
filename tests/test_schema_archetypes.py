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


@pytest.mark.req("REQ-014")
def test_every_archetype_has_a_content_model():
    assert sorted(SLIDE_MODELS) == ARCHETYPES


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_valid_example_validates(archetype):
    check(ss.one(archetype))


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_valid_smallest_form_validates_and_builds(archetype, tmp_path):
    """Drop every optional content key the schema lets us drop. The result must still build."""
    spec = ss.one(archetype)
    for key in list(ss.content(spec)):
        trial = copy.deepcopy(spec)
        del ss.content(trial)[key]
        try:
            check(trial)
        except SpecError:
            continue
        spec = trial
    plain = to_plain(check(spec), ss.EXAMPLES)
    build(plain, str(tmp_path / "small.pptx"))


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
