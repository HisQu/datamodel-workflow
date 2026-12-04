"""The search-field commands (`/type:raw`, `/scoring:constant`, `/search_ontology`,
`/header_label:[person=Ada]`, `/clear`), read by the search language's command grammar
(`query_language/search_query_directives.py`, carried over from v1, CO-12) and turned into what
DMW's one search takes. DMW has no grammar of its own for them: this module only types the
grammar's result and says what each command means here.

The search operation reads them (`CorpusSearchService.search`), so the web app, Thread inputs
and the agents' tool mean the same by a command. They combine with the request's own filter,
every one required; a contradiction is refused. v1's header and subentry are generic here: the
leading and the repeated child of the corpus's document split rule (`SplitRule`)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.search.attached import AttachedKind, AttachedWith, LabelNamed, NothingAttached
from dmw.content.search.ports import SearchScoring
from dmw.content.search.query_language import parse_search_query_directives
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.search.attached import AttachedFilter


class DevelopedForm(StrEnum):
    """`/type:`: the entries with nothing attached (v1's raw regests), with annotations, or
    with statements extracted from them (v1's ontology)."""

    RAW = "raw"
    ANNOTATED = "annotated"
    ONTOLOGY = "ontology"


_KINDS: Final = {
    DevelopedForm.ANNOTATED: AttachedKind.ANNOTATION,
    DevelopedForm.ONTOLOGY: AttachedKind.EXTRACTION_RESULT,
}
_SCORING: Final = {"constant": SearchScoring.CONSTANT, "Bm_25": SearchScoring.BM25}
_RAW_COMMAND: Final = "`/type:raw` keeps entries with nothing attached"
_RAW_FILTER: Final = "The filter keeps entries with nothing attached"


class SegmentRole(StrEnum):
    """Where a label named in the search field lies, by the corpus's document split rule."""

    LEADING = "leading"
    """v1's header: the child before the first boundary."""
    REPEATED = "repeated"
    """v1's subentries: each child a boundary starts."""


@dataclass(frozen=True, slots=True)
class LabelCommand:
    key: str
    role: SegmentRole
    value: str | None


@dataclass(frozen=True, slots=True)
class SearchCommands:
    words: str
    """The query without its commands."""
    clear: bool = False
    """`/clear`: the screen clears its search settings; nothing is searched."""
    form: DevelopedForm | None = None
    scoring: SearchScoring | None = None
    in_statements: bool = False
    """`/search_ontology`: the words are matched in the statements extracted (F141)."""
    labels: tuple[LabelCommand, ...] = ()


def read_commands(query: str) -> SearchCommands:
    """The commands in `query`; his parser's refusal, a plain message, as `invalid_value`."""
    try:
        parsed = parse_search_query_directives(query)
    except ValueError as error:
        raise DmwError(ErrorCode.INVALID_VALUE, str(error), details={"field": "query"}) from None
    form = str(parsed.get("regest_type", "all"))
    scoring = parsed.get("scoring_option")
    return SearchCommands(
        words=str(parsed["query"]),
        clear=parsed.get("clear") is True,
        form=None if form == "all" else DevelopedForm(form),
        scoring=None if scoring is None else _SCORING[str(scoring)],
        in_statements=parsed.get("search_ontology_boxes") is True,
        labels=(
            *_labels(parsed, "header", SegmentRole.LEADING),
            *_labels(parsed, "subentry", SegmentRole.REPEATED),
        ),
    )


def _labels(parsed: Mapping[str, object], prefix: str, role: SegmentRole) -> list[LabelCommand]:
    plain = _strings(parsed.get(f"{prefix}_annotation_labels"))
    keys = _strings(parsed.get(f"specific_{prefix}_annotation_labels"))
    values = _strings(parsed.get(f"specific_{prefix}_annotation_values"))
    return [
        *(LabelCommand(key, role, None) for key in plain),
        *(LabelCommand(key, role, value) for key, value in zip(keys, values, strict=True)),
    ]


def _strings(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        message = f"His parser returned {type(value).__name__} where it returns a list."
        raise TypeError(message)
    return [str(item) for item in value]


def segment_types_by_role(
    segmentations: Iterable[SegmentationConfiguration],
) -> dict[SegmentRole, frozenset[str]]:
    """The segment type each role names in the corpora searched; none where their documents
    have no split rule or the rule no such child. Corpora that split their documents
    differently refuse it: one corpus's labels would count in another's role (Sol r1 R2,
    r2), and the attached-data filter spans the corpora searched."""
    mappings = set()
    for segmentation in segmentations:
        rule = segmentation.rules.get(segmentation.document_segment_type)
        mappings.add(
            (None, None)
            if rule is None
            else (rule.leading_segment_type, rule.repeated_segment_type)
        )
    if len(mappings) > 1:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The corpora searched split their entries into header and subentries differently; "
            "search them one at a time with a label command.",
            details={"field": "query"},
        )
    leading, repeated = mappings.pop() if mappings else (None, None)
    return {
        SegmentRole.LEADING: frozenset() if leading is None else frozenset({leading}),
        SegmentRole.REPEATED: frozenset() if repeated is None else frozenset({repeated}),
    }


def with_commands(
    requested: AttachedFilter | None,
    commands: SearchCommands,
    segment_types: Mapping[SegmentRole, frozenset[str]],
) -> AttachedFilter | None:
    """The request's filter with the commands' `/type:` and labels, all required."""
    named = frozenset(
        LabelNamed(label.key, segment_types[label.role], label.value) for label in commands.labels
    )
    if commands.form is DevelopedForm.RAW:
        if named:
            raise _contradiction(_RAW_COMMAND)
        if isinstance(requested, NothingAttached):
            return requested
        if requested is not None and (
            requested.kinds
            or requested.labels
            or requested.terms
            or requested.named
            or requested.placed
        ):
            raise _contradiction(_RAW_COMMAND)
        return NothingAttached(accepted_only=requested is not None and requested.accepted_only)
    kinds = frozenset({_KINDS[commands.form]}) if commands.form is not None else frozenset()
    if not (kinds or named):
        return requested
    if isinstance(requested, NothingAttached):
        raise _contradiction(_RAW_FILTER)
    if requested is None:
        return AttachedWith(kinds, frozenset(), frozenset(), accepted_only=False, named=named)
    return replace(requested, kinds=requested.kinds | kinds, named=requested.named | named)


def _contradiction(what: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        f"{what}; it takes no kind or label beside it.",
        details={"field": "query"},
    )
