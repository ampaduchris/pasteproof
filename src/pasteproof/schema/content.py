"""Content models of the 44 archetypes (spec sections 5 and 12).

One class per archetype. Count limits are `min_length` and `max_length`, so they
appear in the exported JSON Schema (REQ-014). Rules that need two fields at once
are `model_validator`s. Where the limit is not enforced by the imported code, the
rule is listed in docs/DEVIATIONS.md (DEV-011).
"""
from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Optional, Union

from pydantic import Discriminator, Field, StrictInt, Tag, ValidationInfo, field_validator, model_validator
from pydantic_core import PydanticCustomError

from ..deckkit.style import SLIDE_H, SLIDE_W
from .base import (Annotation, Bool, BubbleOptions, ChartSpec, Cell, Colour, Icon, Model, Num, NumberOrText, Para,
                   TextOrList, TextOrNumber, Align, Anchor, Takeaways, inside_canvas, one_of, Unit, NonNegative)


def fail(code: str, message: str, **ctx) -> PydanticCustomError:
    return PydanticCustomError(code, message, ctx)


# ---- frames shared by the chart archetypes -----------------------------------------------------------------

class TakeawayPanel(Model):
    takeaways: Takeaways | None = None
    takeaway_title: str | None = None
    panel_width: Num | None = None


class ChartFrame(TakeawayPanel):
    chart_title: str
    unit: str | None = None


class OptionalChartFrame(TakeawayPanel):
    chart_title: str | None = None
    unit: str | None = None


# ---- core ---------------------------------------------------------------------------------------------------

class ExecItem(Model):
    headline: str
    text: str | None = None
    points: list[str] | None = None

    @model_validator(mode="after")
    def _one_body(self):
        if (self.text is None) == (self.points is None):
            raise fail("exec_body", "an item takes `text` or `points`, exactly one")
        return self


class Scr(Model):
    situation: str
    complication: str
    resolution: str


class ExecSummary(Model):
    items: list[ExecItem] | None = Field(default=None, min_length=3, max_length=5)
    scr: Scr | None = None

    @model_validator(mode="after")
    def _one_form(self):
        if (self.items is None) == (self.scr is None):
            raise fail("exec_form", "give `items` or `scr`, exactly one")
        return self


class ChartTakeaway(ChartFrame):
    chart: ChartSpec
    takeaways: Optional[list[str]] = Field(default=None, min_length=2, max_length=4)
    takeaway_style: str | None = None


class WaterfallStep(Model):
    label: str
    value: Num
    total: Bool | None = None
    color: Colour | None = None


def running_totals(steps: list, start: float = 0.0) -> list[float]:
    """The running total after each step. A total resets it to its own value."""
    out, run = [], start
    for st in steps:
        run = float(st.value) if st.total else run + float(st.value)
        out.append(run)
    return out


class Waterfall(ChartFrame):
    steps: list[WaterfallStep] = Field(min_length=4, max_length=10)
    axis_min: Num | None = None
    label_format: str | None = None

    @model_validator(mode="after")
    def _running_total(self):
        floor = self.axis_min or 0.0
        for i, run in enumerate(running_totals(self.steps), 1):
            if run < floor:
                raise fail("waterfall_floor", "running total {run} after step {i} is below the axis minimum {floor}",
                           run=run, i=i, floor=floor)
        return self


class Axis(Model):
    label: str
    low: str
    high: str


class Quadrant(Model):
    title: str
    text: str | None = None
    highlight: Bool | None = None


class Dot(Model):
    label: str
    x: Unit
    y: Unit
    highlight: Bool | None = None


class TwoByTwo(TakeawayPanel):
    x_axis: Axis
    y_axis: Axis
    quadrants: list[Quadrant] = Field(min_length=4, max_length=4)
    items: list[Dot] | None = Field(default=None, max_length=10)


class Branch(Model):
    text: str
    children: list[str] = Field(default_factory=list)


class IssueTree(Model):
    root: str
    children: list[Branch] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def _leaves(self):
        n = sum(len(b.children) for b in self.children)
        if n > 9:
            raise fail("issue_tree_leaves", "{n} leaves; at most 9", n=n)
        return self


class Bar(Model):
    start: Num
    end: Num
    label: str | None = None
    color: Colour | None = None


class Milestone(Model):
    at: Num
    label: str


class RoadmapRow(Model):
    workstream: str
    color: Colour | None = None
    bars: list[Bar] = Field(default_factory=list)
    milestones: list[Milestone] = Field(default_factory=list)


class Roadmap(Model):
    periods: list[str] = Field(min_length=1)
    rows: list[RoadmapRow] = Field(min_length=1, max_length=4)
    today: Num | None = None
    label_width: Num | None = None

    @model_validator(mode="after")
    def _scale(self):
        n = len(self.periods)
        for r, row in enumerate(self.rows):
            for b, bar in enumerate(row.bars):
                if not bar.start < bar.end:
                    raise fail("roadmap_bar", "rows[{r}].bars[{b}]: start {s} is not below end {e}", r=r, b=b,
                               s=bar.start, e=bar.end)
                if bar.start < 0 or bar.end > n:
                    raise fail("roadmap_bar", "rows[{r}].bars[{b}] runs from {s} to {e}, outside 0 to {n}", r=r, b=b,
                               s=bar.start, e=bar.end, n=n)
            for m, ms in enumerate(row.milestones):
                if not 0 <= ms.at <= n:
                    raise fail("roadmap_milestone", "rows[{r}].milestones[{m}] at {a} is outside 0 to {n}", r=r, m=m,
                               a=ms.at, n=n)
        if self.today is not None and not 0 <= self.today <= n:
            raise fail("roadmap_today", "today {t} is outside 0 to {n}", t=self.today, n=n)
        return self


class TrackerRow(Model):
    label: str
    scores: list[StrictInt] = Field(max_length=7)
    comment: str | None = None

    @field_validator("scores")
    @classmethod
    def _levels(cls, v):
        for s in v:
            if not 0 <= s <= 4:
                raise fail("harvey_level", "score {s} is outside 0 to 4", s=s)
        return v


class Tracker(Model):
    columns: list[str] = Field(min_length=1, max_length=7)
    rows: list[TrackerRow] = Field(min_length=1, max_length=8)
    comment_header: str | None = None
    legend: Bool | None = None
    legend_labels: list[str] | None = Field(default=None, min_length=5, max_length=5)
    label_width: Num | None = None
    criteria_width: Num | None = None
    row_height: Num | None = None

    @model_validator(mode="after")
    def _widths(self):
        for i, r in enumerate(self.rows):
            if len(r.scores) != len(self.columns):
                raise fail("tracker_scores", "rows[{i}] has {n} scores for {m} columns", i=i, n=len(r.scores),
                           m=len(self.columns))
        return self


class Step(Model):
    title: str
    points: list[str] | None = Field(default=None, max_length=6)
    highlight: Bool | None = None


class Process(Model):
    steps: list[Step] = Field(min_length=3, max_length=6)
    numbered: Bool | None = None
    color: Colour | None = None


class Option(Model):
    name: str
    scores: list[NumberOrText]
    recommended: Bool | None = None
    verdict: str | None = None


class Options(Model):
    criteria: list[str] = Field(min_length=1)
    options: list[Option] = Field(min_length=2, max_length=5)
    verdict: Bool | None = None
    verdict_label: str | None = None
    legend: Bool | None = None
    legend_labels: list[str] | None = Field(default=None, min_length=5, max_length=5)
    label_width: Num | None = None
    row_height: Num | None = None
    tag_recommended: Bool | None = None

    @model_validator(mode="after")
    def _scores(self):
        kinds = set()
        for i, o in enumerate(self.options):
            if len(o.scores) != len(self.criteria):
                raise fail("options_scores", "options[{i}] has {n} scores for {m} criteria", i=i, n=len(o.scores),
                           m=len(self.criteria))
            for s in o.scores:
                kinds.add("text" if isinstance(s, str) else "number")
                if not isinstance(s, str) and not 0 <= s <= 4:
                    raise fail("harvey_level", "options[{i}]: score {s} is outside 0 to 4", i=i, s=s)
        if len(kinds) > 1:
            raise fail("options_mixed", "scores are a mix of numbers and text; use one kind")
        return self


class Side(Model):
    title: str
    points: list[str] = Field(max_length=6)


class BeforeAfter(Model):
    before: Side
    after: Side


class Tile(Model):
    label: str
    value: str
    delta: str | None = None
    delta_dir: Literal["up", "down"] | None = None
    good: Bool | None = None
    note: str | None = None


class KpiTiles(Model):
    tiles: list[Tile] = Field(min_length=2, max_length=3)
    commentary: list[str] | None = Field(default=None, max_length=5)
    commentary_title: str | None = None


class Person(Model):
    name: str
    role: str | None = None


class SubUnit(Person):
    pass


class Unit(Person):
    children: list[SubUnit] = Field(default_factory=list, max_length=4)


class Head(Person):
    children: list[Unit] = Field(default_factory=list, max_length=5)


class OrgChart(Model):
    root: Head


class Column(Model):
    header: str
    points: list[str] = Field(default_factory=list, max_length=6)
    highlight: Bool | None = None


class Columns(Model):
    columns: list[Column] = Field(min_length=2, max_length=4)


# ---- operations pack --------------------------------------------------------------------------------------

class BridgeStart(Model):
    label: str
    value: Num


class Lever(Model):
    label: str
    value: Num
    color: Colour | None = None


class BridgeEnd(Model):
    label: str | None = None
    value: Num | None = None
    color: Colour | None = None


class ValueBridge(ChartFrame):
    start: BridgeStart
    levers: list[Lever] = Field(min_length=1)
    end: BridgeEnd = Field(default_factory=BridgeEnd)
    axis_min: Num | None = None

    @model_validator(mode="after")
    def _adds_up(self):
        if self.end.value is None:
            return self
        total = float(self.start.value) + sum(float(lv.value) for lv in self.levers)
        if abs(total - float(self.end.value)) > 0.05:
            raise fail("bridge_total", "end value {end} differs from start plus levers, {total}", end=self.end.value,
                       total=round(total, 6))
        return self


class Workstream(Model):
    name: str
    cells: list[Annotated[list[str], Field(max_length=6)]]


class HundredDayPlan(Model):
    phases: list[str] | None = Field(default=None, min_length=1)
    workstreams: list[Workstream] = Field(min_length=1, max_length=6)
    label_width: Num | None = None

    @model_validator(mode="after")
    def _cells(self):
        n = len(self.phases) if self.phases is not None else 3
        for i, w in enumerate(self.workstreams):
            if len(w.cells) != n:
                raise fail("plan_cells", "workstreams[{i}] has {have} cells for {n} phases", i=i, have=len(w.cells), n=n)
        return self


RAG = Literal["R", "A", "G"]


class TsaRow(Model):
    function: str
    services: str | None = None
    provider: str | None = None
    duration: str | None = None
    exit_plan: str | None = None
    status: RAG
    status_label: str | None = None


class TsaMap(Model):
    rows: list[TsaRow] = Field(min_length=1, max_length=8)


class Tier(Model):
    name: str
    price: str
    unit: str | None = None
    features: list[str] = Field(default_factory=list, max_length=7)
    highlight: Bool | None = None
    tag: str | None = None


class PricingLadder(Model):
    tiers: list[Tier] = Field(min_length=2, max_length=5)


class Segment(Model):
    name: str
    values: list[str]
    heat: list[Optional[StrictInt]] | None = None
    priority: str | None = None

    @field_validator("heat")
    @classmethod
    def _heat(cls, v):
        for h in v or []:
            if h is not None and not 1 <= h <= 5:
                raise fail("heat_level", "heat {h} is outside 1 to 5", h=h)
        return v


class Segmentation(Model):
    attributes: list[str] = Field(min_length=1)
    segments: list[Segment] = Field(min_length=1, max_length=8)
    priority_header: str | None = None
    heat_labels: list[str] | None = Field(default=None, min_length=5, max_length=5)
    heat_legend: Bool | None = None
    label_width: Num | None = None
    row_height: Num | None = None

    @model_validator(mode="after")
    def _widths(self):
        n = len(self.attributes)
        for i, s in enumerate(self.segments):
            if len(s.values) != n:
                raise fail("segment_values", "segments[{i}] has {have} values for {n} attributes", i=i,
                           have=len(s.values), n=n)
            if s.heat is not None and len(s.heat) != n:
                raise fail("segment_heat", "segments[{i}] has {have} heat entries for {n} attributes", i=i,
                           have=len(s.heat), n=n)
        return self


# ---- advisory pack ----------------------------------------------------------------------------------------

class Level(Model):
    name: str
    long_name: str | None = None
    value: str
    description: str | None = None


class MarketSizing(Model):
    levels: list[Level] = Field(min_length=3, max_length=3)


class BenchItem(Model):
    label: str
    value: Num


class Benchmark(ChartFrame):
    items: list[BenchItem] = Field(min_length=1, max_length=12)
    highlight: one_of(text=str, list=list[str]) | None = None
    sort: Literal["desc", "asc", "none"] | None = None
    number_format: str | None = None
    series_name: str | None = None
    gap_width: StrictInt | None = None

    @model_validator(mode="after")
    def _highlight(self):
        names = {i.label for i in self.items}
        h = [self.highlight] if isinstance(self.highlight, str) else (self.highlight or [])
        for x in h:
            if x not in names:
                raise fail("benchmark_highlight", "highlight '{x}' is not among the items", x=x)
        return self


class Capability(Model):
    name: str
    scores: list[StrictInt]

    @field_validator("scores")
    @classmethod
    def _scale(cls, v):
        for s in v:
            if not 1 <= s <= 5:
                raise fail("maturity_score", "score {s} is outside 1 to 5", s=s)
        return v


class MaturityHeatmap(Model):
    dimensions: list[str] = Field(min_length=1, max_length=6)
    capabilities: list[Capability] = Field(min_length=1, max_length=8)
    scale: list[str] | None = Field(default=None, min_length=5, max_length=5)
    show_numbers: Bool | None = None
    corner: str | None = None
    label_width: Num | None = None
    row_height: Num | None = None

    @model_validator(mode="after")
    def _widths(self):
        for i, c in enumerate(self.capabilities):
            if len(c.scores) != len(self.dimensions):
                raise fail("maturity_scores", "capabilities[{i}] has {have} scores for {n} dimensions", i=i,
                           have=len(c.scores), n=len(self.dimensions))
        return self


class Activity(Model):
    name: str
    assignments: list[Literal["R", "A", "C", "I", ""]]


class Raci(Model):
    roles: list[str] = Field(min_length=1)
    activities: list[Activity] = Field(min_length=1, max_length=10)
    label_width: Num | None = None

    @model_validator(mode="after")
    def _one_accountable(self):
        for i, a in enumerate(self.activities):
            if len(a.assignments) != len(self.roles):
                raise fail("raci_width", "activities[{i}] has {have} assignments for {n} roles", i=i,
                           have=len(a.assignments), n=len(self.roles))
            n = a.assignments.count("A")
            if n != 1:
                raise fail("raci_accountable", "activities[{i}] has {n} accountable (A); it needs exactly one", i=i, n=n)
        return self


class Risk(Model):
    risk: str
    impact: Literal["H", "M", "L", "High", "Medium", "Low"]
    likelihood: str | None = None
    mitigation: str | None = None
    owner: str | None = None
    status: RAG | None = None
    status_label: str | None = None


class RiskRegister(Model):
    rows: list[Risk] = Field(min_length=1, max_length=7)


class Quote(Model):
    text: str
    who: str | None = None


class Theme(Model):
    title: str
    share: str | None = None
    quotes: list[Quote] = Field(min_length=1, max_length=3)
    implication: str | None = None


class InterviewSynthesis(Model):
    themes: list[Theme] = Field(min_length=2, max_length=6)


StatusText = one_of(text=str, list=Annotated[list[str], Field(max_length=6)])


class StatusRow(Model):
    workstream: str
    status: RAG
    status_label: str | None = None
    progress: StatusText | None = None
    next_steps: StatusText | None = None
    decisions: StatusText | None = None


class StatusReport(Model):
    rows: list[StatusRow] = Field(min_length=1, max_length=6)


# ---- utility ----------------------------------------------------------------------------------------------

class Title(Model):
    title: str
    subtitle: str
    author: str | None = None
    date: str | None = None


class Divider(Model):
    number: TextOrNumber
    title: str


class _Placed(Model):
    name: str

    def bounds(self) -> list[tuple[float, float]]:
        return []


class TextBox(_Placed):
    type: Literal["text"]
    x: Num
    y: Num
    w: Num
    h: Num
    paras: list[Para] | None = None
    text: str | None = None
    size: Num | None = None
    color: Colour | None = None
    bold: Bool | None = None
    align: Align | None = None
    anchor: Anchor | None = None
    bullet: Bool | None = None
    fill: Colour | None = None
    line: Colour | None = None

    def bounds(self):
        return [(self.x, self.y), (self.x + self.w, self.y + self.h)]


class Box(_Placed):
    type: Literal["box"]
    x: Num
    y: Num
    w: Num
    h: Num
    shape: str | None = None
    fill: Colour | None = None
    line: Colour | None = None
    line_w: Num | None = None
    paras: list[Para] | None = None
    size: Num | None = None
    color: Colour | None = None
    bold: Bool | None = None
    align: Align | None = None
    anchor: Anchor | None = None

    def bounds(self):
        return [(self.x, self.y), (self.x + self.w, self.y + self.h)]


class LineShape(_Placed):
    type: Literal["line"]
    x1: Num
    y1: Num
    x2: Num
    y2: Num
    color: Colour | None = None
    width: Num | None = None
    dash: one_of(bool=Bool, text=str) | None = None
    head: one_of(bool=Bool, text=str) | None = None
    tail: one_of(bool=Bool, text=str) | None = None

    def bounds(self):
        return [(self.x1, self.y1), (self.x2, self.y2)]


class ChartBox(_Placed):
    type: Literal["chart"]
    x: Num
    y: Num
    w: Num
    h: Num
    chart: ChartSpec

    def bounds(self):
        return [(self.x, self.y), (self.x + self.w, self.y + self.h)]


class TableBox(_Placed):
    type: Literal["table"]
    x: Num
    y: Num
    col_widths: list[Num] = Field(min_length=1)
    rows: list[list[Cell]] = Field(min_length=1)

    @model_validator(mode="after")
    def _rows(self):
        for i, r in enumerate(self.rows):
            if len(r) != len(self.col_widths):
                raise fail("table_row", "rows[{i}] has {have} cells for {n} columns", i=i, have=len(r),
                           n=len(self.col_widths))
        return self

    def bounds(self):
        return [(self.x, self.y), (self.x + sum(self.col_widths), self.y)]


class HarveyBall(_Placed):
    type: Literal["harvey"]
    cx: Num
    cy: Num
    d: Num | None = None
    level: StrictInt = Field(ge=0, le=4)

    def bounds(self):
        r = (self.d if self.d is not None else 0.24) / 2
        return [(self.cx - r, self.cy - r), (self.cx + r, self.cy + r)]


class Group(_Placed):
    type: Literal["group"]
    children: list["Component"] = Field(min_length=1)

    def bounds(self):
        return [p for c in self.children for p in c.bounds()]


Component = Annotated[Union[TextBox, Box, LineShape, ChartBox, TableBox, HarveyBall, Group], Discriminator("type")]
Group.model_rebuild()


def _all_names(components) -> list[str]:
    out = []
    for c in components:
        out.append(c.name)
        if isinstance(c, Group):
            out += _all_names(c.children)
    return out


class Custom(Model):
    components: list[Component] = Field(min_length=1)

    @model_validator(mode="after")
    def _names_and_canvas(self):
        names = _all_names(self.components)
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise fail("custom_names", "component names must be unique on the slide; repeated: {d}", d=", ".join(dupes))
        for i, c in enumerate(self.components):
            for x, y in c.bounds():
                if not (-1e-9 <= x <= SLIDE_W + 1e-9 and -1e-9 <= y <= SLIDE_H + 1e-9):
                    raise fail("custom_canvas", "components[{i}] ({n}) reaches ({x}, {y}), outside the {w} by {h} canvas",
                               i=i, n=c.name, x=round(x, 3), y=round(y, 3), w=SLIDE_W, h=SLIDE_H)
        return self


# ---- chart grammar ----------------------------------------------------------------------------------------

class SlopeItem(Model):
    label: str
    start: Num
    end: Num
    focus: Bool | None = None


class Slope(ChartFrame):
    items: list[SlopeItem] = Field(min_length=3, max_length=8)
    left_label: str | None = None
    right_label: str | None = None
    number_format: str | None = None


class DotPlot(ChartFrame):
    items: list[SlopeItem] = Field(min_length=1, max_length=8)
    start_label: str | None = None
    end_label: str | None = None
    sort: Literal["desc", "none"] | None = None
    x_min: Num | None = None
    x_max: Num | None = None
    number_format: str | None = None

    @model_validator(mode="after")
    def _scale(self):
        lo, hi = self.x_min, self.x_max
        if lo is not None and hi is not None and not lo < hi:
            raise fail("dot_plot_scale", "x_min {lo} is not below x_max {hi}", lo=lo, hi=hi)
        for i, it in enumerate(self.items):
            for v in (it.start, it.end):
                if (lo is not None and v < lo) or (hi is not None and v > hi):
                    raise fail("dot_plot_range", "items[{i}] value {v} is outside the scale {lo} to {hi}", i=i, v=v,
                               lo=lo, hi=hi)
        return self


class Segment2(Model):
    label: str
    value: Num


class MekkoColumn(Model):
    label: str
    size: Num
    segments: list[Segment2] = Field(min_length=1, max_length=6)


class Marimekko(ChartFrame):
    columns: list[MekkoColumn] = Field(min_length=2, max_length=3)
    focus: str | None = None
    size_format: str | None = None
    colors: list[Colour] | None = None

    @model_validator(mode="after")
    def _focus(self):
        labels = {s.label for c in self.columns for s in c.segments}
        if self.focus is not None and self.focus not in labels:
            raise fail("marimekko_focus", "focus '{f}' is not a segment label", f=self.focus)
        return self


class Point(Model):
    label: str
    x: Num
    y: Num
    size: Num | None = None
    focus: Bool | None = None


class QuadrantLabel(Model):
    text: str
    highlight: Bool | None = None


class BubbleQuadrants(Model):
    x: Num
    y: Num
    labels: list[one_of(text=str, object=QuadrantLabel)] = Field(min_length=4, max_length=4)


class Bubble(OptionalChartFrame):
    points: list[Point] = Field(min_length=1, max_length=15)
    x_title: str | None = None
    y_title: str | None = None
    x_min: Num | None = None
    x_max: Num | None = None
    y_min: Num | None = None
    y_max: Num | None = None
    x_format: str | None = None
    y_format: str | None = None
    quadrants: BubbleQuadrants | None = None
    chart: BubbleOptions | None = None

    @model_validator(mode="after")
    def _sizes(self):
        kind = (self.chart.kind if self.chart and self.chart.kind else "bubble")
        if kind == "bubble":
            for i, p in enumerate(self.points):
                if p.size is None:
                    raise fail("bubble_size", "points[{i}] has no `size`; a bubble chart needs one", i=i)
        return self


class Panel(Model):
    title: str
    values: list[Num]
    focus: Bool | None = None


class SmallMultiples(OptionalChartFrame):
    kind: Literal["column", "line"]
    categories: list[str] = Field(min_length=1)
    panels: list[Panel] = Field(min_length=4, max_length=12)
    columns: StrictInt | None = Field(default=None, ge=1)
    number_format: str | None = None
    labels: Bool | None = None
    y_min: Num | None = None
    y_max: Num | None = None

    @model_validator(mode="after")
    def _lengths(self):
        for i, p in enumerate(self.panels):
            if len(p.values) != len(self.categories):
                raise fail("panel_values", "panels[{i}] has {have} values for {n} categories", i=i, have=len(p.values),
                           n=len(self.categories))
        return self


class Phase(Model):
    label: str
    from_: str = Field(alias="from")
    to: str
    current: Bool | None = None


class SCurve(OptionalChartFrame):
    categories: list[str] = Field(min_length=2)
    values: list[Num]
    phases: list[Phase] = Field(min_length=1)
    annotations: list[Annotation] | None = None
    number_format: str | None = None
    series_name: str | None = None
    value_axis: Bool | None = None

    @model_validator(mode="after")
    def _phases(self):
        if len(self.values) != len(self.categories):
            raise fail("s_curve_values", "{have} values for {n} categories", have=len(self.values), n=len(self.categories))
        spans = []
        for i, p in enumerate(self.phases):
            for end in (p.from_, p.to):
                if end not in self.categories:
                    raise fail("phase_ref", "phases[{i}] names '{c}', which is not a category", i=i, c=end)
            a, b = self.categories.index(p.from_), self.categories.index(p.to)
            if a > b:
                raise fail("phase_order", "phases[{i}] runs backwards: {a} to {b}", i=i, a=p.from_, b=p.to)
            spans.append((a, b, i))
        for (a1, b1, i), (a2, b2, j) in zip(sorted(spans), sorted(spans)[1:]):
            if a2 <= b1:
                raise fail("phase_overlap", "phases[{i}] and phases[{j}] overlap", i=i, j=j)
        if sum(1 for p in self.phases if p.current) > 1:
            raise fail("phase_current", "at most one phase is `current`")
        return self


# ---- technology diagrams ----------------------------------------------------------------------------------

class Node(Model):
    title: str
    text: str | None = None
    icon: Icon | None = None
    highlight: Bool | None = None


class Flywheel(TakeawayPanel):
    center: str
    nodes: list[Node] = Field(min_length=3, max_length=6)


class Layer(Model):
    name: str
    text: str | None = None
    icon: Icon | None = None
    items: list[str] = Field(default_factory=list, max_length=6)
    highlight: Bool | None = None


class Stack(Model):
    layers: list[Layer] = Field(min_length=2, max_length=5)
    label_width: Num | None = None


class MapCategory(Model):
    name: str
    players: list[str] = Field(default_factory=list)
    highlight: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _highlight(self):
        for h in self.highlight:
            if h not in self.players:
                raise fail("map_highlight", "highlight '{h}' is not among the players of '{n}'", h=h, n=self.name)
        return self


class MarketMap(Model):
    categories: list[MapCategory] = Field(min_length=1, max_length=12)
    columns: StrictInt | None = Field(default=None, ge=1)


class Stage(Model):
    label: str
    value: NonNegative
    note: str | None = None
    highlight: Bool | None = None


class Funnel(TakeawayPanel):
    stages: list[Stage] = Field(min_length=3, max_length=7)
    number_format: str | None = None


class Era(Model):
    label: str
    start: Num
    end: Num
    text: one_of(text=str, list=Annotated[list[str], Field(max_length=9)]) | None = None
    highlight: Bool | None = None


class EraMilestone(Model):
    at: Num
    date: str | None = None
    label: str


class Eras(Model):
    start: Num
    end: Num
    ticks: list[Num] | None = None
    eras: list[Era] = Field(min_length=1, max_length=6)
    milestones: list[EraMilestone] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def _axis(self):
        if not self.start < self.end:
            raise fail("eras_axis", "start {s} is not below end {e}", s=self.start, e=self.end)
        for i, e in enumerate(self.eras):
            if not (self.start <= e.start < e.end <= self.end):
                raise fail("eras_range", "eras[{i}] runs {a} to {b}, outside the axis {s} to {e}", i=i, a=e.start,
                           b=e.end, s=self.start, e=self.end)
        for i, m in enumerate(self.milestones):
            if not self.start <= m.at <= self.end:
                raise fail("eras_milestone", "milestones[{i}] at {a} is outside the axis {s} to {e}", i=i, a=m.at,
                           s=self.start, e=self.end)
        return self


class Feature(Model):
    name: str
    values: list[str]


class Comparison(Model):
    options: list[str] = Field(min_length=1, max_length=5)
    features: list[Feature] = Field(min_length=1, max_length=8)
    highlight: str | None = None
    label_width: Num | None = None
    legend: Bool | None = None

    @model_validator(mode="after")
    def _widths(self):
        if self.highlight is not None and self.highlight not in self.options:
            raise fail("comparison_highlight", "highlight '{h}' is not one of the options", h=self.highlight)
        for i, f in enumerate(self.features):
            if len(f.values) != len(self.options):
                raise fail("feature_values", "features[{i}] has {have} values for {n} options", i=i, have=len(f.values),
                           n=len(self.options))
        return self


class Callout(Model):
    title: str
    text: str | None = None


class ProductFrame(TakeawayPanel):
    frame: Literal["browser", "phone"]
    image: str
    url: str | None = None
    callouts: list[Callout] | None = Field(default=None, max_length=6)

    @model_validator(mode="after")
    def _image(self, info: ValidationInfo):
        base = (info.context or {}).get("base_dir")
        if base is not None and not (Path(base) / self.image).is_file():
            raise fail("image_missing", "image '{p}' does not exist beside the spec file", p=self.image)
        return self


# ---- hero slides ------------------------------------------------------------------------------------------

class BigNumber(Model):
    value: str
    label: str
    kicker: str | None = None
    context: str | None = None
    color: Colour | None = None
    size: Num | None = None


class QuoteSlide(Model):
    text: str
    who: str | None = None
    role: str | None = None


class Opener(Model):
    number: TextOrNumber | None = None
    title: str
    subtitle: str | None = None


CONTENT: dict[str, type[Model]] = {
    "exec_summary": ExecSummary, "chart_takeaway": ChartTakeaway, "waterfall": Waterfall, "two_by_two": TwoByTwo,
    "issue_tree": IssueTree, "roadmap": Roadmap, "tracker": Tracker, "process": Process, "options": Options,
    "before_after": BeforeAfter, "kpi_tiles": KpiTiles, "org_chart": OrgChart, "columns": Columns,
    "value_bridge": ValueBridge, "hundred_day_plan": HundredDayPlan, "tsa_map": TsaMap,
    "pricing_ladder": PricingLadder, "segmentation": Segmentation,
    "market_sizing": MarketSizing, "benchmark": Benchmark, "maturity_heatmap": MaturityHeatmap, "raci": Raci,
    "risk_register": RiskRegister, "interview_synthesis": InterviewSynthesis, "status_report": StatusReport,
    "title": Title, "divider": Divider, "custom": Custom,
    "slope": Slope, "dot_plot": DotPlot, "marimekko": Marimekko, "bubble": Bubble,
    "small_multiples": SmallMultiples, "s_curve": SCurve,
    "flywheel": Flywheel, "stack": Stack, "market_map": MarketMap, "funnel": Funnel, "eras": Eras,
    "comparison": Comparison, "product_frame": ProductFrame,
    "big_number": BigNumber, "quote": QuoteSlide, "opener": Opener,
}
