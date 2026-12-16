# Changelog

All notable changes are listed here. The format follows Keep a Changelog.

## Unreleased

- Scaffold: uv project, continuous integration, documentation files.
- The imported code now lives in the `pasteproof` package (DEV-010).
- `pasteproof build SPEC -o OUT.pptx`, `pasteproof ghost SPEC` and `pasteproof schema`. YAML and JSON specs.
- The deck spec is a validated schema (pydantic). The JSON Schema is committed as `deck.schema.json`. Limits the old code did not enforce are listed in DEV-011.
