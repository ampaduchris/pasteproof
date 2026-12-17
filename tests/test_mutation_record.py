"""REQ-153: the mutation result is recorded in docs/ with its date, tool version and a score of at least 70%."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

RECORD = Path(__file__).resolve().parent.parent / "docs" / "MUTATION.md"


@pytest.mark.req("REQ-153")
def test_mutation_record():
    text = RECORD.read_text(encoding="utf-8")
    assert re.search(r"^- Date: \d{4}-\d{2}-\d{2}", text, re.M)
    assert re.search(r"^- Tool: mutmut \d+\.\d+\.\d+", text, re.M)
    m = re.search(r"Score: \*\*(\d+(?:\.\d+)?)%\*\* \((\d+) killed of (\d+) mutants\)", text)
    assert m, "the score line is missing"
    pct, killed, total = float(m.group(1)), int(m.group(2)), int(m.group(3))
    assert round(100 * killed / total, 1) == pct, "the percentage is not killed over total"
    assert pct >= 70.0
    rows = re.findall(r"^\| `(\w+)\.py` \| (\d+) \| (\d+) \| (\d+) \|", text, re.M)
    assert {r[0] for r in rows} == {"charts", "annot", "fit", "deck"}
    assert sum(int(r[1]) for r in rows) == killed
    assert sum(int(r[1]) + int(r[2]) + int(r[3]) for r in rows) == total
