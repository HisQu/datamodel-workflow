"""Segmentation configuration `dmw-segmentation/1`: how documents split into segments (D-6).

Declarative data, not code. It is stored in each corpus version's `corpus.json`, so a
corpus version fixes its segmentation too. The structure rules (names, references, no
cycles, patterns compile) are checked by the model itself; the size limits from the
`content` configuration by `check_segmentation_limits`.

`source` says where segments come from: cut by the `rules` (the default), or carried by
each imported document as its own tree (`input`, Q-31; `corpus/input_segments.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from dmw.content.domain.boundary_patterns import compile_boundary_pattern
from dmw.content.domain.document_keys import MAXIMUM_KEY_FORMS, KeyForm
from dmw.content.domain.segment_citations import (
    MAXIMUM_CITATION_FORMS,
    CitationForm,
    SegmentCitation,
)
from dmw.content.process.translations import LanguageTag
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import MAXIMUM_SEGMENT_ORDINAL, SegmentPath, SegmentStep

if TYPE_CHECKING:
    from collections.abc import Mapping

SEGMENTATION_FORMAT: Final = "dmw-segmentation/1"

type SegmentTypeName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}$")]
"""A segment type: what users name in segment paths, such as `head` or `subentry`."""


class SplitRule(BaseModel):
    """How a segment of one type splits into children.

    Each match of `boundary_pattern` (RE2 syntax) starts a child of `repeated_segment_type`:
    at the named group `start` if the pattern has one and it matched, otherwise at the
    match. A child runs to the next child's start or the parent's end. Text before the
    first child becomes the child `leading_segment_type` if one is declared; otherwise it
    belongs to the parent only. With `trim_whitespace`, children exclude surrounding
    whitespace. Empty children are dropped.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    boundary_pattern: str = Field(
        min_length=1,
        description="An RE2 regular expression (linear time; no lookarounds or "
        "backreferences). Each match starts a child, at the named group `start` if present.",
    )
    leading_segment_type: SegmentTypeName | None = Field(
        description="Type of the child before the first match, or null to keep that text "
        "in the parent only."
    )
    repeated_segment_type: SegmentTypeName = Field(
        description="Type of the children that each start at a match."
    )
    trim_whitespace: bool

    @field_validator("boundary_pattern", mode="after")
    @classmethod
    def _boundary_pattern_compiles(cls, boundary_pattern: str) -> str:
        compile_boundary_pattern(boundary_pattern)
        return boundary_pattern

    @model_validator(mode="after")
    def _child_types_differ(self) -> Self:
        if self.leading_segment_type == self.repeated_segment_type:
            message = "leading_segment_type and repeated_segment_type must differ"
            raise ValueError(message)
        return self

    def child_types(self) -> tuple[str, ...]:
        if self.leading_segment_type is None:
            return (self.repeated_segment_type,)
        return (self.leading_segment_type, self.repeated_segment_type)


class SegmentLabel(BaseModel):
    """A corpus's name for a kind of segment in one language, such as `Kopf` for `head`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    language: LanguageTag
    text: str = Field(min_length=1, max_length=80)


class SegmentSource(StrEnum):
    """Where a corpus's segments come from."""

    RULES = "rules"
    """Cut from each document's text by the configuration's rules (D-6)."""
    INPUT = "input"
    """Carried by each imported document as its own tree, checked against its text (Q-31).
    Such a corpus has no rules and never cuts a document itself."""


class SegmentationConfiguration(BaseModel):
    """A corpus's segment types, from the document down. Types without a rule are leaves."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    format: Literal["dmw-segmentation/1"]
    document_segment_type: SegmentTypeName = Field(
        description="Type of the segment that is the whole document, such as `entry`."
    )
    rules: dict[SegmentTypeName, SplitRule] = Field(
        description="Split rule per segment type. Empty for a flat corpus, and for a corpus "
        "whose segments come from the input."
    )
    source: SegmentSource = Field(
        default=SegmentSource.RULES,
        description="`rules`: segments are cut by the rules. `input`: every imported document "
        "carries its own segment tree, whose top segment has `document_segment_type`.",
    )
    key_forms: tuple[KeyForm, ...] = Field(
        default=(),
        max_length=MAXIMUM_KEY_FORMS,
        exclude_if=lambda forms: not forms,
        description="Other ways people write a document's key, such as `3/58` for "
        "`10300058` (`document_keys.py`); the search and references take them.",
    )
    segment_labels: dict[SegmentTypeName, tuple[SegmentLabel, ...]] = Field(
        default_factory=dict,
        exclude_if=lambda labels: not labels,
        description="The corpus's own name for each kind of segment, per language, such as "
        "`Regest` for `subentry`; a kind without one shows its type.",
    )
    citation_forms: tuple[CitationForm, ...] = Field(
        default=(),
        max_length=MAXIMUM_CITATION_FORMS,
        exclude_if=lambda forms: not forms,
        description="Ways people cite one part of a document, such as `3/58/1` "
        "(`segment_citations.py`); the search takes them and opens that part.",
    )

    @model_validator(mode="after")
    def _input_segments_need_no_rules(self) -> Self:
        if self.source is SegmentSource.INPUT and self.rules:
            message = "a corpus whose segments come from the input has no rules"
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _rules_form_a_tree_from_the_document(self) -> Self:
        depths = _segment_type_depths(self.document_segment_type, self.rules)
        unreachable = sorted(set(self.rules) - set(depths))
        if unreachable:
            message = f"rules for segment types that no document contains: {unreachable}"
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _labels_name_known_kinds_once_per_language(self) -> Self:
        if self.source is SegmentSource.RULES:
            known = {self.document_segment_type, *self.segment_types_below_document}
            unknown = sorted(set(self.segment_labels) - known)
            if unknown:
                message = f"names for segment types the rules never make: {unknown}"
                raise ValueError(message)
        for segment_type, labels in self.segment_labels.items():
            languages = [label.language for label in labels]
            if not labels or len(set(languages)) != len(languages):
                message = f"'{segment_type}' has one name per language, and at least one"
                raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _citations_need_the_documents_rule(self) -> Self:
        if self.citation_forms and self.document_segment_type not in self.rules:
            message = "citation forms count the document's parts by its rule; this has none"
            raise ValueError(message)
        return self

    def cited_segments(self, written: str) -> tuple[SegmentCitation, ...]:
        """The segments `written` may cite, one per citation form it is written in: the number
        `first` is the document's leading part if its rule has one, each number after it the
        next repeated part (`segment_citations.py`)."""
        rule = self.rules.get(self.document_segment_type)
        if rule is None:
            return ()
        found: list[SegmentCitation] = []
        for form in self.citation_forms:
            split = form.split(written)
            if split is None:
                continue
            document, number = split
            ordinal = number - form.first + (0 if rule.leading_segment_type else 1)
            if ordinal == 0 and rule.leading_segment_type is not None:
                step = SegmentStep(rule.leading_segment_type, None)
            elif 1 <= ordinal <= MAXIMUM_SEGMENT_ORDINAL:
                step = SegmentStep(rule.repeated_segment_type, ordinal)
            else:
                continue
            found.append(SegmentCitation(document, SegmentPath((step,))))
        return tuple(found)

    def depth(self) -> int:
        """How many levels a document has: 1 for a flat corpus."""
        return max(_segment_type_depths(self.document_segment_type, self.rules).values())

    @property
    def segment_types_below_document(self) -> tuple[str, ...]:
        """The kinds of segment the rules make below the document, shallowest first, as each
        rule names them: what a search can be limited to (F141). None for a flat corpus or one
        whose segments come from the input."""
        found: list[str] = []
        level = [self.document_segment_type]
        while level:
            level = [
                child
                for parent in level
                if (rule := self.rules.get(parent)) is not None
                for child in rule.child_types()
            ]
            found.extend(level)
        return tuple(found)

    @property
    def unit_segment_types(self) -> tuple[str, ...]:
        """The kinds of segment that repeat below the document, shallowest first: what a
        search hit can be instead of the whole document (#218), with the leading child
        beside it as its context. None for a flat corpus or one whose segments come from
        the input, whose trees don't say which kinds repeat."""
        repeated = {rule.repeated_segment_type for rule in self.rules.values()}
        return tuple(each for each in self.segment_types_below_document if each in repeated)


@dataclass(frozen=True, slots=True)
class SegmentationLimits:
    maximum_segment_depth: int
    maximum_boundary_pattern_length: int


def check_segmentation_limits(
    configuration: SegmentationConfiguration, limits: SegmentationLimits
) -> None:
    """Raise `SEGMENTATION_CONFIGURATION_INVALID` if the configuration is too large."""
    if configuration.depth() > limits.maximum_segment_depth:
        raise DmwError(
            ErrorCode.SEGMENTATION_CONFIGURATION_INVALID,
            f"Documents may have at most {limits.maximum_segment_depth} levels of segments.",
            details={"maximum_segment_depth": limits.maximum_segment_depth},
        )
    for segment_type, rule in sorted(configuration.rules.items()):
        if len(rule.boundary_pattern) > limits.maximum_boundary_pattern_length:
            raise DmwError(
                ErrorCode.SEGMENTATION_CONFIGURATION_INVALID,
                f"The boundary pattern of '{segment_type}' is longer than "
                f"{limits.maximum_boundary_pattern_length} characters.",
                details={
                    "segment_type": segment_type,
                    "maximum_boundary_pattern_length": limits.maximum_boundary_pattern_length,
                },
            )


def _segment_type_depths(
    document_segment_type: str, rules: Mapping[str, SplitRule]
) -> dict[str, int]:
    """Depth of every type reachable from the document; a type reached twice is an error,
    so the types form a tree and no document can nest without end."""
    depths = {document_segment_type: 1}
    pending = [document_segment_type]
    while pending:
        parent_type = pending.pop()
        rule = rules.get(parent_type)
        if rule is None:
            continue
        for child_type in rule.child_types():
            if child_type in depths:
                message = f"segment type '{child_type}' occurs at more than one place"
                raise ValueError(message)
            depths[child_type] = depths[parent_type] + 1
            pending.append(child_type)
    return depths
