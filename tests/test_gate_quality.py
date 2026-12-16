"""Gate 3, the quality check (REQ-080 to REQ-082, REQ-084). REQ-083 and REQ-085 need a renderer: session 2.6."""
from __future__ import annotations

import pytest

from gate_support import Deck, base_deck_bytes, probe_text_deck, q, sample_deck_spec
from golden_support import build_raw
from pasteproof.gates import quality


def codes(report) -> list[str]:
    return [f["code"] for f in report.items]


def run_gate(deck: Deck, tmp_path):
    return quality.check(str(deck.save(tmp_path / "q.pptx")))


def clean_deck() -> Deck:
    return Deck(base_deck_bytes())


# ---- REQ-080: contrast ---------------------------------------------------------------------------------------------

# Ratios as published for the WCAG 2 formula (foreground on white), to two places.
KNOWN_RATIOS = [
    ("000000", "FFFFFF", 21.00), ("FFFFFF", "FFFFFF", 1.00), ("767676", "FFFFFF", 4.54), ("777777", "FFFFFF", 4.48),
    ("595959", "FFFFFF", 7.00), ("949494", "FFFFFF", 3.03), ("959595", "FFFFFF", 3.00), ("808080", "FFFFFF", 3.95),
    ("FF0000", "FFFFFF", 4.00), ("0000FF", "FFFFFF", 8.59), ("00FF00", "FFFFFF", 1.37),
]


@pytest.mark.req("REQ-080")
@pytest.mark.parametrize("fg,bg,ratio", KNOWN_RATIOS)
def test_contrast_ratio_matches_wcag(fg, bg, ratio):
    assert quality.contrast(fg, bg) == pytest.approx(ratio, abs=0.006)
    assert quality.contrast(bg, fg) == quality.contrast(fg, bg)


# colour on white, size in points, bold, reported?  Normal text needs 4.5; 18 pt, or 14 pt bold, needs 3.
CONTRAST_CASES = [
    ("767676", 12, False, False),   # 4.54 against 4.5
    ("777777", 12, False, True),    # 4.48
    ("767676", 17.99, False, False),
    ("777777", 17.99, False, True),  # just under 18 pt: still normal text
    ("949494", 18, False, False),   # 3.03 against 3
    ("959595", 18, False, True),    # 2.995
    ("949494", 14, True, False),    # 14 pt bold is large
    ("959595", 14, True, True),
    ("949494", 13.99, True, True),  # just under 14 pt bold: normal text
    ("949494", 14, False, True),    # 14 pt regular is normal text
]


@pytest.mark.req("REQ-080")
@pytest.mark.parametrize("colour,size,bold,reported", CONTRAST_CASES)
def test_contrast_rule(tmp_path, colour, size, bold, reported):
    d = clean_deck()
    d.add_text("Probe", 1.0, 4.5, 4.0, 0.5, text="Readable", size=size, color=colour, fill="FFFFFF", bold=bold)
    got = [f for f in run_gate(d, tmp_path).items if f["code"] == "QC"]
    assert bool(got) is reported
    if reported:
        assert got[0]["level"] == "WARN" and got[0]["slide"] == 4 and got[0]["shape"] == "Probe"


@pytest.mark.req("REQ-080")
def test_contrast_uses_the_fill_beneath(tmp_path):
    """The same text colour passes on a dark fill and fails on a mid-grey one."""
    for fill, reported in (("0B1F3A", False), ("808080", True)):
        d = clean_deck()
        d.add_text("Probe", 1.0, 4.5, 4.0, 0.5, text="Readable", size=12, color="FFFFFF", fill=fill)
        got = [f for f in run_gate(d, tmp_path).items if f["code"] == "QC"]
        assert bool(got) is reported, fill


# ---- REQ-081: colour blindness -------------------------------------------------------------------------------------

# a, b, ordinary distance above 60, distance after the deuteranopia simulation below 30. Reported when both hold.
# Measured with the Machado 2009 matrix of the gate; the ordinary and simulated distances are in the comments.
COLOUR_PAIRS = [
    ("B5651D", "6B8E23", True, True),     # brown and olive: 84.8, 16.4
    ("556B2F", "A52A2A", True, True),     # dark olive and brown: 103.2, 13.3
    ("E15759", "59A14F", True, True),     # red and green: 155.2, 3.1
    ("D55E00", "009E73", True, False),    # vermillion and bluish green, a colour-blind-safe pair
    ("0B1F3A", "808080", True, False),    # navy and grey
    ("0B1F3A", "0B2A3A", False, True),    # near twins: 11.0 ordinary, 18.7 simulated; not reported, the ordinary distance is too small
    ("B5651D", "818221", False, True),    # 59.67 ordinary, 12.2 simulated: just under 60
    ("B5651D", "808221", True, True),     # 60.55, 12.4: just over 60
    ("B5651D", "DB413F", True, True),     # 62.42, 29.84: just under 30 after simulation
    ("B5651D", "DD413F", True, False),    # 63.66, 30.09: just over 30
]


def chart_deck(a: str, b: str) -> Deck:
    """The clean deck with its chart series in colour `a` and one data point in colour `b`."""
    from lxml import etree

    d = clean_deck()
    ser = d.xml("ppt/charts/chart1.xml").find(".//" + q("c:ser"))
    ser.find(q("c:spPr")).find(".//" + q("a:srgbClr")).set("val", a)
    dpt = etree.fromstring(
        '<c:dPt xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><c:idx val="1"/><c:spPr><a:solidFill>'
        f'<a:srgbClr val="{b}"/></a:solidFill></c:spPr></c:dPt>')
    ser.insert(list(ser).index(ser.find(q("c:dLbls"))), dpt)
    return d


@pytest.mark.req("REQ-081")
@pytest.mark.parametrize("a,b,far,collapses", COLOUR_PAIRS)
def test_colour_pair_table_is_consistent(a, b, far, collapses):
    assert (quality.dist(quality.rgb(a), quality.rgb(b)) > 60) is far
    assert (quality.dist(quality.deuteranopia(a), quality.deuteranopia(b)) < 30) is collapses


@pytest.mark.req("REQ-081")
@pytest.mark.parametrize("a,b,far,collapses", COLOUR_PAIRS)
def test_colour_blind_rule(tmp_path, a, b, far, collapses):
    report = run_gate(chart_deck(a, b), tmp_path)
    got = [f for f in report.items if f["code"] == "QB"]
    assert bool(got) is (far and collapses)
    if got:
        assert got[0]["level"] == "WARN" and got[0]["slide"] == 2


# ---- REQ-082: alignment near misses --------------------------------------------------------------------------------

def aligned_pair(tmp_path, gap_emu: int, edge: str = "left"):
    d = clean_deck()
    one = d.add_text("ProbeA", 1.0, 4.5, 2.0, 0.4)
    two = d.add_text("ProbeB", 5.0, 5.4, 2.0, 0.4)
    off = two.find(".//" + q("a:off"))
    if edge == "left":
        off.set("x", str(int(one.find(".//" + q("a:off")).get("x")) + gap_emu))
    else:
        off.set("y", str(int(one.find(".//" + q("a:off")).get("y")) + gap_emu))
        off.set("x", str(int(one.find(".//" + q("a:off")).get("x")) + 3 * 914400))
    return run_gate(d, tmp_path)


@pytest.mark.req("REQ-082")
@pytest.mark.parametrize("gap_emu,reported", [
    (0, False),          # exactly aligned
    (9143, False),       # just under 0.01 inch
    (9144, True),        # 0.01 inch, included
    (36576, True),       # 0.04
    (73152, True),       # 0.08 inch, included
    (73153, False),      # just over 0.08
    (914400, False),     # a whole inch apart
])
@pytest.mark.parametrize("edge", ["left", "top"])
def test_alignment_near_miss_rule(tmp_path, gap_emu, reported, edge):
    got = [f for f in aligned_pair(tmp_path, gap_emu, edge).items if f["code"] == "QA"]
    assert bool(got) is reported
    if reported:
        assert got[0]["level"] == "WARN" and got[0]["slide"] == 4
        assert {"ProbeA", "ProbeB"} == set(got[0]["shape"].split(" / "))
        assert edge in got[0]["msg"]


@pytest.mark.req("REQ-082")
def test_alignment_ignores_frame_shapes(tmp_path):
    """The frame's own parts (Tracker, Title, Source, PageNo, Sticker) are not compared."""
    d = clean_deck()
    d.add_text("Title", 0.55, 2.0, 2.0, 0.3)
    d.add_text("Tracker", 0.58, 3.0, 2.0, 0.3)
    assert "QA" not in codes(run_gate(d, tmp_path))


# ---- REQ-084: wording ----------------------------------------------------------------------------------------------

@pytest.mark.req("REQ-084")
@pytest.mark.parametrize("text,phrases", [
    ("We leverage the data", ["leverage"]),
    ("A SEAMLESS journey", ["journey", "seamless"]),
    ("Plain words about margin and mix", []),
    ("It was leveraged by teams", []),
])
def test_wording_rule_in_gate(tmp_path, text, phrases):
    report = quality.check(str(probe_text_deck(tmp_path, text)))
    hits = [f for f in report.items if f["code"] == "QT"]
    if not phrases:
        assert hits == []
        return
    assert len(hits) == 1 and hits[0]["level"] == "WARN" and hits[0]["slide"] == 4
    assert hits[0]["msg"].endswith(", ".join(phrases))


@pytest.mark.req("REQ-084")
def test_wording_rule_reads_table_cells_and_names_the_slide(tmp_path):
    d = clean_deck()
    cell = d.xml("ppt/slides/slide1.xml").find(".//" + q("a:tc")).find(".//" + q("a:t"))
    cell.text = "Unlock value"
    hits = [f for f in run_gate(d, tmp_path).items if f["code"] == "QT"]
    assert [h["slide"] for h in hits] == [1]
    assert hits[0]["msg"].endswith("unlock")


# ---- not tagged: what the gate does without a renderer -------------------------------------------------------------

def test_sample_deck_has_no_findings_without_render(tmp_path):
    """E2 of the spec: the examples raise nothing in Gate 3 when density is not measured. REQ-085 needs --render."""
    spec = sample_deck_spec()
    out = tmp_path / "sample.pptx"
    out.write_bytes(build_raw(spec))
    assert quality.check(str(out)).items == []
