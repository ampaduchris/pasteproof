---
name: pasteproof
description: Builds consulting-grade PowerPoint (.pptx) decks in which every element is self-contained, so any slide, group or shape can be copied into a blank PowerPoint file and look identical. Use whenever the user asks for a deck, slides, a presentation or a PowerPoint, or hands over a handover .md for one. Covers storyline (ghost deck gate), 44 archetypes (consulting charts with annotations, tech diagrams, live-mode hero slides), native icons, evidence log, transfer-safety and visual-quality checks.
---

# pasteproof: transfer-ready PowerPoint decks

The generated .pptx is a parts kit, not the final file. The user copies slides, groups or single shapes into a blank PowerPoint file and submits that. Two tests govern every choice:

1. **Transfer:** an element looks and behaves the same after it is pasted into a blank 13.333 x 7.5 in PowerPoint file.
2. **Register:** the slide could sit in a consulting deck or a product keynote without looking AI-made: one message per slide, one focal point, restraint over decoration.

## The transfer contract (enforced by Gate 1, `check transfer`)

1. Canvas 13.333 x 7.5 in, the blank-file size, so pasted elements land in the same place.
2. No placeholders; titles and body text are ordinary text boxes.
3. No theme references on slides or in charts: hex colours, named fonts (Georgia titles, Arial everything else), no `<p:style>` blocks.
4. Every run carries font, size, colour, bold, italic and language; every paragraph carries alignment, spacing and bullet state; every text body carries insets, wrap, anchor and autofit off.
5. Tables carry per-cell fills, four borders and margins; no table style.
6. Charts are native and fully formatted; the embedded workbook carries the deck author.
7. Every shape has a meaningful unique name; each logical component is one named group. Tables cannot be grouped, so their overlays are a separate group `<Table>_<Overlay>`.
8. No raster icons: icons are native freeform shapes (Lucide set), recolourable and editable.
9. Explicit slide background; dark slides also carry a `Background` shape so copied components stay legible.

Never write slide content with python-pptx calls directly. Always go through the `build` command: it is what guarantees the contract.

## Setup (once per environment)

```bash
python3 -c "import pptx, pydantic, typer, yaml" || python3 -m pip install python-pptx pydantic typer pyyaml
which soffice pdftoppm   # visual QA only; macOS: brew install --cask libreoffice && brew install poppler
```

`SKILL_DIR` means the folder containing this SKILL.md. Every command below is `python3 SKILL_DIR/scripts/run.py <command>`. It needs no network and installs nothing. Georgia and Arial are referenced by name and never bundled; for render checks on a machine without them, install Gelasio and Liberation Sans (both SIL Open Font Licence) under those family aliases.

## Workflow

### 1. Intake and gap check

Input is a handover .md or, when the user says so, the chat context. Map it onto `references/handover-template.md`. Ask only for missing required fields, **one question at a time, multiple choice with a type-in option and a marked recommended option**. Ask for source material (data, brand hex codes, screenshots) rather than inventing it; illustrative numbers only with permission, and those slides get `"sticker": "Illustrative"`.

### 2. Storyline and ghost deck (approval gate)

Write the spec skeleton (`deck` block plus per slide `tracker`, `title`, `archetype`, `source`, `evidence`). Pyramid: answer first, one message per slide, titles alone tell the story. Then:

```bash
python3 SKILL_DIR/scripts/run.py ghost spec.json
```

Show the ghost table and **stop until the user approves or edits it**.

### 3. Content and visual choices

Fill `content` per `references/archetypes.md`. Visual rules that matter most (full list in `references/house-style.md`):

- **Strategic grey:** set `focus` on charts so context is grey and only the message carries colour. One accent per slide.
- **Annotate the chart** (CAGR arrow, difference arrow, band, reference line, callout, end labels) instead of adding a side panel. At most about half of chart slides should carry a takeaway panel; the lint flags more.
- Pick the chart for the comparison: change over two points = `slope`; before/after per item = `dot_plot`; size and mix = `marimekko`; two metrics plus size = `bubble`; same metric across many units = `small_multiples`.
- Tech diagrams (`flywheel`, `stack`, `market_map`, `funnel`, `eras`, `comparison`, `product_frame`) for systems and positioning; never logos of real companies, use names as text.
- Live decks (`density: live`) use hero slides (`big_number`, `quote`, `opener`), `dark: true` dividers and `transition: morph` between consecutive slides that share components.
- Vary layouts; never three of the same archetype in a row.

`evidence` (claim, source, counter, confidence) goes to the evidence log, never onto slides. `notes` become speaker notes.

### 4. Build

```bash
python3 SKILL_DIR/scripts/run.py build spec.json -o deck.pptx
```

Builds, writes `deck-evidence.md`, prints `LINT` (titles, sources, word caps, acronyms, layout tells), then Gate 1 (transfer) and Gate 3 (quality). Fix every `ERROR` and every quality `WARN` unless there is a stated reason.

### 5. QA (required)

```bash
python3 SKILL_DIR/scripts/run.py render deck.pptx --out render
python3 SKILL_DIR/scripts/run.py check quality deck.pptx --render
python3 SKILL_DIR/scripts/run.py check theme-swap deck.pptx --out swap
```

- Open every slide image and check overflow, overlaps, labels colliding with marks, uneven spacing, annotation arrows pointing at the right bars, titles beyond two lines. Look as a reviewer; a fresh subagent works well when available.
- Quality check: contrast, colour-blind separation, alignment near misses, whitespace above 65%, AI-sounding wording.
- Theme swap must report every slide unaffected.
- LibreOffice approximates PowerPoint: reliable for overflow and alignment, approximate for native chart label placement.

### 6. Deliver

Send `deck.pptx` and `deck-evidence.md`. One line on what the deck argues, ghost-to-final changes, Illustrative slides. Point to `references/transfer-guide.md` on first delivery.

## Spec format (minimal)

```json
{
  "deck": {"title": "...", "author": "Chris Ampadu", "density": "pre-read | live", "shapes": "square | rounded",
           "lang": "en-GB", "palette": {"accent": "0B5BD3"}, "known_acronyms": ["AI"]},
  "slides": [
    {"archetype": "chart_takeaway", "tracker": "Market", "sticker": "Illustrative",
     "title": "Spend grows 45% a year, and enterprise contracts take most of the 2026 step-up",
     "source": "...", "note": "...", "notes": "speaker notes", "transition": "morph", "dark": false,
     "evidence": [{"claim": "...", "source": "...", "counter": "...", "confidence": "High"}],
     "content": {"chart_title": "...", "unit": "USD bn",
                 "chart": {"kind": "column", "categories": [], "series": [], "focus": ["2026E"],
                           "annotations": [{"type": "cagr", "from": "2022", "to": "2026E"}]}}}
  ]
}
```

Inline markup: `**bold**`, `{{accent bold}}`, `\n` for a new paragraph.

## Files

| Path | Purpose |
|---|---|
| `scripts/run.py` | the command line: `build`, `ghost`, `schema`, `check transfer`, `check quality`, `check theme-swap`, `render` |
| `scripts/lib/pasteproof/` | the package (in the zip; a checkout or plugin uses the repository's `src/`) |
| `references/` | handover template, house style, archetype schemas, transfer guide |
| `examples/` | `sample-deck.json` (the sample deck), `showcase-v2.json` (new archetypes), `gallery.json` (core set), `test-spec.json` |

## Known limits

- Annotations are computed from the data at build time; if someone edits chart data later, move or delete the annotation group.
- Combo charts (bars plus a line on a secondary axis) are not built yet.
- Waterfalls need the running total to stay at or above zero (or `axis_min`, disclosed in the unit).
- Harvey balls and comparison marks are overlay groups: copy them together with their table.
- Morph needs PowerPoint 2019 or Microsoft 365; older versions show a fade.
- Georgia draws old-style numerals; large numbers therefore use Arial by design.
