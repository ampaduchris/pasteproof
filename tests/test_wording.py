"""The wording lint, a module of its own (REQ-055)."""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from pasteproof import wording

MODULE = Path(wording.__file__)
LISTED = wording.PHRASES
PHRASE_FILE = Path(wording.PHRASE_FILE)

# Words that contain a listed phrase but are not that phrase. Word boundaries must keep them out.
NEAR_MISSES = [
    ("leveraged", "leverage"), ("deleverage", "leverage"), ("unlocked", "unlock"), ("robustness", "robust"),
    ("journeys", "journey"), ("harnessed", "harness"), ("elevated", "elevate"), ("empowered", "empower"),
    ("streamlined", "streamline"), ("synergistic", "synergy"),
]


def test_list_is_a_data_file_of_distinct_lower_case_phrases():
    lines = [ln for ln in PHRASE_FILE.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    assert len(lines) == len(set(lines)) == len(LISTED) >= 30
    assert all(p == p.lower() == p.strip() for p in lines)


@pytest.mark.req("REQ-055")
@pytest.mark.parametrize("phrase", LISTED)
def test_each_listed_phrase_is_found(phrase):
    assert wording.find_phrases(f"Our plan will {phrase} the quarter.") == [phrase]
    assert wording.find_phrases(phrase.upper()) == [phrase]
    assert wording.find_phrases(phrase.title()) == [phrase]


@pytest.mark.req("REQ-055")
@pytest.mark.parametrize("word,phrase", NEAR_MISSES)
def test_near_misses_inside_longer_words_are_not_found(word, phrase):
    assert phrase in LISTED
    assert wording.find_phrases(f"The {word} figure") == []


@pytest.mark.req("REQ-055")
def test_results_are_sorted_and_unique():
    text = "Seamless, seamless and robust; a journey of Robust change"
    assert wording.find_phrases(text) == ["journey", "robust", "seamless"]


@pytest.mark.req("REQ-055")
def test_punctuation_and_line_breaks_are_boundaries():
    assert wording.find_phrases("(leverage)") == ["leverage"]
    assert wording.find_phrases("data,\nunlock.") == ["unlock"]
    assert wording.find_phrases("world-class") == ["world-class"]
    assert wording.find_phrases("world class") == []


@pytest.mark.req("REQ-055")
def test_plain_text_finds_nothing():
    assert wording.find_phrases("Revenue grew 12% as price rose and volume held.") == []
    assert wording.find_phrases("") == []


@pytest.mark.req("REQ-055")
def test_a_custom_phrase_list_replaces_the_default():
    assert wording.find_phrases("Leverage and synergy", phrases=("synergy",)) == ["synergy"]


@pytest.mark.req("REQ-055")
def test_load_phrases_skips_comments_and_blank_lines(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("# comment\n\nAlpha\n  beta  \nalpha\n", encoding="utf-8")
    assert wording.load_phrases(f) == ("alpha", "beta")


@pytest.mark.req("REQ-055")
def test_lint_module_imports_alone(tmp_path):
    """No import from the rest of the package: only the standard library. And it runs when copied out on its own."""
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import"
            imported.add((node.module or "").split(".")[0])
    assert imported <= set(sys.stdlib_module_names), imported
    shutil_dir = tmp_path / "alone"
    shutil_dir.mkdir()
    (shutil_dir / "wording.py").write_text(MODULE.read_text(encoding="utf-8"), encoding="utf-8")
    (shutil_dir / "wording_phrases.txt").write_text(PHRASE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    code = "import wording; print(wording.find_phrases('We leverage a seamless plan'))"
    out = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(shutil_dir)!r}); {code}"],
                         capture_output=True, text=True, cwd=shutil_dir, check=True)
    assert out.stdout.strip() == "['leverage', 'seamless']"

