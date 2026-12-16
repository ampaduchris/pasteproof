"""Generators and checks for the geometry properties (REQ-099).

A generated spec is the archetype's example slide with its lists resized to lengths the schema accepts, and its free
text replaced by words, up to the body word cap of the density (170 pre-read, 60 live). The schema is the judge of
what is within limits: nothing here restates a limit.
"""
from __future__ import annotations

import copy
import random
import re
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path

from hypothesis import strategies as st
from lxml import etree

import golden_support as gs
import schema_support as ss
from pasteproof.gates import transfer
from pasteproof.validate import SpecError, to_plain, validate_spec

CANVAS = (13.333, 7.5)
CONTENT_AREA = (0.55, 1.68, 12.783, 6.62)  # left, top, right, bottom
FRAME = {"Tracker", "Title", "Sticker", "Source", "PageNo"}
FRAME_FREE = {"title", "divider", "big_number", "quote", "opener"}
TOL = 0.005
MAX_LIST = 12
WORD_CAP = {"pre-read": 170, "live": 60}  # body words per slide, title excluded (spec section 6.2)
WORDS = ("price margin volume channel region customer segment cost growth share demand supply contract renewal "
         "discount mix rebate forecast pipeline account partner quarter budget target pilot rollout network "
         "capacity service product portfolio benchmark driver lever baseline outlook review").split()
SLIDE_TEXT_KEYS = ("tracker", "title", "source", "sticker", "note")


def accepts(spec: dict) -> bool:
    try:
        validate_spec(copy.deepcopy(spec), base_dir=ss.EXAMPLES)
    except SpecError:
        return False
    return True


def get(node, path):
    for step in path:
        node = node[step]
    return node


def put(node, path, value):
    if not path:
        raise ValueError("empty path")
    get(node, path[:-1])[path[-1]] = value


def list_paths(node, path=()):
    """Every list in the content, outermost first. Only the first item of a list is entered."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from list_paths(value, path + (key,))
    elif isinstance(node, list):
        yield path, node
        if node:
            yield from list_paths(node[0], path + (0,))


def text_paths(node, path=()):
    """Every string leaf, as a path."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from text_paths(value, path + (key,))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from text_paths(value, path + (i,))
    elif isinstance(node, str):
        yield path


def pattern(path: tuple) -> tuple:
    """A path with every list index replaced by a star, so that it names a kind of leaf in any resized list."""
    return tuple("*" if isinstance(step, int) else step for step in path)


def resized(spec: dict, path: tuple, n: int) -> dict:
    out = copy.deepcopy(spec)
    items = get(out["slides"][0]["content"], path)
    put(out["slides"][0]["content"], path, [copy.deepcopy(items[i % len(items)]) for i in range(n)])
    return out


@lru_cache(maxsize=None)
def plan(archetype: str):
    """(base spec, list paths with the lengths the schema accepts one at a time, free text paths)."""
    base = ss.one(archetype)
    content = base["slides"][0]["content"]
    lists = []
    for path, items in list_paths(content):
        sizes = [n for n in range(1, MAX_LIST + 1) if accepts(resized(base, path, n))]
        if len(sizes) > 1:
            lists.append((path, tuple(sizes)))
    by_pattern: dict[tuple, list[tuple]] = {}
    for path in text_paths(content):
        by_pattern.setdefault(pattern(path), []).append(path)
    seen: dict[tuple, bool] = {}
    for key, paths in by_pattern.items():
        trial = copy.deepcopy(base)
        for i, path in enumerate(paths):
            put(trial["slides"][0]["content"], path, f"zzz{i}")
        seen[key] = accepts(trial)
    free = tuple(k for k, ok in seen.items() if ok)
    return base, tuple(lists), free


def word_count(text: str) -> int:
    return len(text.split())


def words(rng: random.Random, max_chars: int) -> str:
    """Random words, joined, not longer than `max_chars` characters (at least one word)."""
    out = rng.choice(WORDS)
    while True:
        nxt = out + " " + rng.choice(WORDS)
        if len(nxt) > max_chars:
            return out
        out = nxt


def fill_text(spec: dict, free: tuple, seed: int, fill: float, title_chars: int) -> dict:
    """Replace free text with random words, each leaf at most as long, in characters, as in the example slide.

    The spec states a cap on body words per density but no per-field maximum, so the example slide, which passes both
    gates, sets each field's length. `fill` shortens leaves; 1.0 keeps the example's own lengths.
    """
    rng = random.Random(seed)
    out = copy.deepcopy(spec)
    slide = out["slides"][0]
    content = slide["content"]
    leaves = [(content, p) for p in text_paths(content) if pattern(p) in free]
    leaves += [(slide, (k,)) for k in ("tracker", "source", "note") if isinstance(slide.get(k), str)]
    for holder, p in leaves:
        longest = len(get(holder, p))
        put(holder, p, words(rng, max(len(WORDS[0]), int(longest * fill))))
    if isinstance(slide.get("title"), str):
        slide["title"] = words(rng, max(40, min(title_chars, len(slide["title"]))))
    cap = WORD_CAP[out["deck"].get("density", "pre-read")]
    while sum(word_count(get(h, p)) for h, p in leaves) > cap:
        h, p = max(leaves, key=lambda hp: word_count(get(*hp)))
        if word_count(get(h, p)) == 1:
            break
        put(h, p, " ".join(get(h, p).split()[:-1]))
    return out


@st.composite
def specs(draw, archetype: str, densities=("pre-read", "live")):
    base, lists, free = plan(archetype)
    spec = copy.deepcopy(base)
    spec["deck"]["density"] = draw(st.sampled_from(list(densities)))
    for path, sizes in lists:
        options = [n for n in sizes if accepts(resized(spec, path, n))]
        if not options:
            continue
        pick = draw(st.one_of(st.just(min(options)), st.just(max(options)), st.sampled_from(options)))
        spec = resized(spec, path, pick)
    fill = draw(st.one_of(st.just(0.3), st.just(1.0), st.floats(0.3, 1.0)))
    title_chars = draw(st.integers(40, 140))
    seed = draw(st.integers(0, 2**32 - 1))
    spec = fill_text(spec, free, seed, fill, title_chars)
    if not accepts(spec):
        return None  # the caller assumes this away
    return spec


def extreme(archetype: str, which: str, density: str = "pre-read") -> dict:
    """The example slide with every resizable list at the smallest (`min`) or largest (`max`) length the schema
    accepts, one list after another, and the example's own text."""
    base, lists, _free = plan(archetype)
    spec = copy.deepcopy(base)
    spec["deck"]["density"] = density
    for path, sizes in lists:
        options = [n for n in sizes if accepts(resized(spec, path, n))]
        if options:
            spec = resized(spec, path, min(options) if which == "min" else max(options))
    return spec


def build_deck(spec: dict) -> bytes:
    plain = to_plain(validate_spec(copy.deepcopy(spec), base_dir=ss.EXAMPLES), ss.EXAMPLES)
    return gs.build_raw(plain)


# ---- the six properties --------------------------------------------------------------------------------------------

def _slide_parts(z: zipfile.ZipFile):
    return transfer.slide_order(z)


def top_level(tree):
    """(name, (x, y, w, h)) of every top-level component on the slide."""
    out = []
    for el, box, _top, parent in transfer.walk(tree):
        if parent is None and box:
            out.append((transfer.shape_name(el), box))
    return out


def related(a: str, b: str) -> bool:
    return a.startswith(b + "_") or b.startswith(a + "_")


def violations(raw: bytes, framed: bool, tmp_dir: Path) -> dict[str, list[str]]:
    """Check G1 to G6 on a built deck. Returns the failures of each property."""
    found: dict[str, list[str]] = {f"G{i}": [] for i in range(1, 7)}
    path = tmp_dir / "deck.pptx"
    path.write_bytes(raw)
    with zipfile.ZipFile(path) as z:
        for sn, part in enumerate(_slide_parts(z), 1):
            root = etree.fromstring(z.read(part))
            tree = root.find(transfer.q("p:cSld") + "/" + transfer.q("p:spTree"))
            comps = top_level(tree)
            for name, (x, y, w, h) in comps:
                if w == 0 and h == 0:
                    continue  # an empty group has no extent to place
                if x < -TOL or y < -TOL or x + w > CANVAS[0] + TOL or y + h > CANVAS[1] + TOL:
                    found["G1"].append(f"slide {sn} {name} ({x:.2f},{y:.2f},{w:.2f},{h:.2f}) outside the canvas")
                if framed and name not in FRAME and "Background" not in name:
                    l, t, r, b = CONTENT_AREA
                    if x < l - TOL or y < t - TOL or x + w > r + TOL or y + h > b + TOL:
                        found["G2"].append(f"slide {sn} {name} ({x:.2f},{y:.2f},{w:.2f},{h:.2f}) outside the content area")
            for i in range(len(comps)):
                for j in range(i + 1, len(comps)):
                    (na, ba), (nb, bb) = comps[i], comps[j]
                    if related(na, nb) or "Background" in (na, nb) or not (ba[2] and ba[3] and bb[2] and bb[3]):
                        continue
                    ix = min(ba[0] + ba[2], bb[0] + bb[2]) - max(ba[0], bb[0])
                    iy = min(ba[1] + ba[3], bb[1] + bb[3]) - max(ba[1], bb[1])
                    if ix > 0.02 and iy > 0.02:
                        found["G3"].append(f"slide {sn} {na} / {nb} overlap {ix:.2f} x {iy:.2f}")
            body = [(n, b) for n, b in comps if n not in FRAME]
            for edge in (0, 1):
                for i in range(len(body)):
                    for j in range(i + 1, len(body)):
                        gap = round(abs(body[i][1][edge] - body[j][1][edge]) * 914400)
                        if 9144 <= gap <= 73152:
                            found["G4"].append(f"slide {sn} {body[i][0]} / {body[j][0]} edge {edge} {gap / 914400:.3f} apart")
            names = [n for n, _ in comps]
            for name in names:
                if not name or transfer.DEFAULT_NAME.match(name):
                    found["G6"].append(f"slide {sn} default or empty name {name!r}")
            for name in set(names):
                if names.count(name) > 1:
                    found["G6"].append(f"slide {sn} top-level name used twice: {name}")
    found["G5"] = [f"slide {f['slide']} {f['shape']}: {f['msg']}" for f in transfer.check(str(path)).items
                   if f["code"] == "OF"]
    return found


def run_properties(archetype: str, spec: dict) -> dict[str, list[str]]:
    framed = archetype not in FRAME_FREE
    with tempfile.TemporaryDirectory() as tmp:
        return violations(build_deck(spec), framed, Path(tmp))
