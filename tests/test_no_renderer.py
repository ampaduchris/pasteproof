"""Building and Gate 1 need nothing outside the Python package (REQ-150)."""
from __future__ import annotations

import subprocess
import sys

import pytest

import schema_support as ss

RUN = "import sys; from pasteproof.cli import app; app(sys.argv[1:])"


def run_without_programs(*args, cwd):
    """The command line with an empty search path: no LibreOffice, no fc-match, no shell tools."""
    return subprocess.run([sys.executable, "-c", RUN, *args], cwd=cwd, env={"PATH": ""}, capture_output=True,
                          text=True, timeout=120)


@pytest.mark.req("REQ-150")
def test_build_without_renderer(tmp_path):
    out = tmp_path / "deck.pptx"
    built = run_without_programs("build", str(ss.EXAMPLES / "test-spec.json"), "-o", str(out), cwd=tmp_path)
    assert built.returncode == 0, built.stdout + built.stderr
    assert out.exists() and out.stat().st_size > 0
    checked = run_without_programs("check", "transfer", str(out), cwd=tmp_path)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    # a command that does need a renderer says so with exit 3 and names the program (REQ-007)
    needs = run_without_programs("render", str(out), cwd=tmp_path)
    assert needs.returncode == 3, needs.stdout + needs.stderr
    assert "soffice" in (needs.stdout + needs.stderr).lower() or "libreoffice" in (needs.stdout + needs.stderr).lower()
