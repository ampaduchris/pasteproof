"""The deck spec: deck settings, slides and the archetype that selects each slide's content model (section 5)."""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import Discriminator, Field, Tag, create_model, model_validator
from pydantic_core import PydanticCustomError

from ..deckkit.archetypes import FRAME_FREE, REGISTRY
from ..deckkit.style import PALETTE
from .base import Bool, Colour, Model, Num
from .content import CONTENT


class DeckSettings(Model):
    title: str
    author: str
    density: Literal["pre-read", "live"] | None = None
    shapes: Literal["square", "rounded"] | None = None
    lang: str | None = None
    palette: dict[str, str] | None = None
    known_acronyms: list[str] | None = None
    # Read by the imported code but not in the spec outline (DEV-011).
    font: str | None = None
    title_font: str | None = None
    background: Colour | None = None
    page_numbers: Bool | None = None

    @model_validator(mode="after")
    def _palette(self):
        for k, v in (self.palette or {}).items():
            if k not in PALETTE:
                raise PydanticCustomError("palette_key", "palette key '{k}' is not one of the keys in section 6.3",
                                          {"k": k})
            if len(v) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in v):
                raise PydanticCustomError("palette_hex", "palette.{k} must be six hexadecimal digits, got '{v}'",
                                          {"k": k, "v": v})
        return self


class Evidence(Model):
    claim: str
    source: str | None = None
    counter: str | None = None
    confidence: Literal["High", "Medium", "Low"] | None = None


class FrameFree(Model):
    """Slide keys of the five frame-free archetypes: no tracker, title, sticker or note."""
    source: str | None = None
    notes: str | None = None
    transition: Literal["morph"] | None = None
    dark: Bool | None = None
    no_page_number: Bool | None = None
    evidence: list[Evidence] | None = None
    ghost_evidence: str | None = None


class Framed(FrameFree):
    tracker: str
    title: str
    sticker: Literal["Draft", "Preliminary", "Illustrative"] | None = None
    note: str | None = None


def _slide_model(archetype: str):
    base = FrameFree if archetype in FRAME_FREE else Framed
    return create_model(
        f"Slide_{archetype}", __base__=base, __module__=__name__,
        archetype=(Literal[archetype], ...),
        content=(CONTENT[archetype], ...),
    )


SLIDE_MODELS = {name: _slide_model(name) for name in sorted(REGISTRY)}
Slide = Annotated[Union[tuple(SLIDE_MODELS.values())], Field(discriminator="archetype")]


class DeckSpec(Model):
    deck: DeckSettings
    slides: list[Slide] = Field(min_length=1)


ARCHETYPES = tuple(sorted(REGISTRY))
