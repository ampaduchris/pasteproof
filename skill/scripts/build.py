#!/usr/bin/env python3
"""Build a transfer-ready deck from a slide spec (JSON).

usage:
  python build.py spec.json --ghost             # print the ghost deck (approval gate), build nothing
  python build.py spec.json -o deck.pptx        # build + evidence log + transfer check + content lint

Outputs next to deck.pptx: deck-evidence.md (claims, sources, counter-evidence,
confidence, speaker notes per slide).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from deckkit.archetypes import FRAME_FREE, REGISTRY  # noqa: E402
from deckkit.deck import Deck  # noqa: E402

DATA_ARCHETYPES = {"chart_takeaway", "waterfall", "value_bridge", "benchmark", "kpi_tiles", "market_sizing",
                   "slope", "dot_plot", "marimekko", "bubble", "small_multiples", "s_curve", "funnel", "big_number",
                   "segmentation", "maturity_heatmap"}
WORD_CAP = {"pre-read": 170, "live": 60}  # body words, title excluded


def load(path):
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    if "slides" not in spec:
        sys.exit("spec needs a top-level 'slides' list")
    spec.setdefault("deck", {})
    spec["_base_dir"] = os.path.dirname(os.path.abspath(path))
    return spec


def ghost(spec) -> str:
    rows = ["| # | Tracker | Action title | Archetype | Key evidence | Source |", "|---|---|---|---|---|---|"]
    for i, s in enumerate(spec["slides"], 1):
        ev = s.get("ghost_evidence") or "; ".join(e.get("claim", "") for e in s.get("evidence", []))
        cells = [str(i), s.get("tracker", ""), s.get("title", s.get("content", {}).get("title", "")),
                 s.get("archetype", ""), ev, s.get("source", "")]
        rows.append("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    return "\n".join(rows)


def evidence_log(spec) -> str:
    d = spec["deck"]
    out = [f"# Evidence log: {d.get('title', 'Deck')}", ""]
    if d.get("author"):
        out.append(f"Author: {d['author']}  ")
    out.append(f"Density: {d.get('density', 'pre-read')}\n")
    for i, s in enumerate(spec["slides"], 1):
        out.append(f"## Slide {i}: {s.get('title', s.get('content', {}).get('title', ''))}")
        if s.get("evidence"):
            out.append("")
            out.append("| Claim | Source | Counter-evidence | Confidence |")
            out.append("|---|---|---|---|")
            for e in s["evidence"]:
                out.append("| " + " | ".join(str(e.get(k, "")).replace("|", "/") for k in
                                            ("claim", "source", "counter", "confidence")) + " |")
        if s.get("source"):
            out.append(f"\nSource line on slide: {s['source']}")
        if s.get("notes"):
            out.append(f"\nSpeaker notes: {s['notes']}")
        out.append("")
    return "\n".join(out)


def lint(spec, prs) -> list[str]:
    msgs = []
    dens = spec["deck"].get("density", "pre-read")
    cap = WORD_CAP.get(dens, 190)
    for i, (s, slide) in enumerate(zip(spec["slides"], prs.slides), 1):
        a = s.get("archetype")
        if a in FRAME_FREE:
            continue
        t = s.get("title", "")
        if t.rstrip().endswith("."):
            msgs.append(f"LINT slide {i}: action title ends with a full stop")
        if len(t.split()) < 7:
            msgs.append(f"LINT slide {i}: title has {len(t.split())} words; reads as a topic label, not an action title (state the 'so what')")
        if a in DATA_ARCHETYPES and not s.get("source"):
            msgs.append(f"LINT slide {i}: data slide without a source line")
        words = 0
        for shp in slide.shapes:
            words += _count_words(shp)
        if words > cap:
            msgs.append(f"LINT slide {i}: {words} body words on slide, {dens} cap is {cap}: cut or split")
    # layout tells: the same archetype three times in a row; a takeaway panel on most chart slides
    arts = [s.get("archetype") for s in spec["slides"]]
    for i in range(len(arts) - 2):
        if arts[i] == arts[i + 1] == arts[i + 2] and arts[i] not in ("custom",):
            msgs.append(f"LINT slides {i + 1}-{i + 3}: three '{arts[i]}' slides in a row read as templated; vary the layout")
    chart_slides = [s for s in spec["slides"] if s.get("archetype") in DATA_ARCHETYPES - {"kpi_tiles", "big_number"}]
    with_tk = [s for s in chart_slides if (s.get("content") or {}).get("takeaways")]
    if len(chart_slides) >= 4 and len(with_tk) / len(chart_slides) > 0.7:
        msgs.append(f"LINT {len(with_tk)} of {len(chart_slides)} chart slides carry a takeaway panel; let some charts "
                    "speak through annotations and a full-width plot")
    for i, s in enumerate(spec["slides"], 1):
        pts = [p for p in json.dumps(s.get("content", {})).split('"') if p.strip()]
        bullets = [p for p in pts if len(p.split()) >= 4]
        if len(bullets) >= 4 and all(p.startswith("**") for p in bullets):
            msgs.append(f"LINT slide {i}: every point opens with a bold lead-in; keep bold for the one that matters")
    # acronyms: each should be written out once somewhere in the deck, e.g. "TSA (transitional service agreement)"
    text = "\n".join(t for slide in prs.slides for shp in slide.shapes for t in _texts(shp))
    known = set(ACRONYMS_OK) | set(spec["deck"].get("known_acronyms", []))
    first = {}
    for i, slide in enumerate(prs.slides, 1):
        for shp in slide.shapes:
            for t in _texts(shp):
                for m in re.finditer(r"\b([A-Z][A-Z0-9&]{1,5})s?\b", t):
                    first.setdefault(m.group(1), i)
    missing = [f"{a} (slide {n})" for a, n in sorted(first.items(), key=lambda kv: kv[1])
               if a not in known and not re.fullmatch(r"(FY|Q|H|M|CY)\d+", a)
               and f"{a} (" not in text and f"({a})" not in text and f"{a}: " not in text]
    if missing:
        msgs.append("LINT acronyms never written out: " + ", ".join(missing))
    return msgs


ACRONYMS_OK = ["EUR", "USD", "GBP", "CHF", "FY", "YTD", "LE", "Q1", "Q2", "Q3", "Q4", "H1", "H2", "M1", "M9", "M15",
               "M16", "M17", "M", "OK", "UK", "US", "EU"]


def _texts(shp):
    if shp.shape_type == 6:
        for s in shp.shapes:
            yield from _texts(s)
    elif getattr(shp, "has_table", False) and shp.has_table:
        for row in shp.table.rows:
            for cell in row.cells:
                yield cell.text
    elif getattr(shp, "has_text_frame", False) and shp.has_text_frame and shp.name not in ("PageNo", "Sticker"):
        yield shp.text_frame.text


def _count_words(shp):
    n = 0
    if shp.shape_type == 6:  # group
        for s in shp.shapes:
            n += _count_words(s)
        return n
    if getattr(shp, "has_table", False) and shp.has_table:
        for row in shp.table.rows:
            for cell in row.cells:
                n += len(re.findall(r"\w+", cell.text))
        return n
    if getattr(shp, "has_text_frame", False) and shp.has_text_frame:
        if shp.name in ("PageNo", "Source", "Tracker", "Title", "Sticker"):
            return 0
        n += len(re.findall(r"\w+", shp.text_frame.text))
    return n


def build(spec, out):
    deck = Deck(spec["deck"])
    deck.base_dir = spec.get("_base_dir", ".")
    for i, s in enumerate(spec["slides"], 1):
        a = s.get("archetype")
        if a not in REGISTRY:
            sys.exit(f"slide {i}: unknown archetype {a!r}. Known: {', '.join(sorted(REGISTRY))}")
        frame = s
        if a in FRAME_FREE:  # no action title, tracker or source on these
            frame = {k: s[k] for k in ("notes", "dark", "transition", "no_page_number", "source") if k in s}
        slide = deck.new_slide(frame)
        try:
            REGISTRY[a](deck, slide, s.get("content", {}))
        except KeyError as e:
            sys.exit(f"slide {i} ({a}): content is missing key {e}")
    deck.save(out)
    return deck


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("-o", "--out")
    ap.add_argument("--ghost", action="store_true")
    ap.add_argument("--no-check", action="store_true")
    a = ap.parse_args()
    spec = load(a.spec)
    if a.ghost:
        print(ghost(spec))
        return
    if not a.out:
        sys.exit("give -o deck.pptx (or --ghost)")
    deck = build(spec, a.out)
    base = os.path.splitext(a.out)[0]
    ev = base + "-evidence.md"
    with open(ev, "w", encoding="utf-8") as f:
        f.write(evidence_log(spec))
    print(f"built {a.out} ({len(spec['slides'])} slides); evidence log {ev}")
    for m in lint(spec, deck.prs):
        print(m)
    if not a.no_check:
        author = spec["deck"].get("author")
        cmd = [sys.executable, os.path.join(HERE, "transfer_check.py"), a.out] + (["--author", author] if author else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(r.stdout.strip())
        q = subprocess.run([sys.executable, os.path.join(HERE, "quality_check.py"), a.out], capture_output=True, text=True)
        print(q.stdout.strip())
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
