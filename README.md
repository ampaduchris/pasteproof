# pasteproof

Consulting-grade PowerPoint decks where every shape survives copy-paste into a blank file. Claude Skill, Claude Code plugin and command-line tool.

![A 15-second recording: pasteproof builds the 44-slide sample deck and both gates report nothing.](docs/demo.gif)

**Gallery:** [all 44 slide archetypes, rendered](https://ampaduchris.github.io/pasteproof/). Every picture is a slide of one sample deck about a fictional company. Every figure is made up.

Status: active.

## What it does

You describe a deck in YAML or JSON. Each slide is one of 44 archetypes: a waterfall, a two-by-two, a risk register, a roadmap and so on. `pasteproof build` checks the description in full, builds the file and runs two quality gates on the result.

Every shape in the file states its own colour, font and position. Nothing relies on the theme of the file it sits in. Copy any shape, group or chart into a blank presentation and it looks the same. Three gates enforce that:

| Gate | Question | Command |
| --- | --- | --- |
| 1 Transfer | Does anything depend on its surroundings? | `pasteproof check transfer FILE` |
| 2 Theme swap | Does the slide look the same under a hostile theme? | `pasteproof check theme-swap FILE` |
| 3 Quality | Contrast, colour-blind legibility, wording, density | `pasteproof check quality FILE` |

The gates also run on files pasteproof did not build. [How it works](docs/how-it-works.md) explains the design.

## Install

Python 3.11 or later and [uv](https://docs.astral.sh/uv/). There is no release yet. Work from a clone:

```bash
git clone https://github.com/ampaduchris/pasteproof
cd pasteproof
uv sync --locked
```

## Use

```bash
uv run pasteproof build skill/examples/sample-deck.json -o sample-deck.pptx
uv run pasteproof ghost skill/examples/sample-deck.json
uv run pasteproof check transfer sample-deck.pptx
```

`build` writes the deck and an evidence log beside it. `ghost` prints the storyline table (action titles, archetypes, evidence) and writes no file. Exit codes: 0 done, 1 a gate reported an error, 2 invalid spec or usage, 3 a required program is missing, 4 internal error. `pasteproof schema` prints the JSON Schema of the deck description. Rendering commands need LibreOffice and `pdftoppm`.

## Use as a Claude Skill or Claude Code plugin

```bash
uv run python scripts/build_skill.py          # writes dist/pasteproof-skill.zip
```

**Skill.** Upload the zip as a skill, or unpack it and point your agent at the `pasteproof/` folder. It runs `scripts/run.py`, which needs Python 3.11 or later with `python-pptx`, `pydantic`, `typer` and `pyyaml` installed, and no network.

**Plugin.** The repository is a Claude Code plugin (`.claude-plugin/plugin.json`) that exposes the same skill from `skill/`. Add this repository as the plugin's source in Claude Code. The skill tells the agent to show the ghost table and wait for your approval before it builds anything.

Both were tested by unpacking into an empty folder with network calls refused. Neither has yet been installed into the Claude app or Claude Code by hand: see Limits.

## Verify it yourself

Three commands. All three run in continuous integration on every pull request.

```bash
uv run pasteproof build skill/examples/sample-deck.json -o sample-deck.pptx   # ends: Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings.
uv run pytest -q --tb=line                                                      # 1063 passed locally; 100 tests skip (99 need LibreOffice) without LibreOffice
uv run python scripts/trace.py --report-only                                    # every requirement mapped to its tests; 0 errors
```

The render tests (picture comparison, theme swap on the sample deck, the paste-into-a-blank-file test) run in a pinned container image in continuous integration. Locally they skip and say so.

## Limits

- **Not verified in PowerPoint.** The claims are tested with python-pptx and LibreOffice. Pasting through the PowerPoint clipboard is a different operation. It will be checked by hand for five archetypes at release and recorded in `docs/`.
- **LibreOffice is an approximation.** It places chart labels differently from PowerPoint, so charts are compared by structure, not by pixels. The committed pictures detect change. They do not prove a slide is right.
- **Fonts are named, not bundled.** Decks ask for Georgia and Arial. Tests substitute Gelasio and Liberation Sans, which are installed in the render image and never committed.
- **Density limits are real.** Each archetype rejects content beyond its limits at build time. The `pricing_ladder` archetype at live density shows 7 features per tier with 2 tiers, 6 with 3, 5 with 4 and 1 with 5. Five tiers fit one feature each; use fewer tiers for more detail.
- **Two density warnings on the sample deck.** With `--render`, Gate 3 reports the `marimekko` and `s_curve` slides as more than 65% covered. Both are filled charts. The spec asks for none, so this is logged as DEV-020 and decided by the owner.
- **No model calls.** Nothing here calls a model, and continuous integration never does.
- **Not installed by hand.** The skill zip and the plugin manifest are tested in an empty folder, not inside the Claude app or Claude Code, and `claude plugin validate` was not run.
- **Not yet done.** The mutation-testing result and the density rule rendered at live density are open. `docs/spec.md` lists each. `docs/spec.md` lists each.

Every departure from the specification is numbered in [docs/DEVIATIONS.md](docs/DEVIATIONS.md).

Built by directing Claude Code. No hand-written code. Every pull request was opened by the agent and approved and merged by me. Model and effort for every session are recorded in [docs/BUILD-LOG.md](docs/BUILD-LOG.md).

The code here was generated by Claude Code under my direction. I wrote the requirements and approved each change. The law on copyright in machine-generated code is unsettled. I license whatever rights I hold under the licence in this repository.
