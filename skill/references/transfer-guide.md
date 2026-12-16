# Moving elements into a blank PowerPoint file

The generated deck is a parts kit. Everything on it carries its own formatting, so it looks the same in any file. This guide covers the mechanics and the edge cases.

## Before you start

- A blank PowerPoint file opens at Widescreen, 13.333 x 7.5 in, the same canvas as the kit. If yours opens at another size (old default template, 4:3), set Design > Slide Size > Widescreen first, or pasted elements will sit in the wrong place.
- Optional, 10 seconds: Design > Variants > Fonts > Customize Fonts, heading Georgia and body Arial, so text you type yourself matches pasted text (the blank default is Aptos).

## Three ways to move content

| Goal | How | Notes |
|---|---|---|
| Whole slide | Copy the thumbnail in the slide panel, paste into the blank file's slide panel | Default paste ("Use Destination Theme") is safe because nothing references the theme. Speaker notes come with the slide. |
| One component | Click the component once (selects its group), copy, paste on a blank slide | Lands at the same position. The Selection Pane lists every component by name: Home > Arrange > Selection Pane. |
| One shape inside a component | Ungroup first, or click twice to select inside the group | Ungroup: Ctrl+Shift+G (Windows), Cmd+Option+Shift+G (Mac). |

## Component pairs that travel together

| Pair | Why |
|---|---|
| `HarveyTracker` + `HarveyTracker_HarveyBalls`, `Options` + `Options_HarveyBalls` | PowerPoint cannot group a table, so the balls are an overlay aligned to the cells. Select both in the Selection Pane (Ctrl/Cmd+click) and copy once. |
| A table + its `_Legend` group | Same reason. |
| `Comparison` + `Comparison_Marks` | Check, cross and partial icons are an overlay on the table. |
| Issue-tree boxes + their connectors | Connectors stay glued only to boxes copied with them. Copy the whole `IssueTree` group. |

## Dark slides, icons and Morph

- Dark slides carry a full-size shape named `Background`. Copy it with the components (or copy the whole slide) when you paste onto a white slide, or the white text disappears.
- Icons are native freeform shapes: recolour with Shape Outline, resize freely. Line thickness does not scale with size; adjust Shape Outline > Weight after big resizes.
- Morph: slides marked `transition: morph` carry the Morph transition (PowerPoint 2019 or Microsoft 365). It travels with whole-slide copies. Morph matches shapes by name across consecutive slides, so keep names when you edit.

## Annotations

CAGR arrows, difference arrows, bands, reference lines and callouts are shapes positioned from the data when the deck was built. They sit in the chart's group, so they move and scale with it. If you change the chart data, adjust or delete the annotation group.

## Charts

- Charts are native. Paste keeps the embedded workbook, so right-click > Edit Data works in the new file.
- Colours and fonts are set on every chart element, so the destination's chart style does not re-colour them.
- The embedded workbook's author is the deck author, not a tool name.

## Things that do not travel

- Speaker notes, when you copy components rather than whole slides. The evidence log (`*-evidence.md`) holds every slide's notes as a backup.
- The kit file's own properties (title, author). Your blank file has its own.

## Page numbers and frame elements

`PageNo` is a live slide-number field and renumbers itself in the new file. If your blank file uses its own slide numbers (Insert > Slide Number), delete `PageNo`. `Tracker`, `Title`, `Sticker` and `Source` are plain text boxes; copy or retype as you prefer.

## Check before you submit

- File > Info > Check for Issues > Inspect Document lists hidden properties, comments and notes in the final file.
- Click a pasted chart > Edit Data > the workbook's File > Info shows its author.
- `python3 SKILL_DIR/scripts/transfer_check.py final.pptx` runs the same validator on your final file (expect `PH` errors only if you used the blank file's own title placeholders, which is fine there).
