"""Command line: `build`, `ghost`, `schema`, `check` and `render` (spec section 4).

Exit codes (REQ-006): 0 done; 1 a gate reported an ERROR, or a WARN under --strict; 2 invalid spec or usage;
3 a required program is missing; 4 internal error.
"""
from __future__ import annotations

import functools
import json
import os
import sys
import tempfile
import zipfile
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


def _missing_program():
    from pasteproof.render import MissingProgram

    return MissingProgram


def _guard(fn):
    """Turn an unexpected exception into exit 4 with one line, not a traceback."""
    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except typer.Exit:
            raise
        except _missing_program() as e:
            raise _fail(EXIT_PROGRAM, [f"{e}"])
        except zipfile.BadZipFile as e:
            raise _fail(EXIT_SPEC, [f"not a .pptx file: {e}"])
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


check_app = typer.Typer(no_args_is_help=True, help="Run one gate on any .pptx file, including files pasteproof did not build.")
app.add_typer(check_app, name="check")

FileArg = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="The .pptx file to check.")


def _print_findings(items: list[dict]) -> None:
    for it in sorted(items, key=lambda d: (d["slide"], d["level"] != "ERROR", d["code"])):
        where = f"slide {it['slide']}" if it["slide"] else "deck"
        typer.echo(f"{it['level']:5} [{it['code']}] {where} | {it['shape']}: {it['msg']}")


@check_app.command("transfer")
@_guard
def check_transfer(
    file: Path = FileArg,
    as_json: bool = typer.Option(False, "--json", help="Print the findings as JSON."),
    strict: bool = typer.Option(False, "--strict", help="Exit 1 on a warning as well as an error."),
    author: Optional[str] = typer.Option(None, "--author", help="The expected author of embedded workbooks."),
) -> None:
    """Gate 1: would every element survive a paste into a blank file? Reads the file, never changes it."""
    from pasteproof.gates import transfer

    report = transfer.check(str(file), author)
    if as_json:
        typer.echo(json.dumps(report.items, indent=1))
    else:
        _print_findings(report.items)
        typer.echo(f"Gate 1: {len(report.errors())} errors, {len(report.warns())} warnings.")
    if report.errors() or (strict and report.warns()):
        raise typer.Exit(EXIT_GATE)


@check_app.command("quality")
@_guard
def check_quality(
    file: Path = FileArg,
    render: bool = typer.Option(False, "--render", help="Also measure how much of each slide is covered (needs LibreOffice)."),
    as_json: bool = typer.Option(False, "--json", help="Print the findings as JSON."),
    strict: bool = typer.Option(False, "--strict", help="Exit 1 on any finding."),
) -> None:
    """Gate 3: contrast, colour-blind safety, alignment, wording and density. Findings are warnings."""
    from pasteproof.gates import quality

    report = quality.check(str(file), render)
    if as_json:
        typer.echo(json.dumps(report.items, indent=1))
    else:
        _print_findings(report.items)
        typer.echo(f"Gate 3: {len(report.items)} findings.")
    if strict and report.items:
        raise typer.Exit(EXIT_GATE)


@check_app.command("theme-swap")
@_guard
def check_theme_swap(
    file: Path = FileArg,
    as_json: bool = typer.Option(False, "--json", help="Print the result per slide as JSON."),
    out: Optional[Path] = typer.Option(None, "--out", help="Keep the rendered pictures in this folder."),
) -> None:
    """Gate 2: render the file under a hostile theme and compare. Needs LibreOffice and pdftoppm."""
    from pasteproof.gates import theme_swap

    if out is None:
        with tempfile.TemporaryDirectory(prefix="pasteproof_swap_") as tmp:
            results = theme_swap.check(str(file), tmp)
    else:
        results = theme_swap.check(str(file), str(out))
    changed = [r for r in results if r["status"] == "CHANGED"]
    if as_json:
        typer.echo(json.dumps(results, indent=1))
    else:
        for r in results:
            typer.echo(f"slide {r['slide']:>2}: {r['status']:7} ({r['share'] * 100:.2f}% of pixels differ)")
        typer.echo(f"Gate 2: {len(results) - len(changed)} of {len(results)} slides unaffected by a hostile theme.")
    if changed:
        raise typer.Exit(EXIT_GATE)


@app.command()
@_guard
def render(
    file: Path = FileArg,
    out: Path = typer.Option(Path("render"), "--out", help="The folder for the pictures."),
    dpi: int = typer.Option(110, "--dpi", help="Dots per inch."),
) -> None:
    """Render each slide to a picture with LibreOffice. Prints the path of each picture."""
    from pasteproof.render import render as do_render

    for path in do_render(str(file), str(out), dpi):
        typer.echo(path)


@app.command()
@_guard
def schema() -> None:
    """Print the JSON Schema of the deck spec."""
    from pasteproof.schema.export import json_schema_text

    sys.stdout.write(json_schema_text())


if __name__ == "__main__":
    app()
