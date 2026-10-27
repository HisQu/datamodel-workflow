"""The surface index of one model version: every form under which a term may appear in a
source text, and the matcher that finds them (content D-19). Pure.

Method adapted from haiu's lexical selectors (HisQu AI Utilities, by Martin Kuric, MIT
licence; `legacy/pipelines/haiu`, carry-over CO-13): curated domain forms such as
the Repertorium Germanicum's `stringInRG` abbreviations pin a term exactly; forms of one or
two letters (register sigla such as `V` or `L`) match only case-sensitively between
non-letters. Unlike haiu, spans stay in the original text's code points, and every match
keeps its form and all terms that share it.

Forms come from labels (`rdfs:label`, `skos:prefLabel`, `skos:altLabel`) and from the
project's trigger properties (its `term_properties` role `trigger`), such as the RG's
abbreviated `stringInRG` and written-out `stringInRGX`. Every form is matched in the
original text and in its expanded reading.
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.terms import SKOS_NAMESPACE, Iri, Literal

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.ontology.model_graph import ModelGraph

LABEL_PROPERTIES: Final = (
    "http://www.w3.org/2000/01/rdf-schema#label",
    f"{SKOS_NAMESPACE}prefLabel",
    f"{SKOS_NAMESPACE}altLabel",
)
SHORT_FORM_LETTERS: Final = 2
"""A form with at most this many letters and digits matches case-sensitively only."""


class SurfaceForm(StrEnum):
    LABEL = "label"
    TRIGGER = "trigger"
    """A project trigger property's value."""


@dataclass(frozen=True, slots=True)
class TextUnit:
    text: str
    segment: str | None
    """The segment reference this text comes from, if any."""
    expanded: bool
    """An expanded reading of the source (its abbreviations written out)."""


@dataclass(frozen=True, slots=True)
class SurfaceMatch:
    iri: str
    form: SurfaceForm
    surface: str
    """The form as the ontology writes it."""
    matched: str
    """The text as the unit writes it."""
    unit: int
    start: int
    end: int
    """Code points in the unit's own text."""
    owners: int
    """How many terms share this form: 1 is unambiguous."""


@dataclass(frozen=True, slots=True)
class _Surface:
    normalised: str
    """Case folded, except for short forms, which keep their case."""
    original: str
    owners: tuple[tuple[str, SurfaceForm], ...]
    """Every term with this form, and whether it has it as a label or a trigger."""


@dataclass(frozen=True, slots=True)
class SurfaceIndex:
    surfaces: tuple[_Surface, ...]
    """Longest first, so a longer form claims its span before the forms inside it."""

    def match(
        self, units: Sequence[TextUnit], eligible: Callable[[str], bool] | None = None
    ) -> list[SurfaceMatch]:
        """Every form in the units; with `eligible`, only forms of terms it accepts take
        part, so they alone claim spans and count as owners."""
        found: list[SurfaceMatch] = []
        for index, unit in enumerate(units):
            found.extend(self._exact(index, unit, eligible))
        return found

    def _exact(
        self, index: int, unit: TextUnit, eligible: Callable[[str], bool] | None
    ) -> list[SurfaceMatch]:
        folded, folded_map = _normalised(unit.text, fold=True)
        cased, cased_map = _normalised(unit.text, fold=False)
        taken: list[tuple[int, int]] = []
        found: list[SurfaceMatch] = []
        for surface in self.surfaces:
            owners = [o for o in surface.owners if eligible is None or eligible(o[0])]
            if not owners:
                continue
            count = len({iri for iri, _ in owners})
            short = _letters(surface.normalised) <= SHORT_FORM_LETTERS
            haystack, mapping = (cased, cased_map) if short else (folded, folded_map)
            for start, end in _occurrences(haystack, surface.normalised, strict_end=short):
                span = (mapping[start], mapping[end - 1] + 1)
                if any(span[0] < t_end and t_start < span[1] for t_start, t_end in taken):
                    continue
                taken.append(span)
                found.extend(
                    SurfaceMatch(
                        iri=iri,
                        form=form,
                        surface=surface.original,
                        matched=unit.text[span[0] : span[1]],
                        unit=index,
                        start=span[0],
                        end=span[1],
                        owners=count,
                    )
                    for iri, form in owners
                )
        return found


def surface_index(model: ModelGraph, triggers: tuple[str, ...]) -> SurfaceIndex:
    forms: dict[str, SurfaceForm] = dict.fromkeys(LABEL_PROPERTIES, SurfaceForm.LABEL)
    forms.update(dict.fromkeys(triggers, SurfaceForm.TRIGGER))
    by_text: defaultdict[str, dict[tuple[str, SurfaceForm], str]] = defaultdict(dict)
    for triple in model.triples:
        form = forms.get(triple.predicate.value)
        if (
            form is None
            or not isinstance(triple.subject, Iri)
            or not isinstance(triple.object, Literal)
            or triple.subject.value not in model.terms
            or model.terms[triple.subject.value].deprecated
        ):
            continue  # retired terms are never offered, so they claim no span either
        folded = _normalised(triple.object.lexical_form, fold=True)[0]
        short = _letters(folded) <= SHORT_FORM_LETTERS
        normalised = _normalised(triple.object.lexical_form, fold=not short)[0]
        if normalised:
            by_text[normalised].setdefault((triple.subject.value, form), triple.object.lexical_form)
    surfaces = sorted(
        (
            _Surface(normalised=text, original=min(owners.values()), owners=tuple(sorted(owners)))
            for text, owners in by_text.items()
        ),
        key=lambda s: (-len(s.normalised), s.normalised),
    )
    return SurfaceIndex(surfaces=tuple(surfaces))


def _normalised(text: str, *, fold: bool) -> tuple[str, list[int]]:
    """NFKC, case folded if asked, whitespace (no-break spaces too) collapsed to one space,
    outer spaces dropped; and for each output character, the code point it came from."""
    out: list[str] = []
    mapping: list[int] = []
    for position, character in enumerate(text):
        piece = unicodedata.normalize("NFKC", character)
        if fold:
            piece = piece.casefold()
        if piece.isspace() or not piece:
            if out and out[-1] != " ":
                out.append(" ")
                mapping.append(position)
            continue
        for part in piece:
            out.append(part)
            mapping.append(position)
    while out and out[-1] == " ":
        out.pop()
        mapping.pop()
    return "".join(out), mapping


def _letters(text: str) -> int:
    return sum(character.isalnum() for character in text)


def _occurrences(haystack: str, needle: str, *, strict_end: bool) -> list[tuple[int, int]]:
    """Where `needle` stands as words: a letter or digit never touches its start, nor its
    end unless it ends in a full stop (an abbreviation's stop may run into the next word).
    Short forms bound both ends."""
    found: list[tuple[int, int]] = []
    if not needle:
        return found
    start = haystack.find(needle)
    while start != -1:
        end = start + len(needle)
        before_ok = start == 0 or not haystack[start - 1].isalnum()
        after_ok = (
            end == len(haystack)
            or not haystack[end].isalnum()
            or (needle.endswith(".") and not strict_end)
        )
        if before_ok and after_ok:
            found.append((start, end))
        start = haystack.find(needle, start + 1)
    return found
