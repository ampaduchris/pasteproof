"""Validation of the deck spec as a whole (REQ-010 to REQ-018, and the shared types of section 5.3)."""
from __future__ import annotations

import copy
import json
import shutil

import pytest
import yaml

import golden_support as gs
import schema_support as ss
from pasteproof.schema.export import committed_path, json_schema, json_schema_text
from pasteproof.validate import SpecError, load_spec, to_plain, type_name, validate_spec


def check(spec, base=ss.EXAMPLES):
    return validate_spec(spec, base_dir=base)


def findings(spec) -> list[str]:
    with pytest.raises(SpecError) as e:
        check(spec)
    return e.value.findings


def chart_spec():
    return copy.deepcopy(ss.content(ss.one("chart_takeaway"))["chart"])


def with_chart(chart):
    spec = ss.one("chart_takeaway")
    ss.content(spec)["chart"] = chart
    return spec


@pytest.mark.req("REQ-011")
def test_validation_error_format():
    spec = ss.one("process")
    ss.content(spec)["steps"][2]["title"] = 7
    (line,) = findings(spec)
    assert line.startswith("slides[0].content.steps[2].title: ")
    assert "string" in line.lower() or "str" in line
    assert line.endswith("(got integer)")


@pytest.mark.req("REQ-011")
def test_all_errors_reported():
    spec = ss.one("process")
    ss.content(spec)["steps"][0]["title"] = 7
    ss.content(spec)["steps"][1]["bogus"] = True
    del spec["deck"]["author"]
    lines = findings(spec)
    assert len(lines) == 3, lines
    paths = sorted(l.split(":")[0] for l in lines)
    assert paths == ["deck.author", "slides[0].content.steps[0].title", "slides[0].content.steps[1].bogus"]


@pytest.mark.req("REQ-011")
def test_error_path_has_no_union_noise():
    spec = ss.one("custom")
    ss.content(spec)["components"][0]["x"] = "left"
    (line,) = findings(spec)
    assert line.startswith("slides[0].content.components[0].x: ")


@pytest.mark.req("REQ-010")
def test_validation_happens_before_any_build(monkeypatch):
    """A spec with an error on slide 3 never reaches the builder."""
    from pasteproof import build as builder

    def boom(*a, **k):
        raise AssertionError("the builder ran")
    monkeypatch.setattr(builder, "build", boom)
    spec = ss.one("process")
    spec["slides"] = spec["slides"] * 3
    ss.content({"slides": [spec["slides"][2]]})  # same object: the three slides are shared copies
    spec["slides"] = [copy.deepcopy(s) for s in spec["slides"]]
    spec["slides"][2]["content"]["steps"] = []
    assert findings(spec)


@pytest.mark.req("REQ-012")
@pytest.mark.parametrize("where", ["deck", "slide", "content", "nested"])
def test_unknown_keys_rejected(where):
    spec = ss.one("process")
    target = {"deck": spec["deck"], "slide": spec["slides"][0], "content": ss.content(spec),
              "nested": ss.content(spec)["steps"][0]}[where]
    target["surprise"] = 1
    lines = findings(spec)
    assert len(lines) == 1 and "unknown key" in lines[0] and "surprise" in lines[0]


@pytest.mark.req("REQ-013")
def test_unknown_archetype_suggests():
    spec = ss.one("waterfall")
    spec["slides"][0]["archetype"] = "waterfal"
    (line,) = findings(spec)
    assert "unknown archetype 'waterfal'" in line
    near = line.split("closest: ")[1].split(" (")[0].split(", ")
    assert len(near) == 3 and near[0] == "waterfall"


@pytest.mark.req("REQ-013")
def test_missing_archetype_is_named():
    spec = ss.one("waterfall")
    del spec["slides"][0]["archetype"]
    (line,) = findings(spec)
    assert line.startswith("slides[0].archetype: this key is required")


@pytest.mark.req("REQ-015")
@pytest.mark.parametrize("value", ["#0B1F3A", "0B1F3", "0B1F3AFF", "blue-ish", "NAVY", 7])
def test_colour_values_rejected(value):
    spec = ss.one("process")
    ss.content(spec)["color"] = value
    (line,) = findings(spec)
    assert line.startswith("slides[0].content.color: ")


@pytest.mark.req("REQ-015")
@pytest.mark.parametrize("value", ["navy", "accent", "0B1F3A", "0b1f3a"])
def test_colour_values_accepted(value):
    spec = ss.one("process")
    ss.content(spec)["color"] = value
    check(spec)


@pytest.mark.req("REQ-016")
def test_unknown_icon_suggests():
    spec = ss.one("flywheel")
    ss.content(spec)["nodes"][0]["icon"] = "usres"
    (line,) = findings(spec)
    assert "unknown icon 'usres'" in line
    assert "users" in line.split("closest names: ")[1]


@pytest.mark.req("REQ-017")
@pytest.mark.parametrize("name", ["gallery", "showcase-v2", "test-spec"])
def test_yaml_json_equivalence(name, tmp_path):
    data = json.loads((ss.EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    shutil.copytree(ss.EXAMPLES / "assets", tmp_path / "assets")  # image paths are relative to the spec
    j, y = tmp_path / "d.json", tmp_path / "d.yaml"
    j.write_text(json.dumps(data), encoding="utf-8")
    y.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    lj, ly = load_spec(j), load_spec(y)
    assert ss.dumps(lj.data) == ss.dumps(ly.data)
    pj, py = (to_plain(check(x.data, x.base_dir), x.base_dir) for x in (lj, ly))
    assert ss.dumps(pj) == ss.dumps(py)


@pytest.mark.req("REQ-017")
def test_yaml_and_json_build_the_same_normalised_kit(tmp_path):
    spec = ss.one("waterfall")
    j, y = tmp_path / "d.json", tmp_path / "d.yaml"
    j.write_text(json.dumps(spec), encoding="utf-8")
    y.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    kits = []
    for p in (j, y):
        loaded = load_spec(p)
        plain = to_plain(check(loaded.data, loaded.base_dir), loaded.base_dir)
        kits.append(gs.normalise(gs.build_raw(plain)))
    assert kits[0] == kits[1]


def test_yaml_is_read_with_the_safe_loader(tmp_path):
    p = tmp_path / "evil.yaml"
    p.write_text("deck: !!python/object/apply:os.system ['echo no']\nslides: []\n", encoding="utf-8")
    with pytest.raises(SpecError):
        load_spec(p)


def test_a_file_that_is_not_a_mapping_is_a_spec_error(tmp_path):
    p = tmp_path / "list.yaml"
    p.write_text("- one\n- two\n", encoding="utf-8")
    with pytest.raises(SpecError, match="top level must be a mapping"):
        load_spec(p)


def test_type_names():
    assert [type_name(v) for v in (None, True, 1, 1.5, "s", [], {})] == [
        "null", "boolean", "integer", "number", "string", "list", "object"]


# ---- the exported JSON Schema (REQ-005, REQ-018) ------------------------------------------------------------

@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-018")
def test_schema_export_matches_committed():
    assert committed_path().read_text(encoding="utf-8") == json_schema_text()


@pytest.mark.req("REQ-018")
def test_schema_carries_the_count_limits():
    """Limits live in the models, so they show in the schema: `process` takes 3 to 6 steps."""
    schema = json_schema()
    defs = schema["$defs"]
    steps = defs["Process"]["properties"]["steps"]
    assert (steps["minItems"], steps["maxItems"]) == (3, 6)
    assert defs["MarketSizing"]["properties"]["levels"]["minItems"] == 3


@pytest.mark.req("REQ-018")
def test_schema_lists_all_44_archetypes():
    schema = json_schema()
    mapping = schema["$defs"]["DeckSpec"]["properties"]["slides"] if "DeckSpec" in schema["$defs"] else \
        schema["properties"]["slides"]["items"]["discriminator"]["mapping"]
    assert len(mapping) == 44


# ---- charts (section 5.3) ----------------------------------------------------------------------------------

@pytest.mark.req("REQ-021")
def test_chart_shape_validation():
    chart = chart_spec()
    chart["series"][0]["values"] = chart["series"][0]["values"][:-1]
    (line,) = findings(with_chart(chart))
    assert "values for 4 categories" in line
    pie = chart_spec()
    pie.update(kind="pie")
    assert "exactly one series" in findings(with_chart(pie))[0]
    one = chart_spec()
    one["series"] = one["series"][:1]
    one["kind"] = "pie"
    check(with_chart(one))


@pytest.mark.req("REQ-022")
def test_focus_unknown_name():
    chart = chart_spec()
    chart["focus"] = ["Nonexistent"]
    (line,) = findings(with_chart(chart))
    assert "focus 'Nonexistent'" in line and "closest" in line


@pytest.mark.req("REQ-022")
def test_focus_names_series_when_there_are_several():
    chart = chart_spec()
    chart["focus"] = [chart["series"][0]["name"]]
    check(with_chart(chart))
    chart["focus"] = [chart["categories"][0]]
    assert findings(with_chart(chart))


@pytest.mark.req("REQ-023")
@pytest.mark.parametrize("kind,annotation,ok", [
    ("column", {"type": "cagr", "from": "A", "to": "B"}, True),
    ("bar", {"type": "cagr", "from": "A", "to": "B"}, False),
    ("bar", {"type": "ref_line", "value": 3}, True),
    ("bar", {"type": "band", "from": "A", "to": "B"}, True),
    ("pie", {"type": "ref_line", "value": 3}, False),
    ("stacked_column", {"type": "callout", "category": "A", "text": "x"}, False),
    ("line", {"type": "callout", "category": "A", "text": "x"}, True),
    ("line", {"type": "delta", "from": "A", "to": "B"}, True),
])
def test_annotation_kinds_by_chart(kind, annotation, ok):
    chart = {"kind": kind, "categories": ["A", "B"], "series": [{"name": "S", "values": [1, 2]}], "annotations": [annotation]}
    if ok:
        check(with_chart(chart))
    else:
        (line,) = findings(with_chart(chart))
        assert "is not drawn on" in line


def test_annotation_names_must_be_categories():
    chart = chart_spec()
    chart["annotations"] = [{"type": "band", "from": "Nope", "to": chart["categories"][0]}]
    assert "not a category" in findings(with_chart(chart))[0]


def test_chart_spec_rejects_keys_outside_section_5_3():
    chart = chart_spec()
    chart["font_size"] = 12
    assert "unknown key" in findings(with_chart(chart))[0]


# ---- slide level ------------------------------------------------------------------------------------------

def test_framed_slides_need_tracker_and_title():
    spec = ss.one("process")
    del spec["slides"][0]["tracker"]
    del spec["slides"][0]["title"]
    assert sorted(l.split(":")[0] for l in findings(spec)) == ["slides[0].title", "slides[0].tracker"]


def test_frame_free_slides_take_no_tracker_or_title():
    spec = ss.one("quote")
    check(spec)
    spec["slides"][0]["tracker"] = "Context"
    assert "unknown key" in findings(spec)[0]


def test_deck_needs_title_and_author():
    spec = ss.one("quote")
    del spec["deck"]["title"]
    del spec["deck"]["author"]
    assert sorted(l.split(":")[0] for l in findings(spec)) == ["deck.author", "deck.title"]


def test_palette_overrides_use_known_keys_and_hex():
    spec = ss.one("quote")
    spec["deck"]["palette"] = {"accent": "112233"}
    check(spec)
    spec["deck"]["palette"] = {"nope": "112233", "navy": "12"}
    assert len(findings(spec)) == 1  # the model validator reports the first bad entry


def test_spec_without_slides_is_rejected():
    spec = ss.one("quote")
    spec["slides"] = []
    assert "slides" in findings(spec)[0]


def test_numbers_keep_their_type_through_validation():
    """The builder formats 3 and 3.0 differently, so validation must not turn one into the other."""
    spec = ss.one("roadmap")
    c = ss.content(spec)
    c["today"] = 2
    c["rows"][0]["bars"][0]["end"] = 3.0
    plain = to_plain(check(spec), ss.EXAMPLES)
    assert type(plain["slides"][0]["content"]["today"]) is int
    assert type(plain["slides"][0]["content"]["rows"][0]["bars"][0]["end"]) is float


def test_a_boolean_is_not_a_number():
    spec = ss.one("roadmap")
    ss.content(spec)["today"] = True
    assert "must be a number" in findings(spec)[0]
