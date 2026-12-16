"""Support for the characterisation tests (REQ-093 to REQ-095).

Builds the sample slide of one archetype with the imported code, then reduces
the kit to a normalised, readable text form. Nothing here changes the code
under test.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill" / "scripts"
EXAMPLES = ROOT / "skill" / "examples"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build as build_module  # noqa: E402
from deckkit import fit  # noqa: E402
from deckkit.archetypes import REGISTRY  # noqa: E402

# The first example spec that holds the archetype supplies its sample slide.
SAMPLE_SOURCES = ("gallery.json", "showcase-v2.json", "test-spec.json")

FIXED_TIME = "2000-01-01T00:00:00Z"
FIELD_RE = re.compile(r'(<a:fld id=")\{[0-9A-Fa-f-]+\}(" type="slidenum")')
TIME_RE = re.compile(r"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:)")
# Parts printed in full in the golden. Every other part is recorded by hash.
FULL_PARTS = re.compile(r"^(ppt/slides/slide\d+\.xml|ppt/slides/_rels/.*|ppt/charts/.*|ppt/notesSlides/notesSlide\d+\.xml)$")


def archetypes() -> list[str]:
    return sorted(REGISTRY)


def sample(archetype: str) -> tuple[str, int, dict]:
    """Return (source file, slide index, one-slide spec) for the archetype."""
    for name in SAMPLE_SOURCES:
        spec = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
        for i, slide in enumerate(spec["slides"]):
            if slide.get("archetype") == archetype:
                one = {"deck": spec.get("deck", {}), "slides": [copy.deepcopy(slide)],
                       "_base_dir": str(EXAMPLES)}
                return name, i, one
    raise LookupError(f"no sample slide for {archetype}")


def build_raw(spec: dict) -> bytes:
    """Build a kit with the imported code and return its bytes, unaltered.

    The imported code measures text with whichever Arial or Georgia file the
    machine has, so widths differ between a laptop and a CI runner. For the
    build only, the tests make `fit` use its own font-free estimate (the code
    path it takes when no font is found). Real-font fidelity is REQ-097, in the
    pinned render image. This changes the test's view of `fit`, not the code.
    """
    if not hasattr(fit, "_font"):
        raise RuntimeError("deckkit.fit._font is gone: the goldens' font-free patch (DEV-009) "
                           "no longer applies. Move the patch to the new measurement seam; "
                           "do not regenerate the goldens.")
    original = fit._font
    fit._font = lambda *args, **kwargs: (None, 1.0)
    try:
        if fit.text_width_in("ab", 10) != 2 * 10 * 0.52 / 72.0:
            raise RuntimeError("fit.text_width_in no longer uses the font-free estimate under the "
                               "DEV-009 patch. Fix the patch; do not regenerate the goldens.")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "deck.pptx"
            build_module.build(copy.deepcopy(spec), str(out))
            return out.read_bytes()
    finally:
        fit._font = original


def _slide_number(name: str) -> str:
    m = re.search(r"slide(\d+)\.xml$", name)
    return m.group(1) if m else "0"


def _normalise_xml_text(name: str, text: str) -> str:
    text = FIELD_RE.sub(lambda m: f"{m.group(1)}{{SLIDENUM-{_slide_number(name)}}}{m.group(2)}", text)
    return TIME_RE.sub(lambda m: f"{m.group(1)}{FIXED_TIME}{m.group(2)}", text)


def _normalise_xlsx(data: bytes) -> bytes:
    src = zipfile.ZipFile(io.BytesIO(data))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            body = src.read(info.filename)
            if info.filename.endswith(".xml") or info.filename.endswith(".rels"):
                body = _normalise_xml_text(info.filename, body.decode("utf-8")).encode("utf-8")
            new = zipfile.ZipInfo(info.filename, date_time=(2000, 1, 1, 0, 0, 0))
            dst.writestr(new, body)
    return buf.getvalue()


def normalise(kit: bytes) -> dict[str, bytes]:
    """REQ-095: fix the three sources of run-to-run variation, alter nothing else."""
    parts: dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(kit)) as z:
        for info in z.infolist():
            body = z.read(info.filename)
            if info.filename.endswith((".xml", ".rels")):
                body = _normalise_xml_text(info.filename, body.decode("utf-8")).encode("utf-8")
            elif info.filename.endswith(".xlsx"):
                body = _unzip_hash(body)
            parts[info.filename] = body
    return parts


def _unzip_hash(xlsx: bytes) -> bytes:
    """Embedded workbook: its parts, normalised, listed with a hash each."""
    with zipfile.ZipFile(io.BytesIO(_normalise_xlsx(xlsx))) as z:
        lines = [f"{n} sha256={hashlib.sha256(z.read(n)).hexdigest()}" for n in sorted(z.namelist())]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _pretty(body: bytes) -> str:
    root = etree.fromstring(body)
    return etree.tostring(root, pretty_print=True, encoding="unicode")


def render_golden(archetype: str) -> str:
    """The golden text: header, then every part in name order."""
    source, index, spec = sample(archetype)
    parts = normalise(build_raw(spec))
    out = [f"archetype: {archetype}", f"sample: {source} slide {index}", f"parts: {len(parts)}", ""]
    for name in sorted(parts):
        body = parts[name]
        if FULL_PARTS.match(name):
            out += [f"=== {name} (full)", _pretty(body).rstrip(), ""]
        elif name.endswith(".xlsx"):
            out += [f"=== {name} (workbook parts)", body.decode("utf-8").rstrip(), ""]
        else:
            out += [f"=== {name} (sha256 {hashlib.sha256(body).hexdigest()}, {len(body)} bytes)", ""]
    return "\n".join(out)
