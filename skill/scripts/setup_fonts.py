#!/usr/bin/env python3
"""Make QA rendering metric-exact for the house fonts.

Georgia (titles) is not present on Linux sandboxes. Gelasio, bundled under the
SIL Open Font License, has identical character widths. This installs it for the
current user and maps 'Georgia' to it for LibreOffice. Arial maps to Liberation
Sans, which most Linux images already alias.

Does nothing on machines that already have Georgia. Safe to run repeatedly.
"""
from __future__ import annotations

import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "assets", "fonts", "Gelasio-Variable.ttf")
CONF = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <alias binding="same"><family>Georgia</family><accept><family>Gelasio</family></accept></alias>
  <alias binding="same"><family>Arial</family><accept><family>Liberation Sans</family></accept></alias>
</fontconfig>
"""


def has_georgia() -> bool:
    try:
        out = subprocess.run(["fc-list", ":family=Georgia"], capture_output=True, text=True, timeout=10).stdout
        return bool(out.strip())
    except Exception:
        return True  # no fontconfig: macOS/Windows, which ship Georgia


def main():
    if has_georgia():
        print("Georgia present: nothing to do")
        return
    fonts = os.path.expanduser("~/.fonts")
    os.makedirs(fonts, exist_ok=True)
    shutil.copy(FONT, os.path.join(fonts, "Gelasio-Variable.ttf"))
    confd = os.path.expanduser("~/.config/fontconfig/conf.d")
    os.makedirs(confd, exist_ok=True)
    with open(os.path.join(confd, "30-house-fonts.conf"), "w") as f:
        f.write(CONF)
    subprocess.run(["fc-cache", "-f"], capture_output=True, timeout=120)
    m = subprocess.run(["fc-match", "Georgia"], capture_output=True, text=True).stdout.strip()
    print("Georgia now renders as:", m)


if __name__ == "__main__":
    main()
