"""Tests for scripts/trace.py (requirement traceability), run as a subprocess.

These test the tool that checks the spec, not a requirement of the spec, so
they carry no `req` tag.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "trace.py"

SPEC = """\
# spec

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-001 | MUST | First. | t |
| REQ-002 | SHOULD | Second. | none |
| REQ-004 | MUST | Withdrawn: gone. | none |

## 8. Gate 1: transfer check

| REQ-060 | MUST | Gate one. | t |

## 9. Gate 2: theme swap

| REQ-070 | MUST | Gate two. | t |

## 12. Archetypes

### 12.2 One requirement per archetype

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-101 | MUST | `alpha` | Renders alpha. | t |
| REQ-102 | MUST | `beta` | Renders beta. | t |

### 13.1 Scope bullets

| Scope bullet | MUST requirements |
| --- | --- |
| first thing | REQ-001, 060 |
| the archetypes | REQ-101 to 102 |
| second thing | REQ-002 |

## 14. Evidence
"""

SPEC_FIXED = SPEC.replace("| second thing | REQ-002 |", "| second thing | REQ-070 |")
ALL = ["REQ-001", "REQ-060", "REQ-070", "REQ-101", "REQ-102"]
CODE = 'REGISTRY = {"alpha": a}\nREGISTRY2 = {"beta": b}\nOTHER = {"gamma": g}\n'


def run(tmp_path: Path, spec: str, tagged: list[str], *flags: str, code: str = CODE):
    (tmp_path / "spec.md").write_text(spec, encoding="utf-8")
    tests = tmp_path / "tests"
    tests.mkdir(exist_ok=True)
    body = "import pytest\n" + "".join(
        f'@pytest.mark.req("{rid}")\ndef test_{i}():\n    pass\n' for i, rid in enumerate(tagged)
    )
    (tests / "test_x.py").write_text(body, encoding="utf-8")
    src = tmp_path / "code"
    src.mkdir(exist_ok=True)
    (src / "reg.py").write_text(code, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--spec", str(tmp_path / "spec.md"), "--tests", str(tests),
         "--code", str(src), *flags],
        capture_output=True,
        text=True,
    )


def test_all_musts_tested_passes(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL)
    assert r.returncode == 0, r.stdout
    assert "0 untested MUST" in r.stdout and " 0 errors" in r.stdout


def test_tag_counts_are_exact(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL + ["REQ-001"])
    assert "REQ-001  MUST     2 test(s)" in r.stdout
    assert "REQ-060  MUST     1 test(s)" in r.stdout


def test_untested_must_fails(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL[:-1])
    assert r.returncode == 1
    assert "REQ-102  MUST     NO TEST" in r.stdout


def test_report_only_does_not_fail_on_untested_must(tmp_path):
    r = run(tmp_path, SPEC_FIXED, [], "--report-only")
    assert r.returncode == 0, r.stdout
    assert "5 untested MUST" in r.stdout


def test_untested_should_and_withdrawn_are_ignored(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL)
    assert "REQ-004" not in r.stdout
    assert "REQ-002  SHOULD   NO TEST" in r.stdout and r.returncode == 0


def test_unknown_tag_fails_even_report_only(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL + ["REQ-099"], "--report-only")
    assert r.returncode == 1
    assert "unknown requirement REQ-099" in r.stdout


def test_duplicate_id_fails(tmp_path):
    spec = SPEC_FIXED.replace("| REQ-002 | SHOULD |", "| REQ-001 | SHOULD |")
    r = run(tmp_path, spec, ALL, "--report-only")
    assert r.returncode == 1
    assert "REQ-001 appears more than once" in r.stdout


def test_scope_row_without_must_fails(tmp_path):
    r = run(tmp_path, SPEC, ALL, "--report-only")
    assert r.returncode == 1
    assert "scope row maps to no MUST: second thing" in r.stdout


def test_missing_scope_table_fails(tmp_path):
    spec = SPEC_FIXED.replace("### 13.1 Scope bullets", "### 13.9 Scope bullets")
    r = run(tmp_path, spec, ALL, "--report-only")
    assert r.returncode == 1
    assert "no scope table found in section 13.1" in r.stdout


def test_scope_range_expands(tmp_path):
    spec = SPEC_FIXED.replace("REQ-101 to 102", "REQ-103 to 104")
    r = run(tmp_path, spec, ALL, "--report-only")
    assert "scope row maps to no MUST: the archetypes" in r.stdout


def test_registry_archetype_without_must_fails(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL, "--report-only", code=CODE + 'REGISTRY3 = {"delta": d}\n')
    assert r.returncode == 1
    assert "archetype has no MUST: delta" in r.stdout


def test_archetype_row_that_is_only_should_fails(tmp_path):
    spec = SPEC_FIXED.replace("| REQ-102 | MUST | `beta`", "| REQ-102 | SHOULD | `beta`")
    r = run(tmp_path, spec, ALL, "--report-only")
    assert r.returncode == 1
    assert "archetype has no MUST: beta" in r.stdout


def test_spec_archetype_missing_from_registry_fails(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL, "--report-only", code='REGISTRY = {"alpha": a}\n')
    assert r.returncode == 1
    assert "spec names an archetype not in the registry: beta" in r.stdout


def test_dicts_not_named_registry_are_ignored(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL)
    assert "gamma" not in r.stdout and r.returncode == 0


def test_no_registry_fails(tmp_path):
    r = run(tmp_path, SPEC_FIXED, ALL, "--report-only", code="X = 1\n")
    assert r.returncode == 1
    assert "no archetype registry found" in r.stdout


def test_gate_without_must_fails(tmp_path):
    spec = SPEC_FIXED.replace("| REQ-070 | MUST | Gate two.", "| REQ-070 | SHOULD | Gate two.")
    r = run(tmp_path, spec, ALL, "--report-only")
    assert r.returncode == 1
    assert "Gate 2 has no MUST" in r.stdout


def test_real_spec_every_archetype_and_gate_has_a_must():
    """The session 2.2 exit test, on the real spec and the real registry."""
    r = subprocess.run([sys.executable, str(SCRIPT), "--report-only"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-800:]
    assert "44 archetypes in registry, 44 in spec, 3 gates" in r.stdout
    assert " 0 errors" in r.stdout
