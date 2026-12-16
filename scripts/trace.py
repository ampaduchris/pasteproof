"""Requirement traceability (control R1).

Reads every table row in docs/spec.md that begins `| REQ-`, reads the
`@pytest.mark.req("REQ-###")` tags in tests/, prints the matrix and exits 1 if:

- a MUST or MUST NOT has no test (unless --report-only);
- a test is tagged with an id that is not in the spec (a typo would hide a gap);
- an id appears twice in the spec;
- the scope table in section 13.1 is missing, or one of its rows names no MUST;
- an archetype in the code's registry has no MUST row in section 12.2;
- a row in section 12.2 names an archetype that is not in the registry;
- a gate section (`## N. Gate k: ...`) holds no MUST.

The registry is every dict literal assigned to a name `REGISTRY` or
`REGISTRY<digits>` in a Python file under the given code folders; its string
keys are the archetype names. It is read with `ast`, so no code is imported.

Withdrawn requirements (a row containing the word "withdrawn") are ignored.
Usage: python scripts/trace.py [--report-only] [--spec PATH] [--tests DIR] [--code DIR ...]
"""

import argparse
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROW = re.compile(r"^\|\s*(REQ-\d{3})\s*\|\s*(MUST NOT|MUST|SHOULD|MAY)\s*\|")
ARCH_ROW = re.compile(r"^\|\s*(REQ-\d{3})\s*\|\s*(MUST NOT|MUST|SHOULD|MAY)\s*\|\s*`([a-z0-9_]+)`\s*\|")
MARK = re.compile(r"mark\.req\(([^)]*)\)")
ID = re.compile(r"""["'](REQ-\d{3})["']""")
SCOPE_HEADING = re.compile(r"^###\s+13\.1\b")
ARCH_HEADING = re.compile(r"^###\s+12\.2\b")
GATE_HEADING = re.compile(r"^##\s+\d+\.\s+(Gate \d+)\b")
ANY_HEADING = re.compile(r"^#{2,3}\s")
REGISTRY_NAME = re.compile(r"^REGISTRY\d*$")


class Spec:
    def __init__(self) -> None:
        self.levels: dict[str, str] = {}
        self.dupes: list[str] = []
        self.scope: list[tuple[str, list[str]]] = []
        self.archetypes: dict[str, list[tuple[str, str]]] = {}  # name -> [(id, level)]
        self.gates: dict[str, list[str]] = {}  # "Gate 1" -> MUST ids


def read_spec(path: Path) -> Spec:
    spec = Spec()
    section = None  # "scope", "arch" or a gate name
    for line in path.read_text(encoding="utf-8").splitlines():
        if ANY_HEADING.match(line):
            gate = GATE_HEADING.match(line)
            if SCOPE_HEADING.match(line):
                section = "scope"
            elif ARCH_HEADING.match(line):
                section = "arch"
            elif gate:
                section = gate.group(1)
                spec.gates.setdefault(section, [])
            elif line.startswith("## ") or section in ("scope", "arch"):
                section = None
            continue
        if "withdrawn" in line.lower():
            continue
        m = ROW.match(line)
        if m:
            rid, level = m.groups()
            if rid in spec.levels:
                spec.dupes.append(rid)
            spec.levels[rid] = level
            if section in spec.gates and level.startswith("MUST"):
                spec.gates[section].append(rid)
            a = ARCH_ROW.match(line)
            if section == "arch" and a:
                spec.archetypes.setdefault(a.group(3), []).append((rid, level))
        if section == "scope" and line.startswith("|") and not re.match(r"^\|\s*(Scope bullet|-)", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2:
                spec.scope.append((cells[0], expand_ids(cells[1])))
    return spec


def expand_ids(cell: str) -> list[str]:
    """`REQ-001, 030, 031` -> REQ-001, REQ-030, REQ-031; `REQ-101 to 144` -> the range."""
    ids: list[str] = []
    for a, b in re.findall(r"(\d{3})\s+to\s+(?:REQ-)?(\d{3})", cell):
        ids += [f"REQ-{n:03d}" for n in range(int(a), int(b) + 1)]
    cell = re.sub(r"(\d{3})\s+to\s+(?:REQ-)?(\d{3})", "", cell)
    for token in re.findall(r"REQ-\d{3}|\b\d{3}\b", cell):
        ids.append(token if token.startswith("REQ-") else f"REQ-{token}")
    return ids


def read_registry(folders: list[Path]) -> set[str]:
    names: set[str] = set()
    for folder in folders:
        for path in sorted(folder.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Dict):
                    continue
                if any(isinstance(t, ast.Name) and REGISTRY_NAME.match(t.id) for t in node.targets):
                    for key in node.value.keys:
                        if isinstance(key, ast.Constant) and isinstance(key.value, str):
                            names.add(key.value)
    return names


def read_tags(tests: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    for path in sorted(tests.rglob("*.py")):
        for mark in MARK.findall(path.read_text(encoding="utf-8")):
            for rid in ID.findall(mark):
                counts[rid] = counts.get(rid, 0) + 1
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--report-only", action="store_true", help="do not fail on untested MUSTs")
    ap.add_argument("--spec", type=Path, default=ROOT / "docs" / "spec.md")
    ap.add_argument("--tests", type=Path, default=ROOT / "tests")
    ap.add_argument("--code", type=Path, action="append", help="folder holding the archetype registry")
    args = ap.parse_args(argv)
    code = args.code or [ROOT / "skill", ROOT / "src"]

    spec = read_spec(args.spec)
    tags = read_tags(args.tests)
    registry = read_registry([c for c in code if c.exists()])

    untested = []
    for rid in sorted(spec.levels):
        n = tags.get(rid, 0)
        print(f"{rid}  {spec.levels[rid]:<8} {f'{n} test(s)' if n else 'NO TEST'}")
        if not n and spec.levels[rid].startswith("MUST"):
            untested.append(rid)

    errors = []
    for rid in sorted(set(tags) - set(spec.levels)):
        errors.append(f"tag for unknown requirement {rid}")
    for rid in sorted(set(spec.dupes)):
        errors.append(f"requirement {rid} appears more than once in the spec")
    if not spec.scope:
        errors.append("no scope table found in section 13.1")
    for text, ids in spec.scope:
        if not any(spec.levels.get(i, "").startswith("MUST") for i in ids):
            errors.append(f"scope row maps to no MUST: {text[:60]}")
    if not registry:
        errors.append("no archetype registry found in the code")
    for name in sorted(registry):
        if not any(level.startswith("MUST") for _, level in spec.archetypes.get(name, [])):
            errors.append(f"archetype has no MUST: {name}")
    for name in sorted(set(spec.archetypes) - registry):
        errors.append(f"spec names an archetype not in the registry: {name}")
    if not spec.gates:
        errors.append("no gate section found in the spec")
    for gate, musts in sorted(spec.gates.items()):
        print(f"{gate}: {len(musts)} MUST ({', '.join(musts) or 'none'})")
        if not musts:
            errors.append(f"{gate} has no MUST")
    for e in errors:
        print(f"ERROR {e}")

    print(
        f"{len(spec.levels)} requirements, {len(untested)} untested MUST, "
        f"{len(registry)} archetypes in registry, {len(spec.archetypes)} in spec, "
        f"{len(spec.gates)} gates, {len(spec.scope)} scope rows, {len(errors)} errors"
    )
    if errors:
        return 1
    if untested and not args.report_only:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
