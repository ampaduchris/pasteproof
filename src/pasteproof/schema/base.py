"""Shared types of the deck spec: colours, icons, text, charts, table cells (spec section 5).

Every model rejects unknown keys (REQ-012). Numbers keep their JSON type
(a custom number type) so that validating a spec and dumping it again gives
back exactly what was read, and the builder sees the same values as before.
"""
from __future__ import annotations

import difflib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Union

from typing import Any, Callable

from pydantic import (AfterValidator, BaseModel, ConfigDict, Discriminator, Field, StrictBool,
                      StrictInt, Tag, model_validator)
from pydantic_core import PydanticCustomError, core_schema

from ..deckkit.style import PALETTE, SLIDE_H, SLIDE_W



class _Number:
    """A JSON number that keeps its type (int stays int, float stays float). A bool is not a number."""

    @classmethod
    def __get_pydantic_core_schema__(cls, source: Any, handler: Any):
        def check(v: Any) -> Any:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise PydanticCustomError("number", "must be a number")
            return v

        return core_schema.no_info_plain_validator_function(
            check, json_schema_input_schema=core_schema.float_schema(),
            serialization=core_schema.plain_serializer_function_ser_schema(lambda v: v))

    @classmethod
    def __get_pydantic_json_schema__(cls, schema: Any, handler: Any):
        return {"type": "number"}


Num = Annotated[Union[int, float], _Number]


def _in_range(lo, hi):
    """A number between `lo` and `hi`, both included. `Field(ge=, le=)` does nothing on `Num`, which is a plain
    validator, so the bounds are checked here and written into the JSON Schema."""
    def check(v):
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            where = f"{lo} to {hi}" if None not in (lo, hi) else (f"at least {lo}" if hi is None else f"at most {hi}")
            raise PydanticCustomError("range", "{value} is outside the range: must be {where}", {"value": v, "where": where})
        return v
    extra = {k: v for k, v in (("minimum", lo), ("maximum", hi)) if v is not None}
    return Annotated[Num, AfterValidator(check), Field(json_schema_extra=extra)]


Unit = _in_range(0, 1)
NonNegative = _in_range(0, None)
Bool = StrictBool
HEX = re.compile(r"[0-9A-Fa-f]{6}")
COLOUR_PATTERN = "^(" + "|".join(sorted(PALETTE)) + "|[0-9A-Fa-f]{6})$"


class Model(BaseModel):
    """Base of every model: unknown keys are errors, aliases such as `from` are accepted by name."""
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


def closest(name: str, names, n: int = 3) -> list[str]:
    return difflib.get_close_matches(str(name), sorted(names), n=n, cutoff=0.0)


def _colour(v: str) -> str:
    if v in PALETTE or HEX.fullmatch(v):
        return v
    raise PydanticCustomError(
        "colour", "colour '{value}' is neither a palette key nor six hexadecimal digits; palette keys: {keys}",
        {"value": v, "keys": ", ".join(sorted(PALETTE))})


Colour = Annotated[str, AfterValidator(_colour), Field(json_schema_extra={"pattern": COLOUR_PATTERN})]


@lru_cache(maxsize=1)
def icon_names() -> frozenset[str]:
    path = Path(__file__).resolve().parent.parent / "deckkit" / "icons.json"
    return frozenset(json.loads(path.read_text(encoding="utf-8"))["icons"])


def _icon(v: str) -> str:
    if v in icon_names():
        return v
    raise PydanticCustomError("icon", "unknown icon '{value}'; closest names: {near}",
                              {"value": v, "near": ", ".join(closest(v, icon_names()))})


Icon = Annotated[str, AfterValidator(_icon)]
Takeaways = Annotated[list[str], Field(max_length=7)]


def _kind_of(v: Any) -> str | None:
    if isinstance(v, bool):
        return "~bool"
    if isinstance(v, str):
        return "~text"
    if isinstance(v, (int, float)):
        return "~number"
    if isinstance(v, list):
        return "~list"
    if isinstance(v, dict):
        return "~object"
    return None


def one_of(**branches: Any) -> Any:
    """A union picked by the kind of value (text, number, list, object, bool), so that an error names the
    field and not a union branch. Branch names are `text`, `number`, `list`, `object` and `bool`."""
    tagged = tuple(Annotated[t, Tag("~" + k)] for k, t in branches.items())
    return Annotated[Union[tagged], Discriminator(_kind_of)]


TextOrList = one_of(text=str, list=list[str])
TextOrNumber = one_of(text=str, number=Num)
NumberOrText = one_of(number=Num, text=str)
Align = Literal["l", "c", "r"]
Anchor = Literal["t", "ctr", "b"]


class Para(Model):
    text: str
    size: Num | None = None
    bold: Bool | None = None
    italic: Bool | None = None
    color: Colour | None = None
    font: str | None = None
    bullet: Bool | None = None
    level: StrictInt | None = None
    align: Align | None = None
    space_after: Num | None = None
    space_before: Num | None = None
    line_spacing: Num | None = None


class CellObject(Model):
    text: str | None = None
    paras: list[Para] | None = None
    fill: Colour | None = None
    color: Colour | None = None
    bold: Bool | None = None
    align: Align | None = None
    anchor: Anchor | None = None
    size: Num | None = None
    bullet: Bool | None = None

    @model_validator(mode="after")
    def _text_or_paras(self):
        if self.text is not None and self.paras is not None:
            raise PydanticCustomError("cell_text", "a cell takes `text` or `paras`, not both")
        return self


Cell = one_of(text=str, object=CellObject)

# ---- charts (section 5.3) -------------------------------------------------------------------------------

ChartKind = Literal["column", "bar", "stacked_column", "stacked_bar", "stacked100_column", "stacked100_bar",
                    "line", "pie", "doughnut", "waterfall"]
ANNOTATION_KINDS = {
    "cagr": {"column", "line"}, "delta": {"column", "line"}, "callout": {"column", "line"},
    "band": {"column", "line", "bar"}, "ref_line": {"column", "line", "bar"},
}


class Series(Model):
    name: str
    values: list[Num]
    color: Colour | None = None
    labels: Bool | None = None
    label_pos: Literal["above", "below"] | None = None
    label_bold: Bool | None = None
    dash: Bool | None = None


class _Annotation(Model):
    label: str | None = None
    color: Colour | None = None
    label_color: Colour | None = None
    series: str | None = None
    fill: Colour | None = None


class Cagr(_Annotation):
    type: Literal["cagr"]
    from_: str = Field(alias="from")
    to: str
    periods: StrictInt | None = Field(default=None, ge=1)
    decimals: StrictInt | None = Field(default=None, ge=0)


class Delta(_Annotation):
    type: Literal["delta"]
    from_: str = Field(alias="from")
    to: str
    format: Literal["pct", "abs"] | None = None


class Band(_Annotation):
    type: Literal["band"]
    from_: str = Field(alias="from")
    to: str


class RefLine(_Annotation):
    type: Literal["ref_line"]
    value: Num


class Callout(_Annotation):
    type: Literal["callout"]
    category: str
    text: str
    width: Num | None = None


Annotation = Annotated[Union[Cagr, Delta, Band, RefLine, Callout], Field(discriminator="type")]


class ChartSpec(Model):
    kind: ChartKind
    categories: list[str]
    series: list[Series] = Field(min_length=1)
    number_format: str | None = None
    labels: Bool | None = None
    legend: Literal["auto", "top", "bottom", "right", "none"] | None = None
    highlight: dict[str, Colour] | None = None
    value_axis: Bool | None = None
    gap_width: StrictInt | None = Field(default=None, ge=0)
    y_min: Num | None = None
    y_max: Num | None = None
    focus: list[str] | None = None
    end_labels: Bool | None = None
    smooth: Bool | None = None
    annotations: list[Annotation] | None = None
    colors: list[Colour] | None = None
    show_percent: Bool | None = None
    hole: StrictInt | None = Field(default=None, ge=0, le=95)

    @model_validator(mode="after")
    def _consistent(self):
        n = len(self.categories)
        for s in self.series:
            if len(s.values) != n:
                raise PydanticCustomError(
                    "series_length", "series '{name}' has {have} values for {want} categories",
                    {"name": s.name, "have": len(s.values), "want": n})
        if self.kind in ("pie", "doughnut") and len(self.series) != 1:
            raise PydanticCustomError("pie_series", "a {kind} chart takes exactly one series, not {n}",
                                      {"kind": self.kind, "n": len(self.series)})
        if self.focus:
            names = set(self.categories) if len(self.series) == 1 else {s.name for s in self.series}
            for f in self.focus:
                if f not in names:
                    raise PydanticCustomError("focus_name", "focus '{value}' is not in {names}; closest: {near}",
                                              {"value": f, "names": sorted(names), "near": ", ".join(closest(f, names))})
        for a in self.annotations or []:
            if self.kind not in ANNOTATION_KINDS[a.type]:
                raise PydanticCustomError(
                    "annotation_kind", "annotation '{type}' is not drawn on a {kind} chart; allowed on: {ok}",
                    {"type": a.type, "kind": self.kind, "ok": ", ".join(sorted(ANNOTATION_KINDS[a.type]))})
            refs = [getattr(a, "from_", None), getattr(a, "to", None), getattr(a, "category", None)]
            for r in refs:
                if r is not None and r not in self.categories:
                    raise PydanticCustomError("annotation_ref", "annotation names '{value}', which is not a category",
                                              {"value": r})
            if a.type == "cagr" and a.label is None:
                self._check_cagr_values(a)
        return self


    def _check_cagr_values(self, a) -> None:
        """REQ-024: the rate needs a start above 0 and an end of 0 or more; otherwise it has no real value."""
        i0, i1 = self.categories.index(a.from_), self.categories.index(a.to)
        if self.kind.startswith("stacked"):
            v0 = sum(float(se.values[i0] or 0) for se in self.series)
            v1 = sum(float(se.values[i1] or 0) for se in self.series)
        else:
            se = self.series[0]
            v0, v1 = se.values[i0], se.values[i1]
        if v0 is None or v1 is None:
            return
        if float(v0) <= 0 or float(v1) < 0:
            raise PydanticCustomError(
                "cagr_values",
                "annotation 'cagr' needs a start value above 0 and an end value of 0 or more; "
                "'{a}' is {v0} and '{b}' is {v1}. Give a 'label' to write your own text",
                {"a": a.from_, "b": a.to, "v0": v0, "v1": v1})


class BubbleOptions(Model):
    kind: Literal["bubble", "scatter"] | None = None
    bubble_scale: Num | None = None


# ---- shared helpers for archetype content ---------------------------------------------------------------

class ChartFrame(Model):
    """Keys every chart-style archetype accepts beside its own (catalogue, MBB chart grammar)."""
    chart_title: str
    unit: str | None = None
    takeaways: Takeaways | None = None
    takeaway_title: str | None = None
    panel_width: Num | None = None


def inside_canvas(x: float, y: float, w: float = 0, h: float = 0) -> bool:
    return -1e-9 <= x and -1e-9 <= y and x + w <= SLIDE_W + 1e-9 and y + h <= SLIDE_H + 1e-9
