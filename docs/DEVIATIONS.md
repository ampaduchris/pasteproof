# Deviations

Every departure from `docs/spec.md`, numbered, with the reason. Any hand edit to code by the owner is logged here.

| # | Departure | Reason | Logged |
| --- | --- | --- | --- |
| DEV-001 | Gelasio, the substitute font for Georgia, is not imported. `skill/scripts/setup_fonts.py` still points at `assets/fonts/Gelasio-Variable.ttf` and will fail until a later session replaces it. The adopted spec (REQ-036) says test substitutes ship with their licences; `BUILD.md` and the 2.1 session text say no fonts are bundled. | Session 2.1 follows its own text: no font file enters the repo. Session 2.2 must decide between the two documents. Nothing was refactored here. **Closed in 2.2:** the adopted spec follows `BUILD.md`. REQ-036 now says no font file is in the repo and the pinned render image installs the substitutes. `setup_fonts.py` is still broken; spec section 14.2 N10 hands it to session 2.6. | 2.1, 2.2 |
| DEV-002 | `skill/examples/assets/sample-screenshot.png` is imported with no recorded origin. It is an abstract mock-up with no text. | The private source holds no provenance note for it. Session 2.2 or the owner should confirm it is the owner's own work, or replace it with a generated picture. | 2.1 |
| DEV-003 | The CI traceability step runs `scripts/trace.py --report-only`. `STANDARD.md` control R1 says the script fails CI on an untested MUST. | The spec has 119 MUSTs and one is tested. A failing required check would block every pull request until the tests exist. The flag stops only the untested-MUST failure: unknown tags, duplicate ids, scope rows with no MUST, archetypes with no MUST and gates with no MUST still fail. The session that tests the last MUST removes the flag. | 2.2 |
| DEV-004 | Alignment near-miss: `BUILD.md` says a near-miss under 1 point is flagged. The spec (REQ-082, REQ-099 G4) flags edges 0.01 to 0.08 inches apart, about 0.7 to 5.8 points. | The spec follows what the imported `quality_check.py` does. A 1 point ceiling would miss most of the gaps the gate exists to catch. | 2.2 |
| DEV-005 | Stack: `BUILD.md` lists pixelmatch for visual regression and does not list lxml, Pillow or a PDF rasteriser. The spec needs all three and an image comparison in Python in place of pixelmatch, which is a JavaScript library. | The imported gates already use lxml and Pillow. Rendering goes through LibreOffice to PDF and then to pictures. A Python comparison keeps the suite in one language. The session that adds rendering picks and pins the libraries. | 2.2 |
| DEV-006 | Transfer: `BUILD.md` says every shape, group and chart copied into a blank file renders identically. The spec proves it with three proxies (Gate 1, Gate 2, transfer test T3), compares charts by structure, not pixels (LIM-2), and adds a manual PowerPoint paste check at release (LIM-1). | python-pptx and LibreOffice cannot use the PowerPoint clipboard, and LibreOffice places chart labels differently from PowerPoint. The README says "not verified in PowerPoint" until the manual record exists. | 2.2 |
| DEV-007 | `value_bridge` rejects an end value that disagrees with the start plus the levers (REQ-114). The imported code accepts any end value. | New behaviour: a bridge that does not add up is a wrong chart. Other limits that the code does not enforce today are listed by the schema session (spec section 14.2 N2). | 2.2 |
| DEV-008 | A golden holds the slide, its relations, its chart parts and its notes in full, and every other part (theme, master, layouts, presentation, file properties, embedded workbooks) as a hash. REQ-093 calls the golden a normalised copy of the slide. | A full copy of the shared parts would repeat about 94 KB (measured on the title archetype, before pretty-printing) in each of 44 files and hide the slide's own changes in the diff. A change to a shared part still fails every golden. | 2.3 |
| DEV-009 | The goldens are built with the imported code's font-free width estimate, not with real Arial or Georgia metrics. REQ-093 says goldens come from the imported code unchanged. | The first push failed CI on 20 goldens: the code measures text with whichever font file the machine has, so widths differ by a few thousandths of an inch between a Mac and a Linux runner. The test support swaps `fit._font` for the code's own no-font path while building. No file under `skill/` changed. Real-font layout is covered by REQ-097 in the pinned render image (session 2.6). A guard makes the goldens fail with a message if `fit._font` is renamed or bypassed, so a refactor cannot silently undo the patch. | 2.3 |
| DEV-010 | (Closed in session 2.8: `skill/scripts/run.py` runs the package, DEV-021.) The imported code left `skill/scripts/` and now lives in the package: `src/pasteproof/deckkit/`, `build.py`, `render.py` and `gates/` (the three gates). `skill/` keeps `SKILL.md`, `references/`, `examples/` and `scripts/setup_fonts.py`. The skill's own commands (`python scripts/build.py`) no longer work, so the skill cannot run from its folder until session 2.8. `fit.py` still looks for `Gelasio-Variable.ttf` two folders above `deckkit/`, which is now `src/assets/fonts/`; the file is absent either way (DEV-001). | REQ-001 and the session line ask for one package. The skill folder must run from an unpacked zip with no network (REQ-008); session 2.8 builds that zip from the package. Keeping a second copy of the code in `skill/scripts/` would let the two drift. `git mv` kept the history. | 2.4 |
| DEV-011 | The schema is stricter than the imported code, and in a few places wider than the spec. Detail below the table. | Section 14.2 N2 asks session 2.4 to list every limit that the code did not enforce and that the schema now does. N3: the three examples were validated first and all pass. | 2.4 |
| DEV-012 | Session 2.5 tested the gates against the spec and found these differences. None is fixed except where marked. Detail below the table. | The tests read the spec, not the code. Where the two disagreed the test records which one the gate follows. | 2.5 |
| DEV-013 | Session 2.5b tightened the count limits of 15 archetypes, and of the shared `takeaways` list, so that geometry properties G1 to G6 hold (GATE 2.5-B). Two example slides and their goldens changed. Four geometry findings stay pinned. Detail below. | REQ-099 says to tighten the limit, not weaken the property. | 2.5b |
| DEV-014 | The own-rule tests of session 2.5b found places where the spec and the code differ, and one schema fault. The tests follow the code and name each difference. One schema fault is fixed. Detail below. | The tests read the spec and the built slide. Where they disagree, the owner chooses which to change (GATE 2.5b-A). | 2.5b |
| DEV-015 | Session 2.6 fixed three findings from DEV-013 and DEV-014 (GATES 2.5b-A and 2.5b-C). The `exec_summary` badge now sits on the content area edge. The `pricing_ladder` header block is sized from its own text. At live density the type is larger, so a ladder holds fewer features per tier: a new limit by tier count. Live hairlines are 0.75 pt. Spec wording moved to the code for nine DEV-014 rows. | The pins for `exec_summary` and `pricing_ladder` (live) are removed. Geometry properties G1 to G6 now hold for 42 archetypes at both densities. Detail below. | 2.6 |
| DEV-016 | The renderer tests differ from the spec in four ways: chart frames, not plot areas, are masked in REQ-097; in REQ-090 other components that overlap a component's region are masked and the slide background travels with the component; a slide-number field is frozen to its text in the copy; and the pictures at 80 dots per inch are the first renders from the image, not an independent reference. Detail below. | Each is needed to make the comparison about the component, and each is the owner's to accept or reject. | 2.6 |
| DEV-017 | REQ-152 says every figure slide carries the sticker `Illustrative`. Session 2.7 reads "figure slide" as any slide with a frame, and puts the sticker on every one of them in the sample deck and the three example specs. The five frame-free archetypes (`title`, `divider`, `big_number`, `quote`, `opener`) carry none, because REQ-031 gives them no sticker. The examples also changed: `author` is now `Commercial Strategy`, the data vendor named in one source line is gone, one deck title lost its firm-style label, and `DACH` joined the gallery's known acronyms. All 44 goldens were regenerated, because the author is in the file properties and 29 slides gained a sticker. The 44 committed pictures were rendered before the stickers existed. The render job decides whether they still pass REQ-097. | The spec does not define "figure slide". Marking every framed slide is stricter and needs no judgement per slide. Goldens and pictures follow the examples, as REQ-093 and REQ-097 intend. N8 is answered. | 2.7 |
| DEV-018 | The gallery is deployed by its own workflow, `.github/workflows/pages.yml`, not by the release job. Its deploy job holds `pages: write` and `id-token: write`, and runs only on a push to main. `STANDARD.md` allows wider permissions on the release job only. Pull requests run the build half with read access. The workflow repeats the render image's install steps from `ci.yml`. | Pages needs these two permissions and there is no release job yet. The deploy job runs no repository code. The duplicated install steps are the price of building the gallery in the same pinned image as the pictures it replaces. | 2.7 |
| DEV-019 | `docs/demo.gif` is not a screen recording. `scripts/make_demo.py` runs the real commands, captures their output and draws it frame by frame with Pillow, in a terminal style. The screen shows `pasteproof` and `sample-deck.json` as short names; the commands that ran used the installed tool and the full path of the sample deck. `STANDARD.md` asks for a scripted terminal recorder. | No terminal recorder was installed, and none could be added without a download that the owner has not approved. The output shown is real; the typing and timing are drawn. | 2.7 |
| DEV-020 | REQ-085 says Gate 3 with `--strict --render` reports zero findings on the sample deck. In the pinned image it reports two, both `QW`: `marimekko` (slide 20) covers 74% of the content area and `s_curve` (slide 34) 83%. The strict test is `xfail` (strict, so it fails the day the findings go). A second test pins the exact two findings, so any third finding fails the suite. | Both archetypes are filled charts, so the pixel measure of coverage is high by design. Changing the rule, the threshold or the two charts changes gate behaviour or content that this session does not own. The owner decides which (GATE 2.7-B). | 2.7 |
| DEV-021 | The skill is packaged without a second copy of the code. `skill/scripts/run.py` is a launcher: it finds the package in `scripts/lib/` (the zip, which `scripts/build_skill.py` fills from `src/`) or in the repository's `src/` (a checkout or the plugin). It installs nothing, so python-pptx, pydantic, typer and pyyaml must already be installed. The plugin manifest points at `./skill`. The skill is now named `pasteproof` (it was `transfer-ready-pptx`) and `SKILL.md` calls `run.py <command>` in place of the old scripts. The `Extending` section and the file table of the old scripts are gone. Firm and company names are removed from `SKILL.md` and the references (GATE 2.2). `setup_fonts.py` stays in the repository but is left out of the zip and out of `SKILL.md` (DEV-001). `sample-screenshot.png` is now drawn by `scripts/make_screenshot.py` (GATE 2.7-C); the `product_frame` golden changed in its image hash line only, and its committed picture is regenerated from the render job. | REQ-008 needs scripts that run from the unpacked folder. One code tree cannot drift. The owner decided the names and the picture. The old file had no recorded origin. | 2.8 |
| DEV-022 | REQ-103 (waterfall): the schema accepts a running total down to `axis_min`, which may be negative. The builder refuses any running total below 0 and the build exits 4 with `internal error: ValueError: waterfall: running total went below zero; not supported`. | Review 2.9 F-08, logged, not fixed. Supporting a negative running total changes the bar geometry and the golden. Until a later session does that, a waterfall whose running total goes below 0 does not build. | 2.10 |
| DEV-023 | REQ-060 rule `FN` reads fonts from text runs only. A chart part that names a font (made directly with python-pptx, not by the kit) gets no `FN` finding. | Review 2.9 F-09, logged, not fixed. The kit sets no chart font outside the two house fonts, and `test_no_proprietary_font_files` reads chart parts for REQ-035. A foreign file with a chart in Calibri is not caught by Gate 1. | 2.10 |
| DEV-024 | REQ-060 rule `N1` recognises 23 default shape names. Of six python-pptx default names tried, five were not reported. | Review 2.9 F-10, logged, not fixed. The rule's definition is the 23-name list in `gates/transfer.py` (`DEFAULT_NAME`). Gate 1 on a foreign file can miss a default name outside that list. The kit itself never uses one (REQ-099, G6). | 2.10 |
| DEV-025 | REQ-011 says all errors are reported. Rules that compare fields (for example `raci_accountable`) run only when every field of that content validated. A spec with three problems can report two. | Review 2.9 F-11, logged, not fixed. This is how pydantic runs an after-validator. Fix the field errors and the comparison rule is reported on the next run. | 2.10 |
| DEV-026 | REQ-054 rule `L7` counts every content string of four or more words as a point. A plain header of four or more words beside four bold points stops the rule from firing. | Review 2.9 F-12, logged, not fixed. A lint line is advice, not a gate. Counting only list items needs the lint to know each archetype's list keys. | 2.10 |
| DEV-027 | Closed in session 2.10: DEV-020. The `QW` rule no longer measures a slide whose content is a filled chart (GATE 2.7-B): a top-level `Mekko_` group, or a top-level group with three or more shapes named `_Area`. REQ-083 states this. The strict REQ-085 test is no longer `xfail` and the pinning test is gone. The rule is matched by shape name, so a filled chart built another way would be measured. | Owner decision GATE 2.7-B. Not run locally: the render tests need LibreOffice, which is not on the owner's machine. The render job of this pull request is the evidence. | 2.10 |
| DEV-028 | Review 2.9 notes, none changed. N1: the pull request body of session 2.3 cites a CI run for an earlier commit and lists four items not verified where its BUILD-LOG row says three. N2: five proof tests the spec names exist under other names (`test_colour_values`, `test_exit_codes`, `test_gate_1_read_only`, `test_theme_swap_threshold`, `test_wording_lint_module`); `test_focus_colours`, `test_annotations_in_chart_group` and `test_density_rule` now exist (2.10). N3: REQ-099 still reads G1 to G6 for any spec the schema accepts; `custom` and `roadmap` stay pinned (DEV-013). N4: `value_bridge` accepts a difference of 0.05, where REQ-114 says the label rounding; gate rules `WB` and `MD` read `docProps/core.xml` only, not `app.xml` (see DEV-014, REQ-045). N5: four mutation survivors (`validate_spec` flip, `tables._ln` flip, `Deck._core` flip, `risk_register` flip) change nothing the named requirement states. | Review 2.9. Recorded so that a reader of the spec finds them. | 2.10 |
| DEV-029 | REQ-153 is tested by `test_mutation_record`, which reads `docs/MUTATION.md` and checks the recorded score, date and tool version. It does not run the mutation tool. The mutation run is `uv run mutmut run`, by hand at release, on `charts.py`, `annot.py`, `fit.py` and `deck.py` (the layout and chart core), with the geometry search and render tests left out. | Mutation takes too long for a pull request check. The traceability flag `--report-only` (DEV-003) is removed in this session: every MUST now has a tagged test. | 2.10 |

### DEV-011 detail

**Applies to every spec.** The code ignored unknown keys; the schema rejects them at deck, slide, content and nested level (REQ-012). `deck.title` and `deck.author` are required. A framed slide needs `tracker` and `title`; a frame-free slide (`title`, `divider`, `big_number`, `quote`, `opener`) rejects `tracker`, `title`, `sticker` and `note`, which the code dropped without a message. A colour is a palette key or six hexadecimal digits: the code also took a leading `#`, the schema does not. `deck.palette` takes only the keys of section 6.3. A chart spec takes only the keys of section 5.3: the code also read `font_size`, `focus_color`, `series_name`, `major_unit`, `pad_l`, `pad_r`, `cat_axis_line`, `label_format`, `end_values` and `axis_min`; none is in the spec. A chart annotation names categories that exist, and `cagr`, `delta` and `callout` are drawn on column and line charts only (REQ-023). Numbers must be numbers: a boolean is not accepted for one.

**Wider than the spec, because the code and the imported examples use them.** `deck.font`, `deck.title_font`, `deck.background` and `deck.page_numbers` are read by the code and are not in the section 5.1 outline. `no_page_number` and `ghost_evidence` are slide keys the code reads. Annotations take `color`, `label_color`, `series` and `fill`. `risk_register.impact` accepts `High`, `Medium` and `Low` as well as `H`, `M` and `L`, as the imported example does; the code reads the first letter. `cagr.periods` is optional; the code defaults it to the number of categories spanned.

**Rules the code did not enforce (the broken spec built without error before).** Counts are inclusive.

| Archetype | Now rejected |
| --- | --- |
| `exec_summary` | items outside 3 to 5; both or neither of `items` and `scr`; an item with both `text` and `points` or neither |
| `chart_takeaway` | takeaways outside 2 to 4 |
| `waterfall` | steps outside 4 to 10; a running total below the axis minimum (the code stopped only below zero) |
| `two_by_two` | quadrants other than 4; more than 10 items; `x` or `y` outside 0 to 1 |
| `issue_tree` | branches outside 2 to 4; more than 9 leaves |
| `roadmap` | more than 7 rows; a bar with start not below end, or outside the periods; a milestone or `today` outside the periods |
| `tracker` | more than 7 criteria or 8 rows; a level outside 0 to 4 |
| `process` | steps outside 3 to 6 |
| `options` | options outside 2 to 5; scores that mix numbers and text; a level outside 0 to 4 |
| `before_after` | more than 6 points on a side |
| `kpi_tiles` | tiles outside 2 to 5 |
| `org_chart` | more than 5 units; more than 4 sub-units |
| `columns` | columns outside 2 to 4 |
| `value_bridge` | an `end.value` that differs from start plus levers by more than 0.05 (DEV-007) |
| `tsa_map`, `risk_register`, `status_report` | more than 8, 7 and 6 rows; a status other than `R`, `A` or `G` |
| `pricing_ladder` | tiers outside 2 to 5 |
| `segmentation` | a heat outside 1 to 5 |
| `market_sizing` | levels other than 3 |
| `benchmark` | more than 12 items; a `highlight` that is not an item label |
| `maturity_heatmap` | more than 8 capabilities or 6 dimensions; a score outside 1 to 5 |
| `raci` | an activity without exactly one `A` |
| `interview_synthesis` | themes outside 2 to 6; quotes outside 1 to 3 |
| `custom` | repeated component names; a component outside the canvas; a harvey level outside 0 to 4 |
| `slope` | items outside 3 to 8 |
| `dot_plot` | more than 10 items; a value outside `x_min` to `x_max` |
| `marimekko` | columns outside 2 to 6; more than 6 segments; a `focus` that is not a segment |
| `bubble` | more than 15 points; a bubble point without `size` |
| `small_multiples` | panels outside 4 to 12 |
| `s_curve` | overlapping phases; more than one `current` |
| `flywheel` | nodes outside 3 to 6 |
| `stack` | layers outside 2 to 6; more than 6 items |
| `market_map` | more than 12 categories; a `highlight` that is not a player |
| `funnel` | stages outside 3 to 7 |
| `eras` | more than 6 eras or milestones; an era or milestone outside the axis |
| `comparison` | more than 5 options or 8 features; a `highlight` that is not an option |
| `product_frame` | an image that does not exist beside the spec (the code skipped it without a message) |

**Rules the code already failed on, now caught before building with the path of the field:** `hundred_day_plan` cells not matching the phases, `segmentation` values not matching the attributes, `tracker` scores not matching the columns, `comparison` values not matching the options, a negative `funnel` value, and a wrong type in `title` or `quote`.


### DEV-012 detail

**N5 answered: geometry properties G1 to G6 do not hold at the limits for 17 of 44 archetypes.** REQ-099 says to tighten the limit in the spec, not weaken the property. Session 2.5 did not tighten any limit: a new limit changes which decks the tool accepts, so it is the owner's decision (GATE 2.5-B). The findings are pinned in `tests/test_geometry_properties.py`. Measured at the smallest and largest list lengths the schema accepts, pre-read density, with the example slide's own text:

| Archetype | Property that fails | Where |
| --- | --- | --- |
| `columns`, `custom`, `eras`, `funnel`, `kpi_tiles`, `marimekko`, `pricing_ladder`, `process` | G5, text overflow | largest list length |
| `exec_summary` | G2, the group starts at y 1.67, 0.01 above the content area | smallest and largest |
| `hundred_day_plan` | G2, G3 (overlaps the page number) | largest |
| `product_frame` | G1, G2, G3 (the callouts run to 8.7 inches) | largest |
| `raci`, `roadmap` | G2 | largest |
| `segmentation` | G1, G2, G3 | largest |
| `benchmark`, `stack`, `status_report` | G5 (`benchmark`, `stack`), G2 (`status_report`) | found only by the random search |

Several lists have no upper limit in the schema (for example `takeaways` and `commentary` on most chart archetypes, `rows` of `raci`, `segments`, `callouts`). The search stops at 12. The spec states a body word cap per density and no per-field text maximum, so text was generated no longer, in characters, than the example's own. G4 and G6 held everywhere.

**Spec text and gate behaviour that differ.** The gates follow the code in each case; the spec wording is wider.
- `WB` and `MD`: the spec says "a name other than the deck author". The gate looks for generator names (python-pptx, openpyxl and others). A person's name in the properties is not reported.
- `R1`: the spec lists font, size, colour, bold, italic and language. The gate checks font, size and colour.
- `QA`: the spec says "component edges". The gate compares left and top edges only. The gate used strict bounds; it now includes 0.01 and 0.08 inch (REQ-082 "boundaries included"). This is the only gate behaviour session 2.5 changed, apart from the code renames that section 14.1 E5 asks for.
- REQ-071: "luminance difference" is read as the luminance of the per-channel difference, which is what the code computes. For grey pixels the two readings agree.
- REQ-084 and the gate: findings are per slide, one `QT` finding listing every phrase on the slide.

**Stand-ins until later sessions.** REQ-061 and REQ-085 name the sample deck of session 2.7. Until it exists the Gate 1 test builds one deck from the three examples, which together hold all 44 archetypes (E1). Session 2.7 repoints the test. Gate 2 on a real render (REQ-072, REQ-073), the density rule (REQ-083), `--strict --render` (REQ-085) and the transfer test (REQ-090 to REQ-092, N4) need LibreOffice and wait for session 2.6. The `check theme-swap` tests use a stand-in renderer and prove the wiring, not the rendering.

**Exit test of session 2.5.** "`trace.py` shows no untested MUST" was not met: 85 untested MUSTs remain (99 before). See the pull request.

### DEV-013 detail

**Newly rejected, from the limits of DEV-011 (counts are inclusive).** Measured at pre-read density with the example slide's own text, then confirmed by the random search in both densities.

| Archetype | Before | Now |
| --- | --- | --- |
| `roadmap` | up to 7 rows | up to 4 rows |
| `kpi_tiles` | 2 to 5 tiles; no limit on commentary | 2 to 3 tiles; up to 5 commentary lines |
| `marimekko` | 2 to 6 columns | 2 to 3 columns |
| `stack` | 2 to 6 layers | 2 to 5 layers |
| `dot_plot` | up to 10 rows | up to 8 rows |
| `columns` | no limit on points per column | up to 6 points |
| `process` | no limit on points per step | up to 6 points |
| `hundred_day_plan` | no limit on lines per cell | up to 6 lines |
| `pricing_ladder` | no limit on features per tier | up to 7 features |
| `eras` | no limit on lines of an era's text | up to 9 lines |
| `status_report` | no limit on lines of progress, next steps or decisions | up to 6 lines each |
| `product_frame` | no limit on callouts | up to 6 callouts |
| `raci` | no limit on activities | up to 10 activities |
| `segmentation` | no limit on segments | up to 8 segments |
| every archetype with a takeaway panel, except `chart_takeaway` (2 to 4) | no limit on `takeaways` | up to 7 |

`roadmap` and `kpi_tiles` examples in `skill/examples/gallery.json` held 5 rows and 4 tiles, so each lost its last row or tile. The goldens of those two archetypes were regenerated, and no other golden changed. The 4-row and 3-tile limits are the numbers at which the property holds with text of the example's length. The limit on `kpi_tiles` is set by random words in the delta line, which are wider than the example's digits. The owner may decide that 4 tiles is worth a text limit instead.

**Still pinned, because no count limit changes them.** Each is in `tests/test_geometry_properties.py` and fails the suite if it stops failing.

| Archetype | Property | Why |
| --- | --- | --- |
| `exec_summary` | G2, any length | The number badge sits 0.01 inch above the content area (`y - 0.01` in `deckkit/archetypes.py`). Fixing it moves a shape and changes the golden. |
| `custom` | G5, at 12 paragraphs in a text box | The author places and sizes every box. Gate 1 rule `OF` reports it when the deck is built. |
| `pricing_ladder` at live density | G5, any length | The tier header overflows its block at the live type size. The search for this archetype runs at pre-read density only. |
| `roadmap` | G5, found only by the search at 120 examples | A bar two periods wide with a three-word label. The bar's length is the author's choice. |

**Reliability.** The random search gave different results depending on which test modules ran before it. The cause is not found. After the limits above it passes alone, in the full suite and with the theme-swap tests first. `PASTEPROOF_GEOMETRY_EXAMPLES=150` runs it harder.

**Spec wording moved to the gates (GATE 2.5-C).** `WB`, `MD`, `R1` (section 8) and REQ-082 (`QA`) now describe what the gates do. No gate behaviour changed.

### DEV-014 detail

**Schema fault, fixed.** `Field(ge=, le=)` does nothing on the custom number type `Num`, which is a plain validator. DEV-011 says a `two_by_two` item with `x` or `y` outside 0 to 1 and a negative `funnel` value are rejected. Neither was: both were accepted. The test for REQ-104 found it. `schema/base.py` now has `Unit` (0 to 1) and `NonNegative`, which check the bound and write it into the JSON Schema. `deck.schema.json` is regenerated. No other `Num` carried a bound.

**Spec and code differ, and the tests follow the code.** The owner decides for each whether the spec or the code changes. Nothing below changes behaviour in this session.

| Requirement | Spec says | Code does |
| --- | --- | --- |
| REQ-031 | Frame-free slides carry none of `Tracker`, `Title`, `Source`, `PageNo` and `Sticker`, except that `big_number` may carry `Source`. | Frame-free slides carry a `PageNo` unless the slide sets `no_page_number`. All five frame-free archetypes draw a `Source` when `source` is given. |
| REQ-034 | The title slide, the divider and the quote are Georgia at 22 pt (pre-read) and 24 pt (live). | Title slide 36 and 36 pt, divider 30 and 30 pt, quote 30 and 36 pt. The other rows of the table hold. |
| REQ-039 | Hairlines are 0.75 pt in `live`. | 0.5 pt in both densities. The test for the live half is `xfail(strict=True)`: it fails the suite on the day the code is fixed. |
| REQ-108 | `process` is numbered when `numbered` is set. | Numbered unless `numbered` is false. |
| REQ-020 | The workbook's cells equal the spec's values. | They do, per category. For the three bar kinds the rows run last to first, as does the chart, so that the first category is drawn at the top. |
| REQ-041 | A `custom` slide may place pictures named `Photo_` or `Logo_`. | `custom` has no picture component, so it cannot. The only picture in any kit is the `product_frame` screenshot. |
| REQ-045 | The properties carry "no other personal or tool name". | The tests read "tool name" as the generator names of rules `WB` and `MD`. The kit's `app.xml` still names the application as PowerPoint and the workbook's as Excel. |
| REQ-050 | Columns: number, tracker, title, archetype, source, evidence. | The same six columns, with the evidence before the source. |
| REQ-054 | Each rule is reported with the slide number. | Messages carry the slide number except the deck-wide rule L6, and no message carries its rule code (`L1` to `L8`). |
| REQ-025 | End labels write the series name and last value. | With no `number_format` the value takes the default `#,##0`, so 5.8 is written as 6. |

**Not tested, and why.** REQ-008, REQ-009 and REQ-051 wait for the skill and plugin of session 2.8. REQ-152 and REQ-154 wait for the sample deck and gallery of session 2.7; the three imported examples still name the owner as author (N8). REQ-153 is the mutation job at release.

### DEV-015 detail

**Fixed.** The `exec_summary` number badge was drawn 0.01 inch above the content area (`y - 0.01`). It is now drawn at `y`. G2 holds at every list length. Its golden changed: the badge moved 0.01 inch down. No other golden changed.

**Fixed.** The `pricing_ladder` header block had a fixed base height of 1.25 inch. At live density its text (header 17 pt, price 34 pt, unit 13 pt) needs more. The base height is now the larger of 1.25 and the measured need of the tallest tier. Pre-read density is unchanged and its golden did not move.

**New limit, by tier count, at live density only.** The taller header leaves less room for features. The schema now rejects, in a deck with `density: live`, more features per tier than this table holds. Measured with the example slide's text at both densities, then checked by the random search.

| Tiers | Features per tier, live | Pre-read |
| --- | --- | --- |
| 2 | up to 7 | up to 7 |
| 3 | up to 6 | up to 7 |
| 4 | up to 5 | up to 7 |
| 5 | up to 1 | up to 7 |

Five tiers at live density hold one feature each. That is a real loss: the owner may prefer a lower tier limit at live density instead. The limit lives in `PRICING_LIVE_FEATURES` in `schema/deck.py`. The exported JSON Schema is unchanged, because it cannot express a limit that depends on another field; the error message names the limit.

**Hairlines.** Four call sites drew 0.5 pt lines in both densities (`width=0.5`). They now use the deck hairline (0.5 pt pre-read, 0.75 pt live). `test_hairline_weight_live` is no longer `xfail`. No golden changed, because the goldens are pre-read.

**Spec wording moved to the code** for REQ-020, 025, 031, 034, 041, 045, 050, 054 and 108, and the type table of section 6.2 (the title slide, divider and quote rows). The tests did not change.

**Still pinned.** `custom` (G5, the author sizes the boxes) and `roadmap` (G5, a short bar with a long label), both unchanged and both accepted in GATE 2.5b-C.

### DEV-016 detail

1. **REQ-097 masks the chart frame, not the plot area.** The plot area is not recorded in the file when the layout is automatic. The frame is wider, so more of the slide is unchecked than the spec says. Charts are compared by structure (REQ-091).
2. **REQ-090 masks overlapping components and copies the slide background.** A full-slide background rectangle is a component, and in the source the text lies on it. Its region would differ by the text. Other components' boxes are masked in both pictures. A slide's background fill is copied with each component, because a transparent text box on a dark slide cannot look the same on a white one. This weakens the claim for components that are transparent: they are shown to survive a copy onto the same background, not onto any background.
3. **A slide-number field is frozen to its source text** in the copy, so that slide 3 of the target file does not show a 3 where the source shows a 1. The field itself is not tested for transfer.
4. **The committed pictures are first renders.** They were produced by the render job of this session's pull request and checked by eye for six slides, not against an independent reference. They detect change, not error. REQ-097 as written cannot do more.
5. **Where the digest comes from.** The image is `ubuntu` at the digest of the 24.04 index read from the registry on 2026-12-17, with LibreOffice and poppler pinned by apt version. The apt versions disappear from the archive when Ubuntu supersedes them, and the job then fails at install. That is a loud failure, not a silent one. Gelasio is downloaded from a fixed commit of the `google/fonts` repository and checked against a sha256. No font file is in this repository.
