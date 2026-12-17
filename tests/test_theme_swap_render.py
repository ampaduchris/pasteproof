"""REQ-073: Gate 2 detects dependence on the destination file. Needs the renderer; runs in the render job."""
from __future__ import annotations

import pytest
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

import render_support as R
from pasteproof.gates import theme_swap


def _deck(path, kind: str):
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    # The background follows the theme unless it is fixed, and the hostile theme turns it yellow. Fix it, so that
    # each result below is about the one element under test and not about the slide behind it.
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    if kind == "theme_colour":
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(1), Inches(7), Inches(5))
        shape.fill.solid()
        shape.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_1
        shape.line.fill.background()
    elif kind == "theme_font":
        box = slide.shapes.add_textbox(Inches(0.5), Inches(1), Inches(9), Inches(5))
        box.text_frame.word_wrap = True
        run = box.text_frame.paragraphs[0].add_run()
        run.text = "Margin bridge for the pricing review, FY26 year to date"
        run.font.size = Pt(48)
        run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)  # colour is fixed, the font is the theme's
    else:  # control: a fixed colour and a named font depend on nothing
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(1), Inches(7), Inches(2))
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(0x0B, 0x1F, 0x3A)
        shape.line.fill.background()  # an autoshape's outline is the theme's accent unless it is switched off
        box = slide.shapes.add_textbox(Inches(0.5), Inches(4), Inches(9), Inches(2))
        box.text_frame.word_wrap = True
        run = box.text_frame.paragraphs[0].add_run()
        run.text = "Margin bridge for the pricing review"
        run.font.size = Pt(40)
        run.font.name = "Arial"
        run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
    prs.save(str(path))


@pytest.mark.req("REQ-073")
@pytest.mark.parametrize("kind,status", [("theme_colour", "CHANGED"), ("theme_font", "CHANGED"), ("control", "same")])
def test_theme_swap_has_teeth(kind, status, tmp_path):
    R.require_renderer()
    path = tmp_path / f"{kind}.pptx"
    _deck(path, kind)
    results = theme_swap.check(str(path), str(R.out_dir("theme-swap") / kind))
    assert [r["status"] for r in results] == [status], results
