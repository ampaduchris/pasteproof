"""Wording lint (REQ-055): find phrases that read as machine-written.

This module stands alone. It imports only the standard library, so it can be
copied out of the package and used on its own. The phrase list is a data file
beside it, `wording_phrases.txt`: one phrase per line, `#` starts a comment.
"""
from __future__ import annotations

import re
from pathlib import Path

PHRASE_FILE = Path(__file__).with_name("wording_phrases.txt")


def load_phrases(path: Path = PHRASE_FILE) -> tuple[str, ...]:
    """Read the phrase list. Blank lines and comment lines are skipped; order is kept."""
    seen: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        phrase = line.strip().lower()
        if phrase and not phrase.startswith("#") and phrase not in seen:
            seen.append(phrase)
    return tuple(seen)


PHRASES = load_phrases()


def _pattern(phrase: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w])" + re.escape(phrase) + r"(?![\w])", re.IGNORECASE)


_PATTERNS = {phrase: _pattern(phrase) for phrase in PHRASES}


def find_phrases(text: str, phrases: tuple[str, ...] | None = None) -> list[str]:
    """Return the listed phrases found in `text`, sorted, each once.

    Matching ignores case and respects word boundaries: `leverage` is found in
    "We leverage data" and not in "leveraged" or "deleverage".
    """
    if phrases is None:
        patterns = _PATTERNS
    else:
        patterns = {p.lower(): _pattern(p.lower()) for p in phrases}
    return sorted(p for p, rx in patterns.items() if rx.search(text))
