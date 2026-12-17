# Archetype catalogue

Every slide entry: `archetype`, `tracker`, `title`, optional `sticker`, `source`, `note`, `notes`, `evidence`, and `content` (schema below). `examples/gallery.json` has a working example of every archetype; copy from it.

Colours anywhere accept a palette key (`navy`, `accent`, `sky`...) or 6-digit hex. Levels for Harvey balls are 0 to 4 (quarters).

## Core consulting

| Archetype | Use when | Content keys | Practical limits |
|---|---|---|---|
| `exec_summary` | The deck's answer up front | `items: [{headline, text \| points[]}]` or `scr: {situation, complication, resolution}` | 3 to 5 items |
| `chart_takeaway` | One chart plus its interpretation | `chart_title`, `unit`, `chart` (see Chart spec), `takeaways[]`, `takeaway_title`, `panel_width` (default 3.9) | 2 to 4 takeaways; omit `takeaways` for a full-width chart |
| `waterfall` | Bridge from one total to another | `chart_title`, `unit`, `steps: [{label, value, total?, color?}]`, `axis_min`, `label_format` ("{:,.1f}"), `takeaways[]` | 4 to 10 steps |
| `two_by_two` | Prioritisation on two dimensions | `x_axis`/`y_axis: {label, low, high}`, `quadrants` (4, order TL TR BL BR: `{title, text, highlight}`), `items: [{label, x, y, highlight}]` (x, y from 0 to 1), `takeaways[]` | up to 10 items |
| `issue_tree` | Structuring a question | `root`, `children: [{text, children: [str]}]` | 2 to 4 branches, up to 9 leaves |
| `roadmap` | Gantt / implementation plan | `periods[]`, `rows: [{workstream, color, bars: [{start, end, label, color}], milestones: [{at, label}]}]`, `today`, `label_width` | positions are period indexes (0 = start of first period, decimals allowed); up to 4 rows |
| `tracker` | Harvey-ball assessment | `columns[]`, `rows: [{label, scores[], comment}]`, `comment_header`, `legend`, `legend_labels[5]` | up to 7 criteria, 8 rows |
| `process` | Sequential steps | `steps: [{title, points[], highlight}]`, `numbered`, `color` | 3 to 6 steps, up to 6 points each |
| `options` | Evaluating alternatives | `criteria[]`, `options: [{name, scores[], recommended, verdict}]`, `verdict` (bool), `verdict_label` | scores all numbers (Harvey balls) or all text; phrase criteria so a full ball is always good ("Low cost", not "Cost"); 2 to 5 options |
| `before_after` | Today vs target state | `before: {title, points[]}`, `after: {title, points[]}` | up to 6 points each |
| `kpi_tiles` | Headline metrics | `tiles: [{label, value, delta, delta_dir: up\|down, good: true\|false\|null, note}]`, `commentary[]`, `commentary_title` | 2 to 3 tiles, up to 5 commentary lines; `good` sets green/red independent of direction |
| `org_chart` | Reporting lines | `root: {name, role, children: [{name, role, children: [{name, role}]}]}` | up to 5 units, 4 sub-units each |
| `columns` | Pillars, principles, workstreams | `columns: [{header, points[], highlight}]` | 2 to 4 columns, up to 6 points each |

## Consulting chart grammar (v2)

All accept `chart_title`, `unit`, `takeaways[]`, `takeaway_title`, `panel_width` (default 3.6). Omit `takeaways` for a full-width exhibit.

| Archetype | Use when | Content keys | Practical limits |
|---|---|---|---|
| `slope` | Change between two points in time per item | `left_label`, `right_label`, `items: [{label, start, end, focus}]`, `number_format` | 3 to 8 items; labels de-overlap automatically |
| `dot_plot` | Before/after or gap per item (dumbbell) | `items: [{label, start, end, focus}]`, `start_label`, `end_label`, `sort: desc\|none`, `x_min`, `x_max` | up to 8 rows |
| `marimekko` | Market size and mix at once | `columns: [{label, size, segments: [{label, value}]}]`, `focus` (segment label), `size_format`, `colors[]` | 2 to 3 columns, up to 6 segments |
| `bubble` | Two metrics plus size (portfolio, prioritisation) | `points: [{label, x, y, size, focus}]`, `x_title`, `y_title`, `x_min/x_max/y_min/y_max`, `x_format`, `y_format`, `quadrants: {x, y, labels[TL, TR, BL, BR] (text or {text, highlight})}`, `chart: {kind: bubble\|scatter, bubble_scale}` | up to 15 points; keep labels short |
| `small_multiples` | Same metric across many units, shared scale | `kind: column\|line`, `categories[]`, `panels: [{title, values[], focus}]`, `columns` (grid width), `number_format`, `labels` | 4 to 12 panels |
| `s_curve` | Adoption or diffusion with phases | `categories[]`, `values[]`, `phases: [{label, from, to, current}]`, `annotations[]` | phases must not overlap |

## Tech diagrams (v2)

| Archetype | Use when | Content keys | Practical limits |
|---|---|---|---|
| `flywheel` | Self-reinforcing loop | `center`, `nodes: [{title, text, icon, highlight}]`, `takeaways[]` | 3 to 6 nodes |
| `stack` | Layered architecture or value chain | `layers: [{name, text, icon, items[], highlight}]` (top to bottom), `label_width` | 2 to 5 layers, up to 6 items each |
| `market_map` | Landscape of players by category | `categories: [{name, players[], highlight[]}]`, `columns` | up to 12 categories; names only, no third-party logos |
| `funnel` | Conversion stages | `stages: [{label, value, note, highlight}]`, `number_format`, `takeaways[]` | 3 to 7 stages; widths use a square-root scale |
| `eras` | Phases of history or a roadmap with dates | `start`, `end`, `ticks[]`, `eras: [{label, start, end, text (str or list), highlight}]`, `milestones: [{at, date, label}]` | up to 6 eras (text up to 9 lines), 6 milestones |
| `comparison` | Feature comparison, "us vs alternatives" | `options[]`, `highlight` (option), `features: [{name, values[yes\|no\|partial\|text]}]`, `label_width`, `legend` | up to 5 options, 8 features |
| `product_frame` | Screenshot in a browser or phone frame | `frame: browser\|phone`, `image` (path, relative to the spec), `url`, `callouts: [{title, text}]` or `takeaways[]` | screenshot cropped to fill, up to 6 callouts |

## Live-mode hero slides (v2, no frame; set `dark: true` and `transition: morph` as wanted)

| Archetype | Content keys |
|---|---|
| `big_number` | `kicker`, `value`, `label`, `context`, `color`, `size`; slide-level `source` allowed |
| `quote` | `text`, `who`, `role` |
| `opener` | `number`, `title`, `subtitle` |

## Icons

Any Lucide icon name (lucide.dev, 1,539 icons), e.g. `users`, `database`, `brain-circuit`, `workflow`, `server`, `shield-check`, `trending-up`. Used by `flywheel`, `stack`, and in `custom` via `prims.icon`. Unknown names fail with the closest matches.

## PE operations pack

| Archetype | Use when | Content keys | Practical limits |
|---|---|---|---|
| `value_bridge` | EBITDA (earnings before interest, taxes, depreciation and amortisation) or value creation bridge | `chart_title`, `unit`, `start: {label, value}`, `levers: [{label, value, color}]`, `end: {label, value?, color}`, `axis_min`, `takeaways[]` | end value computed if omitted |
| `hundred_day_plan` | First 100 days by workstream | `phases[]` (default Days 1-30 / 31-60 / 61-100), `workstreams: [{name, cells: [[bullets] per phase]}]` | up to 6 workstreams, up to 6 lines per cell |
| `tsa_map` | Carve-out TSA (transitional service agreement) exit plan | `rows: [{function, services, provider, duration, exit_plan, status: R\|A\|G, status_label}]` | up to 8 rows |
| `pricing_ladder` | Good-better-best tiers | `tiers: [{name, price, unit, features[], highlight, tag}]` | 2 to 5 tiers, up to 7 features each |
| `segmentation` | Segment profile with heat shading | `attributes[]`, `segments: [{name, values[], heat[1-5 or null], priority}]`, `priority_header`, `heat_labels[5]` | up to 8 segments; priority starting with "H" is highlighted |

## Advisory and consulting pack

| Archetype | Use when | Content keys | Practical limits |
|---|---|---|---|
| `market_sizing` | TAM / SAM / SOM (total, serviceable addressable, serviceable obtainable market) | `levels: [{name, long_name, value, description}]` | exactly 3 levels |
| `benchmark` | Peer comparison | `chart_title`, `unit`, `items: [{label, value}]`, `highlight` (label or list), `sort: desc\|asc\|none`, `number_format`, `takeaways[]` | up to 12 items |
| `maturity_heatmap` | Capability maturity by unit | `dimensions[]`, `capabilities: [{name, scores[1-5]}]`, `scale[5]`, `show_numbers` | up to 8 capabilities, 6 dimensions |
| `raci` | Decision rights | `roles[]`, `activities: [{name, assignments[R\|A\|C\|I\|""]}]` | up to 10 activities, one A per activity |
| `risk_register` | Risks with mitigation | `rows: [{risk, impact: H\|M\|L, likelihood, mitigation, owner, status, status_label}]` | up to 7 rows |
| `interview_synthesis` | Qualitative themes with quotes | `themes: [{title, share, quotes: [{text, who}], implication}]`; a share written "14 of 18" also draws a share bar | 2 to 6 themes, 1 to 3 quotes each |
| `status_report` | Steering committee status | `rows: [{workstream, status, status_label, progress, next_steps, decisions}]` (text or lists) | up to 6 workstreams, up to 6 lines in each text |

## Utility

| Archetype | Content keys |
|---|---|
| `title` | `title`, `subtitle`, `author`, `date` (no frame) |
| `divider` | `number`, `title` (no frame) |
| `custom` | `components: [{type, name, ...}]`; types `text` (x, y, w, h, paras or text, size, color, bold, align, anchor, bullet, fill, line), `box` (x, y, w, h, shape, fill, line, paras), `line` (x1, y1, x2, y2, color, width, dash, head, tail), `chart` (x, y, w, h, chart), `table` (x, y, col_widths, rows), `harvey` (cx, cy, d, level), `group` (children). Positions in inches. |

## Chart spec (inside `chart_takeaway.chart` or `custom`)

```json
{"kind": "column | bar | stacked_column | stacked_bar | stacked100_column | stacked100_bar | line | pie | doughnut | waterfall",
 "categories": ["FY23", "FY24"],
 "series": [{"name": "Revenue", "values": [120, 131], "color": "navy",
             "labels": true, "label_pos": "above | below", "label_bold": false, "dash": false}],
 "number_format": "#,##0 | 0.0 | 0% | 0.0%",
 "labels": true, "legend": "auto | top | bottom | right | none",
 "highlight": {"FY24": "accent"}, "value_axis": false, "gap_width": 60,
 "y_min": null, "y_max": null,
 "focus": ["FY24"],
 "end_labels": false, "smooth": false,
 "annotations": [
   {"type": "cagr", "from": "FY21", "to": "FY24", "periods": 3, "decimals": 1, "label": null},
   {"type": "delta", "from": "Today", "to": "Target", "format": "pct | abs", "label": null},
   {"type": "band", "from": "FY25", "to": "FY26", "label": "Forecast"},
   {"type": "ref_line", "value": 39.4, "label": "Median 39.4"},
   {"type": "callout", "category": "FY23", "text": "Price increase", "width": 2.0}]}
```

`focus`: categories (one series) or series names (several series); everything else turns strategic grey. `end_labels` (line charts): series names and last values at the line ends, no legend. Annotations work on column and line charts; `ref_line` and `band` also on bar charts. `cagr`, `delta` and `callout` compute their label from the data unless `label` is given.

Series options: `labels: false` hides that series' labels (e.g. a target line); `label_pos` and `dash` apply to line charts.

Pie and doughnut: one series; `colors[]`, `show_percent` (default true), `hole` (doughnut, default 60).

## Table cells (any table-based archetype, and `custom` tables)

A cell is a string or `{text | paras, fill, color, bold, align: l|c|r, anchor: t|ctr|b, size, bullet}`. Markup `**bold**` works inside cells.
