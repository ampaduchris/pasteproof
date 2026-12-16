# Contributing

This repository is built by directing Claude Code against `docs/spec.md`. Issues describing a spec gap or a deck that does not survive copy-paste are welcome. Use a synthetic deck; never attach real company material.

For a change: open an issue first. Pull requests need green CI and a test tagged with the requirement id it proves.

Set up: `uv sync --locked`, then `uv run pytest -q --tb=line`.

By contributing you agree that your contribution is licensed under the MIT licence.
