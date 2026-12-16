"""The command line: build, ghost, schema, and the exit codes (REQ-001 to REQ-003, REQ-005, REQ-006, REQ-010)."""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

import schema_support as ss
from pasteproof import __version__
from pasteproof.cli import app
from pasteproof.schema.export import json_schema_text

runner = CliRunner()
EXAMPLE = ss.EXAMPLES / "test-spec.json"


def run(*args):
    return runner.invoke(app, [str(a) for a in args])


def listing(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


@pytest.mark.req("REQ-001")
def test_cli_build_end_to_end(tmp_path):
    """Validate, build, write the evidence log beside the kit, print the lint, run Gates 1 and 3.

    Run on `skill/examples/test-spec.json`: the sample deck of session 2.7 does not exist yet.
    """
    out = tmp_path / "deck.pptx"
    r = run("build", EXAMPLE, "-o", out)
    assert r.exit_code == 0, r.output
    assert out.exists() and zipfile.is_zipfile(out)
    log = tmp_path / "deck-evidence.md"
    assert log.exists() and log.read_text(encoding="utf-8").startswith("# Evidence log: ")
    assert re.search(r"built .*deck\.pptx \(6 slides\)", r.output)
    assert "Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings." in r.output


@pytest.mark.req("REQ-001")
def test_build_prints_the_content_lint(tmp_path):
    spec = ss.one("process")
    spec["slides"][0]["title"] = "Short."
    p = tmp_path / "s.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    r = run("build", p, "-o", tmp_path / "o.pptx")
    assert r.exit_code == 0, r.output
    assert "LINT slide 1: action title ends with a full stop" in r.output


@pytest.mark.req("REQ-001")
def test_build_reads_yaml(tmp_path):
    import yaml
    p = tmp_path / "s.yaml"
    p.write_text(yaml.safe_dump(ss.one("process"), sort_keys=False), encoding="utf-8")
    assert run("build", p, "-o", tmp_path / "o.pptx").exit_code == 0


@pytest.mark.req("REQ-002")
def test_build_fails_on_transfer_error(tmp_path, monkeypatch):
    """A theme colour planted in a shape through a test hook: Gate 1 reports an ERROR, exit 1, kit still written."""
    from pasteproof.deckkit.deck import Deck
    real_save = Deck.save

    def save_with_theme_colour(self, path):
        real_save(self, path)
        with zipfile.ZipFile(path) as z:
            parts = {i.filename: z.read(i.filename) for i in z.infolist()}
        slide = parts["ppt/slides/slide1.xml"].decode("utf-8")
        head, tail = slide.split("</p:bg>", 1)  # the background is not a shape; plant the colour in a shape
        planted_tail = re.sub(r'<a:srgbClr val="[0-9A-Fa-f]{6}"/>', '<a:schemeClr val="accent1"/>', tail, count=1)
        assert planted_tail != tail
        planted = head + "</p:bg>" + planted_tail
        parts["ppt/slides/slide1.xml"] = planted.encode("utf-8")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for name, body in parts.items():
                z.writestr(name, body)

    monkeypatch.setattr(Deck, "save", save_with_theme_colour)
    out = tmp_path / "deck.pptx"
    r = run("build", EXAMPLE, "-o", out)
    assert r.exit_code == 1, r.output
    assert out.exists()
    errors = [l for l in r.output.splitlines() if l.startswith("ERROR")]
    assert errors and all("slide 1" in l for l in errors)
    assert "Gate 1: " in r.output and " 0 errors" not in r.output.split("Gate 1:")[1].split(".")[0]


@pytest.mark.req("REQ-003")
def test_ghost_writes_nothing(tmp_path):
    spec = tmp_path / "spec.json"
    shutil.copy(EXAMPLE, spec)
    before = listing(tmp_path)
    r = run("ghost", spec)
    assert r.exit_code == 0, r.output
    assert listing(tmp_path) == before
    lines = r.output.strip().splitlines()
    assert lines[0].startswith("| # | Tracker | Action title | Archetype |")
    assert len(lines) == 2 + 6


@pytest.mark.req("REQ-010")
def test_invalid_spec_builds_nothing(tmp_path):
    spec = ss.one("process")
    ss.content(spec)["steps"] = []
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "bad.pptx"
    r = run("build", p, "-o", out)
    assert r.exit_code == 2
    assert not out.exists() and listing(tmp_path) == ["bad.json"]
    assert "slides[0].content.steps" in r.output


@pytest.mark.req("REQ-010")
def test_an_error_on_the_third_slide_stops_the_build_before_slide_one(tmp_path, monkeypatch):
    """The builder is never called: a call would end in exit 4 (internal error), not 2."""
    from pasteproof import build as builder

    def must_not_run(*a, **k):
        raise AssertionError("the builder ran before validation finished")

    monkeypatch.setattr(builder, "build", must_not_run)
    spec = ss.one("process")
    spec["slides"] = [spec["slides"][0] for _ in range(3)]
    spec["slides"][2] = json.loads(json.dumps(spec["slides"][2]))
    spec["slides"][2]["content"]["steps"] = []
    p = tmp_path / "three.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    r = run("build", p, "-o", tmp_path / "o.pptx")
    assert r.exit_code == 2
    assert "slides[2].content.steps" in r.output and "slides[0]" not in r.output


@pytest.mark.req("REQ-005")
def test_schema_command_prints_the_committed_schema():
    r = run("schema")
    assert r.exit_code == 0
    assert r.output == json_schema_text()
    assert json.loads(r.output)["title"] == "pasteproof deck spec"


# ---- exit codes (REQ-006): 0, 1, 2 and 4 here; code 3 is in test_check_commands.py ---------------------------

@pytest.mark.req("REQ-006")
def test_exit_code_0_done(tmp_path):
    assert run("build", EXAMPLE, "-o", tmp_path / "o.pptx").exit_code == 0


@pytest.mark.req("REQ-006")
def test_exit_code_1_gate_error(tmp_path, monkeypatch):
    from pasteproof.gates import transfer
    real = transfer.check

    def one_error(path, author=None):
        rep = real(path, author)
        rep.add("ERROR", 1, "Title", "XX", "planted")
        return rep

    monkeypatch.setattr(transfer, "check", one_error)
    assert run("build", EXAMPLE, "-o", tmp_path / "o.pptx").exit_code == 1


@pytest.mark.req("REQ-006")
def test_exit_code_1_on_a_warning_only_with_strict(tmp_path, monkeypatch):
    from pasteproof.gates import quality
    real = quality.check

    def one_warning(path, render=False):
        rep = real(path, render)
        rep.add("WARN", 1, "Title", "QX", "planted")
        return rep

    monkeypatch.setattr(quality, "check", one_warning)
    assert run("build", EXAMPLE, "-o", tmp_path / "o.pptx").exit_code == 0
    assert run("build", EXAMPLE, "-o", tmp_path / "o.pptx", "--strict").exit_code == 1


@pytest.mark.req("REQ-006")
def test_exit_code_2_invalid_spec_and_usage(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    assert run("build", p, "-o", tmp_path / "o.pptx").exit_code == 2
    assert run("build", tmp_path / "missing.json", "-o", tmp_path / "o.pptx").exit_code == 2
    assert run("build", EXAMPLE).exit_code == 2  # no -o: usage error
    assert run("no-such-command").exit_code == 2


@pytest.mark.req("REQ-006")
def test_exit_code_4_internal_error(tmp_path, monkeypatch):
    from pasteproof import build as builder

    def boom(*a, **k):
        raise RuntimeError("planted")

    monkeypatch.setattr(builder, "build", boom)
    r = run("build", EXAMPLE, "-o", tmp_path / "o.pptx")
    assert r.exit_code == 4
    assert "internal error: RuntimeError: planted" in r.output


def test_version():
    r = run("--version")
    assert r.exit_code == 0 and __version__ in r.output
