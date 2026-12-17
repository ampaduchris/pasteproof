"""REQ-083: the QW density rule. The rendered test runs in the render job; the exemption is tested everywhere."""
from __future__ import annotations

import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches

import render_support as R
from gate_support import sample_deck_spec
from golden_support import build_raw
from pasteproof.gates import quality


def _density_deck(path, share: float):
    """A blank slide with one dark block over the top `share` of the content area, full width."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    x, y, w, h = quality.CONTENT
    box = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h * share))
    box.name = "Block"
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0x1B, 0x2A, 0x41)
    box.line.fill.background()
    prs.save(path)
    return path


@pytest.mark.req("REQ-083")
def test_density_rule(tmp_path):
    """Two rendered fixtures on either side of 65%: 80% covered is reported, 40% is not."""
    R.require_renderer()
    over = quality.check(str(_density_deck(tmp_path / "over.pptx", 0.80)), render=True)
    under = quality.check(str(_density_deck(tmp_path / "under.pptx", 0.40)), render=True)
    assert [f["code"] for f in over.items if f["code"] == "QW"] == ["QW"]
    assert [f for f in under.items if f["code"] == "QW"] == []


@pytest.mark.req("REQ-083")
def test_filled_chart_slides_are_exempt_from_density(tmp_path):
    """The sample deck's two filled charts (marimekko, s_curve) are the slides the rule leaves out; no other is."""
    path = tmp_path / "sample.pptx"
    path.write_bytes(build_raw(sample_deck_spec()))
    prs = Presentation(str(path))
    names = {}
    for n, slide in enumerate(prs.slides, 1):
        names[n] = [s.name for s in slide.shapes]
    exempt = quality.filled_chart_slides(str(path))
    assert len(exempt) == 2
    for n in exempt:
        assert any(x.startswith(("Mekko_", "Chart_")) for x in names[n]), names[n]
    assert not any(x.startswith("Mekko_") for n in names if n not in exempt for x in names[n])


@pytest.mark.req("REQ-083")
def test_exemption_is_narrow(tmp_path):
    """A plain column chart with a band annotation is not a filled chart."""
    import archetype_support as A
    chart = {"kind": "column", "categories": ["a", "b", "c"], "series": [{"name": "S", "values": [1, 2, 3]}],
             "annotations": [{"type": "band", "from": "a", "to": "b"}]}
    path = tmp_path / "band.pptx"
    path.write_bytes(A.raw_for(A.spec_for("chart_takeaway", lambda c: c.update(chart=chart))))
    assert quality.filled_chart_slides(str(path)) == set()
