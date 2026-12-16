"""Command line: `pasteproof build`, `ghost` and `schema` (spec section 4).

Exit codes (REQ-006): 0 done; 1 a gate reported an ERROR, or a WARN under --strict; 2 invalid spec or usage;
3 a required program is missing; 4 internal error.
"""
from __future__ import annotations

import functools
import os
import sys
from pathlib import Path
from typing import Optional

import typer

from pasteproof import __version__

EXIT_OK, EXIT_GATE, EXIT_SPEC, EXIT_PROGRAM, EXIT_INTERNAL = 0, 1, 2, 3, 4

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Build and check PowerPoint decks.")


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_version, is_eager=True, help="Print the version."),
) -> None:
    """Build and check PowerPoint decks."""


def _fail(code: int, lines: list[str]) -> "typer.Exit":
    for line in lines:
        typer.echo(line, err=True)
    return typer.Exit(code)


def _load(spec: Path):
    """Read and validate the spec in full. Returns (plain dict for the builder). Exits 2 with every finding."""
    from pasteproof.validate import SpecError, load_spec, to_plain, validate_spec

    try:
        loaded = load_spec(spec)
        return to_plain(validate_spec(loaded.data, loaded.base_dir), loaded.base_dir)
    except SpecError as e:
        raise _fail(EXIT_SPEC, [f"{spec}: {len(e.findings)} problem(s), nothing built"] + [f"  {f}" for f in e.findings])


def _guard(fn):
    """Turn an unexpected exception into exit 4 with one line, not a traceback."""
    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except typer.Exit:
            raise
        except Exception as e:  # noqa: BLE001 - the contract is that nothing else escapes
            if os.environ.get("PASTEPROOF_DEBUG"):
                raise
            raise _fail(EXIT_INTERNAL, [f"internal error: {type(e).__name__}: {e}"])
    return wrapped


@app.command()
@_guard
def build(
    spec: Path = typer.Argument(..., help="The deck spec, YAML or JSON."),
    out: Path = typer.Option(..., "-o", "--out", help="The .pptx file to write."),
    strict: bool = typer.Option(False, "--strict", help="Exit 1 on a warning from Gate 3 as well."),
) -> None:
    """Validate SPEC, build the kit, write the evidence log beside it, then run Gate 1 and Gate 3."""
    from pasteproof import build as builder
    from pasteproof.gates import quality, transfer

    plain = _load(spec)
    deck = builder.build(plain, str(out))
    log = out.with_name(out.stem + "-evidence.md")
    log.write_text(builder.evidence_log(plain), encoding="utf-8")
    typer.echo(f"built {out} ({len(plain['slides'])} slides); evidence log {log}")
    for line in builder.lint(plain, deck.prs):
        typer.echo(line)
    gate1 = transfer.check(str(out), plain["deck"].get("author"))
    gate3 = quality.check(str(out))
    for it in sorted(gate1.items, key=lambda d: (d["slide"], d["level"] != "ERROR", d["code"])):
        where = f"slide {it['slide']}" if it["slide"] else "deck"
        typer.echo(f"{it['level']:5} [{it['code']}] {where} | {it['shape']}: {it['msg']}")
    for it in sorted(gate3.items, key=lambda d: (d["slide"], d["code"])):
        typer.echo(f"WARN  [{it['code']}] slide {it['slide']} | {it['shape']}: {it['msg']}")
    typer.echo(f"Gate 1: {len(gate1.errors())} errors, {len(gate1.warns())} warnings. Gate 3: {len(gate3.items)} findings.")
    if gate1.errors() or (strict and (gate1.warns() or gate3.items)):
        raise typer.Exit(EXIT_GATE)


@app.command()
@_guard
def ghost(spec: Path = typer.Argument(..., help="The deck spec, YAML or JSON.")) -> None:
    """Print the ghost deck: one row per slide with its action title and evidence. Writes no file."""
    from pasteproof import build as builder

    typer.echo(builder.ghost(_load(spec)))


@app.command()
@_guard
def schema() -> None:
    """Print the JSON Schema of the deck spec."""
    from pasteproof.schema.export import json_schema_text

    sys.stdout.write(json_schema_text())


if __name__ == "__main__":
    app()
