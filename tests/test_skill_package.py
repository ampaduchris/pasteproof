"""The Claude Skill and the Claude Code plugin (REQ-008, REQ-009, REQ-051). Nothing here needs a renderer."""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import golden_support as gs

ROOT = gs.ROOT
SKILL = ROOT / "skill"
MANIFEST = ROOT / ".claude-plugin" / "plugin.json"
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# Keys the plugin reference documents at the top level of plugin.json. Others are stripped with a warning.
KNOWN_KEYS = {
    "$schema", "name", "displayName", "version", "description", "author", "license", "keywords", "homepage",
    "repository", "defaultEnabled", "engines", "dependencies", "network", "userConfig", "channels", "skills",
    "commands", "agents", "hooks", "mcpServers", "lspServers", "outputStyles", "workflows", "experimental",
    "icon", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl",
}

# Runs `scripts/run.py` with every attempt to reach the network refused. Python's own socket calls are the only way
# the script could go out, so refusing them proves the build needs no network.
NO_NETWORK = """
import runpy, socket, sys
def refuse(*a, **k):
    raise OSError("network blocked by the test")
socket.socket.connect = refuse
socket.socket.connect_ex = refuse
socket.getaddrinfo = refuse
socket.create_connection = refuse
script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
runpy.run_path(script, run_name="__main__")
"""


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def front_matter(text: str) -> dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert m, "SKILL.md has no front matter"
    out = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        out[key.strip()] = value.strip()
    return out


def manifest_problems(manifest, plugin_root) -> list[str]:
    """The documented rules for plugin.json that apply to this plugin. `claude plugin validate` is not run here."""
    if not isinstance(manifest, dict):
        return ["manifest is not an object"]
    problems = []
    name = manifest.get("name")
    if not isinstance(name, str) or not KEBAB.match(name):
        problems.append("name must be a kebab-case string")
    for key in ("version", "description", "license"):
        if key in manifest and not isinstance(manifest[key], str):
            problems.append(f"{key} must be a string")
    author = manifest.get("author")
    if author is not None and not (isinstance(author, dict) and isinstance(author.get("name"), str)):
        problems.append("author must be an object with a name")
    kw = manifest.get("keywords")
    if kw is not None and not (isinstance(kw, list) and all(isinstance(k, str) for k in kw)):
        problems.append("keywords must be a list of strings")
    skills = manifest.get("skills")
    if skills is not None:
        for path in [skills] if isinstance(skills, str) else skills:
            if not (isinstance(path, str) and path.startswith("./")):
                problems.append(f"skills path must start with ./: {path!r}")
            elif not ((plugin_root / path).is_dir() and ((plugin_root / path / "SKILL.md").is_file() or any((plugin_root / path).glob("*/SKILL.md")))):
                problems.append(f"skills path holds no SKILL.md: {path}")
    problems += [f"unknown top-level key: {k}" for k in manifest if k not in KNOWN_KEYS]
    return problems


@pytest.fixture(scope="module")
def unpacked(tmp_path_factory):
    zip_path = _script("build_skill").build_zip(tmp_path_factory.mktemp("zip") / "pasteproof-skill.zip")
    dest = tmp_path_factory.mktemp("unpacked")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dest)
    return zip_path, dest / "pasteproof"


@pytest.mark.req("REQ-008")
def test_skill_folder_structure(unpacked):
    zip_path, folder = unpacked
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    assert {n.split("/")[0] for n in names} == {"pasteproof"}, "the zip holds one folder"
    for must in ("SKILL.md", "scripts/run.py", "scripts/lib/pasteproof/cli.py", "references/house-style.md", "examples/sample-deck.json"):
        assert (folder / must).is_file(), must
    assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc") or n.endswith("setup_fonts.py")]
    for where in (SKILL, folder):
        fm = front_matter((where / "SKILL.md").read_text(encoding="utf-8"))
        assert fm.get("name") == "pasteproof" and len(fm.get("description", "")) > 40, where
    assert not list(folder.rglob("*.ttf")) and not list(folder.rglob("*.otf")), "no font file is bundled (REQ-036)"


@pytest.mark.req("REQ-008")
def test_skill_zip_is_reproducible(tmp_path):
    build = _script("build_skill").build_zip
    a, b = build(tmp_path / "a.zip"), build(tmp_path / "b.zip")
    assert a.read_bytes() == b.read_bytes()


@pytest.mark.req("REQ-008")
def test_skill_builds_sample_from_unpacked_zip(unpacked, tmp_path):
    """The unpacked folder builds the sample deck with the network blocked, from a different working directory."""
    _, folder = unpacked
    out = tmp_path / "deck.pptx"
    run = subprocess.run(
        [sys.executable, "-I", "-c", NO_NETWORK, str(folder / "scripts" / "run.py"),
         "build", str(folder / "examples" / "sample-deck.json"), "-o", str(out)],
        capture_output=True, text=True, cwd=tmp_path, timeout=300,
    )
    assert run.returncode == 0, run.stderr[-600:] + run.stdout[-300:]
    assert "Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings." in run.stdout
    assert out.is_file() and (tmp_path / "deck-evidence.md").is_file()


@pytest.mark.req("REQ-008")
def test_the_network_block_blocks(tmp_path):
    """The check can fail: a script that opens a connection under the same wrapper is refused."""
    probe = tmp_path / "probe.py"
    probe.write_text("import socket\nsocket.create_connection(('127.0.0.1', 9))\n", encoding="utf-8")
    run = subprocess.run([sys.executable, "-I", "-c", NO_NETWORK, str(probe)], capture_output=True, text=True, timeout=60)
    assert run.returncode != 0 and "network blocked by the test" in run.stderr


@pytest.mark.req("REQ-008")
def test_launcher_names_a_missing_library(unpacked, tmp_path):
    """Without typer the launcher exits 3 and says what to install (REQ-006), not a traceback."""
    _, folder = unpacked
    code = f"import runpy, sys; sys.modules['typer'] = None; runpy.run_path({str(folder / 'scripts' / 'run.py')!r}, run_name='__main__')"
    run = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 3 and "typer" in run.stderr and "pip install" in run.stderr, run.stderr[-300:]


@pytest.mark.req("REQ-009")
def test_plugin_manifest_validates():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest_problems(manifest, ROOT) == []
    assert manifest["name"] == "pasteproof"
    # The plugin exposes the skill: its skills path leads to the folder that holds SKILL.md.
    assert (ROOT / manifest["skills"][0] / "SKILL.md").is_file()


@pytest.mark.req("REQ-009")
@pytest.mark.parametrize("change, expect", [
    ({"name": "Bad Name"}, "kebab-case"),
    ({"author": "Chris"}, "author"),
    ({"skills": ["skill"]}, "start with ./"),
    ({"skills": ["./nowhere"]}, "no SKILL.md"),
    ({"surprise": 1}, "unknown top-level key"),
])
def test_plugin_manifest_validation_can_fail(change, expect):
    manifest = {**json.loads(MANIFEST.read_text(encoding="utf-8")), **change}
    assert any(expect in p for p in manifest_problems(manifest, ROOT))


@pytest.mark.req("REQ-009")
def test_plugin_skill_runs_from_a_checkout(tmp_path):
    """The plugin has no zip: the skill finds the package in the repository's `src/` (two folders above `skill/`)."""
    run = subprocess.run(
        [sys.executable, "-I", str(SKILL / "scripts" / "run.py"), "ghost", str(SKILL / "examples" / "test-spec.json")],
        capture_output=True, text=True, cwd=tmp_path, timeout=120,
    )
    assert run.returncode == 0 and run.stdout.strip(), run.stderr[-300:]
    assert list(tmp_path.iterdir()) == [], "ghost writes no file (REQ-003)"


@pytest.mark.req("REQ-051")
def test_skill_file_has_ghost_gate():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "scripts/run.py ghost" in text
    assert re.search(r"\*\*stop until the user approves or edits it\*\*", text)
    assert text.index("run.py ghost") < text.index("run.py build"), "the ghost step comes before the build step"


@pytest.mark.req("REQ-051")
def test_ghost_gate_test_can_fail(tmp_path):
    """Remove the stop instruction and the check notices."""
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8").replace("**stop until the user approves or edits it**", "carry on")
    assert not re.search(r"\*\*stop until the user approves or edits it\*\*", text)


def test_skill_has_no_firm_names():
    """GATE 2.2: the skill and its references describe conventions only and name no firm."""
    text = "".join(p.read_text(encoding="utf-8") for p in SKILL.rglob("*.md"))
    for name in ("McKinsey", "Bain", "BCG", "MBB", "Apple", "BOND"):
        assert not re.search(rf"\b{name}\b", text), name


def test_marketplace_lists_the_plugin():
    root = Path(__file__).resolve().parent.parent / ".claude-plugin"
    market = json.loads((root / "marketplace.json").read_text(encoding="utf-8"))
    plugin = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
    assert [p["name"] for p in market["plugins"]] == [plugin["name"]]
    assert (root.parent / market["plugins"][0]["source"]).resolve() == root.parent
