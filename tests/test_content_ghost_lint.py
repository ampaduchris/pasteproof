"""Ghost table, evidence log and content lint (REQ-050 to REQ-054, section 7)."""
from __future__ import annotations

import copy
import io
import json
import re

import pytest
from pptx import Presentation
from typer.testing import CliRunner

import archetype_support as A
import schema_support as ss
from pasteproof import build as build_module
from pasteproof import validate
from pasteproof.cli import app

runner = CliRunner()
TITLE = "Realised discount rose six points in three years because exceptions are approved without a ceiling"


def slide(archetype: str, **keys) -> dict:
    s = copy.deepcopy(ss.one(archetype)["slides"][0])
    s.update(keys)
    return s


def deck(slides: list[dict], **deck_keys) -> dict:
    base = ss.one("columns")["deck"]
    base.update(deck_keys)
    return {"deck": base, "slides": slides}


def plain(spec: dict) -> dict:
    return validate.to_plain(validate.validate_spec(copy.deepcopy(spec), base_dir=ss.EXAMPLES), ss.EXAMPLES)


def lint(spec: dict) -> list[str]:
    import golden_support as gs
    raw = gs.build_raw(plain(spec))
    return build_module.lint(plain(spec), Presentation(io.BytesIO(raw)))


def write(tmp_path, spec, name="deck.json"):
    path = ss.EXAMPLES / f"_tmp_{name}"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def clean_deck():
    return deck([slide("columns", title=TITLE), slide("process", title=TITLE)])


# ---- REQ-050 ghost table ------------------------------------------------------------------------------------------

@pytest.mark.req("REQ-050")
def test_ghost_table_columns(tmp_path):
    evidence = [{"claim": "Claim one", "source": "Ledger", "counter": "None found", "confidence": "High"},
                {"claim": "Claim two", "source": "Survey", "counter": "Small sample", "confidence": "Low"}]
    spec = deck([slide("columns", title=TITLE, source="Source: fictional ledger", evidence=evidence),
                 slide("title"), slide("process", title=TITLE + " too", tracker="Second tracker")])
    path = write(tmp_path, spec)
    try:
        result = runner.invoke(app, ["ghost", str(path)])
    finally:
        path.unlink(missing_ok=True)
    assert result.exit_code == 0, result.output
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in result.output.strip().splitlines()]
    header, body = rows[0], rows[2:]
    assert set(header) == {"#", "Tracker", "Action title", "Archetype", "Key evidence", "Source"}
    assert len(body) == 3, "one row per slide"
    col = {name: i for i, name in enumerate(header)}
    assert [r[col["#"]] for r in body] == ["1", "2", "3"]
    assert body[0][col["Tracker"]] == ss.one("columns")["slides"][0]["tracker"]
    assert body[0][col["Action title"]] == TITLE and body[0][col["Archetype"]] == "columns"
    assert body[0][col["Source"]] == "Source: fictional ledger"
    assert body[0][col["Key evidence"]] == "Claim one; Claim two", "claims joined"
    assert body[1][col["Archetype"]] == "title" and body[1][col["Action title"]] == ss.content(ss.one("title"))["title"]
    assert body[2][col["Tracker"]] == "Second tracker"
    # built from the spec alone: the same table without building anything
    assert build_module.ghost(plain(spec)).count("\n") == len(body) + 1


# ---- REQ-052 and REQ-053 evidence log -----------------------------------------------------------------------------

CANARIES = ["CANARY-CLAIM-7731", "CANARY-SOURCE-7732", "CANARY-COUNTER-7733"]


def evidence_spec():
    evidence = [{"claim": CANARIES[0], "source": CANARIES[1], "counter": CANARIES[2], "confidence": "Medium"}]
    return deck([slide("columns", title=TITLE, source="Source: fictional ledger", notes="CANARY-NOTES-7734",
                       evidence=evidence), slide("process", title=TITLE)])


@pytest.mark.req("REQ-052")
def test_evidence_log_contents(tmp_path):
    spec = evidence_spec()
    path = write(tmp_path, spec)
    out = tmp_path / "kit.pptx"
    try:
        result = runner.invoke(app, ["build", str(path), "-o", str(out)])
    finally:
        path.unlink(missing_ok=True)
    assert result.exit_code == 0, result.output
    log = (tmp_path / "kit-evidence.md").read_text(encoding="utf-8")
    sections = re.split(r"^## ", log, flags=re.M)[1:]
    assert len(sections) == 2, "one section per slide"
    first = sections[0]
    assert first.startswith("Slide 1: ")
    for canary in CANARIES + ["Medium", "Source: fictional ledger", "CANARY-NOTES-7734"]:
        assert canary in first, canary
    assert re.search(r"\| Claim \| Source \| Counter-evidence \| Confidence \|", first)
    assert "CANARY" not in sections[1] and "Source line" not in sections[1], "nothing invented for a slide without any"


@pytest.mark.req("REQ-053")
def test_evidence_not_on_slides(tmp_path):
    raw = A.multi_raw([{"deck": evidence_spec()["deck"], "slides": [s]} for s in evidence_spec()["slides"]])
    parts = A.parts(raw)
    slide_parts = {n: b for n, b in parts.items() if n.startswith("ppt/slides/") or n.startswith("ppt/charts/")}
    for canary in CANARIES:
        assert not [n for n, b in slide_parts.items() if canary.encode() in b], f"{canary} appears on a slide"
    notes = [b for n, b in parts.items() if n.startswith("ppt/notesSlides/")]
    assert any(b"CANARY-NOTES-7734" in b for b in notes), "the notes do reach the notes page"
    assert not [n for n, b in parts.items() if any(c.encode() in b for c in CANARIES)], "nor anywhere else in the kit"
    path = write(tmp_path, evidence_spec(), "evidence.json")
    try:
        assert runner.invoke(app, ["build", str(path), "-o", str(tmp_path / "k.pptx")]).exit_code == 0
    finally:
        path.unlink(missing_ok=True)
    assert all(c in (tmp_path / "k-evidence.md").read_text(encoding="utf-8") for c in CANARIES), "present in the log"


# ---- REQ-054 content lint -----------------------------------------------------------------------------------------

def messages(spec: dict) -> list[str]:
    return lint(spec)


def has(msgs: list[str], fragment: str) -> list[str]:
    return [m for m in msgs if fragment in m]


@pytest.mark.req("REQ-054")
def test_content_lint_baseline_is_silent():
    assert messages(clean_deck()) == []


@pytest.mark.req("REQ-054")
def test_content_lint_rules():
    """One triggering and one passing spec per rule. Each message names the slide (a deck-wide rule names the count)."""
    # L1: a title ends with a full stop
    bad = deck([slide("columns", title=TITLE + "."), slide("process", title=TITLE)])
    assert has(messages(bad), "slide 1: action title ends with a full stop")
    assert not has(messages(clean_deck()), "full stop")
    # L2: fewer than 7 words
    short = deck([slide("columns", title=TITLE), slide("process", title="Six words only in this title")])
    assert has(messages(short), "slide 2: title has 6 words")
    seven = deck([slide("columns", title=TITLE), slide("process", title="Seven words are in this title now")])
    assert not has(messages(seven), "words; reads as a topic label")
    # L3: a data archetype without a source
    data = slide("benchmark", title=TITLE)
    data.pop("source", None)
    assert has(messages(deck([slide("columns", title=TITLE), data])), "slide 2: data slide without a source line")
    sourced = dict(copy.deepcopy(data), source="Source: fictional peer filings")
    assert not has(messages(deck([slide("columns", title=TITLE), sourced])), "without a source line")
    # L4: body words above the cap for the density
    wordy = slide("columns", title=TITLE)
    wordy["content"]["columns"][0]["points"] = [" ".join(["word"] * 40)] * 5
    assert has(messages(deck([slide("process", title=TITLE), wordy])), "slide 2:") and \
        has(messages(deck([slide("process", title=TITLE), wordy])), "pre-read cap is 170")
    live = deck([slide("columns", title=TITLE)], density="live")
    live["slides"][0]["content"]["columns"][0]["points"] = [" ".join(["word"] * 30)] * 3
    assert has(messages(live), "live cap is 60")
    assert not has(messages(clean_deck()), "cap is")
    # L5: the same archetype three times in a row (`custom` excepted)
    three = deck([slide("columns", title=TITLE)] * 3)
    assert has(messages(three), "slides 1-3: three 'columns' slides in a row")
    assert not has(messages(deck([slide("columns", title=TITLE), slide("process", title=TITLE),
                                  slide("columns", title=TITLE)])), "in a row")
    # L6: at least four chart slides and more than 70% with a takeaway panel
    charts = [slide("chart_takeaway", title=TITLE, source="Source: fictional ledger") for _ in range(2)] + \
             [slide("waterfall", title=TITLE, source="Source: fictional ledger"),
              slide("benchmark", title=TITLE, source="Source: fictional ledger")]
    charts[1], charts[2] = charts[2], charts[1]  # keep the same archetype from sitting three in a row
    assert has(messages(deck(charts)), "chart slides carry a takeaway panel")
    for s in charts[:2]:
        s["content"].pop("takeaways", None)
    assert not has(messages(deck(charts)), "chart slides carry a takeaway panel"), "two of four is not above 70%"
    assert not has(messages(deck(charts[:3])), "chart slides carry a takeaway panel"), "fewer than four chart slides"
    # L7: four or more points of four or more words, every one opening in bold
    bold = slide("columns", title=TITLE)
    bold["content"]["columns"][0]["points"] = [f"**Lead {i}** then the rest of the point" for i in range(4)]
    for col in bold["content"]["columns"][1:]:
        col["points"] = []
    msgs = messages(deck([slide("process", title=TITLE), bold]))
    assert has(msgs, "slide 2: every point opens with a bold lead-in")
    mixed = copy.deepcopy(bold)
    mixed["content"]["columns"][0]["points"][2] = "No bold lead-in in this point"
    assert not has(messages(deck([slide("process", title=TITLE), mixed])), "bold lead-in")
    # L8: an acronym never written out and not in known_acronyms
    acro = slide("columns", title=TITLE)
    acro["content"]["columns"][0]["points"] = ["The ZQX programme runs weekly"]
    msgs = messages(deck([slide("process", title=TITLE), acro]))
    assert has(msgs, "acronyms never written out") and has(msgs, "ZQX (slide 2)")
    assert not has(messages(deck([slide("process", title=TITLE), acro], known_acronyms=["ZQX"])), "ZQX")
    written = copy.deepcopy(acro)
    written["content"]["columns"][0]["points"] = ["The ZQX (zero quality exceptions) programme runs weekly"]
    assert not has(messages(deck([slide("process", title=TITLE), written])), "ZQX")
    # frame-free slides are exempt from L1 to L4
    exempt = deck([slide("columns", title=TITLE), slide("quote")])
    exempt["slides"][1]["content"]["text"] = "A short quotation."
    assert messages(exempt) == []
