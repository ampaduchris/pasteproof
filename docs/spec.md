# pasteproof specification

Status: adopted on 16 Dec 2026 by session 2.2 from frontload draft F4 (Fable 5.2 / high, 14 Nov 2026). Departures from `BUILD.md` and from the imported code are numbered in `docs/DEVIATIONS.md`.

Sources: the skill under `skill/`, imported unchanged in session 2.1. For the draft, its skill file, four reference files, three gate scripts and build script were read in full; the archetype code was read for its registry and component names only. Section 14 lists what was measured by running the existing code and what was not checked.

## 1. Purpose

pasteproof turns a deck specification file into a PowerPoint file in which every element carries its own formatting. A slide, a group or a single shape can be moved into another PowerPoint file and keep its look, because nothing on it depends on the file it came from.

It runs three ways: as a command-line tool, as a Claude Skill, and as a Claude Code plugin.

This document is the sole authority for behaviour. Prompts, README text, the skill file and tests never override it.

### 1.1 The claims, exactly

| Claim | Meaning | Proved by |
| --- | --- | --- |
| CL-1 Self-contained | No shape, text run, table cell or chart element takes a colour, font, size, spacing or style from the theme, the master, a layout or a table style | Gate 1 (section 8) |
| CL-2 Theme-independent | Every slide renders the same when the file's theme and default text styles are replaced by hostile ones | Gate 2 (section 9) |
| CL-3 Extractable | Every top-level component, copied into a blank widescreen file, renders the same as in the kit | Transfer test T3 (section 11) |
| CL-4 House style | Every built deck meets the grid, type, palette and writing rules of section 6, and the checks of Gate 3 (section 10) | Gate 3, content lint |

### 1.2 What is not claimed

| Limit | Meaning |
| --- | --- |
| LIM-1 | The claims are tested with python-pptx and LibreOffice. Pasting through the PowerPoint clipboard is a different operation. It is checked by hand for five archetypes at each release and recorded in `docs/`; until that record exists the README says "not verified in PowerPoint". |
| LIM-2 | LibreOffice places native chart labels a little differently from PowerPoint. Charts are therefore checked by structure, not by pixels. |
| LIM-3 | Annotations are computed when the deck is built. They do not follow later edits to chart data. |
| LIM-4 | Combination charts with a second axis are not built. |
| LIM-5 | The Morph transition needs PowerPoint 2019 or later. |
| LIM-6 | Georgia and Arial are referenced by name and never shipped. On a machine without them the deck falls back to that machine's substitutes. |
| LIM-7 | The text fit check estimates widths from font metrics. It is not a layout engine. |

## 2. Conventions

- MUST, MUST NOT, SHOULD and MAY have their usual specification meaning. Every MUST and MUST NOT has at least one test. A SHOULD without a test is allowed.
- Requirement ids are `REQ-###`, never reused or renumbered. Archetype requirements are `REQ-101` to `REQ-144`, one per archetype.
- Tests are tagged `@pytest.mark.req("REQ-###")`. `scripts/trace.py` reads every table row in this file that begins `| REQ-`, reads the tags, prints the matrix, and exits 1 if any MUST or MUST NOT has no test. It also exits 1 if a tag names an id that is not in this file, if an id appears twice, if a row of section 13.1 names no MUST, if an archetype in the code's registry has no MUST row in section 12.2, if a row there names an archetype that is not in the registry, or if a gate section (sections 8, 9 and 10) has no MUST. With `--report-only` an untested MUST does not fail; every other check still does.
- Lengths are in inches unless a unit is given. The canvas is 13.333 by 7.5.
- A finding is `ERROR` or `WARN`. Each has a rule code that is unique across all gates.

## 3. Definitions

**Deck spec.** The input file, in YAML or JSON, validated against the schema of section 5.

**Kit.** The PowerPoint file that pasteproof builds. It is a parts kit: the user copies from it into their own file.

**Archetype.** A named slide design with its own content schema. There are 44.

**Component.** One logical part of a slide: a named group of shapes, a table, or a chart frame. A table cannot be grouped, so shapes drawn over a table form a separate overlay group named `<Table>_<Overlay>`.

**Frame.** The elements every ordinary slide carries: `Tracker`, `Title`, optional `Sticker`, `Source`, `PageNo`. Five archetypes are frame-free: `title`, `divider`, `big_number`, `quote`, `opener`.

**Content area.** The rectangle from x 0.55 to 12.783 and y 1.68 to 6.62.

**Density.** `pre-read` or `live`. It sets type sizes, word caps and hairline weight.

**Hostile theme.** A theme whose twelve colour slots are saturated primaries, whose fonts are Courier New, and whose default text size is 40 points (section 9).

**Blank target.** A widescreen file with no slides, built by a script in the repo, whose theme fonts are Aptos and whose theme colours differ from the kit's palette. It stands in for a new PowerPoint file.

**Golden.** A committed normalised copy of an archetype's slide, used to detect unintended change.

**Normalised form.** A kit with the three sources of run-to-run variation removed (REQ-095).

## 4. Commands and packaging

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-001 | MUST | `pasteproof build SPEC -o OUT.pptx` validates the spec, builds the kit, writes the evidence log beside it, prints the content lint, then runs Gate 1 and Gate 3 on the result. | `test_cli_build_end_to_end` on the sample deck: kit and log written, exit 0. |
| REQ-002 | MUST | `pasteproof build` exits 1 and names each finding when Gate 1 reports any `ERROR`. The kit is still written, so that it can be inspected. | `test_build_fails_on_transfer_error` with a `custom` slide that plants a theme colour through a test hook. |
| REQ-003 | MUST | `pasteproof ghost SPEC` prints the ghost table of section 7 and writes no file. | `test_ghost_writes_nothing` (directory listing before and after). |
| REQ-004 | MUST | `pasteproof check transfer FILE`, `pasteproof check quality FILE` and `pasteproof check theme-swap FILE` run Gates 1, 3 and 2 on any `.pptx`, including files pasteproof did not build. Each accepts `--json`. | `test_check_commands_on_foreign_file` (a file made directly with python-pptx: Gate 1 reports placeholder and theme findings). |
| REQ-005 | MUST | `pasteproof schema` prints the JSON Schema of the deck spec. The printed schema equals the committed `deck.schema.json`. | `test_schema_export_matches_committed`. |
| REQ-006 | MUST | The tool exits only with these codes: 0 done; 1 a gate reported an `ERROR`, or a `WARN` under `--strict`; 2 invalid spec or usage; 3 a required program is missing; 4 internal error. | `test_exit_codes`, one case per code. |
| REQ-007 | MUST | Commands that render (`check theme-swap`, `check quality --render`, `render`) exit 3 and name the missing program when LibreOffice or the PDF rasteriser is absent. | `test_missing_renderer` with an empty search path. |
| REQ-008 | MUST | The repo contains a Claude Skill: a folder with a `SKILL.md` whose front matter has `name` and `description`, and whose scripts run from the unpacked folder with no network access. | `test_skill_folder_structure`; `test_skill_builds_sample_from_unpacked_zip` (network blocked). |
| REQ-009 | MUST | The repo contains a Claude Code plugin manifest that validates, and the plugin exposes the skill. | `test_plugin_manifest_validates`. |

## 5. Deck spec

### 5.1 Outline

```yaml
deck:
  title: string                      # required
  author: string                     # required; written to file and workbook properties
  density: pre-read | live           # default pre-read
  shapes: square | rounded           # default square
  lang: string                       # default en-GB
  palette: {key: hex}                # optional overrides of the keys in section 6.3
  known_acronyms: [string]
slides:
  - archetype: one of the 44 names   # required; selects the content model
    tracker: string                  # required unless frame-free
    title: string                    # required unless frame-free
    sticker: Draft | Preliminary | Illustrative
    source: string
    note: string
    notes: string                    # speaker notes
    transition: morph
    dark: boolean
    evidence: [{claim, source, counter, confidence: High | Medium | Low}]
    content: object                  # per archetype, section 12
```

Shared value types: a colour is a palette key or six hexadecimal digits; a chart spec and a table cell are as in sections 5.3 and 5.4; text accepts `**bold**`, `{{accent bold}}` and `\n` for a new paragraph.

### 5.2 Validation

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-010 | MUST | The spec is validated in full before any slide is built. An invalid spec exits 2 and builds nothing. | `test_invalid_spec_builds_nothing`. |
| REQ-011 | MUST | Each validation error names the path to the field (`slides[3].content.steps[2].value`), the rule broken and the value's type. All errors are reported, not only the first. | `test_validation_error_format`; `test_all_errors_reported` (spec with three errors). |
| REQ-012 | MUST | Unknown keys are rejected at every level. | `test_unknown_keys_rejected`, deck, slide and content level. |
| REQ-013 | MUST | `archetype` selects the content model. An unknown archetype is rejected and the error lists the three closest names. | `test_unknown_archetype_suggests`. |
| REQ-014 | MUST | Every count limit in section 12 is enforced by the schema. A spec outside a limit is rejected. | The `invalid` test of each archetype (section 12.1). |
| REQ-015 | MUST | A colour value that is neither a palette key nor six hexadecimal digits is rejected. | `test_colour_values`. |
| REQ-016 | MUST | An icon name that is not in the shipped icon set is rejected, and the error lists the closest names. | `test_unknown_icon_suggests`. |
| REQ-017 | MUST | YAML and JSON input with the same content build kits with the same normalised form. | `test_yaml_json_equivalence`. |
| REQ-018 | MUST | The schema is defined once, as typed models, and the JSON Schema is generated from them. | `test_schema_export_matches_committed` (REQ-005). |
| REQ-019 | SHOULD | About 25 schema cases exist in total: one valid and one invalid per shared type, plus the per-archetype cases. | None required. |

### 5.3 Chart spec

A chart has `kind` (`column`, `bar`, `stacked_column`, `stacked_bar`, `stacked100_column`, `stacked100_bar`, `line`, `pie`, `doughnut`, `waterfall`), `categories`, `series` (each with `name`, `values`, and optional `color`, `labels`, `label_pos`, `label_bold`, `dash`), and optional `number_format`, `labels`, `legend`, `highlight`, `value_axis`, `gap_width`, `y_min`, `y_max`, `focus`, `end_labels`, `smooth`, `annotations`. Pie and doughnut take one series and optional `colors`, `show_percent`, `hole`.

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-020 | MUST | Every chart is a native chart with an embedded workbook that holds the plotted data. | `test_chart_is_native_with_workbook`: the workbook's cells equal the spec's values, per category, for each kind. For the three bar kinds the rows run last to first, as does the chart, so that the first category is drawn at the top. |
| REQ-021 | MUST | Every series has `values` of the same length as `categories`. Pie and doughnut have exactly one series. Violations are rejected. | `test_chart_shape_validation`. |
| REQ-022 | MUST | `focus` colours the named categories (one series) or series (several series) with the accent and everything else with `data_grey`. On a line chart with one series the line is `data_grey` and the named points carry accent markers. A focus name that does not exist is rejected. | `test_focus_colours` (column and line, one series and two); `test_focus_unknown_name`. |
| REQ-023 | MUST | Annotations `cagr`, `delta`, `band`, `ref_line` and `callout` are drawn as native shapes inside the chart's group. `cagr`, `delta` and `callout` are accepted on column and line charts; `band` and `ref_line` also on bar charts. Any other combination is rejected. | `test_annotation_kinds_by_chart`; `test_annotations_in_chart_group`. |
| REQ-024 | MUST | A `cagr` label equals `(end / start) ^ (1 / periods) - 1` formatted to `decimals` places, and a `delta` label equals the difference in the chosen format, unless `label` is given. A `cagr` without a `label` whose start value is 0 or below, or whose end value is below 0, is rejected with exit 2 and the rule named, because the rate has no real value. | `test_annotation_arithmetic`, six worked examples and the rejected cases. |
| REQ-025 | MUST | `end_labels` on a line chart writes each series name and last value at the line end and removes the legend. With no `number_format` the value takes the default `#,##0`, so 5.8 is written as 6. | `test_end_labels`. |

### 5.4 Table cells

A cell is a string, or an object with `text` or `paras` and optional `fill`, `color`, `bold`, `align`, `anchor`, `size`, `bullet`.

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-026 | MUST | Every table cell in the kit has an explicit fill, four explicit borders and explicit margins, and no table carries a table style. | Gate 1 rules `TS`, `TF2`, `TB` on every archetype's kit (section 12.1, `gates` test). |

## 6. Frame and house style

### 6.1 Grid

| Zone | Position |
| --- | --- |
| Side margins | 0.55 left and right; content width 12.233 |
| `Tracker` | y 0.32, top left |
| `Sticker` | top right, outlined |
| `Title` | y 0.58, height 0.92, at most two lines |
| Content area | y 1.68 to 6.62 |
| `Source` (source and note) | y 6.74 |
| `PageNo` | bottom right, a live slide-number field |

### 6.2 Type

| Element | Font | pre-read | live |
| --- | --- | --- | --- |
| Action title | Georgia | 22 pt | 24 pt |
| Title slide | Georgia | 36 pt | 36 pt |
| Divider | Georgia | 30 pt | 30 pt |
| Quote | Georgia | 30 pt | 36 pt |
| Panel and column headers | Arial bold | 13 pt | 17 pt |
| Body | Arial | 12 pt | 16 pt |
| Tables | Arial | 10.5 pt | 13 pt |
| Chart and annotation labels | Arial | 10 pt | 12 pt |
| Headline metric values | Arial bold | 36 pt | 44 pt |
| Hero number | Arial bold | 96 pt | 120 pt |
| Source | Arial | 8 pt | 9 pt |
| Body word cap per slide | | 170 | 60 |

### 6.3 Palette

`navy` 0B1F3A, `accent` 0B5BD3, `blue` 5B7290, `sky` B4C3D6, `data_grey` BCC3CC, `ink` 1A1A1A, `grey_900` 333333, `grey_dark` 595959, `grey_mid` 737373, `grey_soft` A6A6A6, `grey_light` D6D9DE, `grey_bg` F3F4F6, `accent_tint` E7F0FD, `navy_tint` E9EDF3, `green` 17663F, `amber` F0A202, `red` C8373B, `amber_text` 8A5A00.

### 6.4 Requirements

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-030 | MUST | The canvas is 13.333 by 7.5. | Gate 1 rule `SZ`; `test_canvas_size`. |
| REQ-031 | MUST | Every slide that is not frame-free carries `Tracker`, `Title`, `Source` (when `source` or `note` is given) and `PageNo` at the positions of section 6.1, and `Sticker` when set. Frame-free slides carry none of `Tracker`, `Title` and `Sticker`. They carry a `PageNo` unless the slide sets `no_page_number`, and a `Source` when `source` is given. | `test_frame_elements`, one framed and each frame-free archetype. |
| REQ-032 | MUST | The frame elements are ordinary text boxes. No slide contains a placeholder. | Gate 1 rule `PH` on every archetype's kit. |
| REQ-033 | MUST | `PageNo` is a slide-number field, not typed text. | `test_page_number_is_field`. |
| REQ-034 | MUST | Type sizes follow section 6.2 for the deck's density. | `test_type_sizes_by_density`: each row of the table read back from a built slide, both densities. |
| REQ-035 | MUST | Only Georgia and Arial are named in any text run or chart. No font file for either is in the repo or the kit. | Gate 1 rule `FN` on every kit; `test_no_proprietary_font_files` (repo listing). |
| REQ-036 | MUST | Tests and rendering substitute open-licence fonts with matching widths for Georgia and Arial: Gelasio and Liberation Sans. No font file is in the repo. The pinned render image of REQ-098 installs them, and its definition names each font and its licence. | `test_render_image_installs_substitutes` (the image definition names both fonts and their licences); `test_licence_inventory_is_complete` (no font file in the repo). |
| REQ-037 | MUST | A palette override in the deck spec replaces that key everywhere it is used. Gate 3 contrast rules run on the overridden colours. | `test_palette_override_applies`; `test_override_can_fail_contrast` (a pale accent yields contrast findings). |
| REQ-038 | MUST | `shapes: rounded` gives cards, tiles, panels and bands a 4-point corner radius. Charts, tables and frames stay square in both settings. Pills are fully rounded in both. | `test_shape_language`. |
| REQ-039 | MUST | Hairlines are 0.5 pt in `pre-read` and 0.75 pt in `live`. | `test_hairline_weight`. |
| REQ-040 | MUST | Icons are native freeform shapes drawn from the shipped icon set. No icon is a picture. The icon set's licence text ships under `LICENSES/`. | `test_icons_are_freeforms`; Gate 1 rule `IMG` reports no picture on icon archetypes. |
| REQ-041 | MUST | The only picture in a kit is the screenshot of `product_frame`. `custom` has no picture component. | `test_pictures_only_where_allowed` over the sample deck. |
| REQ-042 | MUST | Every slide has an explicit background. A slide with `dark: true` also carries a full-canvas shape named `Background`. | `test_backgrounds`. |
| REQ-043 | MUST | `transition: morph` writes the Morph transition on that slide. | `test_morph_transition_written`. |
| REQ-044 | MUST | `notes` become the slide's speaker notes. | `test_speaker_notes`. |
| REQ-045 | MUST | The kit's file properties and every embedded workbook's properties carry the `author` from the deck spec and no other personal name. The generator names that Gate 1 rules `WB` and `MD` look for are absent. The kit's `app.xml` names the application as PowerPoint and the workbook's as Excel. | `test_properties_carry_only_author`; Gate 1 rules `WB`, `WB2`, `MD`. |

## 7. Ghost deck, evidence log and content lint

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-050 | MUST | The ghost table has one row per slide: number, tracker, title, archetype, the evidence claims joined, and source. It is built from the spec alone. | `test_ghost_table_columns`. |
| REQ-051 | MUST | The skill file tells the agent to show the ghost table and stop until the user approves or edits it, before any kit is built. | `test_skill_file_has_ghost_gate` (the instruction and the `ghost` command are present in `SKILL.md`). |
| REQ-052 | MUST | The evidence log lists, per slide, each evidence entry (claim, source, counter, confidence), the source line and the speaker notes. | `test_evidence_log_contents`. |
| REQ-053 | MUST NOT | No evidence field appears on any slide. | `test_evidence_not_on_slides`: canary strings in `evidence` are absent from every slide part and present in the log. |
| REQ-054 | MUST | The content lint reports each of the rules below with the slide number, except the deck-wide rule L6. A message does not carry its rule code (`L1` to `L8`). | `test_content_lint_rules`, one triggering and one passing spec per rule. |

| Rule | Fires when |
| --- | --- |
| `L1` | A title ends with a full stop |
| `L2` | A title has fewer than 7 words |
| `L3` | A data archetype has no `source` |
| `L4` | Body words on a slide exceed the cap for the density |
| `L5` | The same archetype occurs three times in a row (`custom` excepted) |
| `L6` | The deck has at least 4 chart slides and more than 70% of them carry a takeaway panel |
| `L7` | A slide has at least 4 points of 4 or more words and every one opens in bold |
| `L8` | An acronym is never written out in the deck and is not in `known_acronyms` |

Data archetypes for `L3`: `chart_takeaway`, `waterfall`, `value_bridge`, `benchmark`, `kpi_tiles`, `market_sizing`, `slope`, `dot_plot`, `marimekko`, `bubble`, `small_multiples`, `s_curve`, `funnel`, `big_number`, `segmentation`, `maturity_heatmap`. Frame-free slides are exempt from `L1` to `L4`.

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-055 | MUST | The wording lint is its own module with no dependency on the rest of the package. It takes text and returns the listed phrases it finds, case-insensitively, on word boundaries. The phrase list is a data file. | `test_wording_lint_module`, 40 cases: each listed phrase found; near-misses inside longer words not found; `test_lint_module_imports_alone`. |

## 8. Gate 1: transfer check

Gate 1 reads the file's XML. It needs no renderer.

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-060 | MUST | Gate 1 applies every rule in the table below, reports each finding with level, slide number, shape name and rule code, and exits 1 if any finding is an `ERROR`. | `test_transfer_rules`: for each rule, a fixture file that breaks only that rule yields that code, and the clean sample deck yields no finding. |
| REQ-061 | MUST | Gate 1 reports zero findings on the sample deck that covers all 44 archetypes. | `test_sample_deck_passes_gate_1`. |
| REQ-062 | MUST | Gate 1 works on files pasteproof did not build and never modifies the file it checks. | `test_check_commands_on_foreign_file` (REQ-004); `test_gate_1_read_only` (hash before and after). |

| Code | Level | Rule |
| --- | --- | --- |
| `SZ` | ERROR | Slide size is not 13.333 by 7.5 |
| `PH` | ERROR | A shape is a placeholder |
| `ST` | ERROR | A shape carries a style block that refers to the theme |
| `TC` | ERROR | A shape uses a theme colour |
| `TF` | ERROR | A text run uses a theme font |
| `R1` | ERROR | A text run lacks an explicit font, size or colour, or has no run properties at all. Bold, italic and language are not checked |
| `P1` | WARN | A paragraph lacks an explicit bullet state |
| `P2` | WARN | A paragraph lacks explicit line and paragraph spacing |
| `AF` | ERROR | Autofit is on (WARN when it is not explicitly off) |
| `OF` | ERROR | Estimated text height exceeds the box by more than 0.04 |
| `MW` | WARN | A word is wider than its box |
| `N1` | ERROR | A shape has an empty or default name |
| `N2` | WARN | A name is used more than once on a slide |
| `IMG` | WARN | A picture is present and its name does not start `Photo_`, `Logo_` or `Image_` |
| `TG` | ERROR | A table is inside a group |
| `TS` | ERROR | A table carries a table style |
| `TF2` | ERROR | A table cell has no explicit fill |
| `TB` | WARN | A table cell lacks one of its four borders |
| `TO` | ERROR | A table's estimated bottom is off the slide (WARN when it reaches the footer zone) |
| `OB` | ERROR | A top-level shape lies outside the canvas |
| `MG` | WARN | A top-level shape is closer than 0.3 to the left or right edge or 0.2 to the top, unless named `Background` or `Bleed` |
| `OV` | WARN | Two unrelated top-level components overlap by more than 0.02 in both directions |
| `CC` | ERROR | A chart uses theme colours |
| `CF` | ERROR | A chart uses theme fonts |
| `CF2` | WARN | A chart has no explicit base font |
| `CS` | WARN | A chart series has no explicit colour |
| `WB` | ERROR | An embedded workbook's properties name a generator: `pptxgenjs`, `python-pptx`, `steve canny`, `aspose`, `openpyxl`, `xlsxwriter` or `docx4j`, in any letter case |
| `WB2` | WARN | An embedded workbook's author differs from the expected author |
| `MD` | WARN | The file's properties name one of the same generators. A person's name is not reported |
| `FN` | WARN | A font other than Georgia or Arial is in use |

Two components are related when one name is the other plus an underscore suffix.

## 9. Gate 2: theme swap

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-070 | MUST | Gate 2 makes a copy of the file in which all twelve theme colour slots are replaced by the hostile colours below, the theme's major and minor fonts by Courier New, and the default text size in every master and in the presentation defaults by 40 pt. | `test_hostile_copy_contents` (the copy's theme and masters are parsed). |
| REQ-071 | MUST | Gate 2 renders the original and the hostile copy at 60 dots per inch and compares each slide. A pixel differs when its luminance difference exceeds 24 of 255. A slide is `CHANGED` when more than 0.2% of its pixels differ. Gate 2 exits 1 if any slide is `CHANGED`. | `test_theme_swap_threshold` with synthetic image pairs on both sides of each threshold. |
| REQ-072 | MUST | Gate 2 reports every slide of the sample deck as unchanged. | `test_sample_deck_passes_gate_2`, in the pinned render image. |
| REQ-073 | MUST | Gate 2 detects dependence: a fixture slide with one theme-coloured shape, and one with a theme-font text box, are each reported `CHANGED`. | `test_theme_swap_has_teeth`, two fixtures. |

Hostile colours: `dk1` FF00FF, `lt1` FFFF00, `dk2` 00FF00, `lt2` 00FFFF, `accent1` FF0000, `accent2` 00FF00, `accent3` 0000FF, `accent4` FF00FF, `accent5` FF8800, `accent6` 8800FF, `hlink` FF0000, `folHlink` 00FF00.

## 10. Gate 3: quality check

All Gate 3 findings are `WARN`. With `--strict`, any finding exits 1.

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-080 | MUST | `QC` contrast: text below 4.5 to 1 against the fill beneath it is reported. Large text (18 pt or more, or 14 pt or more and bold) is reported below 3 to 1. The ratio is the WCAG (Web Content Accessibility Guidelines) 2 relative-luminance formula. | `test_contrast_rule`, ten colour pairs with known ratios, both size classes, both sides of each threshold. |
| REQ-081 | MUST | `QB` colour blindness: two chart colours whose distance is above 60 in ordinary colour and below 30 after a deuteranopia simulation are reported. | `test_colour_blind_rule`, six pairs. |
| REQ-082 | MUST | `QA` alignment: two top-level components on a slide whose left edges, or whose top edges, are between 0.01 and 0.08 inch apart, both bounds included, are reported. Right and bottom edges are not compared. | `test_alignment_near_miss_rule`, boundaries included. |
| REQ-083 | MUST | `QW` density: with `--render`, a content area more than 65% covered is reported. A slide whose content is a filled chart is not measured: a top-level group named `Mekko_...`, or a top-level group with three or more shapes named `..._Area` (the bands of an S-curve). | `test_density_rule` on two rendered fixtures; `test_filled_chart_slides_are_exempt_from_density`; `test_exemption_is_narrow`. |
| REQ-084 | MUST | `QT` wording: any phrase from the wording lint of REQ-055 on a slide is reported. | `test_wording_rule_in_gate`. |
| REQ-085 | MUST | Gate 3 with `--strict --render` reports zero findings on the sample deck, under the default palette. | `test_sample_deck_passes_gate_3`. |

## 11. Transfer test, determinism and visual regression

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-090 | MUST | Transfer test T3: for each archetype, every top-level component of its sample slide is copied, with the parts it relates to (chart, workbook, image), into the blank target at the same position. The region of the component is rendered in both files. For components that are not charts, at most 0.5% of the region's pixels differ. | `test_transfer_extraction`, 44 parameters, in the pinned render image. |
| REQ-091 | MUST | In T3, a copied chart is compared by structure: same kind, categories, series values, series colours, fonts and label settings in the target file's chart part, and a workbook whose cells equal the source's. | `test_transfer_chart_structure`, every chart-bearing archetype. |
| REQ-092 | MUST | Overlay groups are copied with their table in T3 and stay aligned: each overlay shape's centre lies within 0.02 of its cell's centre in the target. | `test_overlays_travel_with_table` for `tracker`, `options`, `comparison`. |
| REQ-093 | MUST | Each archetype's sample slide has a committed golden in normalised form. The suite fails when the built slide differs from its golden. Goldens for the 44 archetypes are generated from the imported code before any refactor. | `test_goldens`, 44 parameters. |
| REQ-094 | MUST | Building the same spec twice gives the same normalised form. | `test_build_twice_same_normalised_form`. |
| REQ-095 | MUST | The normalised form is the kit with: the creation and modification times in the file properties and in each embedded workbook's properties set to a fixed value; the identifier of each slide-number field set to a value derived from the slide number; archive entry times set to a fixed value. Nothing else is altered. | `test_normalisation_is_minimal`: two raw builds differ only in those three places (measured, section 14). |
| REQ-096 | SHOULD | With the environment variable `SOURCE_DATE_EPOCH` set, the raw kit itself is byte-identical across builds. | None required. |
| REQ-097 | MUST | Visual regression: each archetype's sample slide, rendered in the pinned image, differs from its committed picture in at most 0.5% of pixels outside chart plot areas. Chart plot areas are masked and covered by REQ-091. | `test_visual_regression`, 44 parameters. |
| REQ-098 | MUST | All rendering in tests and in continuous integration runs in one container image pinned by digest, with a pinned LibreOffice version and the substitute fonts installed. | `test_render_image_is_pinned` (the workflow and the test configuration name the same digest). |

### 11.1 Geometry properties (Hypothesis)

For any spec the schema accepts, generated within each archetype's limits and with text lengths up to the stated maximums:

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-099 | MUST | G1: no top-level shape lies outside the canvas. G2: on framed slides every component other than the frame lies inside the content area. G3: no two unrelated top-level components overlap. G4: no two component edges are between 0.01 and 0.08 apart. G5: no text box overflows by the estimate of rule `OF`. G6: every shape name is non-default and top-level names are unique per slide. | Properties G1 to G6, run per archetype. Where a property cannot hold for an archetype at its limits, the limit in section 12 is tightened in the spec, not the property weakened. |

## 12. Archetypes

### 12.1 Requirements common to all 44

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-100 | MUST | Every archetype has five tests: `golden` (REQ-093); `valid` (the smallest and the largest content its limits allow both build); `invalid` (one spec beyond a limit and one with a required key missing are both rejected with exit 2); `gates` (its sample slide passes Gate 1 with zero findings and Gate 3 with zero findings); `transfer` (REQ-090). | `test_every_archetype_has_five_tests` reads the registry and the test files and fails if any archetype lacks one. |

### 12.2 One requirement per archetype

Each row's proof is the five common tests plus the named test for its own rule. Limits are inclusive. Session 2.5b tightened the limits of 15 archetypes, and the shared `takeaways` list, so that properties G1 to G6 hold (DEV-013). On every archetype with a takeaway panel other than `chart_takeaway`, `takeaways` holds up to 7 lines.

**Core**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-101 | MUST | `exec_summary` | Renders 3 to 5 items, each with a headline and either text or points; or a situation, complication, resolution triple. Exactly one of the two forms is given. | `test_exec_summary_forms` |
| REQ-102 | MUST | `chart_takeaway` | Renders one native chart with `chart_title` and `unit`. With 2 to 4 `takeaways` a panel of `panel_width` (default 3.9) sits beside the chart; without them the chart spans the content width. | `test_chart_takeaway_widths` |
| REQ-103 | MUST | `waterfall` | Renders 4 to 10 steps. Each step that is not a total starts where the previous one ended; a total starts at the axis minimum. A running total below the axis minimum is rejected. Totals are navy, increases `blue`, decreases red. | `test_waterfall_running_total` |
| REQ-104 | MUST | `two_by_two` | Renders two labelled axes, exactly four quadrants in the order top-left, top-right, bottom-left, bottom-right, and up to 10 items. An item at `x`, `y` from 0 to 1 is placed linearly, with 0, 0 at the bottom left. | `test_two_by_two_positions` |
| REQ-105 | MUST | `issue_tree` | Renders a root, 2 to 4 branches and at most 9 leaves in one group, with a connector from every parent to each of its children. | `test_issue_tree_connectors` |
| REQ-106 | MUST | `roadmap` | Renders up to 4 workstream rows over the given periods. A bar from `start` to `end` in period units (decimals allowed) is placed linearly. A bar with `start` not below `end`, or outside the periods, is rejected. Milestones and `today` are placed on the same scale. | `test_roadmap_scale` |
| REQ-107 | MUST | `tracker` | Renders a table of up to 8 rows by up to 7 criteria with a Harvey ball of level 0 to 4 in each score cell, as an overlay group centred on the cells, and a five-step legend. | `test_tracker_harvey_levels` |
| REQ-108 | MUST | `process` | Renders 3 to 6 steps in the given order, left to right, numbered unless `numbered` is false. A step has up to 6 points. | `test_process_order` |
| REQ-109 | MUST | `options` | Renders 2 to 5 options against the criteria. Scores are all numbers 0 to 4 (drawn as Harvey balls in an overlay group) or all text; a mix is rejected. The recommended option is highlighted. | `test_options_score_kinds` |
| REQ-110 | MUST | `before_after` | Renders two panels, before on the left and after on the right, with up to 6 points each. | `test_before_after_sides` |
| REQ-111 | MUST | `kpi_tiles` | Renders 2 to 3 tiles and up to 5 commentary lines. The delta colour follows `good` (true green, false red, null neutral) whatever the direction of `delta_dir`. | `test_kpi_good_overrides_direction` |
| REQ-112 | MUST | `org_chart` | Renders a root, up to 5 units and up to 4 sub-units each, with a connector along every reporting line. | `test_org_chart_lines` |
| REQ-113 | MUST | `columns` | Renders 2 to 4 columns of equal width, each with a header and up to 6 points. | `test_columns_equal_width` |

**Operations pack**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-114 | MUST | `value_bridge` | Renders a bridge from `start` through the levers to `end`. When `end.value` is omitted it equals the start plus the sum of the levers. When it is given and differs from that sum by more than the label rounding, the spec is rejected. | `test_value_bridge_end_value` |
| REQ-115 | MUST | `hundred_day_plan` | Renders up to 6 workstreams against the phases (default: days 1 to 30, 31 to 60, 61 to 100). Each workstream has exactly one cell per phase, and a cell has up to 6 lines. | `test_hundred_day_cells_match_phases` |
| REQ-116 | MUST | `tsa_map` | Renders up to 8 rows. Status `R`, `A` or `G` sets a red, amber or green cell that also carries the status label as text. | `test_status_has_text_not_colour_alone` |
| REQ-117 | MUST | `pricing_ladder` | Renders 2 to 5 tiers left to right in the given order, the highlighted tier in the accent, with its tag. A tier has up to 7 features; at live density up to 7, 6, 5 or 1 with 2, 3, 4 or 5 tiers. | `test_pricing_ladder_highlight` |
| REQ-118 | MUST | `segmentation` | Renders up to 8 segments against attributes. Each segment has one value per attribute. A heat of 1 to 5 shades the cell; null leaves it unshaded. A priority starting with `H` is highlighted. | `test_segmentation_heat` |

**Advisory pack**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-119 | MUST | `market_sizing` | Renders exactly 3 nested levels, largest first. | `test_market_sizing_three_levels` |
| REQ-120 | MUST | `benchmark` | Renders up to 12 items as bars, sorted descending by default, ascending or unsorted on request. Every `highlight` label exists among the items. | `test_benchmark_sort_and_highlight` |
| REQ-121 | MUST | `maturity_heatmap` | Renders up to 8 capabilities by up to 6 dimensions. A score of 1 to 5 shades the cell on a five-step scale; with `show_numbers` the number is printed in the cell. | `test_heatmap_scale` |
| REQ-122 | MUST | `raci` | Renders up to 10 activities against roles. Each assignment is `R`, `A`, `C`, `I` or empty, one per role. An activity without exactly one `A` is rejected. | `test_raci_one_accountable` |
| REQ-123 | MUST | `risk_register` | Renders up to 7 risks with impact `H`, `M` or `L`, likelihood, mitigation, owner and a status cell that carries its label as text. | `test_risk_register_fields` |
| REQ-124 | MUST | `interview_synthesis` | Renders 2 to 6 themes with 1 to 3 quotes each and an implication. A share written "n of m" also draws a bar filled to n divided by m. | `test_share_bar_fraction` |
| REQ-125 | MUST | `status_report` | Renders up to 6 workstreams with status, progress, next steps and decisions, each a text or a list of up to 6 lines. The status cell carries its label as text. | `test_status_report_fields` |

**Utility**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-126 | MUST | `title` | Renders a frame-free title slide with title, subtitle, author and date. | `test_title_slide` |
| REQ-127 | MUST | `divider` | Renders a frame-free section slide with a number and a title. | `test_divider_slide` |
| REQ-128 | MUST | `custom` | Renders the listed components of type `text`, `box`, `line`, `chart`, `table`, `harvey` and `group` at their positions in inches. Every component has a name; names are unique on the slide; a component outside the canvas is rejected. The result passes Gate 1. | `test_custom_components` |

**Chart grammar**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-129 | MUST | `slope` | Renders 3 to 8 items, each a line from its start value on the left to its end value on the right, on one shared scale. No two labels on the same side overlap. | `test_slope_labels_do_not_overlap` |
| REQ-130 | MUST | `dot_plot` | Renders up to 8 rows, each with a start and an end marker joined by a line, on one shared scale from `x_min` to `x_max`. Rows sort descending by end value unless `sort` is `none`. | `test_dot_plot_scale_and_sort` |
| REQ-131 | MUST | `marimekko` | Renders 2 to 3 columns of up to 6 segments. Column widths are proportional to `size` and fill the plot width. Segment heights are proportional to each value's share of its column. | `test_marimekko_proportions` |
| REQ-132 | MUST | `bubble` | Renders up to 15 points on two value axes. In `bubble` kind the area of each marker is proportional to `size`. With `quadrants`, dividing lines sit at the given `x` and `y` and four labels are placed. | `test_bubble_area_and_quadrants` |
| REQ-133 | MUST | `small_multiples` | Renders 4 to 12 panels of one kind (`column` or `line`) in a grid of `columns` width. Every panel has the same value-axis range. | `test_small_multiples_shared_scale` |
| REQ-134 | MUST | `s_curve` | Renders one line over the categories with phase bands. Phases that overlap are rejected. At most one phase is `current`. | `test_s_curve_phases` |

**Technology diagrams**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-135 | MUST | `flywheel` | Renders 3 to 6 nodes evenly spaced on a circle around the centre label, with an arrow from each node to the next, clockwise. | `test_flywheel_geometry` |
| REQ-136 | MUST | `stack` | Renders 2 to 5 layers from top to bottom in the given order, each with up to 6 items. | `test_stack_order` |
| REQ-137 | MUST | `market_map` | Renders up to 12 categories, each with its players as text pills. The slide contains no picture. | `test_market_map_text_only` |
| REQ-138 | MUST | `funnel` | Renders 3 to 7 stages top to bottom. Each stage's width is proportional to the square root of its value, with no minimum width. | `test_funnel_square_root_widths`, including a stage below 1% of the top. |
| REQ-139 | MUST | `eras` | Renders up to 6 eras, each with a text or a list of up to 9 lines, and up to 6 milestones on one linear axis from `start` to `end`. An era or milestone outside the axis is rejected. | `test_eras_axis` |
| REQ-140 | MUST | `comparison` | Renders up to 8 features against up to 5 options. `yes`, `no` and `partial` are drawn as marks in an overlay group; any other value is printed as text. The `highlight` option's column is tinted. | `test_comparison_marks` |
| REQ-141 | MUST | `product_frame` | Renders the image in a `browser` or `phone` frame, scaled to fill and cropped without distortion, with up to 6 callouts. The image path is relative to the spec file; a missing image is rejected. The picture is named `Image_Screenshot`. | `test_product_frame_image` |

**Hero slides**

| Id | Level | Archetype | Requirement | Own test |
| --- | --- | --- | --- | --- |
| REQ-142 | MUST | `big_number` | Renders a frame-free slide with one value in Arial bold at the hero size for the density, with kicker, label and context. | `test_big_number_type` |
| REQ-143 | MUST | `quote` | Renders a frame-free slide with the quotation in Georgia and the speaker's name and role. | `test_quote_slide` |
| REQ-144 | MUST | `opener` | Renders a frame-free slide with a section number, title and subtitle. | `test_opener_slide` |

## 13. Platform, licences and traceability

| Id | Level | Requirement | Proof |
| --- | --- | --- | --- |
| REQ-150 | MUST | The tool runs on every Python version in the continuous integration matrix, on Linux. Building and Gate 1 need no program outside the Python package. | The matrix; `test_build_without_renderer` (search path emptied). |
| REQ-151 | MUST | `LICENSES/` holds the licence text of every third-party asset in the repo. Today that is the icon set. No font file is in the repo (REQ-036). | `test_licence_inventory_is_complete`; `test_inventory_check_fails_on_missing_licence_and_font`. |
| REQ-152 | MUST | The sample deck, the gallery and every example use one fictional company and fictional figures. Every figure slide carries the sticker `Illustrative`. | `test_examples_are_marked_illustrative`. |
| REQ-153 | MUST | Mutation testing of the layout and chart core scores at least 70%. | `test_mutation_record` reads `docs/MUTATION.md` (the score, the date, the tool version). The job itself is `uv run mutmut run`, run by hand at release. |
| REQ-154 | MUST | The gallery page shows one rendered picture per archetype, generated from the sample deck by the repo's own commands. | `test_gallery_has_44_pictures` (names match the registry). |
| REQ-155 | SHOULD | The whole suite, rendering included, completes in continuous integration in under 6 minutes. | None required. |

### 13.1 Scope bullets in BUILD.md

| Scope bullet | MUST requirements |
| --- | --- |
| The 44 archetypes | REQ-100, REQ-101 to 144 |
| Georgia and Arial typography | REQ-034, 035, 036 |
| Strategic-grey charts with annotations | REQ-020, 022, 023, 024, 025 |
| Lucide icons as native shapes | REQ-016, 040 |
| Live-mode hero slides | REQ-034, 043, 142, 143, 144 |
| Ghost-deck gate | REQ-003, 050, 051 |
| Evidence log | REQ-052, 053 |
| Gate: transfer_check | REQ-060, 061, 062 |
| Gate: theme_swap_test | REQ-070, 071, 072, 073 |
| Gate: quality_check, AI-tell lint included | REQ-055, 080 to 085 |
| Runs as Claude Skill | REQ-008 |
| Runs as Claude Code plugin | REQ-009 |
| Runs as `pasteproof build deck.yaml` | REQ-001, 002 |
| Deck spec as a validated schema with exported JSON Schema | REQ-005, 010 to 018 |
| Archetype gallery on a fictional company | REQ-152, 154 |
| Fonts referenced, never bundled; open-licence substitutes for tests | REQ-035, 036, 098 |
| AI-tell lint as its own tested module | REQ-055 |

Every scope bullet maps to at least one MUST. All 44 archetypes have their own MUST (REQ-101 to 144). Each of the three gates has its own MUSTs (sections 8, 9, 10).

### 13.2 Test plan rows in BUILD.md

| Test plan row | Target | In this spec |
| --- | --- | --- |
| Characterisation | 44 | REQ-093 |
| Transfer | 44 | REQ-090, 091, 092 |
| Geometry properties | 6 | REQ-099, G1 to G6 |
| Theme swap | 44 | REQ-072 on the 44-archetype sample deck; REQ-073 |
| Quality gate | about 40 | REQ-080 to 085 and the 40 wording cases of REQ-055 |
| Visual regression | 44 | REQ-097, 098 |
| Schema | about 25 | REQ-010 to 018, plus 88 per-archetype valid and invalid cases |
| Mutation | at least 70% | REQ-153 |

## 14. Evidence

### 14.1 Measured on 14 Nov 2026 (the private source, python-pptx, Python 3.12, no renderer)

| # | Observation | Consequence in this spec |
| --- | --- | --- |
| E1 | The registry holds 28 plus 16 names: 44 archetypes. The three example specs between them use all 44. | Section 12 has 44 rows; the sample deck can be assembled from existing structures with new fictional content |
| E2 | All three example specs build with exit 0, zero lint lines, zero Gate 1 findings and zero Gate 3 findings (without rendering). | REQ-061 and REQ-085 start from a passing state |
| E3 | Two builds of the same spec are not byte-identical. They differ in exactly three places: the times in the file properties; the times in each embedded workbook's properties; the identifier of each slide's page-number field. All other parts are identical. | REQ-095 defines the normalised form from this |
| E4 | The built kits contain no font files and, for the gallery spec, no media. | REQ-035 |
| E5 | The two gates' scripts both use the code `CT`, for different rules (chart theme colour; text contrast). | This draft renames them `CC` and `QC` and gives every Gate 3 code a `Q` prefix |

### 14.2 NOT VERIFIED

| # | Point | Who settles it |
| --- | --- | --- |
| N1 | Gate 2, the density rule and every rendering test could not be run: LibreOffice is not installed on this machine. | Session 2.6, in the pinned image |
| N2 | The per-archetype rules in section 12 are taken from the private catalogue's "content keys" and "practical limits", not from reading each archetype's code. Three were checked in code (the `dot_plot` sort, the waterfall colours, the nested market-sizing shapes); the rest, including layout details such as the flywheel's direction and equal column widths, were not. Where the code does not enforce a limit today, making it a schema error is a behaviour change. | Session 2.3 records current behaviour in goldens; session 2.4 lists each newly enforced limit in `docs/DEVIATIONS.md` |
| N3 | Whether the existing examples stay inside every limit in section 12. | Session 2.4: validate the three examples against the new schema first |
| N4 | Whether a component can be copied with its chart and workbook parts by python-pptx reliably (REQ-090, 091). | Session 2.6, with the rest of T3. Session 2.5 did not reach it: the copy and the pixel comparison belong together. |
| N5 | Whether properties G2 to G5 hold for every archetype at its limits. The source documents "practical limits", which suggests some do not. | Answered by session 2.5: they do not for 17 archetypes (DEV-012, section 14.4). Session 2.5b tightened the limits (DEV-013, section 14.5). Four findings stay pinned because no count limit changes them. |
| N6 | The 0.5% and 0.2% pixel tolerances come from the plan and the source script. Neither has been tested for false alarms across machines. | Session 2.6 |
| N7 | The form of a valid Claude Code plugin manifest and how it exposes a skill. | Answered by session 2.8 (E20) |
| N8 | The three example specs imported in session 2.1 (`skill/examples/`) name the owner as `author` and use company names that have not been checked against REQ-152. They are not the sample deck. | Answered by session 2.7 (DEV-017): the examples now say `Commercial Strategy` and carry the sticker; the sample deck is `skill/examples/sample-deck.json` |
| N9 | The origin of `skill/examples/assets/sample-screenshot.png` is not recorded (DEV-002). | Answered by session 2.8: the picture is drawn by `scripts/make_screenshot.py` (DEV-021) |
| N10 | `skill/scripts/setup_fonts.py` still points at a Gelasio file that is not in the repo (DEV-001). | Session 2.6, with the pinned render image |

### 14.3 Measured on 16 Dec 2026 (session 2.2, the code in `skill/` as merged in session 2.1)

| # | Observation | Consequence in this spec |
| --- | --- | --- |
| E6 | The code's registry (`REGISTRY` and `REGISTRY2` in `skill/scripts/deckkit/`) holds 44 names. Each has exactly one MUST row in section 12.2, and section 12.2 names no other archetype. Measured by `scripts/trace.py`. | Every archetype has a MUST |
| E7 | The frame-free set in the code is `title`, `divider`, `big_number`, `quote`, `opener`. | Matches the definition of Frame in section 3 |
| E8 | Each of sections 8, 9 and 10 holds MUST rows: Gate 1 three, Gate 2 four, Gate 3 six. Measured by `scripts/trace.py`. | Every gate has a MUST |

### 14.4 Measured on 16 Dec 2026 (session 2.5, Python 3.13, python-pptx and Hypothesis as locked, no renderer)

| # | Observation | Consequence in this spec |
| --- | --- | --- |
| E9 | Gate 1 reports exactly the expected codes for 33 fixtures that each break one rule, and nothing on the clean deck. `WB` and `MD` look for generator names, not for "a name other than the deck author"; `R1` does not test bold, italic or language (DEV-012). | Section 8 wording to be aligned with the gate by a spec session |
| E10 | G1 to G6 were run on all 44 archetypes at the smallest and largest list lengths the schema accepts and by Hypothesis (15 examples each, derandomised). 17 archetypes fail one or more of G1, G2, G3, G5 at their limits. G4 and G6 held everywhere. Several lists have no upper limit. | N5 answered. Limits to be tightened under REQ-099 (DEV-012 lists them) |
| E11 | The `QA` rule used strict bounds. It now includes 0.01 and 0.08 inch. | REQ-082 read as inclusive |
| E12 | Not run: Gate 2 on a render, the density rule, the transfer test, visual regression. LibreOffice is not installed on the build machine. | N1, N4, N6 stay open for session 2.6 |

### 14.5 Measured on 16 Dec 2026 (session 2.5b, Python 3.13, python-pptx and Hypothesis as locked, no renderer)

| # | Observation | Consequence in this spec |
| --- | --- | --- |
| E13 | After the limits of DEV-013, G1 to G6 hold at the smallest and largest list lengths of every archetype at pre-read density, and in the random search (15 examples each, both densities), except four findings: `exec_summary` (G2, 0.01 inch, any length), `custom` (G5, the author sizes the boxes), `pricing_ladder` at live density (G5, the tier header, any length) and `roadmap` (G5, found at 120 examples: a short bar with a long label). | REQ-099 holds for 40 archetypes. The four findings are logged in DEV-013 and pinned in `tests/test_geometry_properties.py` |
| E14 | The search result depended on which test modules were imported before it. Not traced to a cause. It is stable in the full suite and with the theme-swap tests first. | A harder search runs with `PASTEPROOF_GEOMETRY_EXAMPLES=150` before each release |
| E15 | The own-rule tests for REQ-020 to REQ-054 and REQ-101 to REQ-144 read each built slide back and compare it with the spec. They found ten places where the spec and the code differ (DEV-014) and one schema fault: `Field(ge, le)` did nothing on the number type, so two coordinate bounds and one sign rule of DEV-011 were not enforced. The fault is fixed. | The ten differences are not reworded here. The owner decides, case by case, whether the spec or the code changes |
| E16 | After session 2.5b, 15 MUSTs have no test: REQ-008, 009, 051 (skill, session 2.8), REQ-072, 073, 083, 085, 090, 091, 092, 097, 098 (renderer, session 2.6), REQ-152, 154 (sample deck and gallery, session 2.7) and REQ-153 (mutation, release). REQ-036 and the `transfer` leg of REQ-100 are tested in part. | `--report-only` stays until those have tests (DEV-003) |
| E17 | In session 2.6 the render job ran in the pinned image (Ubuntu 24.04 by digest, LibreOffice 24.2.7.2, Liberation Sans from `fonts-liberation` 2.1.5, Gelasio from a fixed commit of the `google/fonts` repository) on a GitHub-hosted runner. 44 sample slides were rendered at 80 dots per inch and committed; two runs of the render job passed all 103 render-side tests with the same pictures. The job took 1 minute 10 seconds to 2 minutes 9 seconds including the install. | REQ-097, REQ-098, REQ-090 and REQ-036 have tests. The pictures detect change, not error (DEV-016 item 4) |
| E18 | After session 2.6, 9 MUSTs have no test: REQ-008, 009, 051 (skill and plugin, session 2.8), REQ-072 and 085 (the sample deck, session 2.7), REQ-083 (the `QW` density rule rendered: not reached) and REQ-152, 153, 154 (sample deck, mutation, gallery). REQ-073 has a test. `--report-only` stays (DEV-003). Not checked: that the pictures are the same on a different LibreOffice build; the Python 3.11 and 3.12 legs do not render. | |
| E19 | In session 2.7 the sample deck (`skill/examples/sample-deck.json`, written by `scripts/make_sample_deck.py`) was built locally: `pasteproof build` printed `Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings.` and no wording lint finding. The suite gave 1048 passed, 99 skipped (render tests, which need the pinned image), 1 expected failure. Company names were searched for by form (Ltd, GmbH, plc and similar), not read slide by slide: one company, Helix Components GmbH, appears in the gallery slides; the showcase and test slides are generic market content. In the render job of the pull request: Gate 2 reported all 44 slides unchanged (REQ-072); Gate 3 with `--render` reported two `QW` findings, `marimekko` 74% and `s_curve` 83% covered, so REQ-085 is not met as written (DEV-020); the gallery built from a fresh render with 44 pictures (REQ-154). Not checked: the pictures on a different LibreOffice build; the gallery page on a phone or in a screen reader; the deployed Pages site (Pages is not enabled yet). | REQ-085 pinned, not passed |
| E20 | In session 2.8 the skill was packaged. `scripts/build_skill.py` builds `dist/pasteproof-skill.zip` (39 files, one folder `pasteproof/`, byte-identical on two builds). Unpacked into an empty folder and run with `python -I` from another directory, with every Python socket call refused, `scripts/run.py build examples/sample-deck.json` printed `Gate 1: 0 errors, 0 warnings. Gate 3: 0 findings.` The plugin manifest is `.claude-plugin/plugin.json`; the plugin reference (code.claude.com/docs, read 17 Dec 2026) says only `name` is required and `skills` takes `./` paths to a folder holding `SKILL.md`. `test_plugin_manifest_validates` applies those rules and five bad manifests fail it. Not checked: `claude plugin validate` (the `claude` program is not installed here); an install into the Claude app or Claude Code; a clean container (none is available here, the run used a clean folder and the project's own Python environment); that a blocked socket call is the only way out (a subprocess that shells out to curl would not be caught); Windows. | REQ-008, 009 and 051 have tests |
