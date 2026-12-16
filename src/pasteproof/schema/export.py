"""The JSON Schema of the deck spec, generated from the models (REQ-005, REQ-018)."""
from __future__ import annotations

import json
from pathlib import Path

from .deck import DeckSpec

SCHEMA_FILE = "deck.schema.json"


def json_schema() -> dict:
    schema = DeckSpec.model_json_schema(by_alias=True, mode="validation")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "pasteproof deck spec"
    return schema


def json_schema_text() -> str:
    return json.dumps(json_schema(), indent=2, ensure_ascii=False) + "\n"


def committed_path() -> Path:
    """`deck.schema.json` at the repo root (two levels above `src`)."""
    return Path(__file__).resolve().parents[3] / SCHEMA_FILE
