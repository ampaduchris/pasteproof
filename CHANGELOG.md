# Changelog

All notable changes are listed here. The format follows Keep a Changelog.

## Unreleased

- Scaffold: uv project, continuous integration, documentation files.
- The imported code now lives in the `pasteproof` package (DEV-010).
- `pasteproof build SPEC -o OUT.pptx`, `pasteproof ghost SPEC` and `pasteproof schema`. YAML and JSON specs.
- The deck spec is a validated schema (pydantic). The JSON Schema is committed as `deck.schema.json`. Limits the old code did not enforce are listed in DEV-011.
- `pasteproof check transfer|quality|theme-swap FILE` runs one gate on any `.pptx`; `pasteproof render FILE` writes a picture per slide. Exit code 3 when LibreOffice or `pdftoppm` is missing.
- The wording lint is its own module, `pasteproof.wording`, with its phrase list in `wording_phrases.txt`.
- Gate 3 finding codes are now `QC`, `QB`, `QA`, `QW` and `QT`; Gate 1's chart colour rule is `CC`. The alignment rule includes gaps of exactly 0.01 and 0.08 inch.
- Tests for Gates 1, 2 and 3, and Hypothesis geometry properties for all 44 archetypes. 17 archetypes fail a property at their limits (DEV-012).
