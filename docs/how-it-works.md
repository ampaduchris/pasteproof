# How pasteproof works

## The problem

A slide copied from one deck into another often changes. Colours follow the theme of the new file. Fonts fall back. Text boxes pick up the master's spacing. Charts lose their workbook. Consulting teams copy slides all day, so the change costs hours.

## The idea

Build every shape so that it needs nothing from the file around it.

- Colours are fixed values, not theme slots.
- Fonts are named on every run of text (Georgia for headings, Arial for body). The files are never bundled.
- Every shape has a position and size of its own. Nothing sits in a placeholder.
- Charts carry their own workbook, written by the tool.
- Icons are native shapes, so no picture is needed. The only picture in a deck is the screenshot of a `product_frame` slide.

## From description to deck

1. **Describe.** A YAML or JSON file lists slides. Each slide names an archetype and its content. The schema is defined once, as typed models, and exported as `deck.schema.json`.
2. **Validate.** The whole description is checked before anything is built. Every problem is reported with its path (`slides[3].content.steps[2].value`). Unknown keys are rejected.
3. **Ghost.** `pasteproof ghost` prints one row per slide: action title, archetype, key evidence, source. Read the argument before any slide exists.
4. **Build.** Each archetype lays out its content inside fixed limits. Content beyond a limit is rejected, not shrunk until it fits.
5. **Check.** Gates 1 and 3 run on the result. An evidence log is written beside the deck.

## The three gates

**Gate 1, transfer.** Reads the file. It flags theme colours, theme fonts, placeholders, shapes off the slide, overlaps, embedded workbooks from an unexpected author and other things that depend on surroundings. It never changes the file.

**Gate 2, theme swap.** Replaces the file's theme with a hostile one: saturated primaries, Courier New, 40-point default text. It renders both files and compares each slide. A slide that changes depended on its theme. This needs LibreOffice.

**Gate 3, quality.** Contrast against the WCAG AA threshold, a colour-blind simulation, the wording lint, alignment near-misses and how much of the slide is covered.

## What the tests prove, and what they do not

Every requirement in [spec.md](spec.md) has an identifier, and every test names the requirement it proves. `scripts/trace.py` prints the matrix and fails continuous integration on a requirement without a test.

Three proxies stand in for a paste into PowerPoint: Gate 1, Gate 2 and a transfer test that copies each component of each archetype into a blank file and compares the rendered region. None of them uses the PowerPoint clipboard. The README says so, and the spec's evidence section lists what each run did not check.
