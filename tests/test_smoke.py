import subprocess
import sys

import pasteproof


def test_version_importable():
    assert pasteproof.__version__


def test_cli_version_runs():
    out = subprocess.run(
        [sys.executable, "-m", "pasteproof.cli", "--version"], capture_output=True, text=True
    )
    assert out.returncode == 0
    assert pasteproof.__version__ in out.stdout
