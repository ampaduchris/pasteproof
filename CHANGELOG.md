# Changelog

All notable changes are listed here. The format follows Keep a Changelog.

## 1.0.0 - 2026-12-17

- Review 2.9 closed. Fixed: `focus` now draws the named series in the accent (REQ-022); a `cagr` annotation with a start value of 0 or below, or an end below 0, is rejected with exit 2 (REQ-024); funnel stages follow the square-root rule with no minimum width (REQ-138); Gate 3's density rule skips filled charts (REQ-083, DEV-027).
- New tests: `test_focus_colours`, `test_annotations_in_chart_group`, `test_density_rule`, `test_mutation_record`. Every MUST now has a test, and the traceability step no longer runs with `--report-only`.
- Mutation testing of the layout and chart core: 72.2% (`docs/MUTATION.md`).
- Five review findings logged as deviations (DEV-022 to DEV-026).
- README rewritten to one fixed section order, with the limits table from the specification.

## Earlier work, before 1.0.0

- Claude Skill: `scripts/build_skill.py` builds `dist/pasteproof-skill.zip`; the unpacked folder builds the sample deck with no network (REQ-008). Claude Code plugin manifest `.claude-plugin/plugin.json` exposes the skill (REQ-009). `SKILL.md` rewritten for the package, without firm names (DEV-021).
- `sample-screenshot.png` is drawn by `scripts/make_screenshot.py`.
- Sample deck: `skill/examples/sample-deck.json`, one slide for each of the 44 archetypes, about one fictional company. `scripts/make_sample_deck.py` writes it from the three example specs. Every framed slide carries the `Illustrative` sticker (DEV-017).
- Gallery: `scripts/make_gallery.py` builds a page of 44 pictures from a render of the sample deck. `.github/workflows/pages.yml` builds it on pull requests and deploys it from main (DEV-018).
- `docs/how-it-works.md`, a README with a recorded demo (`docs/demo.gif`, made by `scripts/make_demo.py`, DEV-019) and a limits section.
- Scaffold: uv project, continuous integration, documentation files.
- The imported code now lives in the `pasteproof` package (DEV-010).
- `pasteproof build SPEC -o OUT.pptx`, `pasteproof ghost SPEC` and `pasteproof schema`. YAML and JSON specs.
- The deck spec is a validated schema (pydantic). The JSON Schema is committed as `deck.schema.json`. Limits the old code did not enforce are listed in DEV-011.
- `pasteproof check transfer|quality|theme-swap FILE` runs one gate on any `.pptx`; `pasteproof render FILE` writes a picture per slide. Exit code 3 when LibreOffice or `pdftoppm` is missing.
- The wording lint is its own module, `pasteproof.wording`, with its phrase list in `wording_phrases.txt`.
- Gate 3 finding codes are now `QC`, `QB`, `QA`, `QW` and `QT`; Gate 1's chart colour rule is `CC`. The alignment rule includes gaps of exactly 0.01 and 0.08 inch.
- Tests for Gates 1, 2 and 3, and Hypothesis geometry properties for all 44 archetypes. 17 archetypes fail a property at their limits (DEV-012).
- Count limits tightened for 15 archetypes and the shared `takeaways` list so that the geometry properties hold (DEV-013). The `roadmap` and `kpi_tiles` example slides lost a row and a tile.
- A fault in the schema is fixed: a `two_by_two` coordinate outside 0 to 1 and a negative `funnel` value are now rejected (DEV-014).
- Tests for every archetype's own rule (REQ-101 to REQ-144), the chart and table rules, the frame and house style, the ghost table, the evidence log and the content lint. The spec and the code differ in ten places, listed in DEV-014.
- The wording of the `R1`, `WB`, `MD` and `QA` rules in the spec now matches what the gates do.
- Render job in continuous integration, in one pinned container image (REQ-098): 44 committed pictures of the sample slides (REQ-097), transfer test T3 for every archetype (REQ-090 to REQ-092) and the theme-swap teeth test (REQ-073).
- Fixed: the `exec_summary` badge position, the `pricing_ladder` header height at live density, and live-density hairlines (0.75 pt). At live density a ladder holds fewer features per tier (DEV-015).
