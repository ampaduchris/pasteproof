"""Load a deck spec (YAML or JSON) and validate it in full before anything is built (REQ-010 to REQ-013, REQ-017)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from .schema import ARCHETYPES, DeckSpec
from .schema.base import closest


TYPE_TAGS = {"cagr", "delta", "band", "ref_line", "callout", "text", "box", "line", "chart", "table",
             "harvey", "group"}


class SpecError(Exception):
    """The spec could not be read or did not validate. `findings` is one line per problem."""

    def __init__(self, findings: list[str]):
        super().__init__("\n".join(findings))
        self.findings = findings


@dataclass
class Loaded:
    data: dict
    base_dir: Path


def load_spec(path: str | Path) -> Loaded:
    """Read a .yaml, .yml or .json file. YAML is read with the safe loader, so a spec cannot run code."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise SpecError([f"{p}: cannot read the file ({e.strerror})"]) from e
    try:
        data = json.loads(text) if p.suffix.lower() == ".json" else yaml.safe_load(text)
    except (ValueError, yaml.YAMLError) as e:
        raise SpecError([f"{p}: not valid {'JSON' if p.suffix.lower() == '.json' else 'YAML'}: {e}"]) from e
    if not isinstance(data, dict):
        raise SpecError([f"{p}: the top level must be a mapping with `deck` and `slides`, got {type_name(data)}"])
    return Loaded(data, p.resolve().parent)


def type_name(v: Any) -> str:
    if v is None:
        return "null"
    return {bool: "boolean", int: "integer", float: "number", str: "string", list: "list", dict: "object"}.get(
        type(v), type(v).__name__)


def _path(loc: tuple) -> str:
    out = ""
    for part in loc:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += ("." if out else "") + str(part)
    return out or "(spec)"


def _clean_loc(loc: tuple) -> tuple:
    """Drop what pydantic adds for unions: the archetype tag after `slides[i]` and the `~kind` tags."""
    loc = tuple(p for p in loc if not (isinstance(p, str) and p.startswith("~")))
    if len(loc) >= 3 and loc[0] == "slides" and isinstance(loc[1], int) and loc[2] in ARCHETYPES:
        loc = loc[:2] + loc[3:]
    out = []
    for i, part in enumerate(loc):
        # The `type` tag of an annotation or a custom component follows its list index.
        if i >= 2 and isinstance(loc[i - 1], int) and loc[i - 2] in ("annotations", "components", "children") \
                and isinstance(part, str) and part in TYPE_TAGS:
            continue
        out.append(part)
    return tuple(out)


def format_error(err: dict) -> str:
    loc = _clean_loc(err["loc"])
    kind, value = err["type"], err.get("input")
    if kind == "union_tag_invalid" and loc and loc[-1] != "type":
        tag = err.get("ctx", {}).get("tag", value)
        if loc[0] == "slides" and len(loc) == 2:
            near = ", ".join(closest(tag, ARCHETYPES))
            return f"{_path(loc + ('archetype',))}: unknown archetype {tag!r}; closest: {near} (got {type_name(tag)})"
    if kind == "union_tag_not_found":
        what = _path(loc + ("archetype",)) if loc and loc[0] == "slides" and len(loc) == 2 else _path(loc)
        return f"{what}: this key is required (it selects the content model)"
    if kind == "missing":
        return f"{_path(loc)}: this key is required"
    if kind == "extra_forbidden":
        return f"{_path(loc)}: unknown key (got {type_name(value)})"
    if kind == "union_tag_invalid" or kind == "union_tag_not_found":
        return f"{_path(loc)}: {err['msg']} (got {type_name(value)})"
    msg = err["msg"]
    if msg.startswith("Value error, "):
        msg = msg[len("Value error, "):]
    return f"{_path(loc)}: {msg} (got {type_name(value)})"


def validate_spec(data: dict, base_dir: str | Path | None = None) -> DeckSpec:
    """Validate everything and report every problem, not only the first (REQ-011)."""
    try:
        return DeckSpec.model_validate(data, context={"base_dir": str(base_dir) if base_dir else None})
    except ValidationError as e:
        raise SpecError(sorted(dict.fromkeys(format_error(x) for x in e.errors()))) from None


def to_plain(spec: DeckSpec, base_dir: str | Path) -> dict:
    """The validated spec as the plain dict the builder reads.

    `exclude_unset` returns exactly the keys the author wrote, so no default is
    injected and the builder sees what it saw before there was a schema.
    """
    plain = spec.model_dump(mode="python", by_alias=True, exclude_unset=True)
    plain["_base_dir"] = str(base_dir)
    return plain
