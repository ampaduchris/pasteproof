"""Helpers for the schema tests: one-slide specs from the examples, and one way to break each archetype."""
from __future__ import annotations

import copy
import json

import golden_support as gs

EXAMPLES = gs.EXAMPLES


def one(archetype: str) -> dict:
    """A valid one-slide spec built from the archetype's example slide (plain data, safe to mutate)."""
    _, _, spec = gs.sample(archetype)
    spec = copy.deepcopy(spec)
    spec.pop("_base_dir", None)
    return spec


def content(spec: dict) -> dict:
    return spec["slides"][0]["content"]


def _rows_x3(c, key):
    c[key] = c[key] * 3


# One change per archetype that takes it beyond a limit of section 12.2 (REQ-014).
BREAKERS = {
    "exec_summary": lambda c: c.update(items=c["items"][:2]),
    "chart_takeaway": lambda c: c.update(takeaways=["only one"]),
    "waterfall": lambda c: c.update(steps=c["steps"][:3]),
    "two_by_two": lambda c: c.update(quadrants=c["quadrants"][:3]),
    "issue_tree": lambda c: c.update(children=c["children"][:1]),
    "roadmap": lambda c: c["rows"][0]["bars"][0].update(start=c["rows"][0]["bars"][0]["end"]),
    "tracker": lambda c: c["rows"][0].update(scores=c["rows"][0]["scores"] + [1, 1, 1]),
    "process": lambda c: c.update(steps=c["steps"][:2]),
    "options": lambda c: c.update(options=c["options"][:1]),
    "before_after": lambda c: c["before"].update(points=["x"] * 7),
    "kpi_tiles": lambda c: c.update(tiles=c["tiles"][:1]),
    "org_chart": lambda c: c["root"].update(children=c["root"]["children"] * 2),
    "columns": lambda c: c.update(columns=c["columns"][:1]),
    "value_bridge": lambda c: c["end"].update(value=1_000_000),
    "hundred_day_plan": lambda c: c["workstreams"][0].update(cells=c["workstreams"][0]["cells"][:2]),
    "tsa_map": lambda c: _rows_x3(c, "rows"),
    "pricing_ladder": lambda c: c.update(tiers=c["tiers"][:1]),
    "segmentation": lambda c: c["segments"][0].update(values=c["segments"][0]["values"][:-1]),
    "market_sizing": lambda c: c.update(levels=c["levels"][:2]),
    "benchmark": lambda c: _rows_x3(c, "items"),
    "maturity_heatmap": lambda c: c["capabilities"][0]["scores"].__setitem__(0, 6),
    "raci": lambda c: c["activities"][0].update(assignments=[""] * len(c["roles"])),
    "risk_register": lambda c: _rows_x3(c, "rows"),
    "interview_synthesis": lambda c: c.update(themes=c["themes"][:1]),
    "status_report": lambda c: _rows_x3(c, "rows"),
    "title": lambda c: c.update(title=5),
    "divider": lambda c: c.update(number=["x"]),
    "custom": lambda c: c["components"][1].update(name=c["components"][0]["name"]),
    "slope": lambda c: c.update(items=c["items"][:2]),
    "dot_plot": lambda c: _rows_x3(c, "items"),
    "marimekko": lambda c: c.update(columns=c["columns"][:1]),
    "bubble": lambda c: c.update(points=c["points"] * 4),
    "small_multiples": lambda c: c.update(panels=c["panels"][:3]),
    "s_curve": lambda c: c["phases"][1].update({"from": c["phases"][0]["to"]}),
    "flywheel": lambda c: c.update(nodes=c["nodes"][:2]),
    "stack": lambda c: c.update(layers=c["layers"][:1]),
    "market_map": lambda c: _rows_x3(c, "categories"),
    "funnel": lambda c: c.update(stages=c["stages"][:2]),
    "eras": lambda c: c["eras"][0].update(end=c["end"] + 1),
    "comparison": lambda c: c.update(options=c["options"] + ["extra one", "extra two"]),
    "product_frame": lambda c: c.update(image="no-such-picture.png"),
    "big_number": lambda c: c.update(value=["x"]),
    "quote": lambda c: c.update(text=1),
    "opener": lambda c: c.update(title=["x"]),
}


def dumps(data) -> str:
    return json.dumps(data, sort_keys=True)
