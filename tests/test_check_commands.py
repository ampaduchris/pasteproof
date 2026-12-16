"""The `check` and `render` commands (REQ-004, REQ-006 code 3, REQ-007)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from pasteproof import render as render_module
from pasteproof.cli import app
from pasteproof.gates import theme_swap
from test_gate_transfer import make_foreign_file

runner = CliRunner()


def run(*args):
    return runner.invoke(app, [str(a) for a in args])


@pytest.fixture
def foreign(tmp_path) -> Path:
    path = tmp_path / "foreign.pptx"
    make_foreign_file(path)
    return path


@pytest.fixture
def no_renderer(monkeypatch, tmp_path):
    """An empty search path, and no fixed install location either."""
    empty = tmp_path / "empty-path"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.setattr(render_module, "SOFFICE_FALLBACKS", ())


@pytest.mark.req("REQ-004")
def test_check_commands_on_foreign_file(foreign):
    """Gate 1 on a file made directly with python-pptx reports the placeholder and the theme findings."""
    r = run("check", "transfer", foreign, "--json")
    assert r.exit_code == 1, r.output
    codes = {f["code"] for f in json.loads(r.output)}
    assert {"PH", "ST", "SZ"} <= codes
    plain = run("check", "transfer", foreign)
    assert plain.exit_code == 1
    assert "[PH]" in plain.output and "Gate 1:" in plain.output


@pytest.mark.req("REQ-004")
def test_check_quality_on_foreign_file(foreign):
    r = run("check", "quality", foreign, "--json")
    assert r.exit_code == 0, r.output
    assert isinstance(json.loads(r.output), list)
    assert "Gate 3:" in run("check", "quality", foreign).output


@pytest.mark.req("REQ-004")
def test_check_quality_strict_exits_1_on_a_finding(tmp_path):
    from gate_support import probe_text_deck

    path = probe_text_deck(tmp_path, "We leverage a seamless tapestry")
    assert run("check", "quality", path, "--json").exit_code == 0
    r = run("check", "quality", path, "--strict", "--json")
    assert r.exit_code == 1
    assert "QT" in {f["code"] for f in json.loads(r.output)}


def fake_render(tmp_path, changed: bool):
    """A renderer stand-in: two slides, and a hostile copy that differs on the second slide when asked."""
    def fake(pptx, out, dpi=110, sheet=False):
        Path(out).mkdir(parents=True, exist_ok=True)
        paths = []
        for n in (1, 2):
            img = Image.new("RGB", (100, 100), "white")
            if changed and n == 2 and "hostile" in str(out):
                img.paste((0, 0, 0), (0, 0, 50, 50))
            p = Path(out) / f"slide-{n}.png"
            img.save(p)
            paths.append(str(p))
        return paths
    return fake


@pytest.mark.req("REQ-004")
def test_check_theme_swap_wiring(foreign, monkeypatch, tmp_path):
    """With a stand-in renderer: exit 0 and a clean JSON result, or exit 1 naming the changed slide."""
    monkeypatch.setattr(theme_swap, "render", fake_render(tmp_path, changed=False))
    r = run("check", "theme-swap", foreign, "--json")
    assert r.exit_code == 0, r.output
    assert [x["status"] for x in json.loads(r.output)] == ["same", "same"]
    monkeypatch.setattr(theme_swap, "render", fake_render(tmp_path, changed=True))
    r = run("check", "theme-swap", foreign)
    assert r.exit_code == 1
    assert "slide  2: CHANGED" in r.output and "slide  1: same" in r.output


@pytest.mark.req("REQ-004")
def test_check_rejects_a_file_that_is_not_a_deck(tmp_path):
    bad = tmp_path / "not.pptx"
    bad.write_text("plain text", encoding="utf-8")
    assert run("check", "transfer", bad).exit_code == 2
    assert run("check", "transfer", tmp_path / "missing.pptx").exit_code == 2


@pytest.mark.req("REQ-006")
@pytest.mark.req("REQ-007")
def test_exit_code_3_missing_program(foreign, no_renderer, tmp_path):
    r = run("check", "theme-swap", foreign)
    assert r.exit_code == 3
    assert "LibreOffice" in r.output


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize("command", [
    lambda f: ["check", "theme-swap", f],
    lambda f: ["check", "quality", f, "--render"],
    lambda f: ["render", f],
], ids=["theme-swap", "quality-render", "render"])
def test_missing_renderer(command, foreign, no_renderer):
    assert shutil.which("soffice") is None
    r = run(*command(foreign))
    assert r.exit_code == 3, r.output
    assert "LibreOffice not found" in r.output


@pytest.mark.req("REQ-007")
def test_missing_pdf_rasteriser_is_named(foreign, monkeypatch, tmp_path):
    fake = tmp_path / "soffice"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    r = run("render", foreign)
    assert r.exit_code == 3, r.output
    assert "pdftoppm not found" in r.output



def test_check_commands_do_not_touch_the_file(foreign):
    before = foreign.read_bytes()
    run("check", "transfer", foreign)
    run("check", "quality", foreign)
    assert foreign.read_bytes() == before
