# pasteproof

A slide copied from one deck into another often changes, because its colours, fonts and spacing came from the theme of the file it sat in. pasteproof builds every shape with its own colour, font, size and position, so that a slide, a group or a chart pasted into a blank file looks the same. Three automatic checks (the gates) test this, and they also run on decks pasteproof did not build.

Not verified in PowerPoint. The checks use python-pptx and LibreOffice, and pasting through the PowerPoint clipboard is a different operation. See [Limits](#limits).

```console
$ uv run pasteproof build skill/examples/sample-deck.json -o sample-deck.pptx
built sample-deck.pptx (44 slides); evidence log sample-deck-evidence.md
Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings.
```

Claude Code wrote this code under my direction. I approved and merged every pull request. One example: [pull request 4](https://github.com/ampaduchris/pasteproof/pull/4), where the failing tests came first.

## Demo

![A 15-second recording: pasteproof builds the 44-slide sample deck and both gates report nothing.](docs/demo.gif)

The recording is made by `scripts/make_demo.py`. It runs the commands for real and replays what they printed. Text version: the command builds the sample deck of 44 slides, then Gate 1 and Gate 3 each report no findings.

[All 44 slide archetypes, rendered](https://ampaduchris.github.io/pasteproof/). Every picture is a slide of one sample deck about a fictional company. Every figure is made up.

## Install

Python 3.11 or later and [uv](https://docs.astral.sh/uv/). Continuous integration (CI) runs the tests on Python 3.11, 3.12 and 3.13 on Linux. Building a deck and Gate 1 need nothing outside the Python packages. Nothing here uses the network or calls a model. Work from a clone:

```bash
git clone https://github.com/ampaduchris/pasteproof
cd pasteproof
uv sync --locked
```

To add it to Claude Code as a plugin, type these two lines in a session:

```text
/plugin marketplace add ampaduchris/pasteproof
/plugin install pasteproof@pasteproof
```

The plugin installs no Python packages. It needs python-pptx, pydantic, typer and pyyaml in the Python that runs it.

The Claude Skill and the Claude Code plugin were tested by unpacking into an empty folder with network calls refused. They have not been installed by hand into the Claude app or Claude Code. `claude plugin validate` passes with warnings (Claude Code 2.1.352, 18 December 2026).

## Usage

```bash
uv run pasteproof build skill/examples/sample-deck.json -o sample-deck.pptx
uv run pasteproof ghost skill/examples/sample-deck.json
uv run pasteproof check transfer sample-deck.pptx
```

You describe a deck in YAML or JSON. Each slide is one of 44 archetypes: a waterfall, a two-by-two, a risk register, a roadmap and so on. `build` checks the description in full, writes the deck and an evidence log beside it, and runs Gates 1 and 3. `ghost` prints the storyline table (action titles, archetypes, evidence) and writes no file. `check transfer`, `check theme-swap` and `check quality` run one gate on any `.pptx` file.

Exit codes: 0 done, 1 a gate reported an error, 2 invalid spec or usage, 3 a required program is missing, 4 internal error. `pasteproof schema` prints the JSON Schema of the deck description. Rendering commands need LibreOffice and `pdftoppm`.

As a Claude Skill: `uv run python scripts/build_skill.py` writes `dist/pasteproof-skill.zip`. Upload it as a skill, or unpack it and point your agent at the `pasteproof/` folder. It needs Python 3.11 or later with `python-pptx`, `pydantic`, `typer` and `pyyaml`. As a Claude Code plugin: the repository carries `.claude-plugin/plugin.json` and exposes the same skill from `skill/`. The skill tells the agent to show the ghost table and wait for your approval before it builds anything.

Each archetype rejects content beyond its limits at build time. At live density `pricing_ladder` shows 7 features per tier with 2 tiers, 6 with 3, 5 with 4 and 1 with 5. The `waterfall` archetype does not build if its running total goes below zero (DEV-022).

## How the paste-proof claim is tested

1. **Describe.** A deck is a YAML or JSON file. [pydantic](https://docs.pydantic.dev/) checks it against typed models and reports every problem with its path. Unknown keys are rejected.
2. **Build.** [python-pptx](https://python-pptx.readthedocs.io/) writes each shape with its own colour, font, size and position. Charts carry their own workbook. Icons are native shapes. Fonts are named, never bundled.
3. **Gate 1, transfer.** Reads the file and flags anything that depends on its surroundings: theme colours, theme fonts, placeholders, shapes off the slide, overlaps, workbooks from an unexpected author.
4. **Gate 2, theme swap.** Replaces the theme with a hostile one (saturated primaries, Courier New, 40-point text). LibreOffice renders both files and a slide that changes depended on its theme.
5. **Gate 3, quality.** Contrast against the WCAG (Web Content Accessibility Guidelines) AA threshold, a red-green colour-blind simulation, the wording lint, alignment near-misses and slide density.
6. **Transfer test.** Each component of each archetype is copied into a blank file and the rendered region is compared with the original.

How the tool itself is tested: pytest runs the suite, Hypothesis searches for layouts that overflow or overlap, and syrupy holds a golden file for each of the 44 archetypes. [mutmut](https://mutmut.readthedocs.io/) mutates the layout and chart code and the tests must notice (result in [docs/MUTATION.md](docs/MUTATION.md)). [How it works](docs/how-it-works.md) gives the design.

## Limits

What pasteproof does not do. The same table is in the specification.

| Limit | Meaning |
| --- | --- |
| LIM-1 | The claims are tested with python-pptx and LibreOffice. Pasting through the PowerPoint clipboard is a different operation. It is checked by hand for five archetypes at each release and recorded in `docs/`; until that record exists the README says "not verified in PowerPoint". |
| LIM-2 | LibreOffice places native chart labels a little differently from PowerPoint. Charts are therefore checked by structure, not by pixels. |
| LIM-3 | Annotations are computed when the deck is built. They do not follow later edits to chart data. |
| LIM-4 | Combination charts with a second axis are not built. |
| LIM-5 | The Morph transition needs PowerPoint 2019 or later. |
| LIM-6 | Georgia and Arial are referenced by name and never shipped. On a machine without them the deck falls back to that machine's substitutes. |
| LIM-7 | The text fit check estimates widths from font metrics. It is not a layout engine. |

## Verify it yourself

One setup line, then three commands. CI runs the same three on every pull request.

```bash
uv sync --locked
```

```bash
uv run pytest -q --tb=line      # ends: 1070 passed, 100 skipped, 1 xfailed
```

```bash
uv run python scripts/trace.py  # ends: 122 requirements, 0 untested MUST, 44 archetypes in registry, 44 in spec, 3 gates, 17 scope rows, 0 errors
```

```bash
uv run pasteproof build skill/examples/sample-deck.json -o sample-deck.pptx   # ends: Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings.
```

Without LibreOffice, 100 tests skip: 98 need it and 2 are an empty parameter set. One test is an expected failure (`custom`, DEV-012). The render tests run in a pinned container image in CI and report their own counts there. The pictures they compare are first renders: they detect change, not error (DEV-016).

## Status

Status: released, dependencies reviewed monthly.

## How this was built

Built by directing Claude Code. No hand-written code. Every pull request was opened by the agent and approved and merged by me. Model and effort for every session are recorded in docs/BUILD-LOG.md.

The record: [build log](docs/BUILD-LOG.md), [specification](docs/spec.md), [deviations from it](docs/DEVIATIONS.md), [independent review](docs/reviews/).

The code here was generated by Claude Code under my direction. I wrote the requirements and approved each change. The law on copyright in machine-generated code is unsettled. I license whatever rights I hold under the licence in this repository.

## Licence

pasteproof is licensed under the MIT licence. The full text is in LICENSE. The icons are third-party and their licence text is in `LICENSES/`.

## Security and contributing

Report a vulnerability as described in [SECURITY.md](SECURITY.md). Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.
