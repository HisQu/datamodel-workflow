"""Review units: the smallest things a curator decides on (curation-ui.md CU-2, CU-5). Pure.

The server computes unit keys and digests once, so the web app and the carry-over of marks
agree. A term the model diff changes (`term_changes`, the one judgement of how a term changed)
has a term unit, with that change and the term's kind, gathering every added and removed
statement about it in any ontology module, or, for a term changed only by statements about
others (an n-ary axiom), those that name it. Every other statement, about no term, a term it
does not change (a widened domain) or the module's own header, stays with its module's item
unit, which every touched module has. A unit's digest is of its content at the head: the
same digest at a later head means the unit did not change, and its marks still count.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.candidates.statements import statements
from dmw.content.conflicts.model import ConflictLevel, TermChangeKind
from dmw.content.rdf.terms import Iri, n_triples_line
from dmw.kernel.checks import OPEN_CHECK_STATUSES

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.candidates.statements import Statement
    from dmw.content.conflicts.model import ConflictFinding, TermChange
    from dmw.content.process.selectors import OntologyTermKind
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.rdf.terms import RdfTriple
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.refs import GitObjectId

CONVERSATION_UNIT_KEY: Final = "conversation"


class UnitKind(StrEnum):
    CONVERSATION = "conversation"
    TERM = "term"
    ITEM = "item"
    AFFECTED = "affected"
    CHECK = "check"


class UnitChange(StrEnum):
    ADDED = "added"
    CHANGED = "changed"
    REMOVED = "removed"


@dataclass(frozen=True, slots=True)
class ReviewUnit:
    key: str
    kind: UnitKind
    digest: str
    items: tuple[ItemLocation, ...]
    """The touched items the unit belongs to: their curators decide it."""
    change: UnitChange | None
    term: str | None = None
    term_kind: OntologyTermKind | None = None
    """A term unit's kind in the data model, at the head or, for a removed term, the base."""
    added_triples: tuple[str, ...] = ()
    removed_triples: tuple[str, ...] = ()
    added_count: int = 0
    removed_count: int = 0


@dataclass(frozen=True, slots=True)
class ModuleDiff:
    """A touched ontology module's whole diff (not the listing's, which is capped)."""

    item: ItemLocation
    added: frozenset[RdfTriple]
    removed: frozenset[RdfTriple]


@dataclass(frozen=True, slots=True)
class OtherItemChange:
    item: ItemLocation
    old: GitObjectId | None
    new: GitObjectId | None
    library_copy: bool = False
    """The project's own version of a library item (D7): new to the project, a change of that
    item to the person. The digest still reads `old` and `new`, so marks keep their identity."""


@dataclass(frozen=True, slots=True)
class UnitInputs:
    modules: Sequence[ModuleDiff]
    other_items: Sequence[OtherItemChange]
    term_changes: Mapping[str, TermChange]
    """The model diff's changed terms, by IRI (`term_changes`)."""
    term_kinds: Mapping[str, OntologyTermKind]
    """Their kinds, at the head or, for a removed term, the base."""
    findings: Sequence[ConflictFinding]
    check_results: Sequence[CheckResult]
    maximum_listed_triples: int


@dataclass(slots=True)
class _Gathered:
    items: set[ItemLocation] = field(default_factory=set)
    added: list[tuple[str, str]] = field(default_factory=list)
    removed: list[tuple[str, str]] = field(default_factory=list)


def review_units(inputs: UnitInputs) -> tuple[ReviewUnit, ...]:
    units = [ReviewUnit(CONVERSATION_UNIT_KEY, UnitKind.CONVERSATION, _digest(), (), None)]
    terms: defaultdict[str, _Gathered] = defaultdict(_Gathered)
    leftovers: defaultdict[ItemLocation, _Gathered] = defaultdict(_Gathered)
    parts = [
        (module.item, side, part)
        for module in inputs.modules
        for side, triples in (("added", module.added), ("removed", module.removed))
        for part in statements(triples)
    ]
    for item, side, part in parts:
        changed = sorted(part.subjects & inputs.term_changes.keys())
        _gather(terms[changed[0]] if changed else leftovers[item], item, side, part)
    # A term changed only by a statement about another (an n-ary axiom, the far end of a
    # symmetric one) shows the statements that name it; they stay in their own unit too.
    named_only = inputs.term_changes.keys() - terms.keys()
    for item, side, part in parts if named_only else ():
        for iri in _named(part) & named_only:
            _gather(terms[iri], item, side, part)
    for iri, gathered in sorted(terms.items()):
        units.append(_term_unit(iri, gathered, inputs))
    touched = {module.item for module in inputs.modules}
    for item in sorted(touched, key=_item_order):
        # Every module has its unit, the home of its summary by term, even when all its
        # statements are about changed terms.
        leftover = leftovers.get(item, _Gathered())
        units.append(_lines_unit(f"item:{item.item_id}", UnitKind.ITEM, item, leftover, inputs))
    for change in sorted(inputs.other_items, key=lambda change: _item_order(change.item)):
        units.append(  # noqa: PERF401 - one unit per item, in order
            ReviewUnit(
                key=f"item:{change.item.item_id}",
                kind=UnitKind.ITEM,
                digest=_digest(str(change.old), str(change.new)),
                items=(change.item,),
                change=(
                    UnitChange.CHANGED
                    if change.library_copy
                    else _change(old=change.old is not None, new=change.new is not None)
                ),
            )
        )
    units.extend(_affected_units(inputs, touched | {c.item for c in inputs.other_items}))
    units.extend(
        ReviewUnit(
            key=f"check:{result.check_id}",
            kind=UnitKind.CHECK,
            digest=_digest(result.check_id, result.status.value, result.summary),
            items=(),
            change=None,
        )
        for result in inputs.check_results
        if result.status in OPEN_CHECK_STATUSES
    )
    return tuple(units)


def _gather(gathered: _Gathered, item: ItemLocation, side: str, part: Statement) -> None:
    gathered.items.add(item)
    lines = gathered.added if side == "added" else gathered.removed
    lines.extend((str(item.item_id), n_triples_line(t)) for t in part.triples)


def _named(part: Statement) -> set[str]:
    return {
        term.value
        for triple in part.triples
        for term in (triple.subject, triple.object)
        if isinstance(term, Iri)
    }


def _term_unit(iri: str, gathered: _Gathered, inputs: UnitInputs) -> ReviewUnit:
    kinds = inputs.term_changes[iri].kinds
    return _lines_unit(
        f"term:{iri}",
        UnitKind.TERM,
        None,
        gathered,
        inputs,
        term=iri,
        change=(
            UnitChange.ADDED
            if TermChangeKind.ADDED in kinds
            else UnitChange.REMOVED
            if TermChangeKind.REMOVED in kinds
            else UnitChange.CHANGED
        ),
        term_kind=inputs.term_kinds.get(iri),
    )


def _lines_unit(  # noqa: PLR0913 - one unit, by keyword
    key: str,
    kind: UnitKind,
    item: ItemLocation | None,
    gathered: _Gathered,
    inputs: UnitInputs,
    *,
    term: str | None = None,
    term_kind: OntologyTermKind | None = None,
    change: UnitChange = UnitChange.CHANGED,
) -> ReviewUnit:
    added = sorted(gathered.added)
    removed = sorted(gathered.removed)
    limit = inputs.maximum_listed_triples
    items = (item,) if item is not None else tuple(sorted(gathered.items, key=_item_order))
    return ReviewUnit(
        key=key,
        kind=kind,
        digest=_digest(
            *(f"+{m}\t{line}" for m, line in added), *(f"-{m}\t{line}" for m, line in removed)
        ),
        items=items,
        change=change,
        term=term,
        term_kind=term_kind,
        added_triples=tuple(line for _, line in added[:limit]),
        removed_triples=tuple(line for _, line in removed[:limit]),
        added_count=len(added),
        removed_count=len(removed),
    )


def _affected_units(inputs: UnitInputs, touched: set[ItemLocation]) -> list[ReviewUnit]:
    """Connected items the change set does not touch, with `conflict` or `check` findings."""
    by_item: dict[str, list[ConflictFinding]] = defaultdict(list)
    for finding in inputs.findings:
        if finding.item is None or finding.level is ConflictLevel.INFO:
            continue
        if any(item.item_id == finding.item.item_id for item in touched):
            continue
        by_item[str(finding.item.item_id)].append(finding)
    return [
        ReviewUnit(
            key=f"affected:{item_id}",
            kind=UnitKind.AFFECTED,
            digest=_digest(*sorted(f"{f.kind.value}\t{f.term}\t{f.message}" for f in findings)),
            items=(),
            change=None,
        )
        for item_id, findings in sorted(by_item.items())
    ]


def _change(*, old: bool, new: bool) -> UnitChange:
    if old and new:
        return UnitChange.CHANGED
    return UnitChange.ADDED if new else UnitChange.REMOVED


def _item_order(item: ItemLocation) -> tuple[str, str]:
    return item.kind.value, str(item.item_id)


def _digest(*parts: str) -> str:
    hasher = hashlib.sha256()
    for part in parts:
        hasher.update(part.encode())
        hasher.update(b"\n")
    return hasher.hexdigest()[:32]


def units_by_key(units: Sequence[ReviewUnit]) -> Mapping[str, ReviewUnit]:
    return {unit.key: unit for unit in units}
