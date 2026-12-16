# House style (v2: MBB base, editorial charts, tech-keynote live mode)

Calibrated from published conventions of McKinsey and Bain exhibits, Benedict Evans' annual presentation, BOND's *Trends: Artificial Intelligence* and Apple keynotes. These are conventions, not measurements: confidence in exact numbers is medium.

## Grid (inches, 13.333 x 7.5 canvas)

| Zone | Position |
|---|---|
| Side margins | 0.55 left and right; content width 12.233 |
| Tracker (section label) | y 0.32, 10pt bold grey, top left |
| Sticker | top right, outlined (Draft, Preliminary, Illustrative) |
| Action title | y 0.58, height 0.92, two lines maximum, leading 0.9 |
| Content area | y 1.68 to 6.62 (4.94 high); content always starts here |
| Source and note | y 6.74, 8pt grey |
| Page number | bottom right, live slide-number field |

## Type

| Element | Font | pre-read | live |
|---|---|---|---|
| Action title, divider, title slide, quote | Georgia regular | 22pt | 24pt |
| Panel and column headers | Arial bold | 13pt | 17pt |
| Body | Arial | 12pt | 16pt |
| Tables | Arial | 10.5pt | 13pt |
| Chart and annotation labels | Arial | 10pt | 12pt |
| KPI values | Arial bold | 36pt | 44pt |
| Hero number (`big_number`) | Arial bold | 96pt | 120pt |
| Source | Arial | 8pt | 9pt |
| Body word cap per slide, title excluded (lint) | | 170 | 60 |

Georgia ships with Office on Windows and Mac. It draws old-style numerals (some digits drop below the line), which suit titles but look uneven in large figures, so every big number is Arial. QA renders Georgia with Gelasio, which has the same character widths.

## Palette

| Key | Hex | Use |
|---|---|---|
| navy | 0B1F3A | deep base: titles, primary series, dark slides |
| accent | 0B5BD3 | electric accent: the one message per slide (focus bar, recommended option, highlighted node); white text on it passes 4.5:1 |
| blue / sky | 5B7290 / B4C3D6 | second and third series |
| data_grey | BCC3CC | strategic grey: data that is context |
| ink | 1A1A1A | body text |
| grey ramp | 333333, 595959, 737373, A6A6A6, D6D9DE, F3F4F6 | grey_900, grey_dark, grey_mid (lightest grey allowed for text), grey_soft, grey_light, grey_bg |
| accent_tint / navy_tint | E7F0FD / E9EDF3 | highlighted columns, bands, layers |
| green / amber / red | 17663F / F0A202 / C8373B | status only; luminance-separated for red-green colour blindness; amber cells take dark text; amber as text uses amber_text 8A5A00 |

Override any key per deck with `deck.palette` (client brand). The quality check re-tests contrast after any override.

## Shape language

`deck.shapes`: `square` (default, MBB) or `rounded` (tech: 4pt radius on cards, tiles, panels and bands). Pills (annotation labels, market-map players) are always fully rounded; charts, tables and frames never are. Hairlines are 0.5pt in pre-read and 0.75pt in live mode, because thinner lines vanish on projectors and in video-call compression.

## Writing rules

- **Action titles:** a full sentence stating the so-what, two lines maximum, no full stop. The titles alone, in sequence, tell the story.
- One message per slide; numbers carry units and periods in the chart header.
- Every data slide has a source line; estimates say so in a `note`.
- Takeaways interpret, never restate. Default style is editorial: a hairline rule and text, no grey box, no "Key takeaways" heading.
- Bold for one thing per paragraph at most; `{{accent}}` once per slide.
- Write acronyms out once per deck unless listed in `known_acronyms`.
- British spelling by default.

## Chart rules

- Native charts; value axis hidden unless a scatter or S-curve needs it; data labels on; no gridlines; no borders.
- **Strategic grey:** `focus` turns everything else `data_grey` and the focus category or series accent. One focus per chart.
- **Annotate, don't legend:** `end_labels` on line charts replaces the legend; `annotations` add CAGR (compound annual growth rate) arrows, difference arrows, bands, reference lines and callouts as native shapes in the chart's group.
- Bar charts list the first category at the top; benchmarks sort descending.
- Waterfalls: totals navy, increases slate, decreases red; disclose a truncated axis in the unit.
- Pie and doughnut only for 2 to 5 parts of one whole.

## Live mode

`density: live` plus hero slides: `big_number` for the one figure, `quote` for voice-of-customer, `opener` for sections. `dark: true` for openers, hero numbers and the title slide only; never for content with charts. `transition: morph` on a slide animates shapes that share names with the previous slide.

## AI-deck tells the skill avoids (and the lint flags)

| Tell | Rule here |
|---|---|
| Icons in coloured circles on every row | Icons sit on square tiles or stand alone, only where they identify something |
| Accent bar under titles, edge stripes on cards | None anywhere |
| Takeaway box beside every chart | At most about half of chart slides; annotations instead |
| Three identical cards per slide, slide after slide | Lint flags three equal archetypes in a row |
| Bold lead-in on every bullet | Lint flags it |
| "Leverage", "unlock", "seamless", "robust", "transformative" | Quality check flags them |
| Generator names in file or chart workbook properties | Author stamped everywhere |
